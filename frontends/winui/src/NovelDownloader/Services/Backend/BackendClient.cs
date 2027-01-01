using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace NovelDownloader.Services.Backend;

/// <summary>
/// 后端进程客户端 (计划 §3.2 方案 A): spawn <c>python server.py</c> (或打包后的
/// <c>bookdl-backend.exe</c>), stdin 写 {"cmd": ...} 行 / stdout 逐行读 JSONL,
/// stderr 收尾写入诊断事件。
///
/// 线程纪律: 本类所有回调 (LineReceived / StderrLineReceived / DiagnosticMessage /
/// ProcessExited) 都在**后台线程**触发; 订阅方 (EventRouter) 必须自行编组到 UI 线程,
/// 绝不能在回调里直接改 ObservableCollection —— WinUI 3 是单线程单元, 会崩。
///
/// 编码: 三个管道都显式钉 UTF-8 **无 BOM**。
///   - 不显式设 StandardOutputEncoding 时管道按系统 OEM 代码页 (cp936) 解码, 中文全乱码;
///   - 用无 BOM 的 UTF8Encoding(false) 而非 Encoding.UTF8, 避免 .NET 往 stdin 首行
///     写入 BOM —— Python 侧 sys.stdin 是纯 utf-8 (非 utf-8-sig), 带 BOM 会让第一条
///     命令 json.loads 直接失败。
/// </summary>
public sealed class BackendClient : IAsyncDisposable, IDisposable
{
    private static readonly UTF8Encoding Utf8NoBom = new(encoderShouldEmitUTF8Identifier: false);
    private static readonly JsonSerializerOptions JsonOpts = new()
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    private const int MaxAutoRestarts = 3;
    private const int StderrTailLines = 20;

    private readonly object _writeLock = new();
    private readonly object _tailLock = new();
    private readonly Queue<string> _stderrTail = new();

    private Process? _process;
    private CancellationTokenSource? _lifeCts;
    private int _generation;
    private int _restartCount;
    private volatile bool _disposed;

    /// <summary>后端是否已连接 (进程存活)。</summary>
    public bool IsRunning => !_disposed && _process is { HasExited: false };

    /// <summary>实际使用的启动命令行 (诊断用)。</summary>
    public string LaunchCommand { get; private set; } = "";

    /// <summary>后端工作目录 (仓库根)。</summary>
    public string WorkingDirectory { get; private set; } = "";

    /// <summary>收到一行 stdout (已剥离换行)。后台线程触发。</summary>
    public event Action<string>? LineReceived;

    /// <summary>收到一行 stderr。后台线程触发。</summary>
    public event Action<string>? StderrLineReceived;

    /// <summary>进程级诊断 (启动失败 / 退出 / 重启 / stderr 尾巴)。后台线程触发。</summary>
    public event Action<string>? DiagnosticMessage;

    /// <summary>后端进程退出 (退出码)。后台线程触发。</summary>
    public event Action<int>? ProcessExited;

    // ------------------------------------------------------------------ 启动 --

    /// <summary>
    /// 启动后端进程并挂上读写循环。
    /// 优先级: exe 同目录的 bookdl-backend.exe (安装包形态) &gt; python &gt; py -3。
    /// 返回是否启动成功。启动后由调用方发 init (App 里发, 便于"启动即握手"流程可见)。
    /// </summary>
    public async Task<bool> StartAsync(CancellationToken ct = default)
    {
        if (_disposed)
        {
            return false;
        }

        var baseDir = AppContext.BaseDirectory;
        var bundled = Path.Combine(baseDir, "bookdl-backend.exe");
        var root = ResolveRepoRoot();

        string exe, args, workDir;
        if (File.Exists(bundled))
        {
            // 安装包形态: 冻结出的 bookdl-backend.exe, 就在 exe 同目录。
            exe = bundled;
            args = "";
            workDir = root ?? baseDir;
        }
        else
        {
            if (root is null)
            {
                RaiseDiagnostic("启动失败: 找不到仓库根 (向上未发现 server.py)。");
                return false;
            }

            var python = ResolvePython();
            if (python is null)
            {
                RaiseDiagnostic("启动失败: 未找到 python / py -3, 请确认 Python 已在 PATH。");
                return false;
            }

            exe = python.Value.Exe;
            args = CombineArgs(python.Value.Args, Quote(Path.Combine(root, "server.py")));
            workDir = root;
        }

        var psi = new ProcessStartInfo(exe, args)
        {
            WorkingDirectory = workDir,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardInputEncoding = Utf8NoBom,
            StandardOutputEncoding = Utf8NoBom,
            StandardErrorEncoding = Utf8NoBom,
        };
        psi.Environment["PYTHONIOENCODING"] = "utf-8";
        psi.Environment["PYTHONUTF8"] = "1";
        psi.Environment["PYTHONUNBUFFERED"] = "1";

        // 用户自定义数据存储目录 (设置页可改): 后端 core.config 以此环境变量为最高优先。
        var dataDir = App.Settings?.DataDir;
        if (!string.IsNullOrWhiteSpace(dataDir))
        {
            psi.Environment["BOOKDL_DATA_DIR"] = dataDir;
        }

        Process p;
        try
        {
            p = new Process { StartInfo = psi, EnableRaisingEvents = true };
            if (!p.Start())
            {
                RaiseDiagnostic($"启动失败: Process.Start 返回 false ({exe})。");
                p.Dispose();
                return false;
            }
        }
        catch (Exception ex)
        {
            RaiseDiagnostic($"启动后端进程失败: {ex.Message} ({exe} {args})");
            return false;
        }

        var gen = ++_generation;
        _process = p;
        LaunchCommand = $"{exe} {args}".Trim();
        WorkingDirectory = workDir;
        p.Exited += (s, _) => OnProcessExited((Process)s!, gen);

        var life = new CancellationTokenSource();
        var old = _lifeCts;
        _lifeCts = life;
        old?.Cancel();
        old?.Dispose();

        _stderrTail.Clear();
        RaiseDiagnostic($"后端已启动: {LaunchCommand} (工作目录 {workDir})");

        _ = Task.Run(() => ReadStdoutLoopAsync(p, gen, life.Token));
        _ = Task.Run(() => ReadStderrLoopAsync(p, gen, life.Token));

        await Task.CompletedTask;
        return true;
    }

    // ------------------------------------------------------------------ 发送 --

    /// <summary>向前端 stdin 写一条命令 (加锁 + flush; 进程已退出时静默忽略)。</summary>
    public Task SendAsync(string jsonCommand, CancellationToken ct = default)
    {
        var p = _process;
        if (_disposed || p is null || p.HasExited)
        {
            RaiseDiagnostic("发送命令失败: 后端未运行。");
            return Task.CompletedTask;
        }

        lock (_writeLock)
        {
            try
            {
                p.StandardInput.WriteLine(jsonCommand);
                p.StandardInput.Flush();
            }
            catch (Exception ex)
            {
                RaiseDiagnostic($"写入后端 stdin 失败: {ex.Message}");
            }
        }

        return Task.CompletedTask;
    }

    /// <summary>init: 握手, 后端回 hello (版本/JS/源统计)。</summary>
    public Task InitAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "init" }), ct);

    /// <summary>search: 并发搜索。domain = 自动|书名|作者|分类; group = 「全部」或书源分组名。</summary>
    public Task SearchAsync(
        string keyword, bool fuzzy = true, bool rel = true,
        string domain = "自动", bool deepOnly = false, string group = "全部",
        int? workers = null, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "search",
            ["keyword"] = keyword,
            ["fuzzy"] = fuzzy,
            ["rel"] = rel,
            ["domain"] = domain,
            ["deep_only"] = deepOnly,
            ["group"] = group,
            ["workers"] = workers,
        }), ct);

    /// <summary>stop: 等价旧 stop_all, 后端置当前重操作的 threading.Event。</summary>
    public Task StopAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "stop" }), ct);

    /// <summary>config.get: 只读并发档 / 目录等配置。</summary>
    public Task ConfigGetAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "config.get" }), ct);

    /// <summary>
    /// verify: 校验书源文件。deep=false 常规 (HTTP 探测) / true 深度 (试搜+分类)。
    /// files=null 校验清单内全部; 传文件名数组 (如 "xx.json") 只校验所选。
    /// 进度经 vfile/vprog/vdeep/vfile_done/vdone 事件回流。
    /// </summary>
    public Task VerifyAsync(bool deep = false, IReadOnlyList<string>? files = null,
        int? workers = null, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "verify",
            ["deep"] = deep,
            ["files"] = files,
            ["workers"] = workers,
        }), ct);

    /// <summary>sources.list: 书源文件清单 (ack 携带 files/checked/dir, 经 EventRouter 投递)。</summary>
    public Task SourcesListAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "sources.list" }), ct);

    /// <summary>
    /// sources.add: 添加书源文件 (后端负责复制进 shuyuan/ 并入清单)。
    /// paths 可以是 shuyuan/ 下的裸文件名, 也可以是任意路径的 json 文件。
    /// </summary>
    public Task SourcesAddAsync(IReadOnlyList<string> paths, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "sources.add",
            ["paths"] = paths,
        }), ct);

    /// <summary>sources.remove: 把文件移出校验/搜索清单 (仅清单, 磁盘文件保留)。</summary>
    public Task SourcesRemoveAsync(string file, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "sources.remove",
            ["file"] = file,
        }), ct);

    /// <summary>恢复已移出: 把目录下被隐藏的书源重新纳入清单 (v1.44.2)。</summary>
    public Task SourcesRestoreAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "sources.restore",
        }), ct);

    // ------------------------------------------------ data / 清理 命令族 ----

    /// <summary>data.getdir: 查询当前数据目录布局 (ack 携带 data_dir/source_dir/… 经 EventRouter 投递)。</summary>
    public Task DataGetDirAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "data.getdir" }), ct);

    /// <summary>data.setdir: 切换数据存储目录; migrate=true 时后端把已有数据整体搬过去并清理旧目录。</summary>
    public Task DataSetDirAsync(string path, bool migrate = true, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "data.setdir",
            ["path"] = path,
            ["migrate"] = migrate,
        }), ct);

    /// <summary>cache.clear: 只清可再生的校验产物与校验记忆 (登录头/书源/下载保留)。</summary>
    public Task CacheClearAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "cache.clear" }), ct);

    /// <summary>data.clear: 清登录头 + 全部书源文件 + 运行记忆, 清除后需自行导入书源 (下载目录不动)。</summary>
    public Task DataClearAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "data.clear" }), ct);

    // ------------------------------------------------ downloads 命令族 ----

    /// <summary>downloads.list: 扫描下载目录里的 txt/epub (ack 携带 dir/items 经 EventRouter → DownloadsViewModel)。
    /// repaired=true 时列 修复版(repaired/) 子目录。</summary>
    public Task DownloadsListAsync(bool repaired = false, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "downloads.list",
            ["repaired"] = repaired,
        }), ct);

    /// <summary>downloads.open: 打开文件本体; reveal=true 时打开所在目录并选中。</summary>
    public Task DownloadsOpenAsync(string path, bool reveal = false,
        bool repaired = false, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "downloads.open",
            ["path"] = path,
            ["reveal"] = reveal,
            ["repaired"] = repaired,
        }), ct);

    /// <summary>downloads.delete: 删除一本已下载的书 (后端有下载目录包含性校验)。
    /// repaired=true 时连同名 .notes.json 一起删。</summary>
    public Task DownloadsDeleteAsync(string path, bool repaired = false,
        CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "downloads.delete",
            ["path"] = path,
            ["repaired"] = repaired,
        }), ct);

    /// <summary>
    /// downloads.notes: 读取修复版的同名旁注 (.notes.json)。
    /// AI 裁决依据与被拒原因只在旁注里, 报告 issues 中没有 —— 前端要展示
    /// "AI 选了什么/哪几处未采纳"必须读它。门禁只放行 downloads/repaired 下。
    /// </summary>
    public Task DownloadsNotesAsync(string path, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "downloads.notes",
            ["path"] = path,
        }), ct);

    // ------------------------------------- 任务化 / 校验审查命令族 (v1.42) ----

    /// <summary>tasks.list: 后端任务注册表清单 (ack items=[{id,kind,title,meta,status,done,total,note}])。</summary>
    public Task TasksListAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "tasks.list" }), ct);

    /// <summary>task.stop: 中断任务 (后端置 stop Event, 任务优雅收尾为 cancel)。</summary>
    public Task TaskStopAsync(int id, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "task.stop", ["id"] = id }), ct);

    /// <summary>task.stop{batch_id}: 整批取消 (v1.45.0, 一次下载拆出的 N 本一起停)。</summary>
    public Task TaskStopBatchAsync(int batchId, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "task.stop",
            ["batch_id"] = batchId,
        }), ct);

    /// <summary>task.pause: 暂停/继续任务 (value=true 暂停, false 继续)。</summary>
    public Task TaskPauseAsync(int id, bool value = true, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "task.pause", ["id"] = id, ["value"] = value }), ct);

    public Task TaskSuspendAsync(int id, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "task.pause", ["id"] = id, ["value"] = true, ["stopped"] = true,
        }), ct);

    public Task TaskPauseBatchAsync(int batchId, bool value, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "task.pause", ["batch_id"] = batchId, ["value"] = value,
        }), ct);

    /// <summary>task.remove: 从注册表移除任务 (仍在收尾时 ack removed=false, 稍后重试)。</summary>
    public Task TaskRemoveAsync(int id, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "task.remove", ["id"] = id }), ct);

    /// <summary>tasks.clear: 清掉全部已完结 (done/cancel/fail) 任务。</summary>
    public Task TasksClearAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "tasks.clear" }), ct);

    /// <summary>
    /// review: 校验已下载的成品。paths 为 downloads/ 下的绝对路径 (同名多版本全部带上),
    /// mode = "local" (本地规则) | "deep" (多源交叉 + AI 审校)。进度经 arprog/arhit/ardone/arerr 回流。
    /// </summary>
    /// <summary>review v1.43: mode=local/cross(两项化), ai=是否启用 AI 审校定夺。</summary>
    public Task ReviewStartAsync(IReadOnlyList<string> paths, string mode,
        bool ai = false, bool normEquiv = true, bool normDigits = false,
        CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "review",
            ["paths"] = paths,
            ["mode"] = mode,
            ["ai"] = ai,
            ["norm"] = new Dictionary<string, object?>
            {
                ["enabled"] = normEquiv,
                ["digits"] = normDigits,
            },
        }), ct);

    /// <summary>
    /// repair.apply: 按决策表生成修复版(原文件不动)。
    ///
    /// fixes 是**决策表条目原样回传**(id/ch/ch_occ/action/text/offset/offset_end/
    /// versions/...) —— 后端 build_repair_variant 只认决策表口径; 缺 offset 的
    /// 条目会被逐条 warning 跳过(这正是此前"修复版=骨架原样复制"的根因)。
    /// refetch 是独立通道 [{ch, from_file}], from_file 必须是 paths 里的绝对路径。
    /// norm 传报告里记录的归一化口径(offset 坐标依赖它, 口径不一致即错位)。
    /// </summary>
    public Task RepairApplyAsync(IReadOnlyList<string> paths,
        IReadOnlyList<Dictionary<string, object?>> fixes,
        IReadOnlyList<Dictionary<string, object?>>? refetch = null,
        Dictionary<string, object?>? norm = null,
        CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "repair.apply",
            ["paths"] = paths,
            ["fixes"] = fixes,
            ["refetch"] = refetch ?? new List<Dictionary<string, object?>>(),
            ["norm"] = norm,
        }), ct);

    /// <summary>site.list: 站点速度表 + 全局默认速度档。</summary>
    public Task SiteListAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "site.list" }), ct);

    /// <summary>site.set: 为单个域名设置速度档(可选)与并发上限(可选)。</summary>
    public Task SiteSetAsync(string host, string? policy = null, int? workers = null,
        CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "site.set",
            ["host"] = host,
            ["policy"] = policy,
            ["workers"] = workers,
        }), ct);

    /// <summary>site.remove: 移除单域覆盖, 回落全局默认速度档。</summary>
    public Task SiteRemoveAsync(string host, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "site.remove",
            ["host"] = host,
        }), ct);

    /// <summary>bridge.start: 启动 AI 联动桥 (ack 带 port/token/pid/version)。</summary>
    public Task BridgeStartAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "bridge.start" }), ct);

    /// <summary>bridge.stop: 关闭联动桥并删除发现文件。</summary>
    public Task BridgeStopAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "bridge.stop" }), ct);

    /// <summary>bridge.status: 查询联动桥运行状态与连接信息。</summary>
    public Task BridgeStatusAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "bridge.status" }), ct);

    /// <summary>ai.config 无参: 读取 AI 服务配置 (ack 带 provider/url/model/has_key, 密钥本体不下发)。</summary>
    public Task AiConfigGetAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "ai.config" }), ct);

    /// <summary>ai.config save=true: 保存 AI 配置 (key 留空 = 保留已存密钥, 与密钥框
    /// "留空则不修改"一致; allow_private 允许内网/本机端点)。</summary>
    public Task AiConfigSaveAsync(string provider, string url, string model, string key,
        bool allowPrivate = false, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "ai.config",
            ["save"] = true,
            ["provider"] = provider,
            ["url"] = url,
            ["model"] = model,
            ["key"] = key,
            ["allow_private"] = allowPrivate,
        }), ct);

    /// <summary>ai.config test=true: 连通性测试 (用表单当前值, 不落盘; ack 带 ok/note)。</summary>
    public Task AiConfigTestAsync(string provider, string url, string model, string key,
        bool allowPrivate = false, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "ai.config",
            ["test"] = true,
            ["provider"] = provider,
            ["url"] = url,
            ["model"] = model,
            ["key"] = key,
            ["allow_private"] = allowPrivate,
        }), ct);

    /// <summary>reports.get: 读取校验报告 (name 为 reports/ 下的文件名, 如 "书名.review.json")。</summary>
    public Task ReportsGetAsync(string name, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "reports.get",
            ["name"] = name,
        }), ct);

    /// <summary>policy.set: 下载限流策略 auto/gentle/std/aggr, 运行时全局生效。</summary>
    public Task PolicySetAsync(string policy, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "policy.set",
            ["policy"] = policy,
        }), ct);

    // ------------------------------------------------- auth 命令族 (M4) ----

    /// <summary>
    /// auth.list: 已配置登录头清单 (ack 携带 count/entries, 经 EventRouter → AuthViewModel)。
    /// 注意: server 只回已配置源 (url + cookie/header), 不含书源名 —— 源列表名以 host 展示。
    /// </summary>
    public Task AuthListAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "auth.list" }), ct);

    /// <summary>
    /// auth.save: 保存所选源的 Cookie 与自定义 header。
    /// headerJson 传非空 JSON 字符串由后端 parse_header 解析; 空/null 表示不配 header。
    /// cookie 与 header 皆空 = 移除所选源配置 (server.py 的 auth.save 语义)。
    /// </summary>
    public Task AuthSaveAsync(
        IReadOnlyList<string> urls, string cookie = "", string? headerJson = null,
        CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "auth.save",
            ["urls"] = urls,
            ["cookie"] = cookie ?? "",
            ["header"] = string.IsNullOrWhiteSpace(headerJson) ? null : headerJson,
        }), ct);

    /// <summary>auth.fetch 两段式第一步: 拉起浏览器打开 url 的登录页 (ack phase=launched)。</summary>
    public Task AuthFetchStartAsync(string url, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "auth.fetch",
            ["url"] = url,
        }), ct);

    /// <summary>auth.fetch 两段式第二步: 从已打开浏览器按 host 抓取 Cookie 并关浏览器 (ack phase=captured)。</summary>
    public Task AuthFetchGrabAsync(string host, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "auth.fetch",
            ["grab"] = true,
            ["host"] = host,
        }), ct);

    // ------------------------------------------ auth.batch (三段式批量) ----

    /// <summary>
    /// auth.batch.start: 三段式批量自动抓取 (v1.35 接入 core.AuthManager:
    /// 秒过 → 并行扫 → 登录扫)。目标收集与 loginUrl 映射全在服务端;
    /// skipConfigured=true 跳过已配 Cookie 站点; k = 并行标签数(2~20)。
    /// 进度经 pprog/lprog/login_stage/auto_done 事件回流。
    /// </summary>
    public Task AuthBatchStartAsync(bool auto = true, int? k = null,
        bool skipConfigured = false, IReadOnlyList<string>? urls = null,
        CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "auth.batch.start",
            ["auto"] = auto,
            ["k"] = k,
            ["skip_configured"] = skipConfigured,
            ["urls"] = urls,
        }), ct);

    /// <summary>auth.batch.pause: 暂停/继续登录扫 (value=true 暂停, 倒计时冻结)。</summary>
    public Task AuthBatchPauseAsync(bool value = true, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "auth.batch.pause",
            ["value"] = value,
        }), ct);

    /// <summary>auth.batch.stop: 结束批量 (登录扫优雅收尾, 已抓到的保留; auto_done 收尾)。</summary>
    public Task AuthBatchStopAsync(CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?> { ["cmd"] = "auth.batch.stop" }), ct);

    /// <summary>
    /// auth.remove: 移除所选源的登录头配置。
    /// server.py 没有独立的 auth.remove 命令 —— 按 core.auth_manager.apply_to_urls 的
    /// 「cookie/header 两项都空 = 移除所选源配置」语义, 以 auth.save 空载荷实现
    /// (与 app.save_sel 的删除路径同口径)。
    /// </summary>
    public Task AuthRemoveAsync(IReadOnlyList<string> urls, CancellationToken ct = default)
        => SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "auth.save",
            ["urls"] = urls,
            ["cookie"] = "",
            ["header"] = null,
        }), ct);

    /// <summary>
    /// download: 下载选中书目。hits 为 HitItem 列表 (转为 DTO 传给后端)。
    /// mode = "万里挑一" | "全部下载", fmt = "自动" | "TXT" | "EPUB", outDir 为输出目录。
    /// v1.42 起受理 ack 为 {"cmd":"task","id":N,...} (经 EventRouter → 进程页归行);
    /// policy 可选一次性覆盖限流策略 (auto/gentle/std/aggr), 通常不传、用进程页全局设置。
    /// </summary>
    public Task DownloadAsync(
        IReadOnlyList<Models.HitItem> hits, string mode, string fmt, string outDir,
        int? workers = null, string? policy = null, CancellationToken ct = default,
        int? requestId = null)
    {
        // 线协议: server._cmd_download 认 "single"/"merge" (内部再 merge→batch),
        // fmt 认 "txt"/"epub"/"auto"。UI 侧是中文文案, 这里统一映射, 兼容旧记忆值。
        return SendAsync(Json(new Dictionary<string, object?>
        {
            ["cmd"] = "download",
            ["request_id"] = requestId,
            ["hits"] = BuildDownloadHits(hits),
            ["mode"] = MapMode(mode),
            ["fmt"] = MapFormat(fmt),
            ["out"] = outDir,
            ["workers"] = workers,
            ["policy"] = string.IsNullOrWhiteSpace(policy) ? null : policy,
        }), ct);
    }

    /// <summary>
    /// 选中行 → download 线协议 hits。source 必须**原样回传** hit 事件带来的完整
    /// 书源对象 (含 ruleToc/ruleContent/bookSourceUrl 等) —— 后端不做按名回填,
    /// 规则缺失时每本书都会在 fetch_toc 秒挂 "缺少 ruleToc.chapterList"。
    /// (v1.35 前只回传 bookSourceName, 18 本命中全部秒失败的根因。)
    /// </summary>
    public static List<Dictionary<string, object?>> BuildDownloadHits(
        IEnumerable<Models.HitItem> hits)
        => hits.Select(h =>
        {
            object? source = h.Source.ValueKind == JsonValueKind.Object
                ? h.Source
                : new Dictionary<string, string> { ["bookSourceName"] = h.SourceName };
            return new Dictionary<string, object?>
            {
                ["name"] = h.Name,
                ["author"] = h.Author,
                ["kind"] = h.Kind,
                ["book_url"] = h.BookUrl,
                ["last_chapter"] = h.LastChapter,
                ["source"] = source,
            };
        }).ToList();

    /// <summary>UI 下载模式 → server 线协议: 全部下载/合并/merge → "merge", 其余 (含旧值"单一") → "single"。</summary>
    public static string MapMode(string? mode)
        => mode is not null &&
           (mode.Equals("全部下载", StringComparison.Ordinal) ||
            mode.Equals("合并", StringComparison.Ordinal) ||
            mode.Equals("merge", StringComparison.OrdinalIgnoreCase))
            ? "merge"
            : "single";

    /// <summary>UI 导出格式 → server 线协议: 含 "epub" → "epub", 其余(含 null/旧「自动」) → "txt"。
    /// v1.45.0 已删除 auto 格式, 后端也只认 txt/epub。</summary>
    public static string MapFormat(string? fmt)
    {
        if (string.IsNullOrWhiteSpace(fmt))
        {
            return "txt";
        }

        return fmt.Contains("epub", StringComparison.OrdinalIgnoreCase) ? "epub" : "txt";
    }

    // -------------------------------------------------------------- 读行循环 --

    private async Task ReadStdoutLoopAsync(Process p, int gen, CancellationToken ct)
    {
        try
        {
            while (!ct.IsCancellationRequested)
            {
                var line = await p.StandardOutput.ReadLineAsync(ct).ConfigureAwait(false);
                if (line is null)
                {
                    break; // EOF: 进程要退出了, 退出处理走 Exited 事件。
                }

                if (gen == _generation && !_disposed)
                {
                    LineReceived?.Invoke(line);
                }
            }
        }
        catch (OperationCanceledException)
        {
            // 正常收尾。
        }
        catch (Exception ex)
        {
            if (gen == _generation && !_disposed)
            {
                RaiseDiagnostic($"读取后端 stdout 异常: {ex.Message}");
            }
        }
    }

    private async Task ReadStderrLoopAsync(Process p, int gen, CancellationToken ct)
    {
        try
        {
            while (!ct.IsCancellationRequested)
            {
                var line = await p.StandardError.ReadLineAsync(ct).ConfigureAwait(false);
                if (line is null)
                {
                    break;
                }

                PushStderrTail(line);
                if (gen == _generation && !_disposed)
                {
                    StderrLineReceived?.Invoke(line);
                }
            }
        }
        catch (OperationCanceledException)
        {
        }
        catch (Exception)
        {
            // stderr 读取失败不致命 (进程退出时常见)。
        }
    }

    // ------------------------------------------------------------ 退出/重启 --

    private void OnProcessExited(Process p, int gen)
    {
        if (_disposed || gen != _generation)
        {
            return;
        }

        int code;
        try
        {
            code = p.ExitCode;
        }
        catch
        {
            code = -1;
        }

        FlushStderrTail();
        RaiseDiagnostic($"后端进程已退出 (退出码 {code})。");
        ProcessExited?.Invoke(code);

        if (code != 0 && _restartCount < MaxAutoRestarts)
        {
            _ = AutoRestartAsync();
        }
    }

    private async Task AutoRestartAsync()
    {
        _restartCount++;
        RaiseDiagnostic($"后端异常退出, 2 秒后自动重启 (第 {_restartCount}/{MaxAutoRestarts} 次)…");
        try
        {
            await Task.Delay(2000).ConfigureAwait(false);
        }
        catch
        {
            return;
        }

        if (_disposed)
        {
            return;
        }

        if (await StartAsync().ConfigureAwait(false))
        {
            await InitAsync().ConfigureAwait(false);
        }
        else
        {
            RaiseDiagnostic("后端自动重启失败, 请检查 Python 环境。");
        }
    }

    /// <summary>手动重启 (停止旧进程并重新 spawn + init)。</summary>
    public async Task<bool> RestartAsync()
    {
        StopCurrentProcess();
        var ok = await StartAsync().ConfigureAwait(false);
        if (ok)
        {
            await InitAsync().ConfigureAwait(false);
        }

        return ok;
    }

    // ------------------------------------------------------------- 生命周期 --

    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        StopCurrentProcess();
    }

    public ValueTask DisposeAsync()
    {
        Dispose();
        return ValueTask.CompletedTask;
    }

    private void StopCurrentProcess()
    {
        try
        {
            _lifeCts?.Cancel();
        }
        catch
        {
        }

        var p = _process;
        _process = null;
        if (p is null)
        {
            return;
        }

        TryExitGracefully(p);
        try
        {
            if (!p.HasExited)
            {
                p.Kill(entireProcessTree: true);
                p.WaitForExit(2000);
            }
        }
        catch
        {
            // 进程已退出, 忽略。
        }

        try
        {
            p.Dispose();
        }
        catch
        {
        }
    }

    /// <summary>
    /// 优雅退出: 关闭后端 stdin, 其主循环读到 EOF 后自行收尾 (关 AI 联动桥、删除
    /// bridge.json 发现文件), 最多等 800ms。此前直接结束整棵进程树, 后端来不及
    /// 清理, 发现文件连同令牌残留在数据目录, 桥客户端会把它当成"软件在运行"。
    /// 超时或失败都由调用方回退到结束进程树。
    /// </summary>
    private static void TryExitGracefully(Process p)
    {
        try
        {
            if (p.HasExited)
            {
                return;
            }

            p.StandardInput.Flush();
            p.StandardInput.Close();
            p.WaitForExit(800);
        }
        catch
        {
            // 管道已断或进程已退出: 交给调用方强制结束。
        }
    }

    // ----------------------------------------------------------------- 助手 --

    private static string Json(object payload) => JsonSerializer.Serialize(payload, JsonOpts);

    private void RaiseDiagnostic(string message) => DiagnosticMessage?.Invoke(message);

    private void PushStderrTail(string line)
    {
        lock (_tailLock)
        {
            _stderrTail.Enqueue(line);
            while (_stderrTail.Count > StderrTailLines)
            {
                _stderrTail.Dequeue();
            }
        }
    }

    private void FlushStderrTail()
    {
        string[] lines;
        lock (_tailLock)
        {
            lines = _stderrTail.ToArray();
            _stderrTail.Clear();
        }

        if (lines.Length > 0)
        {
            RaiseDiagnostic("── stderr 尾巴 ──");
            foreach (var l in lines)
            {
                RaiseDiagnostic("  " + l);
            }
        }
    }

    /// <summary>向上查找包含 server.py 的仓库根; 支持 BOOKDL_ROOT 覆盖。</summary>
    private static string? ResolveRepoRoot()
    {
        var env = Environment.GetEnvironmentVariable("BOOKDL_ROOT");
        if (!string.IsNullOrWhiteSpace(env) && File.Exists(Path.Combine(env, "server.py")))
        {
            return Path.GetFullPath(env);
        }

        foreach (var start in new[] { AppContext.BaseDirectory, Environment.CurrentDirectory })
        {
            try
            {
                for (var dir = new DirectoryInfo(start); dir is not null; dir = dir.Parent)
                {
                    if (File.Exists(Path.Combine(dir.FullName, "server.py")))
                    {
                        return dir.FullName;
                    }
                }
            }
            catch
            {
                // 路径非法, 试下一个起点。
            }
        }

        return null;
    }

    /// <summary>探测 Python 解释器: 先 python, 失败回退 py -3 (各探一次)。</summary>
    private static (string Exe, string Args)? ResolvePython()
    {
        foreach (var (exe, args) in new[] { ("python", ""), ("py", "-3") })
        {
            if (ProbeInterpreter(exe, args))
            {
                return (exe, args);
            }
        }

        return null;
    }

    private static bool ProbeInterpreter(string exe, string args)
    {
        try
        {
            var psi = new ProcessStartInfo(exe, CombineArgs(args, "--version"))
            {
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            };
            using var p = Process.Start(psi);
            if (p is null)
            {
                return false;
            }

            if (!p.WaitForExit(5000))
            {
                try
                {
                    p.Kill(entireProcessTree: true);
                }
                catch
                {
                }

                return false;
            }

            return p.ExitCode == 0;
        }
        catch
        {
            return false;
        }
    }

    private static string CombineArgs(string a, string b)
        => string.Join(' ', new[] { a, b }.Where(s => !string.IsNullOrWhiteSpace(s)));

    private static string Quote(string path) => path.Contains(' ') ? $"\"{path}\"" : path;
}
