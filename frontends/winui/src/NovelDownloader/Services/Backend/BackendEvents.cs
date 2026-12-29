using System.Text.Json;
using System.Text.Json.Serialization;

namespace NovelDownloader.Services.Backend;

// =====================================================================================
//  后端事件契约 (M0: 只做类型定义与 JSON 反序列化, 不接进程)
//
//  线协议 (见 server.py 头部与计划 §8):
//    后端 → stdout, 每行一个 JSON 对象:
//      {"type":"event","kind":<kind>,"payload":<payload>,"task_id":<int|null>}
//        ↑ v1.42 起事件信封带 task_id (下载/审查事件携带具体任务 id, 其余为 null)
//      {"type":"hello", ...} / {"type":"ack", ...} / {"type":"busy", ...} / {"type":"error", ...}
//    payload 为元组(JSON 数组)或对象; 字段名与 core 结构逐字同名 (snake_case)。
//
//  core 事件契约 20 种 kind + 登录头批量 4 种 (pprog/lprog/login_stage/auto_done,
//  v1.41 auth.batch 经 _auth_batch_emit 直通/转译) = 解析器实际处理 24 种。
//  payload 形状 (源自 cli.py report() 与 core/{search,verify,download,review}.py 的 emit):
//    log        string
//    sprog      string
//    hit        object {source,name,author,kind,book_url,last_chapter,intro}
//    sres       [n_hits, fuzzy, [[book_url, 书源名], ...]] (第 3 元素 v1.39 起, 相关度排序键)
//    vfile      [file_index, file_count, file_name]                        (1-based)
//    vprog      [file_index, file_count, file_name, done, total, ok, bad]  (1-based)
//    vfile_done [file_name, origin, ok, bad, elapsed_seconds]
//    vdeep      [file_index, file_count, file_name, phase, done, total]    (1-based)
//    vdone      [file_count, total_ok, total_bad, elapsed_seconds, aborted]
//    dlbook     [book_index, book_count, name, source, message]            (0-based)
//    dlprog     [done, total, message]
//    dlone      [book, path, book_index, book_count]                       (0-based)
//    dldone     [mode, fmt, ok_list, fail_list]
//    dlcancel   [ok_list, fail_list]
//    dlerr      string
//    dlcool     [book_idx, n_books, host, cooldown_seconds, retry_count]   (v1.42, 域限流冷却)
//    arprog     [书名, done, total, 阶段名]                                 (v1.42, 校验进度)
//    arhit      [书名, issue{engine,kind,ch,text,fix}]                      (v1.42, 单条问题)
//    ardone     [书名, 问题数, 报告路径, {engine:count}]                    (v1.42, 单本完成)
//    arerr      string                                                     (v1.42, 校验错误)
//    pprog / lprog / login_stage / auto_done          (v1.41, 登录头批量三段式, 形状见 EventRouter)
// =====================================================================================

/// <summary>
/// 所有后端 core 事件的基类。Kind 为事件映射表里的 24 种之一 (core 契约 20 + 登录头批量 4)。
/// TaskId 为 v1.42 起的任务归属 (下载/审查事件由信封填入, 供「进程」页按 id 归行; 其余为 null)。
/// Scope 为 v1.43 起的日志页来源分组 (log 事件由信封填入: search/verify/review/download/auth/bridge; 其余为 null)。
/// </summary>
public abstract record BackendEvent(string Kind)
{
    public int? BatchId { get; init; }
    public int? TaskId { get; init; }

    public string? Scope { get; init; }
}

/// <summary>
/// 搜索结果命中项 (hit 事件的 payload)。字段名与 legado.engine.search_sources 产出逐字一致。
/// </summary>
public sealed record HitDto
{
    [JsonPropertyName("name")] public string Name { get; init; } = "";
    [JsonPropertyName("author")] public string Author { get; init; } = "";
    [JsonPropertyName("kind")] public string Kind { get; init; } = "";
    [JsonPropertyName("book_url")] public string BookUrl { get; init; } = "";
    [JsonPropertyName("last_chapter")] public string LastChapter { get; init; } = "";
    [JsonPropertyName("intro")] public string Intro { get; init; } = "";

    /// <summary>是否被封源 (深度判定表里试搜未通过)。v1.35 起后端 hit 投影补发该字段。</summary>
    [JsonPropertyName("blocked")] public bool Blocked { get; init; }

    /// <summary>完整书源对象 (原样透传)。</summary>
    [JsonPropertyName("source")] public JsonElement Source { get; init; }

    /// <summary>书源名便捷读取 (source.bookSourceName)。</summary>
    public string SourceName
        => Source.ValueKind == JsonValueKind.Object
           && Source.TryGetProperty("bookSourceName", out var v)
           && v.ValueKind == JsonValueKind.String
            ? (v.GetString() ?? "")
            : "";
}

/// <summary>dlone / dldone 的 book 摘要 (server 已剔除 chapters 大字段)。</summary>
public sealed record BookSummaryDto
{
    [JsonPropertyName("title")] public string Title { get; init; } = "";
    [JsonPropertyName("author")] public string Author { get; init; } = "";
    [JsonPropertyName("kind")] public string Kind { get; init; } = "";
    [JsonPropertyName("source")] public string Source { get; init; } = "";
    [JsonPropertyName("book_url")] public string BookUrl { get; init; } = "";
    [JsonPropertyName("total")] public int Total { get; init; }
    [JsonPropertyName("ok")] public int Ok { get; init; }

    /// <summary>其余未显式声明的字段原样保留, 便于 M2 扩展 (不含 chapters)。</summary>
    [JsonExtensionData] public Dictionary<string, JsonElement>? Extra { get; init; }
}

/// <summary>dldone/dlcancel 的 ok_list 单项: [book, path]。</summary>
public sealed record DownloadOkItemDto(BookSummaryDto Book, string Path);

/// <summary>dldone/dlcancel 的 fail_list 单项: [hit_index, name, source, error]。</summary>
public sealed record DownloadFailItemDto(int Index, string Name, string Source, string Error);

// ---------------------------------- 15 种事件 ----------------------------------

/// <summary>log —— 一行日志 (任何级别, 前端按前缀着色)。</summary>
public sealed record LogEvent(string Message) : BackendEvent("log");

/// <summary>sprog —— 搜索进度文本, 如 "3/10 源 · 抓取中"。</summary>
public sealed record SearchProgressEvent(string Text) : BackendEvent("sprog");

/// <summary>hit —— 单条命中 (增量上屏, 边搜边显示)。</summary>
public sealed record HitEvent(HitDto Hit) : BackendEvent("hit");

/// <summary>sres —— 搜索结束: 命中数以引擎返回为准, fuzzy 表示是否模糊模式;
/// Order = 已上屏命中按 merge_hits 口径(相关度/同书相邻)排好的键序列
/// (v1.39), 空表 = 保持到达序。</summary>
public sealed record SearchResultEvent(
    int HitCount, bool Fuzzy, IReadOnlyList<IReadOnlyList<string>> Order, bool Stopped = false) : BackendEvent("sres");

/// <summary>vfile —— 开始校验某文件。file_index 为 1-based。</summary>
public sealed record VerifyFileEvent(int FileIndex, int FileCount, string FileName) : BackendEvent("vfile");

/// <summary>vprog —— 文件内校验进度 (每 25 个源上报一次)。</summary>
public sealed record VerifyProgressEvent(
    int FileIndex, int FileCount, string FileName,
    int Done, int Total, int OkCount, int BadCount) : BackendEvent("vprog");

/// <summary>vfile_done —— 单个文件校验完成。</summary>
public sealed record VerifyFileDoneEvent(
    string FileName, string Origin, int OkCount, int BadCount, double ElapsedSeconds)
    : BackendEvent("vfile_done");

/// <summary>vdeep —— 深度校验阶段 (试搜 → 分类)。</summary>
public sealed record VerifyDeepEvent(
    int FileIndex, int FileCount, string FileName, string Phase, int Done, int Total)
    : BackendEvent("vdeep");

/// <summary>vdone —— 全部校验完成汇总。</summary>
public sealed record VerifyDoneEvent(
    int FileCount, int TotalOk, int TotalBad, double ElapsedSeconds, bool Aborted)
    : BackendEvent("vdone");

/// <summary>dlbook —— 开始下载某本书 (book_index 为 0-based)。</summary>
public sealed record DownloadBookEvent(
    int BookIndex, int BookCount, string Name, string Source, string Message)
    : BackendEvent("dlbook");

/// <summary>dlprog —— 当前书章节进度。</summary>
public sealed record DownloadProgressEvent(int Done, int Total, string Message)
    : BackendEvent("dlprog");

/// <summary>dlone —— 单本下载完成。</summary>
public sealed record DownloadOneEvent(
    BookSummaryDto Book, string Path, int BookIndex, int BookCount)
    : BackendEvent("dlone");

/// <summary>dldone —— 下载任务完成 (mode: single/batch; fmt: txt/epub)。</summary>
public sealed record DownloadDoneEvent(
    string Mode, string Format,
    IReadOnlyList<DownloadOkItemDto> OkList,
    IReadOnlyList<DownloadFailItemDto> FailList) : BackendEvent("dldone");

/// <summary>dlcancel —— 下载被取消。</summary>
public sealed record DownloadCancelEvent(
    IReadOnlyList<DownloadOkItemDto> OkList,
    IReadOnlyList<DownloadFailItemDto> FailList) : BackendEvent("dlcancel");

/// <summary>dlerr —— 业务级错误 (区别于协议级 error)。</summary>
public sealed record DownloadErrorEvent(string Message) : BackendEvent("dlerr");

// ------ auth.batch 三段式批量事件 (v1.35, 经 server 转发 core.AuthManager) ------

/// <summary>pprog — 并行扫进度 (秒过/并行扫阶段)。</summary>
public sealed record ParaProgressEvent(int Done, int Total, int K) : BackendEvent("pprog");

/// <summary>login_stage — 并行扫完成, 剩余站进入并行登录扫。</summary>
public sealed record LoginStageEvent(int Instant, int Para, int Left, int K)
    : BackendEvent("login_stage");

/// <summary>lprog — 并行登录扫进度 (1s 节流; 暂停时停发)。</summary>
public sealed record LoginProgressEvent(int Done, int Total, int K, int Got, int Skip,
    string CurHost, int Idle) : BackendEvent("lprog");

/// <summary>auto_done 的汇总字段。error: 启动/中途失败的原因 (v1.44.4 起失败
/// 也发 auto_done 收尾, 没有这一项时前端会显示"全自动完成")。</summary>
public sealed record AutoDoneDto(
    [property: JsonPropertyName("n_instant")] int Instant,
    [property: JsonPropertyName("n_para")] int Para,
    [property: JsonPropertyName("n_login")] int Login,
    [property: JsonPropertyName("n_login_got")] int LoginGot,
    [property: JsonPropertyName("stopped")] bool Stopped,
    [property: JsonPropertyName("error")] string? Error = null);

/// <summary>auto_done — 批量抓取收尾汇总 (自然完成或手动停止)。</summary>
public sealed record AutoDoneEvent(AutoDoneDto Summary) : BackendEvent("auto_done");

// ------------- 校验审查与任务化事件 (v1.42, 事件信封带 task_id) -------------

/// <summary>dlcool —— 某本书的下载域触发限流冷却 (进程页显示"限流冷却"状态行)。
/// [book_idx, n_books, host, cooldown_seconds, retry_count], book_idx 0-based。</summary>
public sealed record DownloadCoolEvent(
    int BookIndex, int BookCount, string Host, int CooldownSeconds, int RetryCount)
    : BackendEvent("dlcool");

/// <summary>arprog —— 校验进度。[书名, done, total, 阶段名(本地规则/多源交叉/AI 审校)]。</summary>
public sealed record ReviewProgressEvent(string Title, int Done, int Total, string Stage)
    : BackendEvent("arprog");

/// <summary>arhit —— 校验发现单条问题。[书名, issue]。</summary>
public sealed record ReviewHitEvent(string Title, ReviewIssueDto Issue) : BackendEvent("arhit");

/// <summary>ardone —— 单本校验完成。[书名, 问题数, 报告路径, {engine: count}]。</summary>
public sealed record ReviewDoneEvent(
    string Title, int IssueCount, string ReportPath,
    IReadOnlyDictionary<string, int> Counts) : BackendEvent("ardone");

/// <summary>arerr —— 校验业务级错误文本。</summary>
public sealed record ReviewErrorEvent(string Message) : BackendEvent("arerr");

// ---------------------------------- 线协议解析 ----------------------------------

/// <summary>
/// init 的应答 (hello 消息)。字段名与 server.py `_cmd_init` 的 reply 逐字同名。
/// </summary>
public sealed record BackendHello(
    string Version,
    bool Js,
    int Sources,
    int Files,
    int Checked,
    int Auth,
    string SourceDir,
    string DataDir = "",
    string DefaultOut = "",
    IReadOnlyList<string>? Groups = null)
{
    /// <summary>一行可读的后端状态摘要 (日志/状态栏用)。</summary>
    public string Summary =>
        $"已连接后端 v{Version} · JS 引擎{(Js ? "可用" : "不可用")} · " +
        $"工作源 {Sources} 个 · 书源文件 {Files} 个（勾选 {Checked}）· 登录头 {Auth} 条";
}

/// <summary>
/// 后端 → 前端的一行 JSON 消息。type 决定语义:
/// event / hello / ack / busy / error。M0 只解析, 不消费。
/// </summary>
public sealed class BackendEnvelope
{
    [JsonPropertyName("type")] public string Type { get; init; } = "";
    [JsonPropertyName("kind")] public string? Kind { get; init; }
    [JsonPropertyName("payload")] public JsonElement Payload { get; init; }

    // v1.42: 事件信封带任务归属 (下载/审查事件携带, 其余为 null)。task ack 的 id 也走这里。
    [JsonPropertyName("task_id")] public int? TaskId { get; init; }

    // v1.43: log 事件带来源分组 (search/verify/review/download/auth/bridge), 其余为 null。
    [JsonPropertyName("scope")] public string? Scope { get; init; }

    [JsonPropertyName("cmd")] public string? Cmd { get; init; }
    [JsonPropertyName("message")] public string? Message { get; init; }
    [JsonPropertyName("running")] public string? Running { get; init; }

    // hello 专属字段 (其余消息缺省, 无害)。
    // files/checked 用 JsonElement 承载: hello 时是数字 (文件数/清单数),
    // sources.list ack 时是数组 (SourceFileDto 行 / 清单文件名)。用数值访问器
    // (FilesCount / CheckedCount) 只取数字形态, 数组形态留给 ParseSourcesListAck。
    [JsonPropertyName("version")] public string? Version { get; init; }
    [JsonPropertyName("js")] public bool Js { get; init; }
    [JsonPropertyName("sources")] public int Sources { get; init; }
    [JsonPropertyName("files")] public JsonElement Files { get; init; }
    [JsonPropertyName("checked")] public JsonElement Checked { get; init; }
    [JsonPropertyName("auth")] public int Auth { get; init; }
    [JsonPropertyName("source_dir")] public string? SourceDir { get; init; }

    // 数据布局字段 (hello / config.get / data.getdir / data.setdir ack; 其余消息缺省, 无害)。
    [JsonPropertyName("data_dir")] public string? DataDir { get; init; }
    [JsonPropertyName("default_out")] public string? DefaultOut { get; init; }

    // hello / sources.list 的分组名列表 (server collect_groups)。
    [JsonPropertyName("groups")] public List<string>? Groups { get; init; }

    // auth 命令族 ack 专属字段 (auth.list / auth.save / auth.fetch; 其余消息缺省, 无害)。
    [JsonPropertyName("count")] public int Count { get; init; }
    [JsonPropertyName("entries")] public JsonElement Entries { get; init; }
    [JsonPropertyName("phase")] public string? Phase { get; init; }
    [JsonPropertyName("url")] public string? Url { get; init; }
    [JsonPropertyName("host")] public string? Host { get; init; }
    [JsonPropertyName("grab_host")] public string? GrabHost { get; init; }
    [JsonPropertyName("cookie")] public string? Cookie { get; init; }

    /// <summary>hello 的文件数 (files 为数字形态时; 数组形态回 0)。</summary>
    public int FilesCount => Files.ValueKind == JsonValueKind.Number ? Files.GetInt32() : 0;

    /// <summary>hello 的清单数 (checked 为数字形态时; 数组形态回 0)。</summary>
    public int CheckedCount => Checked.ValueKind == JsonValueKind.Number ? Checked.GetInt32() : 0;

    /// <summary>其余字段 (后续命令的 ack 数据等) 原样保留。</summary>
    [JsonExtensionData] public Dictionary<string, JsonElement>? Extra { get; init; }

    /// <summary>hello → 强类型 BackendHello。</summary>
    public BackendHello ToHello() => new(
        Version ?? "", Js, Sources, FilesCount, CheckedCount, Auth,
        SourceDir ?? "", DataDir ?? "", DefaultOut ?? "", Groups);
}

// ---------------------------------- sources.list ack 数据 ----------------------------------

/// <summary>
/// sources.list ack 的 files 单项 (server._cmd_sources_list)。
/// checked = 该文件是否在校验/搜索清单内; exists = 磁盘上是否仍存在。
/// </summary>
public sealed record SourceFileDto(
    [property: JsonPropertyName("name")] string Name,
    [property: JsonPropertyName("checked")] bool Checked,
    [property: JsonPropertyName("exists")] bool Exists,
    [property: JsonPropertyName("summary")] JsonElement Summary = default);
// summary = 后端 _verify_summary: good/total/failed/reasons/deep 计数与
// stale(源文件变更后校验结果过期);无校验产物时为 null (Undefined)。

/// <summary>sources.list 命令的完整应答 (files + 生效清单 + 书源目录)。</summary>
public sealed class SourcesListResult
{
    public IReadOnlyList<SourceFileDto> Files { get; init; } = Array.Empty<SourceFileDto>();
    public IReadOnlyList<string> Checked { get; init; } = Array.Empty<string>();
    public string Dir { get; init; } = "";
}

// ---------------------------------- auth 命令族 ack 数据 ----------------------------------

/// <summary>
/// auth.list 的 entries 单项 (server._cmd_auth_list)。
/// header 为原始 dict (JSON 对象); cookie 为字符串 (空串 = 该源仅配了 header)。
/// </summary>
public sealed record AuthEntryDto(
    [property: JsonPropertyName("url")] string Url,
    [property: JsonPropertyName("cookie")] string Cookie,
    [property: JsonPropertyName("header")] JsonElement Header)
{
    /// <summary>header dict → 可编辑的 JSON 文本 (空对象回空串)。</summary>
    public string HeaderJson
        => Header.ValueKind == JsonValueKind.Object && Header.EnumerateObject().Any()
            ? Header.ToString()
            : "";
}

/// <summary>auth.list 命令的完整应答 (已配置源条目)。</summary>
public sealed class AuthListResult
{
    public int Count { get; init; }
    public IReadOnlyList<AuthEntryDto> Entries { get; init; } = Array.Empty<AuthEntryDto>();
}

/// <summary>
/// auth.fetch 两段式 ack (server._run_auth_launch / _run_auth_grab):
///   phase=launched  → 浏览器已打开 url, 抓取主机为 grab_host;
///   phase=captured  → 已按 host 抓回 cookie (空串 = 没抓到)。
/// </summary>
public sealed record AuthFetchAckInfo(
    string Phase, string Url, string Host, string GrabHost, string Cookie);

// ---------------------------------- data / 清理 / downloads ack 数据 ----------------------------------

/// <summary>
/// 后端数据布局 (server._paths_info): hello / config.get / data.getdir / data.setdir ack 共用。
/// </summary>
public sealed class DataDirPaths
{
    public string DataDir { get; init; } = "";
    public string SourceDir { get; init; } = "";
    public string DefaultSource { get; init; } = "";
    public string DefaultOut { get; init; } = "";
    public string StateFile { get; init; } = "";
    public string AuthProfileDir { get; init; } = "";
}

/// <summary>
/// data.setdir 的 ack (server._cmd_data_setdir): 迁移结果 + 新布局。
/// unchanged=true 表示目标与当前目录相同 (未搬任何文件)。
/// </summary>
public sealed class DataSetDirResult
{
    public bool Unchanged { get; init; }
    public bool Migrate { get; init; } = true;
    public IReadOnlyList<string> Moved { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> KeptOld { get; init; } = Array.Empty<string>();
    public DataDirPaths Paths { get; init; } = new();
}

/// <summary>
/// cache.clear / data.clear 的 ack: 删除清单 + 失败清单 (+ 缓存释放字节数)。
/// </summary>
public sealed class ClearResult
{
    public IReadOnlyList<string> Deleted { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> Failed { get; init; } = Array.Empty<string>();
    public long FreedBytes { get; init; }
    public string Note { get; init; } = "";
}

/// <summary>downloads.list 的 items 单项 (server._cmd_downloads_list)。</summary>
public sealed record DownloadItemDto(
    [property: JsonPropertyName("name")] string Name,
    [property: JsonPropertyName("file")] string File,
    [property: JsonPropertyName("path")] string Path,
    [property: JsonPropertyName("ext")] string Ext,
    [property: JsonPropertyName("size")] long Size,
    [property: JsonPropertyName("mtime")] double Mtime,
    // v1.45.0: 同名 .notes.json 是否存在 (server._cmd_downloads_list 已下发,
    // 此前被前端丢弃 → 修复版页签无法知道哪本有旁注可看)。
    [property: JsonPropertyName("has_notes")] bool HasNotes = false)
{
    /// <summary>Unix 秒 → 本地时间 (无效值回 DateTime.MinValue)。</summary>
    public DateTimeOffset Modified
        => Mtime > 0
            ? DateTimeOffset.FromUnixTimeSeconds((long)Mtime).ToLocalTime()
            : DateTimeOffset.MinValue;
}

/// <summary>downloads.list 的完整应答 (下载目录 + 按下载时间倒序的文件清单)。</summary>
public sealed class DownloadsListResult
{
    public string Dir { get; init; } = "";
    public IReadOnlyList<DownloadItemDto> Items { get; init; } = Array.Empty<DownloadItemDto>();
}

// ---------------------- 校验审查 / 任务化 ack 数据 (v1.42) ----------------------

/// <summary>arhit 单条问题 / 报告 issues 单项: engine/kind/ch/text/fix (字段名与 core.review 逐字同名)。
/// v1.43 加 note (修复说明) 与 action (replace/refetch/manual 分类型动作)。
/// v1.44.1 加 pair (typo 的目标词 [错, 对]): repair.apply 靠它精确替换,
/// 缺 pair 时后端拒绝执行, 避免整表替换误伤正确用法。
/// v1.44.4 加 ctx (pair 在出错版正文里的上下文 [前文, 后文], 后端靠它只改对的那一处)
/// 与 file (问题所属的版本文件名, 后端按它把修复分发到正确的文件)。
/// v1.45.0 加 decision: 修复版链路的生死线 —— offset/offset_end 只存在这里,
/// 前端不解析则后端逐条 warning 跳过, 修复版 = 骨架原样复制。</summary>
public sealed record ReviewIssueDto(
    [property: JsonPropertyName("engine")] string Engine,
    [property: JsonPropertyName("kind")] string Kind,
    [property: JsonPropertyName("ch")] string Ch,
    [property: JsonPropertyName("text")] string Text,
    [property: JsonPropertyName("fix")] string? Fix = null,
    [property: JsonPropertyName("note")] string? Note = null,
    [property: JsonPropertyName("action")] string? Action = null,
    [property: JsonPropertyName("pair")] IReadOnlyList<string>? Pair = null,
    [property: JsonPropertyName("ctx")] IReadOnlyList<string>? Ctx = null,
    [property: JsonPropertyName("file")] IReadOnlyList<string>? File = null,
    [property: JsonPropertyName("decision")] ReviewDecisionDto? Decision = null,
    [property: JsonPropertyName("local")] bool Local = false);

/// <summary>
/// 决策表条目 (core.review 的 issue["decision"]; 本地规则与交叉校验同形)。
///
/// ★ Text 是**替换后**的文本 —— AI 裁决会覆盖它 (keep_x/drop_all/No 三态),
///   原文切片只在 <see cref="Versions"/> 里 is_skeleton 的那一项。
///   repair 的切片守卫只认后者, 拿 Text 比对会把所有已裁决项误拒。
/// ★ ChOcc = 同名章第几次出现: cross_scan 用 (标题键, 出现序号) 区分同名章,
///   但 ch 只留章名字符串 —— 只按名定位会恒落到第一个同名章上。跨文件
///   定位只有"同名第几次出现"是可移植的键 (绝对下标在两套文件间不相干)。
/// </summary>
public sealed record ReviewDecisionDto(
    [property: JsonPropertyName("id")] string Id,
    [property: JsonPropertyName("ch")] string Ch,
    [property: JsonPropertyName("scope")] string Scope,
    [property: JsonPropertyName("action")] string Action,
    [property: JsonPropertyName("source")] string Source,
    [property: JsonPropertyName("text")] string Text,
    [property: JsonPropertyName("offset")] int? Offset = null,
    [property: JsonPropertyName("offset_end")] int? OffsetEnd = null,
    [property: JsonPropertyName("ch_occ")] int? ChOcc = null,
    [property: JsonPropertyName("norm_offset")] int? NormOffset = null,
    [property: JsonPropertyName("context")] ReviewDecisionContextDto? Context = null,
    [property: JsonPropertyName("versions")] IReadOnlyList<ReviewDecisionVersionDto>? Versions = null,
    [property: JsonPropertyName("excluded")] IReadOnlyList<ReviewDecisionVersionDto>? Excluded = null,
    [property: JsonPropertyName("note")] string? Note = null,
    [property: JsonPropertyName("confidence")] double? Confidence = null);

/// <summary>决策表 context: **对象** {before, after} (注意与 issue 的 ctx 数组不同名同形)。</summary>
public sealed record ReviewDecisionContextDto(
    [property: JsonPropertyName("before")] string Before = "",
    [property: JsonPropertyName("after")] string After = "");

/// <summary>
/// 决策表 versions[] 单项。IsSkeleton 为真时 Text 是**该处原文切片** ——
/// repair 靠它定位基准文本并校验 offset 没切错位置。
/// </summary>
public sealed record ReviewDecisionVersionDto(
    [property: JsonPropertyName("id")] string Id,
    [property: JsonPropertyName("file")] string File,
    [property: JsonPropertyName("text")] string Text,
    [property: JsonPropertyName("is_skeleton")] bool IsSkeleton = false,
    [property: JsonPropertyName("reason")] string? Reason = null);

/// <summary>reports.get 的 report 本体 (downloads/reports/&lt;书名&gt;.review.json, server 原样回传)。</summary>
public sealed record ReportDto(
    [property: JsonPropertyName("title")] string Title,
    [property: JsonPropertyName("mode")] string Mode,
    [property: JsonPropertyName("time")] string Time,
    [property: JsonPropertyName("versions")] IReadOnlyList<string> Versions,
    [property: JsonPropertyName("counts")] IReadOnlyDictionary<string, int> Counts,
    [property: JsonPropertyName("issues")] IReadOnlyList<ReviewIssueDto> Issues,
    // v1.44.2: 各版本的绝对路径(服务端写入), 供「应用修复」直接用。
    // 旧报告没有该字段 → null, 前端回退按文件名拼 downloads/ 目录。
    [property: JsonPropertyName("paths")] IReadOnlyList<string>? Paths = null,
    // v1.45.0: 生成本报告时的归一化口径 (core.review 明文要求"写进报告供修复
    // 阶段复用" —— offset 坐标依赖它, 校验与修复口径不一致就是错位事故)。
    [property: JsonPropertyName("norm")] ReviewNormDto? Norm = null);

/// <summary>归一化口径 (enabled=等价层 / digits=数字写法)。</summary>
public sealed record ReviewNormDto(
    [property: JsonPropertyName("enabled")] bool Enabled = true,
    [property: JsonPropertyName("digits")] bool Digits = false,
    [property: JsonPropertyName("chapter_rules")] IReadOnlyDictionary<string, int>? ChapterRules = null);

/// <summary>tasks.list 的 items 单项 (server._task_payload, 字段名逐字同名)。
/// status ∈ queued/run/pause/done/cancel/fail (限流冷却由前端按 dlcool 自行叠加, 后端无 cool)。</summary>
public sealed record TaskItemDto(
    [property: JsonPropertyName("id")] int Id,
    [property: JsonPropertyName("kind")] string Kind,
    [property: JsonPropertyName("title")] string Title,
    [property: JsonPropertyName("meta")] JsonElement Meta,
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("done")] int Done,
    [property: JsonPropertyName("total")] int Total,
    [property: JsonPropertyName("note")] string Note,
    // v1.45.0: 下载批次号 —— 一次 download 拆出的 N 个任务共用, 前端据此归组
    // 并支持"整批停止"(task.stop{batch_id})。
    [property: JsonPropertyName("batch_id")] int? BatchId = null)
{
    /// <summary>meta.mode (下载/校验方式) — 缺失回空串。</summary>
    public string MetaMode
        => Meta.ValueKind == JsonValueKind.Object
           && Meta.TryGetProperty("mode", out var v)
           && v.ValueKind == JsonValueKind.String
            ? (v.GetString() ?? "")
            : "";

    /// <summary>meta.book_index (本批第几本, 0-based) — 缺失回 null。</summary>
    public int? MetaBookIndex
        => Meta.ValueKind == JsonValueKind.Object
           && Meta.TryGetProperty("book_index", out var v)
           && v.ValueKind == JsonValueKind.Number
            ? v.GetInt32()
            : null;

    /// <summary>meta.book_count (本批共几本) — 缺失回 null。</summary>
    public int? MetaBookCount
        => Meta.ValueKind == JsonValueKind.Object
           && Meta.TryGetProperty("book_count", out var v)
           && v.ValueKind == JsonValueKind.Number
            ? v.GetInt32()
            : null;
}

/// <summary>tasks.list 的完整应答 (按 id 倒序的任务清单)。</summary>
public sealed class TasksListResult
{
    public IReadOnlyList<TaskItemDto> Items { get; init; } = Array.Empty<TaskItemDto>();
}

/// <summary>
/// ai.config 的 ack 三形态: 读取 (provider/url/model/has_key) / 保存 (saved=true) /
/// 测试 (tested=true, ok, note)。同一个 cmd, 字段互斥出现, 解析时按标志位判形态。
/// </summary>
public sealed class AiConfigResult
{
    public string Provider { get; init; } = "";
    public string Url { get; init; } = "";
    public string Model { get; init; } = "";
    public bool HasKey { get; init; }
    public bool AllowPrivate { get; init; }
    public bool Saved { get; init; }
    public bool Tested { get; init; }
    public bool Ok { get; init; }
    public string Note { get; init; } = "";
}

/// <summary>
/// JSONL 行 → 强类型 BackendEvent 的解析器。
/// 线程纪律: 纯函数, 无共享状态; 调用方负责在 DispatcherQueue 上编组。
/// </summary>
public static class BackendEventParser
{
    private static readonly JsonSerializerOptions Opts = new()
    {
        PropertyNameCaseInsensitive = false,
    };

    /// <summary>
    /// 解析一行 JSONL 的信封 (不区分 type)。空行返回 null 且 error 为 null;
    /// JSON 破损返回 null 且 error 带原因 (不抛异常, 保证读行循环不中断)。
    /// </summary>
    public static BackendEnvelope? ParseEnvelope(string line, out string? error)
    {
        error = null;
        if (string.IsNullOrWhiteSpace(line))
        {
            return null;
        }

        try
        {
            return JsonSerializer.Deserialize<BackendEnvelope>(line, Opts);
        }
        catch (JsonException ex)
        {
            error = $"JSON 解析失败: {ex.Message}";
            return null;
        }
    }

    /// <summary>
    /// 信封 → 强类型事件。非 event 消息或未知 kind 返回 null。
    /// payload 解析失败时 error 带原因 (不抛异常)。
    /// </summary>
    public static BackendEvent? ParseEventFromEnvelope(BackendEnvelope env, out string? error)
    {
        error = null;
        if (env.Type != "event" || string.IsNullOrEmpty(env.Kind))
        {
            return null;
        }

        try
        {
            var ev = ParseEvent(env.Kind!, env.Payload);
            // task_id / scope 在信封上, 事件本体经 with 补上
            // (供进程页按 id 归行 / 日志页按来源筛选)。
            var withMeta = ev with { TaskId = env.TaskId, BatchId = ExtraInt(env, "batch_id") };
            return string.IsNullOrEmpty(env.Scope)
                ? withMeta
                : withMeta with { Scope = env.Scope };
        }
        catch (Exception ex)
        {
            error = $"事件 {env.Kind} payload 解析失败: {ex.Message}";
            return null;
        }
    }

    /// <summary>
    /// 解析一行 JSONL。成功时返回强类型事件; 非 event 消息或未知 kind 返回 null。
    /// 反序列化失败时 error 带原因 (不抛异常, 保证读行循环不中断)。
    /// </summary>
    public static BackendEvent? ParseLine(string line, out string? error)
    {
        var env = ParseEnvelope(line, out error);
        if (env is null)
        {
            return null;
        }

        return ParseEventFromEnvelope(env, out error);
    }

    private static BackendEvent ParseEvent(string kind, JsonElement p) => kind switch
    {
        "log" => new LogEvent(p.GetString() ?? ""),
        "sprog" => new SearchProgressEvent(p.GetString() ?? ""),
        "hit" => new HitEvent(Deserialize<HitDto>(p)),
        "sres" => new SearchResultEvent(AtInt(p, 0), AtBool(p, 1), ParseHitOrder(p), p.GetArrayLength() > 3 && AtBool(p, 3)),
        "vfile" => new VerifyFileEvent(AtInt(p, 0), AtInt(p, 1), AtString(p, 2)),
        "vprog" => new VerifyProgressEvent(
            AtInt(p, 0), AtInt(p, 1), AtString(p, 2),
            AtInt(p, 3), AtInt(p, 4), AtInt(p, 5), AtInt(p, 6)),
        "vfile_done" => new VerifyFileDoneEvent(
            AtString(p, 0), AtString(p, 1), AtInt(p, 2), AtInt(p, 3), AtDouble(p, 4)),
        "vdeep" => new VerifyDeepEvent(
            AtInt(p, 0), AtInt(p, 1), AtString(p, 2), AtString(p, 3), AtInt(p, 4), AtInt(p, 5)),
        "vdone" => new VerifyDoneEvent(
            AtInt(p, 0), AtInt(p, 1), AtInt(p, 2), AtDouble(p, 3), AtBool(p, 4)),
        "dlbook" => new DownloadBookEvent(
            AtInt(p, 0), AtInt(p, 1), AtString(p, 2), AtString(p, 3), AtString(p, 4)),
        "dlprog" => new DownloadProgressEvent(AtInt(p, 0), AtInt(p, 1), AtString(p, 2)),
        "dlone" => new DownloadOneEvent(
            Deserialize<BookSummaryDto>(p[0]), AtString(p, 1), AtInt(p, 2), AtInt(p, 3)),
        "dldone" => new DownloadDoneEvent(
            AtString(p, 0), AtString(p, 1), ParseOkList(p[2]), ParseFailList(p[3])),
        "dlcancel" => new DownloadCancelEvent(ParseOkList(p[0]), ParseFailList(p[1])),
        "dlerr" => new DownloadErrorEvent(p.GetString() ?? ""),
        "pprog" => new ParaProgressEvent(AtInt(p, 0), AtInt(p, 1), AtInt(p, 2)),
        "login_stage" => new LoginStageEvent(
            AtInt(p, 0), AtInt(p, 1), AtInt(p, 2), AtInt(p, 3)),
        "lprog" => new LoginProgressEvent(
            AtInt(p, 0), AtInt(p, 1), AtInt(p, 2), AtInt(p, 3),
            AtInt(p, 4), AtString(p, 5), AtInt(p, 6)),
        "auto_done" => new AutoDoneEvent(Deserialize<AutoDoneDto>(p)),
        "dlcool" => new DownloadCoolEvent(
            AtInt(p, 0), AtInt(p, 1), AtString(p, 2), AtInt(p, 3), AtInt(p, 4)),
        "arprog" => new ReviewProgressEvent(
            AtString(p, 0), AtInt(p, 1), AtInt(p, 2), AtString(p, 3)),
        "arhit" => new ReviewHitEvent(AtString(p, 0), Deserialize<ReviewIssueDto>(p[1])),
        "ardone" => new ReviewDoneEvent(
            AtString(p, 0), AtInt(p, 1), AtString(p, 2), ParseCounts(p[3])),
        "arerr" => new ReviewErrorEvent(p.GetString() ?? ""),
        _ => throw new NotSupportedException($"未知事件 kind: {kind}"),
    };

    /// <summary>ardone 第 4 元素 {engine: count} → 引擎计数表 (形状不符回空表)。</summary>
    private static IReadOnlyDictionary<string, int> ParseCounts(JsonElement obj)
    {
        var counts = new Dictionary<string, int>();
        if (obj.ValueKind == JsonValueKind.Object)
        {
            foreach (var prop in obj.EnumerateObject())
            {
                if (prop.Value.ValueKind == JsonValueKind.Number)
                {
                    counts[prop.Name] = prop.Value.GetInt32();
                }
            }
        }

        return counts;
    }

    /// <summary>
    /// sres payload 第 3 元素 → 相关度排序键序列 [[book_url, 书源名], ...]
    /// (v1.39, 后端 merge_hits 口径)。旧后端/空表缺省为空 = 保持到达序。
    /// </summary>
    private static IReadOnlyList<IReadOnlyList<string>> ParseHitOrder(JsonElement p)
    {
        if (p.ValueKind != JsonValueKind.Array || p.GetArrayLength() < 3
            || p[2].ValueKind != JsonValueKind.Array)
        {
            return Array.Empty<IReadOnlyList<string>>();
        }

        var order = new List<IReadOnlyList<string>>();
        foreach (var pair in p[2].EnumerateArray())
        {
            if (pair.ValueKind == JsonValueKind.Array && pair.GetArrayLength() >= 2
                && pair[0].ValueKind == JsonValueKind.String
                && pair[1].ValueKind == JsonValueKind.String)
            {
                order.Add(new[] { pair[0].GetString() ?? "", pair[1].GetString() ?? "" });
            }
        }

        return order;
    }

    // -------- ack 数据读取 (sources.list) --------

    /// <summary>
    /// sources.list 的 ack 信封 → SourcesListResult。数据字段在 ack 顶层
    /// (files / checked / dir), 反序列化后落在 <see cref="BackendEnvelope.Extra"/> 里,
    /// 这里取出并强类型化。非该 ack 或形状不符返回 null (不抛)。
    /// </summary>
    public static SourcesListResult? ParseSourcesListAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "sources.list")
        {
            return null;
        }

        try
        {
            var files = new List<SourceFileDto>();
            if (env.Files.ValueKind == JsonValueKind.Array)
            {
                foreach (var row in env.Files.EnumerateArray())
                {
                    files.Add(new SourceFileDto(
                        RowString(row, "name"),
                        RowBool(row, "checked"),
                        RowBool(row, "exists"),
                        row.TryGetProperty("summary", out var sum)
                            ? sum : default));
                }
            }

            var checkedList = new List<string>();
            if (env.Checked.ValueKind == JsonValueKind.Array)
            {
                foreach (var s in env.Checked.EnumerateArray())
                {
                    if (s.ValueKind == JsonValueKind.String)
                    {
                        checkedList.Add(s.GetString() ?? "");
                    }
                }
            }

            var dir = "";
            if (env.Extra is not null
                && env.Extra.TryGetValue("dir", out var dEl)
                && dEl.ValueKind == JsonValueKind.String)
            {
                dir = dEl.GetString() ?? "";
            }

            return new SourcesListResult { Files = files, Checked = checkedList, Dir = dir };
        }
        catch (Exception)
        {
            // ack 形状意外 (理论不该发生): 视为无数据, 前端保持旧列表。
            return null;
        }
    }

    private static string RowString(JsonElement obj, string prop)
        => obj.ValueKind == JsonValueKind.Object
           && obj.TryGetProperty(prop, out var v)
           && v.ValueKind == JsonValueKind.String
            ? (v.GetString() ?? "")
            : "";

    private static bool RowBool(JsonElement obj, string prop)
        => obj.ValueKind == JsonValueKind.Object
           && obj.TryGetProperty(prop, out var v)
           && v.ValueKind == JsonValueKind.True;

    // -------- ack 数据读取 (auth) --------

    /// <summary>
    /// auth.list 的 ack 信封 → AuthListResult。数据字段在 ack 顶层
    /// (count / entries), 反序列化后落在 <see cref="BackendEnvelope"/> 对应属性上。
    /// 非该 ack 或形状不符返回 null (不抛)。
    /// </summary>
    public static AuthListResult? ParseAuthListAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "auth.list")
        {
            return null;
        }

        try
        {
            var entries = new List<AuthEntryDto>();
            if (env.Entries.ValueKind == JsonValueKind.Array)
            {
                foreach (var row in env.Entries.EnumerateArray())
                {
                    if (row.ValueKind != JsonValueKind.Object)
                    {
                        continue;
                    }

                    entries.Add(new AuthEntryDto(
                        RowString(row, "url"),
                        RowString(row, "cookie"),
                        RowElement(row, "header")));
                }
            }

            return new AuthListResult { Count = env.Count, Entries = entries };
        }
        catch (Exception)
        {
            // ack 形状意外 (理论不该发生): 视为无数据, 前端保持旧列表。
            return null;
        }
    }

    /// <summary>
    /// auth.fetch 的 ack 信封 → AuthFetchAckInfo (phase/url/host/grab_host/cookie)。
    /// 非该 ack 或 phase 缺失返回 null (不抛)。
    /// </summary>
    public static AuthFetchAckInfo? ParseAuthFetchAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "auth.fetch" || string.IsNullOrEmpty(env.Phase))
        {
            return null;
        }

        return new AuthFetchAckInfo(
            env.Phase!,
            env.Url ?? "",
            env.Host ?? "",
            env.GrabHost ?? "",
            env.Cookie ?? "");
    }

    private static JsonElement RowElement(JsonElement obj, string prop)
        => obj.ValueKind == JsonValueKind.Object
           && obj.TryGetProperty(prop, out var v)
            ? v
            : default;

    // -------- ack 数据读取 (data.* / cache.clear / data.clear / downloads.*) --------

    /// <summary>
    /// data.getdir / config.get 的 ack 信封 → 当前数据布局 (paths 落在 Extra)。
    /// 非该类 ack 或 data_dir 缺失返回 null (不抛)。
    /// </summary>
    public static DataDirPaths? ParseDataGetDirAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || (env.Cmd != "data.getdir" && env.Cmd != "config.get"))
        {
            return null;
        }

        var paths = ReadPaths(env);
        return string.IsNullOrEmpty(paths.DataDir) ? null : paths;
    }

    /// <summary>data.setdir 的 ack 信封 → DataSetDirResult (moved/kept_old/unchanged + 新布局)。</summary>
    public static DataSetDirResult? ParseDataSetDirAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "data.setdir")
        {
            return null;
        }

        try
        {
            return new DataSetDirResult
            {
                Unchanged = ExtraBool(env, "unchanged"),
                Migrate = ExtraBool(env, "migrate", fallback: true),
                Moved = ExtraStringList(env, "moved"),
                KeptOld = ExtraStringList(env, "kept_old"),
                Paths = ReadPaths(env),
            };
        }
        catch (Exception)
        {
            return null;
        }
    }

    /// <summary>
    /// cache.clear / data.clear 的 ack 信封 → ClearResult。
    /// cmd 不匹配或形状不符返回 null (不抛)。
    /// </summary>
    public static ClearResult? ParseClearAck(BackendEnvelope env, string cmd)
    {
        if (env.Type != "ack" || env.Cmd != cmd)
        {
            return null;
        }

        try
        {
            long freed = 0;
            if (TryExtra(env, "freed_bytes", out var fEl) && fEl.ValueKind == JsonValueKind.Number)
            {
                freed = fEl.GetInt64();
            }

            return new ClearResult
            {
                Deleted = ExtraStringList(env, "deleted"),
                Failed = ExtraStringList(env, "failed"),
                FreedBytes = freed,
                Note = ExtraString(env, "note"),
            };
        }
        catch (Exception)
        {
            return null;
        }
    }

    /// <summary>downloads.list 的 ack 信封 → DownloadsListResult (dir + items 行)。</summary>
    public static DownloadsListResult? ParseDownloadsListAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "downloads.list")
        {
            return null;
        }

        try
        {
            var items = new List<DownloadItemDto>();
            if (TryExtra(env, "items", out var el) && el.ValueKind == JsonValueKind.Array)
            {
                foreach (var row in el.EnumerateArray())
                {
                    if (row.ValueKind == JsonValueKind.Object)
                    {
                        items.Add(row.Deserialize<DownloadItemDto>(Opts)
                                  ?? throw new JsonException("items 行反序列化失败"));
                    }
                }
            }

            return new DownloadsListResult { Dir = ExtraString(env, "dir"), Items = items };
        }
        catch (Exception)
        {
            return null;
        }
    }

    // -------- ack 数据读取 (任务化 / 校验审查, v1.42) --------

    /// <summary>
    /// download / review 受理 ack (cmd="task", id/kind/title, id 在扩展字段) → 任务四元组。
    /// 非该形态返回 null (不抛)。旧后端 download 的 ack 无 cmd="task", 不会误入。
    /// v1.45.0: 带 batch_id (下载批次, 一次 download 拆出的 N 个任务共用)。
    /// </summary>
    public static (int Id, string Kind, string Title, int? BatchId)? ParseTaskAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "task")
        {
            return null;
        }

        var id = env.TaskId
                 ?? (env.Extra is not null
                     && env.Extra.TryGetValue("id", out var idEl)
                     && idEl.ValueKind == JsonValueKind.Number
                     ? idEl.GetInt32()
                     : null);
        if (id is not int tid)
        {
            return null;
        }

        return (tid, env.Kind ?? "", ExtraString(env, "title") ?? "",
                ExtraInt(env, "batch_id"));
    }

    /// <summary>downloads.notes 的 ack → (path, 旁注原文 JSON)。非该形态返回 null。</summary>
    public static (string Path, JsonElement Notes)? ParseDownloadsNotesAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "downloads.notes")
        {
            return null;
        }

        if (!TryExtra(env, "notes", out var el) || el.ValueKind != JsonValueKind.Object)
        {
            return null;
        }

        return (ExtraString(env, "path") ?? "", el);
    }

    /// <summary>tasks.list 的 ack 信封 → TasksListResult (items 数组行)。</summary>
    public static TasksListResult? ParseTasksListAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "tasks.list")
        {
            return null;
        }

        try
        {
            var items = new List<TaskItemDto>();
            if (TryExtra(env, "items", out var el) && el.ValueKind == JsonValueKind.Array)
            {
                foreach (var row in el.EnumerateArray())
                {
                    if (row.ValueKind == JsonValueKind.Object)
                    {
                        items.Add(row.Deserialize<TaskItemDto>(Opts)
                                  ?? throw new JsonException("items 行反序列化失败"));
                    }
                }
            }

            return new TasksListResult { Items = items };
        }
        catch (Exception)
        {
            return null;
        }
    }

    /// <summary>ai.config 的 ack 信封 → AiConfigResult (读取/保存/测试三形态)。
    /// 注意 url 是信封已声明字段 (auth.fetch 共用), 不落 Extra, 要从 env.Url 取。</summary>
    public static AiConfigResult? ParseAiConfigAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "ai.config")
        {
            return null;
        }

        return new AiConfigResult
        {
            Provider = ExtraString(env, "provider") ?? "",
            Url = env.Url ?? ExtraString(env, "url") ?? "",
            Model = ExtraString(env, "model") ?? "",
            HasKey = ExtraBool(env, "has_key"),
            AllowPrivate = ExtraBool(env, "allow_private"),
            Saved = ExtraBool(env, "saved"),
            Tested = ExtraBool(env, "tested"),
            Ok = ExtraBool(env, "ok"),
            Note = ExtraString(env, "note") ?? "",
        };
    }

    /// <summary>reports.get 的 ack 信封 → ReportDto (report 本体落在 Extra)。</summary>
    public static ReportDto? ParseReportAck(BackendEnvelope env)
    {
        if (env.Type != "ack" || env.Cmd != "reports.get")
        {
            return null;
        }

        try
        {
            return TryExtra(env, "report", out var el) && el.ValueKind == JsonValueKind.Object
                ? el.Deserialize<ReportDto>(Opts)
                : null;
        }
        catch (Exception)
        {
            return null;
        }
    }

    private static DataDirPaths ReadPaths(BackendEnvelope env) => new()
    {
        DataDir = env.DataDir ?? "",
        SourceDir = env.SourceDir ?? "",
        DefaultSource = ExtraString(env, "default_source"),
        DefaultOut = env.DefaultOut ?? "",
        StateFile = ExtraString(env, "state_file"),
        AuthProfileDir = ExtraString(env, "auth_profile_dir"),
    };

    private static bool TryExtra(BackendEnvelope env, string key, out JsonElement el)
    {
        if (env.Extra is not null)
        {
            return env.Extra.TryGetValue(key, out el);
        }

        el = default;
        return false;
    }

    private static string ExtraString(BackendEnvelope env, string key)
        => TryExtra(env, key, out var el) && el.ValueKind == JsonValueKind.String
            ? (el.GetString() ?? "")
            : "";

    private static bool ExtraBool(BackendEnvelope env, string key, bool fallback = false)
        => TryExtra(env, key, out var el)
            ? el.ValueKind == JsonValueKind.True
            : fallback;

    /// <summary>ack 顶层扩展字段里的整数; 缺失/非数字回 null。</summary>
    private static int? ExtraInt(BackendEnvelope env, string key)
        => TryExtra(env, key, out var el) && el.ValueKind == JsonValueKind.Number
            ? el.GetInt32()
            : null;

    private static IReadOnlyList<string> ExtraStringList(BackendEnvelope env, string key)
    {
        var list = new List<string>();
        if (TryExtra(env, key, out var el) && el.ValueKind == JsonValueKind.Array)
        {
            foreach (var s in el.EnumerateArray())
            {
                if (s.ValueKind == JsonValueKind.String)
                {
                    list.Add(s.GetString() ?? "");
                }
            }
        }

        return list;
    }

    // -------- 数组元素读取助手 (payload 是元组 → JSON 数组) --------

    private static T Deserialize<T>(JsonElement e)
        => e.Deserialize<T>(Opts) ?? throw new JsonException($"无法反序列化为 {typeof(T).Name}");

    private static string AtString(JsonElement arr, int i)
        => arr[i].ValueKind == JsonValueKind.String ? (arr[i].GetString() ?? "") : arr[i].ToString();

    private static int AtInt(JsonElement arr, int i)
        => arr[i].ValueKind == JsonValueKind.Number ? arr[i].GetInt32() : 0;

    private static double AtDouble(JsonElement arr, int i)
        => arr[i].ValueKind == JsonValueKind.Number ? arr[i].GetDouble() : 0d;

    private static bool AtBool(JsonElement arr, int i)
        => arr[i].ValueKind == JsonValueKind.True;

    private static IReadOnlyList<DownloadOkItemDto> ParseOkList(JsonElement arr)
    {
        var list = new List<DownloadOkItemDto>();
        if (arr.ValueKind != JsonValueKind.Array)
        {
            return list;
        }

        foreach (var pair in arr.EnumerateArray())
        {
            list.Add(new DownloadOkItemDto(
                Deserialize<BookSummaryDto>(pair[0]),
                AtString(pair, 1)));
        }

        return list;
    }

    private static IReadOnlyList<DownloadFailItemDto> ParseFailList(JsonElement arr)
    {
        var list = new List<DownloadFailItemDto>();
        if (arr.ValueKind != JsonValueKind.Array)
        {
            return list;
        }

        foreach (var row in arr.EnumerateArray())
        {
            list.Add(new DownloadFailItemDto(
                AtInt(row, 0), AtString(row, 1), AtString(row, 2), AtString(row, 3)));
        }

        return list;
    }
}
