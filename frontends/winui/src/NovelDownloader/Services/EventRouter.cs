using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Microsoft.UI.Dispatching;
using NovelDownloader.Models;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Services;

/// <summary>
/// 事件路由: BackendClient 的后台线程行 → BackendEventParser → UiThrottle 批量
/// 编组 (DispatcherQueue + ~64ms DispatcherQueueTimer) → VM。
///
/// 线程纪律 (§4.2): 解析可在后台线程做, 但所有 VM/UI 写操作一律经
/// <see cref="DispatcherQueue.TryEnqueue"/> 编组到 UI 线程后再执行 —— WinUI 3 是单线程
/// 单元, 在后台线程直接改 ObservableCollection 会崩。
///
/// 响应性 (并发洪流): 所有消息 (hello/ack/busy/error/event/stderr/exit) 按 FIFO
/// 进 <see cref="UiThrottle"/> 缓冲, UI 线程每个 ~64ms 回合批量应用:
///   - 连续 hit 合并为一次 MainViewModel.AddHitsRange (整批一次计数/占位刷新);
///   - 连续 log 合并为一次 AppendLogsRange;
///   - 同一批内多条 sprog/vprog 只应用最后一条 (最新值覆盖, 中间值不逐条刷 UI);
///   - 其余操作按原序逐条执行。
/// 旁路出口 <see cref="EventParsed"/> 仍对每条 event 逐条、按原序触发 (不丢中间事件)。
///
/// 路由: 搜索链路 (log/sprog/hit/sres/dl*) → MainViewModel;
///       校验链路 (vfile/vprog/vfile_done/vdeep/vdone + log 镜像 + sources.* ack) → SourcesViewModel。
/// dispatcher 为 null (单测) 时批量关闭, 行为与逐条同步完全一致。
/// </summary>
public sealed class EventRouter : IDisposable
{
    /// <summary>批量排空周期 (ms)。hit 洪流下 UI 每秒最多重排 ~16 次, 输入不被饿死。</summary>
    public const int FlushIntervalMs = 64;

    private readonly BackendClient _client;
    private readonly DispatcherQueue? _dispatcher;
    private readonly DispatcherQueueTimer? _timer;
    private readonly UiThrottle _throttle;
    private readonly object _sync = new();

    private MainViewModel? _vm;
    private SourcesViewModel? _sourcesVm;
    private AuthViewModel? _authVm;
    private LogSettingsViewModel? _settingsVm;
    private DownloadsViewModel? _downloadsVm;
    private ReviewViewModel? _reviewVm;
    private ProcessesViewModel? _processesVm;
    private LogViewModel? _logVm;
    private BridgeViewModel? _bridgeVm;
    private bool _disposed;

    public EventRouter(BackendClient client, DispatcherQueue? dispatcher)
    {
        _client = client;
        _dispatcher = dispatcher;
        _throttle = new UiThrottle(
            batching: dispatcher is not null,
            onCallbackThread: () => dispatcher is null || dispatcher.HasThreadAccess,
            postToCallbackThread: a => dispatcher?.TryEnqueue(new DispatcherQueueHandler(a)),
            sink: ApplyOps);

        if (dispatcher is not null)
        {
            // 构造发生在 UI 线程 (App.OnLaunched), DispatcherQueueTimer 的创建/启动也在那里。
            _timer = dispatcher.CreateTimer();
            _timer.Interval = TimeSpan.FromMilliseconds(FlushIntervalMs);
            _timer.IsRepeating = true;
            _timer.Tick += OnTimerTick;
            _timer.Start();
        }

        WireClient();
    }

    private void OnTimerTick(object? sender, object e)
    {
        TraceLog.Write("Tick");
        _throttle.FlushNow();
    }
    /// <summary>
    /// 测试/特殊接线入口: 自带节流器 (可控排空节奏), 不依赖 DispatcherQueue。
    /// 典型用法: UiThrottle(batching: true, onCallbackThread: () => true, ...) + 手动 FlushNow。
    /// </summary>
    public EventRouter(BackendClient client, UiThrottle throttle)
    {
        _client = client;
        _dispatcher = null;
        _throttle = throttle;
        WireClient();
    }

    private void WireClient()
    {
        _client.LineReceived += OnLineReceived;
        _client.StderrLineReceived += OnStderrLine;
        _client.DiagnosticMessage += OnDiagnostic;
        _client.ProcessExited += OnProcessExited;
    }

    /// <summary>核心事件出口 (任意 kind), 已在 UI 线程上触发。逐条、按原序。</summary>
    public event Action<BackendEvent>? EventParsed;

    /// <summary>hello 到达 (已在 UI 线程上触发)。</summary>
    public event Action<BackendHello>? HelloReceived;

    /// <summary>状态/诊断文本变化 (已在 UI 线程上触发)。</summary>
    public event Action<string>? StatusChanged;

    /// <summary>协议级错误 (JSON 破损 / 未知 kind), 已在 UI 线程上触发。</summary>
    public event Action<string>? ParseError;

    /// <summary>把搜索页 VM 接上搜索链路 (log/sprog/hit/sres/dl* + hello)。</summary>
    public void Attach(MainViewModel vm)
    {
        lock (_sync)
        {
            _vm = vm;
            // v1.43: 本地操作提示转投日志页 (来源=系统)。
            vm.LocalLogged += m => LogVm()?.Append(
                "sys", m, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"), DateTime.Now.ToString("fff"));
        }
    }

    /// <summary>把书源页 VM 接上校验链路 (v* + log 镜像 + sources.* ack)。</summary>
    public void Attach(SourcesViewModel vm)
    {
        lock (_sync)
        {
            _sourcesVm = vm;
        }
    }

    /// <summary>把登录头页 VM 接上 auth 链路 (auth.* ack + log 镜像 + 错误/忙拒)。</summary>
    public void Attach(AuthViewModel vm)
    {
        lock (_sync)
        {
            _authVm = vm;
        }
    }

    /// <summary>把设置页 VM 接上 data.* / cache.clear / data.clear ack 链路。</summary>
    public void Attach(LogSettingsViewModel vm)
    {
        lock (_sync)
        {
            _settingsVm = vm;
        }
    }

    /// <summary>把下载页 VM 接上 downloads.* ack 链路。</summary>
    public void Attach(DownloadsViewModel vm)
    {
        lock (_sync)
        {
            _downloadsVm = vm;
        }
    }

    /// <summary>把校验页 VM 接上 ai.config/reports.get ack + ar* 事件链路。</summary>
    public void Attach(ReviewViewModel vm)
    {
        lock (_sync)
        {
            _reviewVm = vm;
        }
    }

    /// <summary>把进程页 VM 接上 tasks.*/policy.set ack + 带 task_id 事件链路。</summary>
    public void Attach(ProcessesViewModel vm)
    {
        lock (_sync)
        {
            _processesVm = vm;
        }
    }

    /// <summary>把日志页 VM 接上全部 log 事件 (v1.43, 按来源 scope 分组)。</summary>
    public void Attach(LogViewModel vm)
    {
        lock (_sync)
        {
            _logVm = vm;
        }
    }

    /// <summary>把 AI 联动页 VM 接上 bridge.* ack 与 scope=bridge 调用记录。</summary>
    public void Attach(BridgeViewModel vm)
    {
        lock (_sync)
        {
            _bridgeVm = vm;
        }
    }

    /// <summary>
    /// 测试/复用入口: 直接投喂一行后端输出 (无需真实进程)。
    /// dispatcher 为 null 且节流器批量关闭时同步执行, 便于脱离 UI 线程做状态机单测。
    /// </summary>
    public void RouteRawLine(string line) => OnLineReceived(line);

    // ------------------------------------------------------------ 后台线程 --

    private void OnLineReceived(string line)
    {
        var env = BackendEventParser.ParseEnvelope(line, out var error);
        if (error is not null)
        {
            PostOp(new ActionOp(() =>
            {
                ParseError?.Invoke(error);
                Vm()?.AppendLog("[失败] " + error);
            }));
            return;
        }

        if (env is null)
        {
            return;
        }

        if (env.Type == "hello")
        {
            var hello = env.ToHello();
            PostOp(new ActionOp(() =>
            {
                HelloReceived?.Invoke(hello);
                Vm()?.ApplyHello(hello);
            }));
            return;
        }

        if (env.Type == "error")
        {
            var msg = env.Message ?? "未知协议错误";
            var errCmd = env.Cmd ?? "";
            PostOp(new ActionOp(() =>
            {
                StatusChanged?.Invoke("后端错误: " + msg);
                Vm()?.AppendLog("[失败] [后端] " + msg);
                if (errCmd == "download" && ExtraInt(env, "request_id") is int requestId)
                {
                    Vm()?.RejectDownload(requestId, msg);
                }
                // auth 命令族错误路由到登录头页 (auth.fetch 失败要复位抓取态)。
                if (errCmd.StartsWith("auth.", StringComparison.Ordinal))
                {
                    AuthVm()?.OnAuthError(errCmd, msg);
                }

                // data.*/清理命令错误: 设置页解锁 (迁移失败/清理失败都要恢复按钮)。
                if (IsSettingsCmd(errCmd))
                {
                    SettingsVm()?.OnBackendError(errCmd, msg);
                }

                // downloads.* 错误: 下载页解锁。
                if (errCmd.StartsWith("downloads.", StringComparison.Ordinal))
                {
                    DownloadsVm()?.OnBackendError(errCmd, msg);
                }

                // 校验命令族错误: 校验页状态行显示原因。
                if (IsReviewCmd(errCmd))
                {
                    ReviewVm()?.OnBackendError(msg);
                }

                // 任务/限流/站点速度命令错误: 进程页状态行显示原因。
                if (IsProcessesCmd(errCmd))
                {
                    ProcessesVm()?.OnBackendError(errCmd, msg);
                }

                // bridge.* 命令错误: AI 联动页状态行显示原因。
                if (IsBridgeCmd(errCmd))
                {
                    BridgeVm()?.OnBridgeError(errCmd, msg);
                }
            }));
            return;
        }

        if (env.Type == "busy")
        {
            var running = env.Running ?? "";
            var busyCmd = env.Cmd ?? "";
            var msg = $"后端忙 (正在跑 {running}), 已拒绝本条命令。";
            PostOp(new ActionOp(() =>
            {
                StatusChanged?.Invoke(msg);
                Vm()?.AbortSearch(msg);
                // 被拒的若是 verify, 书源页同样要解锁, 否则按钮永远停在「停止」。
                if (busyCmd == "verify")
                {
                    SourcesVm()?.AbortVerify(msg);
                }

                // 被拒的若是 auth.fetch, 登录头页复位抓取/批量态。
                if (busyCmd == "auth.fetch")
                {
                    AuthVm()?.OnAuthRejected(msg);
                }

                // 被拒的若是设置页命令族 (重操作在跑), 同样要解锁。
                if (IsSettingsCmd(busyCmd))
                {
                    SettingsVm()?.OnBackendError(busyCmd, msg);
                }

                // 被拒的若是 downloads.*, 下载页解锁。
                if (busyCmd.StartsWith("downloads.", StringComparison.Ordinal))
                {
                    DownloadsVm()?.OnBackendError(busyCmd, msg);
                }
            }));
            return;
        }

        if (env.Type == "ack")
        {
            PostOp(BuildAckOp(env));
            return;
        }

        var ev = BackendEventParser.ParseEventFromEnvelope(env, out var evError);
        if (evError is not null)
        {
            PostOp(new ActionOp(() =>
            {
                ParseError?.Invoke(evError);
                Vm()?.AppendLog("[失败] " + evError);
            }));
            return;
        }

        if (ev is not null)
        {
            PostOp(new EventOp(ev));
        }
    }

    /// <summary>ack → 操作。携带数据的 ack 解析后投递对应 VM; 纯回执不再刷日志。</summary>
    private ThrottleOp BuildAckOp(BackendEnvelope env)
    {
        if (env.Cmd == "sources.list")
        {
            // 解析在后台线程做 (纯函数, JSON 读取不碰 UI)。
            var result = BackendEventParser.ParseSourcesListAck(env);
            var groups = env.Groups;
            return new ActionOp(() =>
            {
                var svm = SourcesVm();
                if (result is not null)
                {
                    svm?.ApplySourcesList(result);
                }
                else
                {
                    svm?.FinishListLoad();
                }

                if (groups is { Count: > 0 })
                {
                    Vm()?.ApplyGroups(groups);
                }
            });
        }

        if (env.Cmd == "auth.list")
        {
            var result = BackendEventParser.ParseAuthListAck(env);
            return new ActionOp(() =>
            {
                var avm = AuthVm();
                if (result is not null)
                {
                    avm?.ApplyAuthList(result.Entries);
                }
                else
                {
                    avm?.FinishListLoad();
                }
            });
        }

        if (env.Cmd == "auth.save")
        {
            return new ActionOp(() => AuthVm()?.OnAuthSavedAck(env.Count));
        }

        if (env.Cmd == "auth.fetch")
        {
            var info = BackendEventParser.ParseAuthFetchAck(env);
            return new ActionOp(() =>
            {
                if (info is not null)
                {
                    AuthVm()?.ApplyFetchAck(info);
                }
            });
        }

        if (env.Cmd is "data.getdir" or "config.get")
        {
            var paths = BackendEventParser.ParseDataGetDirAck(env);
            var policy = ExtraString(env, "download_policy");
            return new ActionOp(() =>
            {
                if (paths is not null)
                {
                    SettingsVm()?.ApplyPaths(paths);
                    Vm()?.ApplyPaths(paths);
                }

                // config.get 的 download_policy 回填进程页限流策略下拉。
                if (policy is not null)
                {
                    ProcessesVm()?.ApplyPolicy(policy);
                }
            });
        }

        if (env.Cmd == "data.setdir")
        {
            var result = BackendEventParser.ParseDataSetDirAck(env);
            return new ActionOp(() =>
            {
                if (result is not null)
                {
                    SettingsVm()?.OnSetDirAck(result);
                    Vm()?.ApplyPaths(result.Paths);
                }
            });
        }

        if (env.Cmd is "cache.clear" or "data.clear")
        {
            var clearCmd = env.Cmd;
            var result = BackendEventParser.ParseClearAck(env, clearCmd);
            return new ActionOp(() =>
            {
                if (result is not null)
                {
                    SettingsVm()?.OnClearAck(clearCmd, result);
                }
            });
        }

        if (env.Cmd == "downloads.list")
        {
            var result = BackendEventParser.ParseDownloadsListAck(env);
            return new ActionOp(() =>
            {
                var dvm = DownloadsVm();
                if (result is not null)
                {
                    dvm?.ApplyList(result);
                    // 校验页的对象清单同源复用 (同名多版本在 ReviewViewModel 里归组)。
                    ReviewVm()?.ApplyDownloads(result);
                }
                else
                {
                    dvm?.FinishList();
                }
            });
        }

        if (env.Cmd == "downloads.delete")
        {
            var path = ExtraString(env, "path");
            return new ActionOp(() =>
            {
                if (path is not null)
                {
                    DownloadsVm()?.OnDeleteAck(path);
                }
            });
        }

        if (env.Cmd == "downloads.notes")
        {
            // v1.45.0: 修复版旁注 (AI 裁决依据/被拒原因只在里面)。
            var notes = BackendEventParser.ParseDownloadsNotesAck(env);
            return new ActionOp(() =>
            {
                if (notes is { } n)
                {
                    DownloadsVm()?.OnNotesAck(n.Path, n.Notes);
                }
            });
        }

        // ---------------- 任务化 / 校验审查 ack (v1.42) ----------------

        if (env.Cmd == "download" && ExtraInt(env, "request_id") is int requestId
            && ExtraInt(env, "batch_id") is int downloadBatch)
        {
            return new ActionOp(() =>
            {
                if (Vm()?.AcceptDownload(requestId, downloadBatch) == true)
                {
                    _ = _client.TaskStopBatchAsync(downloadBatch);
                }
            });
        }

        if (env.Cmd == "task")
        {
            // 受理 ack: {"cmd":"task","id":N,"kind":...,"title":...}
            // v1.43: kind=search/download 额外通知主 VM (会话绑定/下载停止要用)。
            // v1.45.0: 带 batch_id (下载批次归组用)。
            var task = BackendEventParser.ParseTaskAck(env);
            return new ActionOp(() =>
            {
                if (task is not { } t)
                {
                    return;
                }

                var meta = env.Extra is not null && env.Extra.TryGetValue("meta", out var data) ? data : default;
                ProcessesVm()?.ApplyTaskAck(t.Id, t.Kind, t.Title, t.BatchId, meta);
                if (t.Kind == "search")
                {
                    Vm()?.OnSearchTaskAccepted(t.Id, t.Title);
                }
                else if (t.Kind == "download")
                {
                    Vm()?.OnDownloadTaskAccepted(t.Id, t.BatchId);
                }
            });
        }

        if (env.Cmd == "task.stop")
        {
            // v1.45.0: 整批停止的 ack {"batch_id":N,"stopping":true,"count":M};
            // 单本停止 {"id":N,"stopping":true} 无需额外处理 (状态由事件流/tasks.list 兜底)。
            var batchId = ExtraInt(env, "batch_id");
            var count = ExtraInt(env, "count") ?? 0;
            if (batchId is { } b)
            {
                return new ActionOp(() => ProcessesVm()?.ApplyStopBatchAck(b, count));
            }

            var id = ExtraInt(env, "id");
            return id is int taskId
                ? new ActionOp(() => ProcessesVm()?.ApplyStopAck(taskId))
                : NullOp;
        }

        if (env.Cmd == "tasks.list")
        {
            var result = BackendEventParser.ParseTasksListAck(env);
            return new ActionOp(() =>
            {
                if (result is not null)
                {
                    ProcessesVm()?.ApplyTasksList(result);
                }
            });
        }

        if (env.Cmd == "task.pause")
        {
            var id = env.TaskId ?? ExtraInt(env, "id") ?? -1;
            var paused = ExtraBool(env, "paused") ?? false;
            return new ActionOp(() =>
            {
                Vm()?.SetSearchPaused(id, paused);
                ProcessesVm()?.ApplyPauseAck(id, paused);
            });
        }

        if (env.Cmd == "task.remove")
        {
            var id = env.TaskId ?? ExtraInt(env, "id") ?? -1;
            var removed = ExtraBool(env, "removed") ?? true;
            return new ActionOp(() => ProcessesVm()?.ApplyRemoveAck(id, removed));
        }

        if (env.Cmd == "tasks.clear")
        {
            var removed = ExtraIntArray(env, "removed");
            return new ActionOp(() => ProcessesVm()?.ApplyTasksClearAck(removed));
        }

        if (env.Cmd == "policy.set")
        {
            var policy = ExtraString(env, "policy");
            return new ActionOp(() =>
            {
                if (policy is not null)
                {
                    ProcessesVm()?.ApplyPolicy(policy);
                }
            });
        }

        if (env.Cmd == "ai.config")
        {
            var result = BackendEventParser.ParseAiConfigAck(env);
            return new ActionOp(() =>
            {
                if (result is not null)
                {
                    ReviewVm()?.ApplyAiConfig(result);
                }
            });
        }

        if (env.Cmd == "reports.get")
        {
            var report = BackendEventParser.ParseReportAck(env);
            return new ActionOp(() =>
            {
                if (report is not null)
                {
                    ReviewVm()?.ApplyReport(report);
                }
            });
        }

        if (env.Cmd == "sources.add")
        {
            // added/copied/skipped(校验产物被拒) → 即时日志, 不再只靠列表刷新兜底。
            var added = ExtraStringArray(env, "added");
            var skipped = ExtraStringArray(env, "skipped");
            return new ActionOp(() =>
            {
                var svm = SourcesVm();
                if (svm is null)
                {
                    return;
                }
                if (added is { Count: > 0 })
                {
                    svm.AppendLog($"已加入清单: {string.Join("、", added)}");
                }
                if (skipped is { Count: > 0 })
                {
                    svm.AppendLog($"[注意] 跳过校验产物(不能当书源输入): {string.Join("、", skipped)}");
                }
            });
        }

        if (env.Cmd == "sources.remove")
        {
            var note = ExtraString(env, "note");
            var removed = ExtraString(env, "removed");
            return new ActionOp(() =>
            {
                var svm = SourcesVm();
                if (svm is null)
                {
                    return;
                }
                svm.AppendLog($"已移出清单: {removed}" + (note is null ? "" : $"({note})"));
            });
        }

        if (env.Cmd == "auth.batch.start")
        {
            return new ActionOp(() =>
                AuthVm()?.ApplyBatchStartAck(
                    ExtraInt(env, "hosts") ?? 0,
                    ExtraInt(env, "skipped") ?? 0,
                    ExtraInt(env, "n_all") ?? 0,
                    ExtraInt(env, "k") ?? 0));
        }

        if (env.Cmd == "auth.batch.pause")
        {
            return new ActionOp(() =>
                AuthVm()?.OnBatchPauseAck(ExtraBool(env, "paused") ?? false));
        }

        // ---------------- v1.43: AI 联动桥 / 站点速度表 ----------------
        if (env.Cmd == "bridge.start")
        {
            var port = ExtraInt(env, "port") ?? 0;
            var token = ExtraString(env, "token") ?? "";
            var started = ExtraString(env, "started_at") ?? "";
            return new ActionOp(() => BridgeVm()?.ApplyStartAck(port, token, started));
        }

        if (env.Cmd == "bridge.stop")
        {
            return new ActionOp(() => BridgeVm()?.ApplyStopAck());
        }

        if (env.Cmd == "bridge.status")
        {
            var enabled = ExtraBool(env, "enabled") ?? false;
            var port = ExtraInt(env, "port") ?? 0;
            string? token = null;
            string? started = null;
            if (env.Extra is not null
                && env.Extra.TryGetValue("info", out var info)
                && info.ValueKind == JsonValueKind.Object)
            {
                if (info.TryGetProperty("token", out var tk)
                    && tk.ValueKind == JsonValueKind.String)
                {
                    token = tk.GetString();
                }
                if (info.TryGetProperty("started_at", out var sa)
                    && sa.ValueKind == JsonValueKind.String)
                {
                    started = sa.GetString();
                }
            }
            return new ActionOp(() => BridgeVm()?.ApplyStatusAck(
                enabled, port, token ?? "", started ?? ""));
        }

        if (env.Cmd == "site.list")
        {
            var sites = new List<(string Host, string Policy, int? Workers)>();
            if (env.Extra is not null
                && env.Extra.TryGetValue("sites", out var arr)
                && arr.ValueKind == JsonValueKind.Array)
            {
                foreach (var it in arr.EnumerateArray())
                {
                    var host = it.TryGetProperty("host", out var h)
                        ? h.GetString() ?? "" : "";
                    var pol = it.TryGetProperty("policy", out var p)
                              && p.ValueKind == JsonValueKind.String
                        ? p.GetString() ?? "auto" : "auto";
                    int? w = it.TryGetProperty("workers", out var wk)
                             && wk.ValueKind == JsonValueKind.Number
                        ? wk.GetInt32() : null;
                    if (!string.IsNullOrEmpty(host))
                    {
                        sites.Add((host, pol, w));
                    }
                }
            }

            var def = ExtraString(env, "default");
            return new ActionOp(() => ProcessesVm()?.ApplySiteList(sites, def));
        }

        if (env.Cmd == "site.set" || env.Cmd == "site.remove")
        {
            // 站点速度表改动 → 进程页重新拉取整表 (数据源单一: site.list)。
            // 只发 SiteChanged: 进程页收到后走 backend.SiteListAsync()。
            // 此前这里还额外 Task.Run 了一条裸 "site.list" 字符串, 那是把命令名
            // 当 JSON 发给后端(必回「JSON 解析失败」), 且与页面的重拉重复。
            return new ActionOp(() => ProcessesVm()?.OnSiteChanged());
        }

        return NullOp;
    }

    /// <summary>ack 顶层扩展字段里的整数; 缺失/非数字返回 null。</summary>
    private static int? ExtraInt(BackendEnvelope env, string key)
    {
        if (env.Extra is not null
            && env.Extra.TryGetValue(key, out var el)
            && el.ValueKind == JsonValueKind.Number)
        {
            return el.GetInt32();
        }

        return null;
    }

    /// <summary>ack 顶层扩展字段里的布尔; 缺失/非布尔返回 null。</summary>
    private static bool? ExtraBool(BackendEnvelope env, string key)
    {
        if (env.Extra is not null
            && env.Extra.TryGetValue(key, out var el)
            && el.ValueKind is JsonValueKind.True or JsonValueKind.False)
        {
            return el.GetBoolean();
        }

        return null;
    }

    /// <summary>ack 顶层扩展字段里的整数数组; 缺失/非数组回空表。</summary>
    private static IReadOnlyList<int> ExtraIntArray(BackendEnvelope env, string key)
    {
        var list = new List<int>();
        if (env.Extra is not null
            && env.Extra.TryGetValue(key, out var el)
            && el.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in el.EnumerateArray())
            {
                if (item.ValueKind == JsonValueKind.Number)
                {
                    list.Add(item.GetInt32());
                }
            }
        }

        return list;
    }

    /// <summary>ack 顶层扩展字段里的字符串数组; 缺失/非数组返回 null。</summary>
    private static IReadOnlyList<string>? ExtraStringArray(BackendEnvelope env, string key)
    {
        if (env.Extra is not null
            && env.Extra.TryGetValue(key, out var el)
            && el.ValueKind == JsonValueKind.Array)
        {
            var list = new List<string>();
            foreach (var item in el.EnumerateArray())
            {
                if (item.ValueKind == JsonValueKind.String)
                {
                    list.Add(item.GetString() ?? "");
                }
            }
            return list;
        }

        return null;
    }

    private static readonly ThrottleOp NullOp = new ActionOp(() => { });

    private void OnStderrLine(string line)
    {
        if (string.IsNullOrWhiteSpace(line))
        {
            return;
        }

        PostOp(new ActionOp(() => Vm()?.AppendLog("[stderr] " + line)));
    }

    private void OnDiagnostic(string message)
    {
        PostOp(new ActionOp(() =>
        {
            StatusChanged?.Invoke(message);
            Vm()?.AppendLog(message);
        }));
    }

    private void OnProcessExited(int code)
    {
        var msg = $"后端进程已退出 (退出码 {code})。";
        PostOp(new ActionOp(() =>
        {
            StatusChanged?.Invoke(msg);
            Vm()?.AppendLog(msg);
            // 进程没了, 搜索/校验态必须解锁, 否则按钮会永远停在「停止」。
            Vm()?.AbortSearch("后端进程已退出");
            Vm()?.AbortAllDownloads("后端进程已退出");
            SourcesVm()?.AbortVerify("后端进程已退出");
            // 登录头页: 抓取浏览器也没了, 复位抓取/批量态。
            AuthVm()?.AbortAll("后端进程已退出");
            // 下载页: 刷新/删除在途也会被掐, 解锁。
            DownloadsVm()?.AbortAll("后端进程已退出");
            // 校验/进程页: 状态行提示 (任务行原样保留, 后端恢复后 tasks.list 兜底刷新)。
            ReviewVm()?.OnBackendError(msg);
            ProcessesVm()?.OnBackendError("exit", msg);
        }));
    }

    private void PostOp(ThrottleOp op)
    {
        lock (_sync)
        {
            if (_disposed)
            {
                return;
            }
        }

        _throttle.Post(op);
    }

    // ------------------------------------------------------- 批量应用 (UI 线程) --

    /// <summary>
    /// UiThrottle 的 sink: 在 UI 线程按原序应用一批操作。
    /// 连续 hit/log 合并; 批内 sprog/vprog 仅保留最后一条 (最新值覆盖)。
    /// </summary>
    public void ApplyOps(IReadOnlyList<ThrottleOp> ops)
    {
        if (_disposed)
        {
            return;
        }

        TraceLog.Write($"ApplyOps n={ops.Count}");

        var vm = Vm();
        var svm = SourcesVm();
        var avm = AuthVm();

        // 1) 旁路出口逐条按序回放 (不丢被合流的中间事件)。
        foreach (var op in ops)
        {
            if (op is EventOp e)
            {
                EventParsed?.Invoke(e.Event);
            }
        }

        // 2) 合流锚点: 批内 sprog / vprog 按 (kind, task_id) 各保留最后一条
        //    (更早的同 kind+同任务跳过, 不逐条刷)。v1.44 修正: 锚点原为全局
        //    "最后一条", 多会话并发时同批交错会丢掉其它会话的进度文本。
        //    无 task_id 的事件(旧信封)走独立哨兵。
        var lastSprog = new Dictionary<int, int>();
        var lastVprog = new Dictionary<int, int>();
        var lastSprogAny = -1;
        var lastVprogAny = -1;
        for (var i = 0; i < ops.Count; i++)
        {
            if (ops[i] is EventOp op1 && op1.Event is SearchProgressEvent)
            {
                if (op1.Event.TaskId is int t1)
                {
                    lastSprog[t1] = i;
                }
                else
                {
                    lastSprogAny = i;
                }
            }
            else if (ops[i] is EventOp op2 && op2.Event is VerifyProgressEvent)
            {
                if (op2.Event.TaskId is int t2)
                {
                    lastVprog[t2] = i;
                }
                else
                {
                    lastVprogAny = i;
                }
            }
        }

        // 3) 顺序应用, 连续同种合流。
        var idx = 0;
        while (idx < ops.Count)
        {
            switch (ops[idx])
            {
                case ActionOp action:
                {
                    action.Action();
                    idx++;
                    continue;
                }

                case EventOp { Event: HitEvent }:
                {
                    // v1.43 多会话: 连续 hit 按 task_id 分段, 各归各的会话
                    // (两个搜索并发流式上屏时, 批内会交错)。
                    var j = idx;
                    while (j < ops.Count && ops[j] is EventOp { Event: HitEvent })
                    {
                        var tid = ((EventOp)ops[j]).Event.TaskId;
                        var items = new List<HitItem>();
                        while (j < ops.Count && ops[j] is EventOp inner
                               && inner.Event is HitEvent h2
                               && inner.Event.TaskId == tid)
                        {
                            items.Add(HitItem.FromDto(h2.Hit));
                            j++;
                        }

                        vm?.AddHitsRange(items, tid);
                    }

                    idx = j;
                    continue;
                }

                case EventOp { Event: LogEvent }:
                {
                    // v1.43: 全量日志入日志页(按 scope 分组), bridge 来源同时
                    // 供联动页"最近调用"显示。
                    // v1.45.0: 先收集再一次性入集 —— 逐条 Append 会每条发一次
                    // CollectionChanged, 4000 条日志能把 UI 线程占满(实测假死)。
                    var now = DateTime.Now;
                    var stamp = now.ToString("yyyy-MM-dd HH:mm:ss");
                    var ms = now.ToString("fff");
                    var batch = new List<LogViewModel.LogLine>();
                    var j = idx;
                    while (j < ops.Count && ops[j] is EventOp { Event: LogEvent l })
                    {
                        var scope = l.Scope ?? "";
                        batch.Add(LogViewModel.MakeLine(scope, l.Message, stamp, ms));
                        if (scope == "bridge")
                        {
                            BridgeVm()?.ApplyCall(l.Message, stamp);
                        }
                        j++;
                    }

                    LogVm()?.AppendRange(batch);
                    idx = j;
                    continue;
                }

                case EventOp { Event: SearchProgressEvent prog }:
                {
                    // v1.43: 进度归所属会话 (当前视图的才更新 SearchProgress);
                    // v1.44: 锚点按 task_id, 多会话同批不互吞。
                    var sAnchor = prog.TaskId is int sid
                        ? (lastSprog.TryGetValue(sid, out var sv) ? sv : -1)
                        : lastSprogAny;
                    if (sAnchor == idx && vm is not null)
                    {
                        vm.ApplySearchProgress(prog.Text, prog.TaskId);
                        ProcessesVm()?.ApplyTaskEvent(prog);
                    }

                    idx++;
                    continue;
                }

                case EventOp op when op.Event is VerifyProgressEvent:
                {
                    var vAnchor = op.Event.TaskId is int vid
                        ? (lastVprog.TryGetValue(vid, out var vv) ? vv : -1)
                        : lastVprogAny;
                    if (vAnchor == idx && svm is not null)
                    {
                        svm.ApplyEvent(op.Event);
                    }

                    idx++;
                    continue;
                }

                case EventOp op when op.Event is ParaProgressEvent pp:
                {
                    avm?.ApplyParaProgress(pp.Done, pp.Total, pp.K);
                    idx++;
                    continue;
                }

                case EventOp op when op.Event is LoginStageEvent ls:
                {
                    avm?.EnterLoginStage(ls.Instant, ls.Para, ls.Left, ls.K);
                    idx++;
                    continue;
                }

                case EventOp op when op.Event is LoginProgressEvent lp:
                {
                    avm?.ApplyLoginProgress(lp.Done, lp.Total, lp.K, lp.Got,
                        lp.Skip, lp.CurHost, lp.Idle);
                    idx++;
                    continue;
                }

                case EventOp op when op.Event is AutoDoneEvent done:
                {
                    avm?.ApplyAutoDone(done);
                    idx++;
                    continue;
                }

                case EventOp { Event: ReviewHitEvent }:
                {
                    // v1.45.0: arhit 逐条上屏且每条携带各版本全文片段 —— 本地规则
                    // 改"一处一条"后一次校验能发几千条, 每条还要过 ProcessesViewModel
                    // 的线性 Find + 4 次属性通知。前端对它**没有任何消费者**(校验页
                    // 只认报告, 进程页只拿它猜 kind 建占位行), 所以整段合流丢弃:
                    // 保留每 task 最后一条即可满足 GuessKind 的占位需求。
                    var j = idx;
                    while (j < ops.Count && ops[j] is EventOp { Event: ReviewHitEvent })
                    {
                        j++;
                    }

                    var last = (ReviewHitEvent)((EventOp)ops[j - 1]).Event;
                    if (last.TaskId is not null)
                    {
                        ProcessesVm()?.ApplyTaskEvent(last);
                    }

                    idx = j;
                    continue;
                }

                case EventOp single:
                {
                    var kind = single.Event.Kind;
                    vm?.ApplyEvent(single.Event);   // v* 在 MainViewModel 里 default 忽略
                    if (kind.Length > 0 && kind[0] == 'v')
                    {
                        svm?.ApplyEvent(single.Event);   // vfile/vfile_done/vdeep/vdone
                    }

                    // v1.42 任务链路: 带 task_id 的事件归进程页对应任务行;
                    // ar* 事件同时喂校验页 (进度/完成报告/错误)。
                    if (single.Event.TaskId is not null)
                    {
                        ProcessesVm()?.ApplyTaskEvent(single.Event);
                    }

                    if (kind.Length > 1 && kind[0] == 'a' && kind[1] == 'r')
                    {
                        ReviewVm()?.ApplyReviewEvent(single.Event);
                    }

                    idx++;
                    continue;
                }
            }
        }
    }

    // ------------------------------------------------------------ VM 引用读取 --

    private MainViewModel? Vm()
    {
        lock (_sync)
        {
            return _vm;
        }
    }

    private SourcesViewModel? SourcesVm()
    {
        lock (_sync)
        {
            return _sourcesVm;
        }
    }

    private AuthViewModel? AuthVm()
    {
        lock (_sync)
        {
            return _authVm;
        }
    }

    private LogSettingsViewModel? SettingsVm()
    {
        lock (_sync)
        {
            return _settingsVm;
        }
    }

    private DownloadsViewModel? DownloadsVm()
    {
        lock (_sync)
        {
            return _downloadsVm;
        }
    }

    private ReviewViewModel? ReviewVm()
    {
        lock (_sync)
        {
            return _reviewVm;
        }
    }

    private ProcessesViewModel? ProcessesVm()
    {
        lock (_sync)
        {
            return _processesVm;
        }
    }

    private LogViewModel? LogVm()
    {
        lock (_sync)
        {
            return _logVm;
        }
    }

    private BridgeViewModel? BridgeVm()
    {
        lock (_sync)
        {
            return _bridgeVm;
        }
    }

    /// <summary>ack 顶层扩展字段 (JsonExtensionData) 里的字符串; 缺失/非字符串返回 null。</summary>
    private static string? ExtraString(BackendEnvelope env, string key)
    {
        if (env.Extra is not null
            && env.Extra.TryGetValue(key, out var el)
            && el.ValueKind == JsonValueKind.String)
        {
            return el.GetString();
        }

        return null;
    }

    /// <summary>设置页命令族: data.* / cache.clear / data.clear (错误与忙拒都要解锁)。</summary>
    private static bool IsSettingsCmd(string cmd)
        => cmd.StartsWith("data.", StringComparison.Ordinal)
           || cmd is "cache.clear" or "data.clear";

    /// <summary>校验页命令族: review / ai.config / reports.get。</summary>
    private static bool IsReviewCmd(string cmd)
        => cmd is "review" or "ai.config" or "reports.get";

    /// <summary>进程页命令族: task.* / tasks.* / policy.set / site.*。</summary>
    private static bool IsProcessesCmd(string cmd)
        => cmd.StartsWith("task", StringComparison.Ordinal)
           || cmd.StartsWith("site.", StringComparison.Ordinal)
           || cmd == "policy.set";

    /// <summary>AI 联动页命令族: bridge.* (错误与状态都路由到联动页)。</summary>
    private static bool IsBridgeCmd(string cmd)
        => cmd.StartsWith("bridge.", StringComparison.Ordinal);

    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        try
        {
            if (_timer is not null)
            {
                _timer.Stop();
                _timer.Tick -= OnTimerTick;
            }
        }
        catch
        {
        }

        _throttle.ClearPending();
        _client.LineReceived -= OnLineReceived;
        _client.StderrLineReceived -= OnStderrLine;
        _client.DiagnosticMessage -= OnDiagnostic;
        _client.ProcessExited -= OnProcessExited;
    }
}
