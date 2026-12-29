using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using System.Text.Json;
using NovelDownloader.Services.Backend;

namespace NovelDownloader.ViewModels;

/// <summary>
/// 进程页 VM (v1.42): 后端任务注册表 (下载/校验) 的前端镜像。
///
/// 纯逻辑, 不引用任何 WinUI 类型, 所有写入由 EventRouter 在 UI 线程调用。
/// 数据来源双通道:
///   - tasks.list ack (整表刷新, 页面加载与定时兜底);
///   - 带 task_id 的事件 (dlbook/dlprog/dldone/dlcancel/dlcool/arprog/ardone/arerr…) 增量归行。
/// 状态机: queued/run/pause/done/cancel/fail 为后端口径; "限流冷却"由前端收到
/// dlcool 时叠加 CoolUntil 时间戳, 倒计时归零回到 run 的显示 (后端无 cool 状态)。
/// </summary>
public sealed class ProcessesViewModel : ObservableObject
{
    /// <summary>限流策略候选 (值 = 线协议, 文案 = 页面 ComboBox 显示)。</summary>
    public static readonly IReadOnlyList<OptionItem> Policies = new[]
    {
        new OptionItem("auto", "自动 · 先快后慢"),
        new OptionItem("gentle", "温和 · 3.5 秒/请求"),
        new OptionItem("std", "标准 · 1.5 秒/请求"),
        new OptionItem("aggr", "激进 · 0.5 秒/请求"),
    };

    public ObservableCollection<TaskRow> Tasks { get; } = new();

    /// <summary>站点速度表 (v1.43): 域名 / 速度档 / 并发上限, site.list 整表重建。</summary>
    public ObservableCollection<SiteRow> Sites { get; } = new();

    /// <summary>行内编辑提交 (页面订阅后发 site.set)。</summary>
    public event Action<(string Host, string Policy, int? Workers)>? SiteEdited;

    /// <summary>site.list ack: 整表重建 + 全局默认档回填。</summary>
    public void ApplySiteList(
        IReadOnlyList<(string Host, string Policy, int? Workers)> sites,
        string? defaultPolicy)
    {
        Sites.Clear();
        foreach (var (host, policy, workers) in sites)
        {
            // 传线协议值(policy 本身), 构造器内部统一转显示文案 —— 此前这里
            // 先转一次、构造器又按线协议再转一次, 结果所有行都落回默认"自动"。
            var row = new SiteRow(host, policy, workers);
            row.OnChanged = () =>
            {
                int? w = int.TryParse(row.WorkersText, out var v) && v > 0 ? v : null;
                SiteEdited?.Invoke((row.Host, row.PolicyWire, w));
            };
            Sites.Add(row);
        }
        OnPropertyChanged(nameof(IsSitesEmpty));
        OnPropertyChanged(nameof(SpeedSummary));

        if (!string.IsNullOrEmpty(defaultPolicy))
        {
            ApplyPolicy(defaultPolicy);
        }
    }

    /// <summary>站点表空态 (空表时显示一行提示, 否则那片区域是一片空白)。</summary>
    public bool IsSitesEmpty => Sites.Count == 0;

    private string _policy = "auto";
    private string _status = "就绪";

    public ProcessesViewModel()
    {
        Tasks.CollectionChanged += (_, _) =>
        {
            OnPropertyChanged(nameof(IsEmpty));
            OnPropertyChanged(nameof(TotalCount));
            OnPropertyChanged(nameof(HeaderText));
        };
    }

    // ---------------------------------------------------------- 分组视图 (v1.45.0) --

    /// <summary>
    /// 分组视图: 同 batch_id 的任务归一组 (一次「全部下载」8 本 = 8 个子任务),
    /// 无 batch_id 的任务自成一组。
    ///
    /// ★ <see cref="Tasks"/> 平铺集合**保持不变** —— 现有 41 处 Tasks[...] 断言
    ///   与事件流的增量归行都依赖它; Groups 只是派生视图, 只在**结构变化**时重建
    ///   (受理/整表刷新/移除/清空), 事件流只就地改 TaskRow 属性。
    /// </summary>
    public ObservableCollection<TaskGroup> Groups { get; } = new();

    /// <summary>按 batch_id 重建分组视图 (保持 Tasks 的原顺序)。</summary>
    public void RebuildGroups()
    {
        // 刷新或新增任务会替换组对象，沿用还在列表中的批次折叠状态。
        var expanded = Groups.Where(g => g.HasHeader && g.IsExpanded).Select(g => g.BatchId).ToHashSet();
        var ordered = new List<TaskGroup>();
        var byBatch = new Dictionary<int, TaskGroup>();
        foreach (var row in Tasks)
        {
            if (row.BatchId is { } b)
            {
                if (!byBatch.TryGetValue(b, out var g))
                {
                    g = new TaskGroup(b) { IsExpanded = expanded.Contains(b) };
                    byBatch[b] = g;
                    ordered.Add(g);
                }

                g.Children.Add(row);
            }
            else
            {
                var single = new TaskGroup(null);
                single.Children.Add(row);
                ordered.Add(single);
            }
        }

        Groups.Clear();
        foreach (var g in ordered.OrderBy(g => g.BatchId ?? int.MaxValue))
        {
            g.Children.Sort((x, y) => (x.BatchIndex ?? x.Id).CompareTo(y.BatchIndex ?? y.Id));
            g.Refresh();
            Groups.Add(g);
        }

        OnPropertyChanged(nameof(IsEmpty));
        OnPropertyChanged(nameof(HeaderText));
        UpdateSummary();
    }

    // ------------------------------------------------------------- 可绑定态 --

    /// <summary>空态提示 (列表为空时居中显示)。</summary>
    public bool IsEmpty => Tasks.Count == 0;

    /// <summary>任务总数。</summary>
    public int TotalCount => Tasks.Count;

    /// <summary>进行中数 (排队/运行/暂停/冷却都算未完结)。</summary>
    public int RunningCount => Tasks.Count(t => !t.IsFinished);

    /// <summary>顶部统计徽标: 「共 N 个 · 进行中 M」。</summary>
    public string HeaderText => $"共 {TotalCount} 个任务 · 进行中 {RunningCount}";

    // 同一批次在每一类只计一次。暂停和冷却沿用未完结口径。
    public int RunningGroupCount { get; private set; }
    public int FailedCount { get; private set; }
    public string SummaryText => $"进行中 {RunningGroupCount} · 异常 {FailedCount}";

    private void UpdateSummary()
    {
        int running = Groups.Count(group => !group.IsFinished);
        int failed = Groups.Count(group => group.Children.Any(task => task.StatusRaw == "fail"));
        if (running == RunningGroupCount && failed == FailedCount) return;

        RunningGroupCount = running;
        FailedCount = failed;
        OnPropertyChanged(nameof(RunningGroupCount));
        OnPropertyChanged(nameof(FailedCount));
        OnPropertyChanged(nameof(SummaryText));
    }

    /// <summary>限流策略 (auto/gentle/std/aggr; 来源 config.get 的 download_policy / policy.set ack)。</summary>
    public string Policy
    {
        get => _policy;
        set
        {
            if (SetProperty(ref _policy, NormalizedPolicy(value) ?? _policy))
            {
                OnPropertyChanged(nameof(PolicyLabel));
                OnPropertyChanged(nameof(SpeedSummary));
            }
        }
    }

    /// <summary>当前策略的显示文案 (ComboBox 选中项同步)。</summary>
    public string PolicyLabel
        => Policies.FirstOrDefault(p => p.Value == _policy)?.Label ?? _policy;

    public string SpeedSummary => $"全局默认：{PolicyLabel} · {Sites.Count} 个例外站点";

    /// <summary>页面底部状态行。</summary>
    public string Status
    {
        get => _status;
        set => SetProperty(ref _status, value);
    }

    // ------------------------------------------------------------ ack 入口 --

    /// <summary>download/review 受理 ack (cmd="task"): 新任务入表 (排队中)。</summary>
    public void ApplyTaskAck(int id, string kind, string title, int? batchId = null, JsonElement meta = default)
    {
        var row = EnsureRow(id, kind, title);
        row.UpdateStatus("queued");
        if (batchId is { } b)
        {
            row.BatchId = b;
            row.ReadDownloadMeta(meta);
        }

        Status = $"已受理任务 #{id}: {title}";
        RebuildGroups();
        RefreshCounts();
    }

    /// <summary>tasks.list ack: 整表重建 (后端按 id 倒序, 原样保留)。</summary>
    public void ApplyTasksList(TasksListResult result)
    {
        Tasks.Clear();
        foreach (var dto in result.Items)
        {
            var row = new TaskRow(dto.Id, dto.Kind, dto.Title, dto.MetaMode)
            {
                StatusRaw = dto.Status,
                Done = dto.Done,
                Total = dto.Total,
                Note = dto.Note,
                BatchId = dto.BatchId,
                BatchIndex = dto.MetaBookIndex,
                BatchCount = dto.MetaBookCount,
            };
            if (dto.BatchId.HasValue) row.ReadDownloadMeta(dto.Meta);
            Tasks.Add(row);
        }

        Status = Tasks.Count == 0 ? "还没有后台任务" : $"已加载 {Tasks.Count} 个后台任务";
        RebuildGroups();
        RefreshCounts();
    }

    /// <summary>task.pause ack: 同步暂停/继续态。</summary>
    public void ApplyPauseAck(int id, bool paused)
    {
        if (Find(id) is not { } row)
        {
            return;
        }

        if (row.IsFinished || (!paused && row.StatusRaw == "queued")) return;
        row.UpdateStatus(paused ? "pause" : "run");
        RefreshGroup(row);
        Status = paused ? $"任务 #{id} 已暂停" : $"任务 #{id} 已继续";
    }

    public void ApplyStopAck(int id)
    {
        if (Find(id) is not { IsFinished: false } row || row.KindRaw is not ("search" or "download")) return;
        row.UpdateStatus("cancel");
        RefreshGroup(row);
        RefreshCounts();
        UpdateSummary();
    }

    /// <summary>task.remove ack: removed=true 移除该行; false=仍在收尾, 提示稍后重试。</summary>
    public void ApplyRemoveAck(int id, bool removed)
    {
        if (removed)
        {
            RemoveRow(id);
            RebuildGroups();
            Status = $"已移除任务 #{id}";
            return;
        }

        if (Find(id) is { } row)
        {
            row.Note = "任务仍在收尾, 稍后再移除";
        }

        Status = $"任务 #{id} 仍在收尾, 稍后再试";
    }

    /// <summary>tasks.clear ack: 移除已清掉的完结任务行。</summary>
    public void ApplyTasksClearAck(IReadOnlyList<int> removedIds)
    {
        foreach (var id in removedIds)
        {
            RemoveRow(id);
        }

        RebuildGroups();
        Status = $"已清空 {removedIds.Count} 个已完结的后台任务";
    }

    /// <summary>
    /// task.stop{batch_id} ack: 整批已请求停止 (v1.45.0)。
    /// 子任务各自收尾为 cancel, 这里只更新状态行; 分组视图随事件流就地刷新。
    /// </summary>
    public void ApplyStopBatchAck(int batchId, int count)
    {
        foreach (var row in Tasks.Where(row => row.BatchId == batchId && !row.IsFinished))
            row.UpdateStatus("cancel");
        Groups.FirstOrDefault(g => g.BatchId == batchId)?.Refresh();
        RefreshCounts();
        UpdateSummary();
        Status = $"已请求停止批次 #{batchId} 的 {count} 个任务";
    }

    /// <summary>policy.set ack / config.get 的 download_policy 回填。未知值忽略。</summary>
    public void ApplyPolicy(string? policy)
    {
        var norm = NormalizedPolicy(policy);
        if (norm is null)
        {
            return;
        }

        Policy = norm;
    }

    /// <summary>任务/策略命令被拒或出错: 状态行显示原因 (任务行原样保留, 由 tasks.list 兜底)。</summary>
    public void OnBackendError(string cmd, string message)
    {
        Status = $"[失败] {message}";
    }

    // ----------------------------------------------------------- 事件入口 --

    /// <summary>
    /// 带 task_id 的下载/校验事件归行 (在 UI 线程调用)。
    /// dlprog→进度; dlbook→开跑; dldone/dlcancel→完结; dlcool→叠加冷却;
    /// arprog→校验进度; ardone→完成并记报告; arerr→失败。
    /// </summary>
    public void ApplyTaskEvent(BackendEvent ev)
    {
        if (ev.TaskId is not int id)
        {
            return;
        }

        // 事件可能先于 tasks.list/ack 到达 (首条事件建行, 标题未知)。
        var row = Find(id) ?? EnsureRow(id, GuessKind(ev), "");

        var previousStatus = row.StatusRaw;
        switch (ev)
        {
            case DownloadBookEvent dlbook:
                if (row.IsFinished || row.StatusRaw == "pause") break;
                if (row.StatusRaw == "queued") row.UpdateStatus("run");
                if (!row.BatchId.HasValue && row.Total < dlbook.BookCount)
                {
                    row.Total = dlbook.BookCount;
                }

                row.Note = $"{dlbook.Name} ({dlbook.Source}) {dlbook.Message}";
                break;

            case DownloadProgressEvent dlprog:
                if (row.IsFinished || row.StatusRaw == "pause") break;
                if (row.StatusRaw == "queued")
                {
                    row.UpdateStatus("run");
                }

                row.Done = dlprog.Done;
                row.Total = dlprog.Total;
                row.Note = dlprog.Message;
                break;

            case DownloadOneEvent when !row.IsFinished:
            case DownloadDoneEvent:
                row.UpdateStatus("done");
                row.Done = row.Total;
                break;

            case DownloadCancelEvent:
                row.UpdateStatus("cancel");
                break;

            case DownloadErrorEvent err:
                // dlerr = 下载线程异常终止(v1.42.1 起后端随后把任务标 fail,
                // 事件流无 dldone 终结) → 这里同步置 fail, 行不至于卡"进行中"。
                row.UpdateStatus("fail");
                row.Note = err.Message;
                break;

            case DownloadCoolEvent cool when !row.IsFinished && row.StatusRaw != "pause":
                row.BeginCooldown(cool.CooldownSeconds, cool.RetryCount);
                row.Note = $"域名 {cool.Host} 触发限流 (第 {cool.RetryCount} 次)";
                break;

            case ReviewProgressEvent prog:
                if (row.StatusRaw == "queued")
                {
                    row.UpdateStatus("run");
                }

                row.Done = prog.Done;
                row.Total = prog.Total;
                row.Note = $"{prog.Title} · {prog.Stage}";
                break;

            case ReviewDoneEvent done:
                row.UpdateStatus("done");
                row.Done = row.Total;
                row.ReportFileName = ReportNameFromPath(done.ReportPath);
                row.Note = $"{done.Title}: {done.IssueCount} 个问题";
                ReportReadyArrived?.Invoke(done.Title, row.ReportFileName);
                break;

            case ReviewErrorEvent arerr:
                row.UpdateStatus("fail");
                row.Note = arerr.Message;
                break;

            // ---- v1.43: 搜索/书源校验/登录头批量任务链路 ----
            case SearchProgressEvent sp:
                if (row.IsFinished || row.StatusRaw == "pause") break;
                var count = sp.Text.Split(' ', 2)[0].Split('/', 2);
                if (count.Length == 2 && int.TryParse(count[0], out int sourcesDone)
                    && int.TryParse(count[1], out int sourcesTotal))
                {
                    row.Total = sourcesTotal;
                    row.Done = sourcesDone;
                }
                if (row.StatusRaw == "queued")
                {
                    row.UpdateStatus("run");
                }

                row.Note = sp.Text;
                break;

            case HitEvent hit when !row.IsFinished && row.StatusRaw != "pause":
                row.Note = $"{hit.Hit.Name} ({hit.Hit.SourceName})";
                break;

            case SearchResultEvent sres:
                if (sres.Stopped)
                {
                    row.UpdateStatus("cancel");
                    break;
                }
                row.UpdateStatus("done");
                row.Done = row.Total;
                row.Note = $"命中 {sres.HitCount} 本";
                break;

            case VerifyFileEvent vfile:
                if (row.StatusRaw == "queued")
                {
                    row.UpdateStatus("run");
                }

                row.Done = vfile.FileIndex;
                row.Total = Math.Max(row.Total, vfile.FileCount);
                row.Note = vfile.FileName;
                break;

            case VerifyProgressEvent vprog:
                if (row.StatusRaw == "queued")
                {
                    row.UpdateStatus("run");
                }

                row.Done = vprog.FileIndex;
                row.Total = Math.Max(row.Total, vprog.FileCount);
                row.Note = $"{vprog.FileName} · {vprog.OkCount} 有效 / {vprog.BadCount} 失效";
                break;

            case VerifyFileDoneEvent vfd:
                row.Note = $"{vfd.FileName} · 有效 {vfd.OkCount} / 失效 {vfd.BadCount}";
                break;

            case VerifyDeepEvent vdeep:
                row.Note = $"{vdeep.FileName} · {vdeep.Phase} ({vdeep.Done}/{vdeep.Total})";
                break;

            case VerifyDoneEvent vdone:
                row.UpdateStatus(vdone.Aborted ? "cancel" : "done");
                row.Done = row.Total;
                row.Note = $"校验完成 · 有效 {vdone.TotalOk} / 失效 {vdone.TotalBad}";
                break;

            case ParaProgressEvent pp:
                if (row.StatusRaw == "queued")
                {
                    row.UpdateStatus("run");
                }

                row.Done = Math.Min(pp.Done, Math.Max(row.Total, pp.Total));
                row.Total = Math.Max(row.Total, pp.Total);
                break;

            case AutoDoneEvent:
                row.UpdateStatus("done");
                row.Done = row.Total;
                break;
        }

        if (row.StatusRaw != previousStatus) RefreshGroup(row);
        RefreshCounts();
        UpdateSummary();
    }

    private void RefreshGroup(TaskRow row)
    {
        if (row.BatchId is int batchId) Groups.FirstOrDefault(g => g.BatchId == batchId)?.Refresh();
    }

    /// <summary>单本校验完成 (报告文件名) 通知 — 校验页订阅, 主动拉 reports.get。</summary>
    public event Action<string, string?>? ReportReadyArrived;

    /// <summary>站点速度表变更通知 (site.set/site.remove ack) → 页面整表重拉。</summary>
    public event Action? SiteChanged;

    public void OnSiteChanged() => SiteChanged?.Invoke();

    public void OnBridgeError(string cmd, string message)
    {
        Status = $"[失败] {message}";
    }

    // ------------------------------------------------------------- 定时器 --

    /// <summary>
    /// 1 秒心跳 (页面 DispatcherQueueTimer 驱动): 刷新冷却倒计时文字。
    /// 返回仍有冷却中的行数 (供页面决定是否继续高频刷新, 当前恒传 true 也正确)。
    /// </summary>
    public int Tick()
    {
        var cooling = 0;
        foreach (var row in Tasks)
        {
            if (row.OnTick())
            {
                cooling++;
            }
        }

        // 组头派生文案随子任务状态变化 (事件流只改 TaskRow, 组头要跟着刷)。
        foreach (var g in Groups)
        {
            g.Refresh();
        }

        return cooling;
    }

    // ---------------------------------------------------------------- 助手 --

    private TaskRow? Find(int id) => Tasks.FirstOrDefault(t => t.Id == id);

    private TaskRow EnsureRow(int id, string kind, string title)
    {
        if (Find(id) is { } existing)
        {
            // 标题/类型补全 (事件先到时行是占位建的)。
            if (existing.KindRaw == "" && kind.Length > 0)
            {
                existing.KindRaw = kind;
            }

            if (existing.Title == "" && title.Length > 0)
            {
                existing.Title = title;
            }

            return existing;
        }

        var row = new TaskRow(id, kind, title, "");
        Tasks.Add(row);
        RebuildGroups();
        return row;
    }

    private void RemoveRow(int id)
    {
        if (Find(id) is { } row)
        {
            Tasks.Remove(row);
        }
    }

    private void RefreshCounts()
    {
        OnPropertyChanged(nameof(RunningCount));
        OnPropertyChanged(nameof(HeaderText));
        OnPropertyChanged(nameof(IsEmpty));
        OnPropertyChanged(nameof(TotalCount));
    }

    private static string? NormalizedPolicy(string? policy)
        => Policies.Any(p => p.Value == policy) ? policy : null;

    /// <summary>事件先于 ack 到达时按事件 kind 猜任务类型 (仅建占位行用)。</summary>
    private static string GuessKind(BackendEvent ev) => ev switch
    {
        ReviewProgressEvent or ReviewDoneEvent or ReviewErrorEvent or ReviewHitEvent => "review",
        SearchProgressEvent or HitEvent or SearchResultEvent => "search",
        VerifyFileEvent or VerifyProgressEvent or VerifyFileDoneEvent
            or VerifyDeepEvent or VerifyDoneEvent => "verify",
        ParaProgressEvent or LoginStageEvent or LoginProgressEvent
            or AutoDoneEvent => "auth",
        _ => "download",
    };

    /// <summary>报告绝对路径 → 文件名 (reports.get 只收文件名; 已是裸名原样返回)。</summary>
    public static string ReportNameFromPath(string path)
    {
        if (string.IsNullOrEmpty(path))
        {
            return "";
        }

        var name = path.Replace('\\', '/');
        var idx = name.LastIndexOf('/');
        return idx >= 0 ? name[(idx + 1)..] : name;
    }
}

/// <summary>
/// 进程表一行。StatusRaw ∈ queued/run/pause/done/cancel/fail (后端口径);
/// 冷却由 CoolUntil 叠加 —— IsCooling 时状态显示「限流冷却 Ns」倒计时, 归零回 run。
/// 操作按钮显隐全部由状态推导 (ShowPause/ShowResume/ShowStop/ShowRemove/ShowOpenSearch/ShowOpenReview)。
/// </summary>
public sealed class TaskRow : ObservableObject
{
    public TaskRow(int id, string kind, string title, string metaMode)
    {
        Id = id;
        _kindRaw = kind;
        _title = title;
        _metaMode = metaMode;
    }

    public int Id { get; }

    private string _kindRaw;
    private string _title;
    private string _metaMode;

    private string _statusRaw = "queued";
    private int _done;
    private int _total;
    private string _note = "";
    private string? _reportFileName;

    private DateTimeOffset _coolUntil = DateTimeOffset.MinValue;
    private int _coolSeconds;
    private int _coolRetry;

    /// <summary>v1.45.0 下载批次号 (同一次 download 拆出的 N 个任务共用; 无 = 独立任务)。</summary>
    public int? BatchId { get; set; }
    public bool ShowKind => BatchId is null;
    public bool ShowCancel => KindRaw == "download" && StatusRaw is "run" or "pause" or "queued";
    public bool HasSource => !string.IsNullOrEmpty(Source);
    public string Source { get; private set; } = "";

    public void ReadDownloadMeta(JsonElement meta)
    {
        if (meta.ValueKind != JsonValueKind.Object) return;
        if (meta.TryGetProperty("name", out var name) && name.ValueKind == JsonValueKind.String)
            Title = name.GetString() ?? Title;
        if (meta.TryGetProperty("source", out var source) && source.ValueKind == JsonValueKind.String)
            Source = source.GetString() ?? "";
        if (meta.TryGetProperty("fmt", out var fmt) && fmt.ValueKind == JsonValueKind.String)
            MetaMode = fmt.GetString()?.ToUpperInvariant() ?? MetaMode;
        if (meta.TryGetProperty("book_index", out var index) && index.ValueKind == JsonValueKind.Number && index.TryGetInt32(out int i))
            BatchIndex = i;
    }

    /// <summary>本批第几本 (0-based; meta.book_index)。</summary>
    public int? BatchIndex { get; set; }

    /// <summary>本批共几本 (meta.book_count)。</summary>
    public int? BatchCount { get; set; }

    /// <summary>批内位置文案 (如 "3/8"; 非批次任务为空串)。</summary>
    public string BatchIndexText
        => BatchIndex is { } i && BatchCount is { } n && n > 1
            ? $"{i + 1}/{n}"
            : "";

    /// <summary>任务类型原值 (download/review)。</summary>
    public string KindRaw
    {
        get => _kindRaw;
        set
        {
            if (SetProperty(ref _kindRaw, value))
            {
                OnPropertyChanged(nameof(KindDisplay));
                OnPropertyChanged(nameof(Details));
            }
        }
    }

    /// <summary>类型显示: 搜索 / 下载 / 书源校验 / 校验 / 登录头 (v1.43 扩展)。</summary>
    public string KindDisplay => _kindRaw switch
    {
        "search" => "搜索",
        "verify" => "书源校验",
        "review" => "校验",
        "auth" => "登录头",
        _ => "下载",
    };

    /// <summary>类型图标 glyph (与侧边栏导航一致: E721=搜索 E8F1=书源 E896=下载 E73E=校验 E72E=登录头)。</summary>
    public string KindGlyph => _kindRaw switch
    {
        "search" => "\uE721",
        "verify" => "\uE8F1",
        "review" => "\uE73E",
        "auth" => "\uE72E",
        _ => "\uE896",
    };

    public string Title
    {
        get => _title;
        set
        {
            if (SetProperty(ref _title, value))
            {
                OnPropertyChanged(nameof(TitleDisplay));
                OnPropertyChanged(nameof(Details));
            }
        }
    }

    /// <summary>名称显示 (占位行标题未知时给 id)。</summary>
    public string TitleDisplay
        => string.IsNullOrWhiteSpace(_title) ? $"任务 #{Id}" : _title;

    /// <summary>方式 (meta.mode): single/batch/local/deep → 中文, 其余原样。</summary>
    public string MetaMode
    {
        get => _metaMode;
        set
        {
            if (SetProperty(ref _metaMode, value))
            {
                OnPropertyChanged(nameof(MetaDisplay));
                OnPropertyChanged(nameof(Details));
            }
        }
    }

    public string MetaDisplay => _metaMode switch
    {
        "single" => "单本",
        "batch" => "批量",
        "merge" => "批量",
        "local" => "本地规则",
        "cross" => "多源交叉",
        "deep" => "深度",
        "" => "—",
        _ => _metaMode,
    };

    /// <summary>后端状态原值 (queued/run/pause/done/cancel/fail)。</summary>
    public string StatusRaw
    {
        get => _statusRaw;
        set
        {
            if (SetProperty(ref _statusRaw, value))
            {
                RefreshStatusDisplay();
                OnAllFlagsChanged();
            }
        }
    }

    /// <summary>按后端口径切换状态 (queued/run/pause/done/cancel/fail)。</summary>
    public void UpdateStatus(string status) => StatusRaw = status;

    public int Done
    {
        get => _done;
        set
        {
            if (SetProperty(ref _done, value))
            {
                OnPropertyChanged(nameof(ProgressText));
                OnPropertyChanged(nameof(ProgressValue));
                OnPropertyChanged(nameof(IsProgressIndeterminate));
            }
        }
    }

    public int Total
    {
        get => _total;
        set
        {
            if (SetProperty(ref _total, value))
            {
                OnPropertyChanged(nameof(ProgressText));
                OnPropertyChanged(nameof(ProgressValue));
                OnPropertyChanged(nameof(IsProgressIndeterminate));
            }
        }
    }

    /// <summary>备注/当前动作 (失败原因、当前章节、限流域名等)。</summary>
    public string Note
    {
        get => _note;
        set
        {
            if (SetProperty(ref _note, value))
            {
                OnPropertyChanged(nameof(StatusText));
                OnPropertyChanged(nameof(ShowStop));
                OnPropertyChanged(nameof(Details));
            }
        }
    }

    public string Details => string.IsNullOrWhiteSpace(Note)
        ? $"{TitleDisplay}\n{KindDisplay} · {MetaDisplay}"
        : $"{TitleDisplay}\n{KindDisplay} · {MetaDisplay}\n{Note}";

    /// <summary>校验报告文件名 (ardone 记下, 「返回校验」用 reports.get 拉取)。</summary>
    public string? ReportFileName
    {
        get => _reportFileName;
        set => SetProperty(ref _reportFileName, value);
    }

    // -------------------------------------------------------------- 冷却 --

    /// <summary>冷却截止时刻 (dlcool 到达时 = now + cooldown_seconds)。</summary>
    public DateTimeOffset CoolUntil => _coolUntil;

    public int CoolSeconds => _coolSeconds;

    public int CoolRetry => _coolRetry;

    /// <summary>叠加限流冷却 (状态原值不变, 显示层优先呈现冷却倒计时)。</summary>
    public void BeginCooldown(int cooldownSeconds, int retryCount)
    {
        _coolSeconds = Math.Max(0, cooldownSeconds);
        _coolRetry = retryCount;
        _coolUntil = DateTimeOffset.Now.AddSeconds(_coolSeconds);
        RefreshStatusDisplay();
    }

    /// <summary>1 秒心跳: 冷却中则刷新倒计时; 归零时切回 run 显示。返回是否仍在冷却。</summary>
    public bool OnTick()
    {
        if (!IsCooling)
        {
            return false;
        }

        RefreshStatusDisplay();
        return RemainingCoolSeconds > 0;
    }

    public bool IsCooling => StatusRaw == "run" && RemainingCoolSeconds > 0;

    /// <summary>剩余冷却秒数 (向上取整, 归零即出冷却态)。</summary>
    public int RemainingCoolSeconds
        => _coolUntil > DateTimeOffset.Now
            ? (int)Math.Ceiling((_coolUntil - DateTimeOffset.Now).TotalSeconds)
            : 0;

    // ----------------------------------------------------------- 展示推导 --

    /// <summary>状态徽标文案: 优先冷却倒计时, 其次后端状态。</summary>
    public string StatusText => IsCooling
        ? $"限流冷却 {RemainingCoolSeconds}s"
        : _statusRaw switch
        {
            "queued" => "排队中",
            "run" => "进行中",
            "pause" when Note == "已停止" => "已停止",
            "pause" => "已暂停",
            "done" => "已完成",
            "cancel" => "已取消",
            "fail" => "失败",
            _ => _statusRaw,
        };

    /// <summary>状态色键 (TaskStatusToBrushConverter 用): cool 优先, 否则原状态。</summary>
    public string StatusKey => IsCooling ? "cool" : _statusRaw;

    /// <summary>进度文字: done/total (total 未知时 —)。</summary>
    public string ProgressText => _total > 0 ? $"{_done}/{_total}" : $"{_done}/—";

    /// <summary>进度条 0-100 (total 未知时 0)。</summary>
    public double ProgressValue
        => _total > 0 ? Math.Clamp(100.0 * _done / _total, 0, 100) : 0;

    /// <summary>total 未知时进度条走不确定模式。</summary>
    public bool IsProgressIndeterminate => _total <= 0;

    /// <summary>是否已完结 (不再计入「进行中」)。</summary>
    public bool IsFinished => _statusRaw is "done" or "cancel" or "fail";

    // ------------------------------------------------------------ 操作显隐 --

    public bool ShowPause => _statusRaw == "run" && !IsCooling;
    public bool ShowResume => _statusRaw == "pause";
    public bool ShowStop => (_statusRaw is "run" or "pause" or "queued") && StatusText != "已停止";
    public bool ShowRemove => IsFinished;

    /// <summary>v1.43: 搜索任务(进行中/已完成)一键返回当时的搜索界面。</summary>
    public bool ShowBackSearch
        => _kindRaw == "search";

    public bool ShowOpenReview => _statusRaw == "done" && _kindRaw == "review";

    /// <summary>冷却边界 (开始/结束) 刷新显示: 状态徽标与「暂停」按钮显隐都依赖 IsCooling。</summary>
    private void RefreshStatusDisplay()
    {
        OnPropertyChanged(nameof(StatusText));
        OnPropertyChanged(nameof(StatusKey));
        OnPropertyChanged(nameof(IsCooling));
        OnPropertyChanged(nameof(ShowPause));
    }

    private void OnAllFlagsChanged()
    {
        OnPropertyChanged(nameof(ShowPause));
        OnPropertyChanged(nameof(ShowResume));
        OnPropertyChanged(nameof(ShowStop));
        OnPropertyChanged(nameof(ShowCancel));
        OnPropertyChanged(nameof(ShowRemove));
        OnPropertyChanged(nameof(ShowBackSearch));
        OnPropertyChanged(nameof(ShowOpenReview));
        OnPropertyChanged(nameof(IsFinished));
    }
}

/// <summary>
/// 任务分组 (v1.45.0): 同 batch_id 的下载任务归一组。
/// 一次「全部下载」8 本 = 8 个子任务, 平铺时用户看不出它们属于同一次点击;
/// 分组后组头可整批停止。
/// </summary>
public sealed class TaskGroup : ObservableObject
{
    public TaskGroup(int? batchId)
    {
        BatchId = batchId;
    }

    /// <summary>批次号 (null = 独立任务自成一组)。</summary>
    public int? BatchId { get; }

    /// <summary>组内子任务 (保持 Tasks 的原顺序)。</summary>
    public List<TaskRow> Children { get; } = new();

    /// <summary>是否为真正的批次组 (≥2 个子任务才显示组头)。</summary>
    public bool IsBatch => BatchId is not null && Children.Count > 1;

    public bool HasHeader => BatchId.HasValue;
    private bool _isExpanded;
    public bool IsExpanded
    {
        get => _isExpanded;
        set
        {
            if (SetProperty(ref _isExpanded, value))
            {
                OnPropertyChanged(nameof(ExpandGlyph));
                OnPropertyChanged(nameof(ShowRows));
            }
        }
    }

    public bool ShowRows => !HasHeader || IsExpanded;

    public string ExpandGlyph => IsExpanded ? "\uE70D" : "\uE76C";

    /// <summary>组标题: 批次用「下载 N 本」, 独立任务用首行标题。</summary>
    public string Title
    {
        get
        {
            if (!IsBatch)
            {
                return Children.Count > 0 ? Children[0].TitleDisplay : "";
            }

            return $"下载 {Children.Count} 本";
        }
    }

    /// <summary>组内未完结数 (决定「停止整批」是否可用)。</summary>
    public int RunningCount => Children.Count(c => !c.IsFinished);

    /// <summary>组内全部完结。</summary>
    public bool IsFinished => RunningCount == 0;

    /// <summary>有未完结子任务时才给「停止整批」。</summary>
    public bool ShowStopBatch => HasHeader && !IsFinished;
    public bool ShowRemoveBatch => HasHeader && IsFinished;
    public bool ShowBatchPause => Children.Any(c => c.StatusRaw == "run");
    public bool ShowBatchResume => !ShowBatchPause && Children.Any(c => c.StatusRaw == "pause" && c.Note != "已停止");
    public string BatchStatus => ShowBatchPause ? "run" : Children.Any(c => c.StatusRaw == "pause") ? "pause"
        : !IsFinished ? "queued" : Children.Any(c => c.StatusRaw == "fail") ? "fail"
        : Children.Any(c => c.StatusRaw == "cancel") ? "cancel" : "done";
    public string BatchStatusText => BatchStatus switch
    {
        "run" => "下载中", "pause" => ShowBatchResume ? "已暂停" : "已停止", "queued" => "排队中",
        "fail" => "有失败", "cancel" => "已取消", _ => "已完成",
    };
    public string BatchAction => BatchStatus == "queued" ? "取消排队" : "停止";
    public string Format => Children.FirstOrDefault()?.MetaDisplay ?? "";
    public string BookCount => $"{Children.Count} 本";
    public double BatchProgress => Children.Count == 0 ? 0 : 100.0 * Children.Count(c => c.StatusRaw == "done") / Children.Count;

    public string BatchName
    {
        get
        {
            const string digits = "零一二三四五六七八九";
            int n = BatchId ?? 0;
            string number = n switch
            {
                > 0 and < 10 => digits[n].ToString(),
                >= 10 and < 100 => (n < 20 ? "" : digits[n / 10].ToString()) + "十"
                    + (n % 10 == 0 ? "" : digits[n % 10].ToString()),
                _ => n.ToString(),
            };
            return $"下载 第{number}批";
        }
    }

    /// <summary>组内进度文案 (如 "5/8 本完成")。</summary>
    public string ProgressText
    {
        get
        {
            if (!HasHeader)
            {
                return Children.Count > 0 ? Children[0].ProgressText : "";
            }

            var done = Children.Count(c => c.StatusRaw == "done");
            return $"{done}/{Children.Count} 本";
        }
    }

    /// <summary>结构变化后重算派生文案 (事件流就地改 TaskRow 时由页面/Tick 触发)。</summary>
    public void Refresh()
    {
        OnPropertyChanged(nameof(IsBatch));
        OnPropertyChanged(nameof(ShowRows));
        OnPropertyChanged(nameof(Title));
        OnPropertyChanged(nameof(RunningCount));
        OnPropertyChanged(nameof(IsFinished));
        OnPropertyChanged(nameof(ShowStopBatch));
        OnPropertyChanged(nameof(ShowRemoveBatch));
        OnPropertyChanged(nameof(ShowBatchPause));
        OnPropertyChanged(nameof(ShowBatchResume));
        OnPropertyChanged(nameof(BatchStatus));
        OnPropertyChanged(nameof(BatchStatusText));
        OnPropertyChanged(nameof(BatchAction));
        OnPropertyChanged(nameof(BatchProgress));
        OnPropertyChanged(nameof(ProgressText));
    }
}

/// <summary>
/// 站点速度表一行 (v1.43): 域名 / 速度档(覆盖全局默认) / 并发上限。
/// Policy 与 WorkersText 由页面双向绑定, site.set 由页面在编辑提交时发起。
/// </summary>
public sealed class SiteRow : ObservableObject
{
    /// <summary>速度档候选 (与全局默认档同一组语义); 实例属性供行模板绑定。</summary>
    public static readonly IReadOnlyList<string> PolicyList = new[]
    {
        "自动 · 先快后慢", "温和 · 3.5 秒/请求", "标准 · 1.5 秒/请求", "激进 · 0.5 秒/请求",
    };

    public IReadOnlyList<string> PolicyOptions => PolicyList;

    public SiteRow(string host, string policy, int? workers)
    {
        // 此前漏了这一行: Host 是只读属性, 没赋值就恒为 null —— 站点表每行
        // 的域名列一直是空白, 用户看不到自己配的是哪个站(v1.44.4 实测发现)。
        Host = host;
        _policyText = WireToText(policy);
        _workersText = workers is > 0 ? workers.Value.ToString() : "";
    }

    public string Host { get; }

    private string _policyText;
    private string _workersText;

    public string PolicyText
    {
        get => _policyText;
        set
        {
            if (SetProperty(ref _policyText, value))
            {
                RaiseChanged();
            }
        }
    }

    public string WorkersText
    {
        get => _workersText;
        set
        {
            if (SetProperty(ref _workersText, value))
            {
                RaiseChanged();
            }
        }
    }

    /// <summary>行内任一字段变更回调 (ApplySiteList 装配, 页面据此发 site.set)。</summary>
    public Action? OnChanged { get; set; }

    private void RaiseChanged() => OnChanged?.Invoke();

    public string PolicyWire
    {
        get
        {
            if (_policyText.StartsWith("自动")) return "auto";
            if (_policyText.StartsWith("温和")) return "gentle";
            if (_policyText.StartsWith("标准")) return "std";
            if (_policyText.StartsWith("激进")) return "aggr";
            return "auto";
        }
    }

    public static string WireToText(string wire) => wire switch
    {
        "auto" => "自动 · 先快后慢",
        "gentle" => "温和 · 3.5 秒/请求",
        "std" => "标准 · 1.5 秒/请求",
        "aggr" => "激进 · 0.5 秒/请求",
        _ => "自动 · 先快后慢",
    };
}
