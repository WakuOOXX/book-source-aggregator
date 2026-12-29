using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using NovelDownloader.Models;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;

namespace NovelDownloader.ViewModels;

/// <summary>
/// 搜索页 VM (§4.2 事件映射的落点)。
///
/// 纯逻辑, 不引用任何 WinUI 类型 —— 事件由 EventRouter 在 UI 线程上调用
/// <see cref="ApplyEvent"/> / <see cref="ApplyHello"/>, 因此这里可以脱离 UI 线程单测
/// (tests/NovelDownloader.Tests 用 EventRouter.RouteLine 喂 JSONL 行断言状态机)。
///
/// 映射:
///   log   → Logs (带上限)         sprog → SearchProgress
///   hit   → Hits (逐条 Add)       sres  → 结算 IsSearching=false + 计数徽标
/// </summary>
public sealed class MainViewModel : ObservableObject
{
    /// <summary>日志上限 (防长跑内存膨胀; 旧版 tk.Text 无上限是已知短板)。</summary>
    public const int LogCapacity = 500;

    /// <summary>
    /// 相关度重排的命中数上限 (v1.45.0)。超过即跳过重排: 整表 Clear + 重建在
    /// 几千条下会让 UI 假死, 此时保住可用性比排序完整性重要。
    /// </summary>
    public const int ReorderThreshold = 5000;

    private readonly List<string> _log = new();

    private string _keyword = string.Empty;
    private string _searchProgress = "就绪";
    private string _backendStatus = "后端未连接";
    private string _domain = "自动";
    private string _sourceGroup = "全部";
    private int _hitCount;
    private int _engineHitCount;
    private int _selectedCount;
    private int _sourceCount;
    private bool _isSearching;
    private bool _fuzzy = true;
    private bool _relatedOnly = true;
    private bool _deepOnly;
    private readonly SettingsStore? _settings;

    /// <summary>settings 非空时, 搜索/下载选项的勾选状态跨启动记忆 (settings.json)。</summary>
    public MainViewModel(SettingsStore? settings = null)
    {
        _settings = settings;
        if (settings is null)
        {
            return;
        }
        _fuzzy = settings.GetOption(SettingsStore.OptFuzzy, true);
        _relatedOnly = settings.GetOption(SettingsStore.OptRel, true);
        _deepOnly = settings.GetOption(SettingsStore.OptDeepOnly, false);
        _domain = settings.GetOption(SettingsStore.OptDomain, "自动");
        _exportFormat = settings.GetOption(SettingsStore.OptFormat, "TXT");
        _downloadMode = settings.GetOption(SettingsStore.OptMode, "万里挑一");
    }

    // 下载状态
    // 一个搜索会话拥有一个下载批次；后台事件始终按批次投递。
    internal sealed class DownloadState
    {
        public int? TaskId;
        public int? BatchId;
        public bool Running;
        public bool Stopping;
        public int Count;
        public int Index;
        public string Status = "";
        public double Percent;
        public bool Indeterminate = true;
        public readonly Dictionary<int, double> Fractions = new();
        public ObservableCollection<DownloadQueueItem> Queue { get; } = new();
    }

    private readonly DownloadState _standalone = new();
    private DownloadState Download => _currentSession?.Download ?? _standalone;
    private readonly Dictionary<int, DownloadState> _pendingDownloads = new();
    private readonly Dictionary<int, DownloadState> _batches = new();
    private int _nextRequestId;

    private void RefreshDownload()
    {
        OnPropertyChanged(nameof(DownloadButtonText));
        OnPropertyChanged(nameof(CanDownload));
        OnPropertyChanged(nameof(IsDownloading));
        OnPropertyChanged(nameof(IsDownloadStopping));
        OnPropertyChanged(nameof(DownloadStatus));
        OnPropertyChanged(nameof(DownloadProgress));
        OnPropertyChanged(nameof(IsDownloadIndeterminate));
        OnPropertyChanged(nameof(DownloadQueue));
    }

    private string _downloadMode = "万里挑一";
    private string _exportFormat = "TXT";
    private string _outDir = "";
    // v1.43: 同书分组游标移入 SearchSession (多会话并发各自维护)。

    /// <summary>
    /// 一次搜索会话 (v1.43): 一次「搜索」点击 = 一个会话, 绑定后端任务 id。
    /// 分组注记游标 (_lastHitName/_groupIndex/_currentGroupAlt) 挂会话上,
    /// 多会话并发流式上屏互不串扰。
    /// </summary>
    public sealed class SearchSession
    {
        internal DownloadState Download { get; } = new();
        public int TaskId { get; set; } = -1;
        public string Keyword { get; }
        public RangeObservableCollection<HitItem> Hits { get; } = new();
        public string State { get; set; } = "搜索中";
        public string LastProgress { get; set; } = "";
        internal List<HitItem> DeferredHits { get; } = new();
        internal int EngineHitCount;
        internal string? DeferredProgress;
        internal SearchResultEvent? DeferredResult;
        internal bool CanStop => State is "搜索中" or "已暂停";

        // 相邻同名分组游标 (AddHitCore 用)
        public int ExactCount;
        public string? LastHitName;
        public int GroupIndex = -1;
        public bool CurrentGroupAlt;

        public SearchSession(string keyword) { Keyword = keyword; }

        public string Badge => $"会话 #{TaskId}「{Keyword}」· {State}";
    }

    private readonly Dictionary<int, SearchSession> _sessions = new();
    private SearchSession? _currentSession;
    private readonly RangeObservableCollection<HitItem> _noHits = new();

    // 无会话 fallback 的分组游标 (旧测试直调 AddHit 时用)。
    private string? _fallbackLastHitName;
    private int _fallbackGroupIndex = -1;
    private bool _fallbackCurrentGroupAlt;

    /// <summary>会话集合 (进程徽标/会话切换 UI 用)。</summary>
    public IReadOnlyCollection<SearchSession> Sessions => _sessions.Values;

    /// <summary>当前查看的会话 (切换时 OnPropertyChanged(Hits) 换视图引用)。</summary>
    public SearchSession? CurrentSession
    {
        get => _currentSession;
        private set
        {
            if (_currentSession == value)
            {
                return;
            }

            _currentSession = value;
            RefreshDownload();
            OnPropertyChanged(nameof(Hits));
            OnPropertyChanged(nameof(SessionBadge));
            OnPropertyChanged(nameof(HasCurrentSession));
            OnPropertyChanged(nameof(HasCurrentSearch));
        }
    }

    /// <summary>当前视图是否挂着会话 (无会话时结果区为空)。</summary>
    public bool HasCurrentSession => _currentSession is not null;

    /// <summary>结果区绑定: 当前会话的命中集合 (无会话 = 空集合)。</summary>
    public ObservableCollection<HitItem> Hits => _currentSession?.Hits ?? _noHits;

    /// <summary>会话徽标文案 (demo 同款: 会话 #N「关键词」· 状态)。</summary>
    public string SessionBadge => _currentSession?.Badge ?? "尚无搜索会话";

    /// <summary>按任务 id 取会话 (无则 null)。</summary>
    public SearchSession? SessionOf(int taskId)
        => _sessions.TryGetValue(taskId, out var s) ? s : null;

    /// <summary>进程页「返回搜索页」: 切回该会话视图并恢复关键词。</summary>
    public void SwitchSession(int taskId)
    {
        if (_sessions.TryGetValue(taskId, out var s))
        {
            CurrentSession = s;
            Keyword = s.Keyword;
            HitCount = s.Hits.Count;
            SearchProgress = s.LastProgress;
            EngineHitCount = s.EngineHitCount;
            RefreshSearchingFlag();
            OnPropertyChanged(nameof(HasCurrentSearch));
            OnPropertyChanged(nameof(HasCurrentSession));
        }
    }

    /// <summary>运行日志行 (log 事件 / 后端诊断)。</summary>
    public ObservableCollection<string> LogBuffer { get; } = new();

    /// <summary>下载队列: 下载中/完成/失败的书目列表 (M2)。</summary>
    public ObservableCollection<DownloadQueueItem> DownloadQueue => Download.Queue;

    /// <summary>搜索域下拉数据源。</summary>
    public IReadOnlyList<string> Domains { get; } = new[] { "自动", "书名", "作者", "分类" };

    // ------------------------------------------------------------- 可绑定态 --

    public string Keyword
    {
        get => _keyword;
        set => SetProperty(ref _keyword, value);
    }

    /// <summary>搜索进度文字 (sprog)。</summary>
    public string SearchProgress
    {
        get => _searchProgress;
        set
        {
            if (SetProperty(ref _searchProgress, value))
            {
                TraceLog.Write("sprog: " + value);
            }
        }
    }

    /// <summary>后端连接摘要 (hello)。</summary>
    public string BackendStatus
    {
        get => _backendStatus;
        set => SetProperty(ref _backendStatus, value);
    }

    /// <summary>搜索域: 自动 / 书名 / 作者 / 分类。</summary>
    public string Domain
    {
        get => _domain;
        set { if (SetProperty(ref _domain, value)) _settings?.SetOption(SettingsStore.OptDomain, value); }
    }

    /// <summary>书源分组候选: 「全部」+ 后端 hello/sources.list 回传的分组名。</summary>
    public IReadOnlyList<string> SourceGroups { get; private set; } = new[] { "全部" };

    /// <summary>书源分组: 全部或书源包内分组名, 服务端按 bookSourceGroup 过滤工作源。</summary>
    public string SourceGroup
    {
        get => _sourceGroup;
        set => SetProperty(ref _sourceGroup,
                           string.IsNullOrWhiteSpace(value) ? "全部" : value);
    }

    /// <summary>hello 到达后灌分组列表; 当前选中分组失效时回退「全部」。</summary>
    public void ApplyGroups(IReadOnlyList<string>? groups)
    {
        var list = new List<string> { "全部" };
        if (groups is { Count: > 0 })
        {
            list.AddRange(groups);
        }

        SourceGroups = list;
        OnPropertyChanged(nameof(SourceGroups));
        if (!list.Contains(SourceGroup))
        {
            SourceGroup = "全部";
        }
    }

    /// <summary>界面上实际收到的命中卡片数 (与 sres 的引擎全量口径可能不同)。</summary>
    public int HitCount
    {
        get => _hitCount;
        private set
        {
            if (SetProperty(ref _hitCount, value))
            {
                OnPropertyChanged(nameof(HitBadgeText));
            }
        }
    }

    /// <summary>sres 报告的引擎全量命中数 (含被「只看相关」过滤掉的)。</summary>
    public int EngineHitCount
    {
        get => _engineHitCount;
        private set => SetProperty(ref _engineHitCount, value);
    }

    public int SelectedCount
    {
        get => _selectedCount;
        set
        {
            if (SetProperty(ref _selectedCount, value))
            {
                OnPropertyChanged(nameof(SelectedBadgeText));
                OnPropertyChanged(nameof(DownloadButtonText));
                OnPropertyChanged(nameof(CanDownload));
            }
        }
    }

    /// <summary>hello 里的工作源数。</summary>
    public int SourceCount
    {
        get => _sourceCount;
        private set => SetProperty(ref _sourceCount, value);
    }

    public bool IsSearching
    {
        get => _isSearching;
        private set
        {
            if (SetProperty(ref _isSearching, value))
            {
                OnPropertyChanged(nameof(SearchButtonText));
                OnPropertyChanged(nameof(IsIdle));
                OnPropertyChanged(nameof(ShowEmptyHint));
            }
        }
    }

    /// <summary>空闲态 (与 <see cref="IsSearching"/> 互补, 供 XAML 简化显隐)。</summary>
    public bool IsIdle => !_isSearching;

    /// <summary>是否显示"还没有结果"占位: 仅空闲且当前无命中时显示 (避免浮在结果之上)。</summary>
    public bool ShowEmptyHint => !_isSearching && Hits.Count == 0;

    /// <summary>模糊搜索 (默认开)。</summary>
    public bool Fuzzy
    {
        get => _fuzzy;
        set { if (SetProperty(ref _fuzzy, value)) _settings?.SetOption(SettingsStore.OptFuzzy, value); }
    }

    /// <summary>只看相关结果 (默认开)。</summary>
    public bool RelatedOnly
    {
        get => _relatedOnly;
        set { if (SetProperty(ref _relatedOnly, value)) _settings?.SetOption(SettingsStore.OptRel, value); }
    }

    /// <summary>只搜试搜通过源 (默认关)。</summary>
    public bool DeepOnly
    {
        get => _deepOnly;
        set { if (SetProperty(ref _deepOnly, value)) _settings?.SetOption(SettingsStore.OptDeepOnly, value); }
    }

    // ------------------------------------------------------------- 下载属性 (M2) --

    /// <summary>是否正在下载中。</summary>
    public bool IsDownloading => Download.Running;

    /// <summary>下载按钮文案: 下载中变「停止下载」。</summary>
    public string DownloadButtonText
    {
        get
        {
            if (Download.Stopping)
            {
                return "停止中…";
            }

            if (Download.Running)
            {
                return $"停止下载（{Download.Index + 1}/{Download.Count}）";
            }

            return $"下载选中（{_selectedCount}）";
        }
    }

    /// <summary>当前下载进度: 已完成章数/总章数。</summary>
    public string DownloadStatus => Download.Status;
    public double DownloadProgress => Download.Percent;
    public bool IsDownloadIndeterminate => Download.Indeterminate;

    /// <summary>
    /// 整轮下载结束 (含取消), 参数 (成功本数, 失败本数)。
    /// 供页面层做完成反馈动画; VM 保持不引用 WinUI 类型。
    /// </summary>
    public event Action<int, int>? DownloadFinished;

    /// <summary>导出格式: 自动 (书源能力检测, EPUB 优先降级 TXT) / EPUB / TXT。</summary>
    public string ExportFormat
    {
        get => _exportFormat is "epub" or "EPUB" ? "EPUB" : "TXT";
        set { if (SetProperty(ref _exportFormat, (value ?? "TXT").ToLowerInvariant() == "epub" ? "EPUB" : "TXT")) _settings?.SetOption(SettingsStore.OptFormat, _exportFormat); }
    }

    /// <summary>下载模式: 万里挑一 (换源试下, 一本成功即停) 或 全部下载 (每本选中各存一个文件)。</summary>
    public string DownloadMode
    {
        get => _downloadMode;
        set { if (SetProperty(ref _downloadMode, value)) _settings?.SetOption(SettingsStore.OptMode, value); }
    }

    /// <summary>下载输出目录 (hello ack 的 default_out 灌入; 下载命令用它)。</summary>
    public string OutDir
    {
        get => _outDir;
        private set => SetProperty(ref _outDir, value);
    }

    /// <summary>搜索并发档位覆盖 (null = 后端默认; 设置页配置)。</summary>
    public int? SearchWorkers => _settings?.GetOption<int?>(SettingsStore.OptSearchWorkers, null);

    /// <summary>下载并发档位覆盖 (null = 后端默认 10; 设置页配置)。</summary>
    public int? DownloadWorkers => _settings?.GetOption<int?>(SettingsStore.OptDownloadWorkers, null);

    // ------------------------------------------------------------- 计算属性 --

    /// <summary>搜索按钮文案: 搜索中变「停止」。</summary>
    /// <summary>v1.43: 搜索按钮恒「搜索」—— 搜索中再点一次即发起新会话 (多会话)。</summary>
    public string SearchButtonText => "搜索";

    public string HitBadgeText => $"命中 {_hitCount} 本";

    public string SelectedBadgeText => $"已选 {_selectedCount} 本";

    public bool CanDownload => Download.Running ? !Download.Stopping : _selectedCount > 0;

    // --------------------------------------------------------------- 事件入口 --

    /// <summary>分发一条 core 事件 (在 UI 线程调用)。M1 搜索 + M2 下载。</summary>
    public void ApplyEvent(BackendEvent ev)
    {
        switch (ev)
        {
            case LogEvent log:
                AppendLog(log.Message);
                break;

            case SearchProgressEvent prog:
                ApplySearchProgress(prog.Text, prog.TaskId);
                break;

            case HitEvent hit:
                AddHit(HitItem.FromDto(hit.Hit), hit.TaskId);
                break;

            case SearchResultEvent sres:
                FinishSearch(sres);
                break;

            case DownloadBookEvent or DownloadProgressEvent or DownloadOneEvent
                or DownloadDoneEvent or DownloadCancelEvent or DownloadErrorEvent:
                if (ev.BatchId is int id)
                {
                    if (_batches.TryGetValue(id, out var batch))
                    {
                        ApplyDownloadEvent(batch, ev);
                    }
                }
                else
                {
                    ApplyDownloadEvent(Download, ev);
                }
                break;

            // vfile/vprog/vfile_done/vdeep/vdone: M1 不接, 由 EventParsed 出口旁路。
            default:
                break;
        }
    }

    /// <summary>hello 到达: 记录后端版本 / 源统计 / 下载目录 / 书源分组。</summary>
    public void ApplyHello(BackendHello hello)
    {
        SourceCount = hello.Sources;
        BackendStatus = hello.Summary;
        OutDir = hello.DefaultOut;
        ApplyGroups(hello.Groups);
        AppendLog("· " + hello.Summary);
    }

    /// <summary>数据目录迁移后刷新下载目录 (data.setdir ack)。</summary>
    public void ApplyPaths(DataDirPaths paths)
    {
        if (!string.IsNullOrEmpty(paths.DefaultOut))
        {
            OutDir = paths.DefaultOut;
        }
    }

    /// <summary>
    /// 开始搜索 (v1.43 多会话): 创建会话占位 (taskId 由 task ack 回填),
    /// 立即切换为当前视图。旧会话不受影响, 继续在进程页跑。
    /// </summary>
    public void BeginSearch(string keyword)
    {
        Keyword = keyword;
        EngineHitCount = 0;
        SelectedCount = 0;
        SearchProgress = $"搜索中… ({_domain})";

        var session = new SearchSession(keyword) { LastProgress = SearchProgress };
        _pendingSessions.Enqueue(session);
        CurrentSession = session;
        HitCount = 0;                       // 新会话空视图
        OnPropertyChanged(nameof(Hits));
        OnPropertyChanged(nameof(SessionBadge));
        AppendLog($"[开始] 搜索「{keyword}」· 分组 {SourceGroup} · 域 {_domain} · 模糊 {(Fuzzy ? "开" : "关")}"
                  + $" · 只看相关 {(RelatedOnly ? "开" : "关")}"
                  + $" · 只搜试搜通过源 {(DeepOnly ? "开" : "关")}");
        IsSearching = true;
    }

    private readonly Queue<SearchSession> _pendingSessions = new();

    /// <summary>
    /// task ack (kind=search) 到达: 从待绑定队列取最早未绑定的会话回填任务 id。
    /// stdin 命令顺序 = ack 顺序, 按序配对是准确的。
    /// </summary>
    public void OnSearchTaskAccepted(int taskId, string title)
    {
        var pending = _pendingSessions.Count > 0 ? _pendingSessions.Dequeue() : null;
        if (pending is null)
        {
            // 前端重启等场景: 直接按标题建会话兜底。
            pending = new SearchSession(title.StartsWith("搜索 ", StringComparison.Ordinal)
                ? title["搜索 ".Length..]
                : title);
        }

        pending.TaskId = taskId;
        _sessions[taskId] = pending;
        if (_currentSession == pending)
        {
            OnPropertyChanged(nameof(SessionBadge));
            OnPropertyChanged(nameof(HasCurrentSearch));
        }
    }

    /// <summary>是否存在仍在运行的搜索会话 (任一)。</summary>
    private void RefreshSearchingFlag()
    {
        IsSearching = _sessions.Values.Any(s => s.State == "搜索中");
    }

    /// <summary>停止当前正在查看的会话 (页面调用, 发 task.stop)。</summary>
    public int? CurrentSearchTaskId => _currentSession is { TaskId: > 0, CanStop: true }
        ? _currentSession.TaskId
        : null;

    /// <summary>「停止本次搜索」按钮可用 = 当前会话在跑。</summary>
    public bool HasCurrentSearch => CurrentSearchTaskId is not null;

    public void SetSearchPaused(int id, bool paused)
    {
        if (SessionOf(id) is not { CanStop: true } session) return;
        session.State = paused ? "已暂停" : "搜索中";
        if (!paused)
        {
            AddHitsRange(session.DeferredHits, id);
            session.DeferredHits.Clear();
            if (session.DeferredProgress is { } progress) ApplySearchProgress(progress, id);
            session.DeferredProgress = null;
            var result = session.DeferredResult;
            session.DeferredResult = null;
            if (result is not null) FinishSearch(result);
        }
        RefreshSearchingFlag();
        if (session == _currentSession) OnPropertyChanged(nameof(SessionBadge));
    }

    public void StopSearch(int id)
    {
        if (SessionOf(id) is not { CanStop: true } session) return;
        session.DeferredHits.Clear();
        session.DeferredProgress = null;
        session.DeferredResult = null;
        FinishSearch(new SearchResultEvent(session.Hits.Count, Fuzzy, Array.Empty<IReadOnlyList<string>>())
            { TaskId = id, Stopped = true });
    }

    /// <summary>sres 结算: 会话标已完成; 当前视图同步进度与相关度重排。</summary>
    public void FinishSearch(SearchResultEvent sres)
    {
        var session = ev_session(sres);
        if (session is { CanStop: false }) return;
        if (session is { State: "已暂停" } && !sres.Stopped)
        {
            session.DeferredResult = sres;
            return;
        }
        // v1.43: 无会话 (旧后端/旧测试直调) 时以 _noHits 为视图, 行为与旧单会话一致。
        var hits = session?.Hits ?? _noHits;
        var isCurrent = session is null || _currentSession == session;

        TraceLog.Write($"sres: task={session?.TaskId} ui={hits.Count} engine={sres.HitCount} fuzzy={sres.Fuzzy}");
        if (session is not null)
        {
            session.State = sres.Stopped ? "已取消" : "已完成";
            session.EngineHitCount = sres.Stopped ? hits.Count : sres.HitCount;
            session.LastProgress = sres.Stopped ? $"已取消 · 保留 {hits.Count} 本 · {session.LastProgress}" : $"搜索结束: 命中 {hits.Count} 本{(sres.Fuzzy ? "(模糊)" : "")}";
        }

        if (isCurrent) EngineHitCount = session?.EngineHitCount ?? sres.HitCount;
        if (isCurrent)
        {
            HitCount = hits.Count;
            IsSearching = false;
            var suffix = sres.Fuzzy ? "(模糊)" : "(精确)";
            var extra = sres.HitCount != hits.Count
                ? $" · 引擎全量 {sres.HitCount} 本"
                : "";
            SearchProgress = $"搜索结束: 命中 {hits.Count} 本{suffix}{extra}";
            if (sres.Stopped) SearchProgress = session?.LastProgress ?? "已取消";
            AppendLog("[完成] " + SearchProgress);
        }

        if (!sres.Stopped) ReorderHitsByRelevance(sres.Order, session);
        RefreshSearchingFlag();
        if (_currentSession == session)
        {
            OnPropertyChanged(nameof(SessionBadge));
            OnPropertyChanged(nameof(HasCurrentSearch));
        }
    }

    /// <summary>事件 → 所属会话 (task_id 归属; 缺失时视为当前会话, 兼容旧后端)。</summary>
    private SearchSession? ev_session(BackendEvent ev)
    {
        if (ev.TaskId is int id && _sessions.TryGetValue(id, out var s))
        {
            return s;
        }

        return _currentSession;
    }

    /// <summary>v1.43: 搜索进度归所属会话; 无会话 (兼容旧后端/旧测试) 直接更新进度行。</summary>
    public void ApplySearchProgress(string text, int? taskId)
    {
        var session = taskId is { } id && _sessions.TryGetValue(id, out var s)
            ? s
            : _currentSession;
        if (session is null)
        {
            SearchProgress = text;
            return;
        }

        if (!session.CanStop) return;
        if (session.State == "已暂停")
        {
            session.DeferredProgress = text;
            return;
        }
        session.LastProgress = text;
        if (_currentSession == session)
        {
            SearchProgress = text;
        }
    }

    /// <summary>
    /// 按后端 merge_hits 口径的键序列重排结果表 (v1.39): 组间按组内最高相关度、
    /// 同书相邻、组内按字段完整度 —— 打分与 CLI 收尾同源, 不在前端复刻。
    /// 流式上屏期间保持到达序, 搜索结算时一次性重建 (无入场动画, 单次布局)。
    /// order 为空 (旧后端/解析失败) 时保持到达序。重建会清空当前选中。
    /// </summary>
    public void ReorderHitsByRelevance(IReadOnlyList<IReadOnlyList<string>> order)
        => ReorderHitsByRelevance(order, _currentSession);

    /// <summary>
    /// 会话级重排 (v1.43): 相同算法, 分组游标挂会话。
    ///
    /// v1.45.0: 命中数超过 <see cref="ReorderThreshold"/> 时**跳过重排** ——
    /// 整表 Clear + 重建在几千条下必卡死 UI, 保命优先于排序完整性。
    /// </summary>
    public void ReorderHitsByRelevance(
        IReadOnlyList<IReadOnlyList<string>> order, SearchSession? session)
    {
        var hits = session?.Hits ?? _noHits;    // 无会话 = 兜底集合
        if (order.Count == 0 || hits.Count == 0)
        {
            return;
        }

        if (hits.Count > ReorderThreshold)
        {
            TraceLog.Write($"reorder: skipped n={hits.Count} (> {ReorderThreshold})");
            AppendLog($"[提示] 命中 {hits.Count} 本超过 {ReorderThreshold}, 保持到达序"
                      + "(跳过相关度重排以免界面卡死)。");
            return;
        }

        var map = new Dictionary<string, HitItem>(hits.Count);
        foreach (var h in hits)
        {
            map[$"{h.BookUrl}\n{h.SourceName}"] = h;
        }

        var reordered = new List<HitItem>(hits.Count);
        var taken = new HashSet<HitItem>();
        foreach (var key in order)
        {
            if (map.TryGetValue($"{key[0]}\n{key[1]}", out var item)
                && item is not null && taken.Add(item))
            {
                reordered.Add(item);
            }
        }

        foreach (var h in hits)                     // 键序列之外的按原顺序补尾
        {
            if (taken.Add(h))
            {
                reordered.Add(h);
            }
        }

        if (session is { ExactCount: > 0 })
            reordered = reordered.OrderByDescending(hit => ExactTitle(hit, session)).ToList();

        if (reordered.Count == hits.Count
            && reordered.Zip(hits, (a, b) => ReferenceEquals(a, b)).All(x => x))
        {
            return;                                 // 顺序未变, 不重建
        }

        // 整表重建走 Reset (本来就该重建: 顺序已变, 且原实现就是 Clear + 逐条 Add)。
        if (session is not null)
        {
            session.LastHitName = null;
            session.GroupIndex = -1;
            session.CurrentGroupAlt = false;
        }
        else
        {
            _fallbackLastHitName = null;
            _fallbackGroupIndex = -1;
            _fallbackCurrentGroupAlt = false;
        }
        foreach (var item in reordered)
        {
            MarkGrouping(item, session);             // 重算同书分组注记 (相邻同名)
        }

        if (hits is RangeObservableCollection<HitItem> range)
        {
            range.ResetRange(reordered);
        }
        else
        {
            hits.Clear();
            foreach (var item in reordered)
            {
                hits.Add(item);
            }
        }

        if (session is null || _currentSession == session)
        {
            HitCount = hits.Count;
        }
        OnPropertyChanged(nameof(ShowEmptyHint));
        TraceLog.Write($"reorder: n={reordered.Count}");
    }

    /// <summary>搜索被后端拒绝 (busy) 或协议错误时回到空闲态。</summary>
    public void AbortSearch(string reason)
    {
        SearchProgress = reason;
        AppendLog("[失败] " + reason);
        if (_pendingSessions.Count > 0)
        {
            var dropped = _pendingSessions.Dequeue();
            dropped.State = "已停止";
        }

        RefreshSearchingFlag();
    }

    /// <summary>清空结果 (保留日志)。</summary>
    public void ClearHits()
    {
        Hits.Clear();
        HitCount = 0;
        if (_currentSession is not null)
        {
            _currentSession.ExactCount = 0;
            _currentSession.LastHitName = null;
            _currentSession.GroupIndex = -1;
            _currentSession.CurrentGroupAlt = false;
        }
        else
        {
            _fallbackLastHitName = null;
            _fallbackGroupIndex = -1;
            _fallbackCurrentGroupAlt = false;
        }

        OnPropertyChanged(nameof(ShowEmptyHint));
    }

    /// <summary>命中逐条上屏 (含同书相邻分组注记)。v1.43: 归当前会话。</summary>
    public void AddHit(HitItem item)
    {
        AddHit(item, _currentSession?.TaskId);
    }

    /// <summary>批量命中上屏 (UiThrottle 排空路径)。v1.43: 归所属会话。</summary>
    public void AddHitsRange(IReadOnlyList<HitItem> items)
    {
        AddHitsRange(items, null);
    }

    /// <summary>
    /// 会话归属版 (EventRouter 按 task_id 分段调用; null = 当前会话)。
    ///
    /// v1.45.0: 先在纯数据层算完分组游标, 再**一次性**入集 —— 逐条 Add 在
    /// 384 并发洪峰下每条都发 CollectionChanged, UI 线程被逐条布局占满。
    /// </summary>
    public void AddHitsRange(IReadOnlyList<HitItem> items, int? taskId)
    {
        if (items.Count == 0)
        {
            return;
        }

        TraceLog.Write($"AddHitsRange n={items.Count} task={taskId}");
        var session = taskId is { } id && _sessions.TryGetValue(id, out var s)
            ? s
            : _currentSession;
        if (session is null)
        {
            foreach (var item in items)
            {
                MarkGrouping(item, null);
            }

            _noHits.AddRange(items);
            HitCount = _noHits.Count;
            OnPropertyChanged(nameof(ShowEmptyHint));
            return;
        }

        if (!session.CanStop) return;
        if (session.State == "已暂停")
        {
            session.DeferredHits.AddRange(items);
            return;
        }

        // 精确书名先到达的结果保持原序，后到达的同名书紧随其后。
        var tail = new List<HitItem>();
        foreach (var hit in items)
        {
            if (ExactTitle(hit, session))
            {
                hit.IsGroupContinuation = session.ExactCount > 0;
                hit.IsAltGroup = false;
                session.Hits.Insert(session.ExactCount++, hit);
            }
            else
            {
                MarkGrouping(hit, session);
                tail.Add(hit);
            }
        }
        session.Hits.AddRange(tail);
        if (_currentSession == session)
        {
            HitCount = session.Hits.Count;
            OnPropertyChanged(nameof(ShowEmptyHint));
        }
    }

    /// <summary>命中逐条上屏 (含同书相邻分组注记)。v1.43: 归所属会话。</summary>
    public void AddHit(HitItem item, int? taskId)
    {
        var session = taskId is { } id && _sessions.TryGetValue(id, out var s)
            ? s
            : _currentSession;
        if (session is null)
        {
            AddHitCore(item, null);         // 无会话 (旧测试直调): 进兜底集合
            HitCount = _noHits.Count;
            OnPropertyChanged(nameof(ShowEmptyHint));
            return;
        }

        if (!session.CanStop) return;
        if (session.State == "已暂停")
        {
            session.DeferredHits.Add(item);
            return;
        }
        AddHitCore(item, session);
        if (_currentSession == session)
        {
            HitCount = session.Hits.Count;
            OnPropertyChanged(nameof(ShowEmptyHint));
        }
    }

    /// <summary>
    /// 分组注记 + Hits.Add (不触碰计数, 供单条/批量两条路径复用)。
    ///
    /// 单条路径保留逐条 Add —— MainViewModelTests 断言"3 条命中触发 3 次
    /// CollectionChanged"; 批量路径走 <see cref="MarkGrouping"/> + 一次性入集。
    /// </summary>
    private static bool ExactTitle(HitItem hit, SearchSession session) =>
        string.Equals(hit.Name.Trim(), session.Keyword.Trim(), StringComparison.OrdinalIgnoreCase);

    private void AddHitCore(HitItem item, SearchSession? session)
    {
        if (session is not null && ExactTitle(item, session))
        {
            item.IsGroupContinuation = session.ExactCount > 0;
            session.Hits.Insert(session.ExactCount++, item);
            return;
        }
        MarkGrouping(item, session);
        if (session is not null)
        {
            session.Hits.Add(item);
        }
        else
        {
            _noHits.Add(item);      // 无会话 (兼容旧测试直调): 进兜底集合
        }
    }

    /// <summary>只算分组注记并推进游标 (不动集合; 批量路径先算完再一次性入集)。</summary>
    private void MarkGrouping(HitItem item, SearchSession? session)
    {
        string? last;
        int gi;
        bool alt;
        if (session is not null)
        {
            last = session.LastHitName;
            gi = session.GroupIndex;
            alt = session.CurrentGroupAlt;
        }
        else
        {
            // 无会话 fallback (旧测试直调): 游标挂实例字段。
            last = _fallbackLastHitName;
            gi = _fallbackGroupIndex;
            alt = _fallbackCurrentGroupAlt;
        }

        if (item.Name == last && gi >= 0)
        {
            // 同一本书的下一个源: 属当前组, 非首项。
            item.IsGroupContinuation = true;
            item.IsAltGroup = alt;
        }
        else
        {
            gi++;
            item.IsGroupContinuation = false;
            item.IsAltGroup = gi % 2 == 1;
            if (session is not null)
            {
                session.GroupIndex = gi;
                session.LastHitName = item.Name;
                session.CurrentGroupAlt = gi % 2 == 1;
            }
            else
            {
                _fallbackGroupIndex = gi;
                _fallbackLastHitName = item.Name;
                _fallbackCurrentGroupAlt = gi % 2 == 1;
            }
        }
    }

    /// <summary>v1.43: 本地提示转投日志页 (scope=sys, EventRouter 订阅)。</summary>
    public event Action<string>? LocalLogged;

    /// <summary>追加一行日志 (超上限丢最旧)。</summary>
    public void AppendLog(string? message)
    {
        if (string.IsNullOrEmpty(message))
        {
            return;
        }

        // [失败] 行落盘: 下载/搜索失败的原因此前只存在于内存日志面板,
        // 关掉就丢, 排查全靠猜 (novel_ui_trace.log 只记计数不记文案)。
        if (message.StartsWith("[失败]", StringComparison.Ordinal))
        {
            TraceLog.Write("fail: " + message);
        }

        _log.Add(message);
        LogBuffer.Add(message);
        TrimLogs();
        LocalLogged?.Invoke(message);
    }

    /// <summary>批量日志 (UiThrottle 排空路径): 整批入队后一次性修剪到上限。</summary>
    public void AppendLogsRange(IReadOnlyList<string?> messages)
    {
        var added = false;
        foreach (var m in messages)
        {
            if (string.IsNullOrEmpty(m))
            {
                continue;
            }

            _log.Add(m);
            LogBuffer.Add(m);
            added = true;
        }

        if (added)
        {
            TrimLogs();
        }
    }

    private void TrimLogs()
    {
        while (_log.Count > LogCapacity)
        {
            _log.RemoveAt(0);
            LogBuffer.RemoveAt(0);
        }
    }

    /// <summary>VM 层纯函数: 解析一行 JSONL 并分发 (单测复用, 不依赖 UI)。</summary>
    public void ApplyLine(string jsonlLine)
    {
        var env = BackendEventParser.ParseEnvelope(jsonlLine, out var error);
        if (error is not null)
        {
            AppendLog("[失败] " + error);
            return;
        }

        if (env is null)
        {
            return;
        }

        if (env.Type == "hello")
        {
            ApplyHello(env.ToHello());
            return;
        }

        if (!string.IsNullOrEmpty(env.Message) && env.Type == "error")
        {
            AppendLog("[失败] [后端] " + env.Message);
            return;
        }

        var ev = BackendEventParser.ParseEventFromEnvelope(env, out var evError);
        if (evError is not null)
        {
            AppendLog("[失败] " + evError);
            return;
        }

        if (ev is not null)
        {
            ApplyEvent(ev);
        }
    }

    /// <summary>日志快照 (便于断言/导出)。</summary>
    public IReadOnlyList<string> LogSnapshot() => _log.ToArray();

    // ------------------------------------------------------------- 下载方法 (M2) --

    public int? CurrentDownloadTaskId => Download.TaskId;
    public int? CurrentDownloadBatchId => Download.BatchId;
    public bool IsDownloadStopping => Download.Stopping;

    public bool AcceptDownload(int requestId, int batchId)
    {
        if (!_pendingDownloads.Remove(requestId, out var batch)) return false;
        batch.BatchId = batchId;
        _batches[batchId] = batch;
        return batch.Stopping;
    }

    public void RejectDownload(int requestId, string reason)
    {
        if (_pendingDownloads.Remove(requestId, out var batch))
        {
            AbortDownload(batch, reason);
        }
    }

    public void OnDownloadTaskAccepted(int taskId, int? batchId = null)
    {
        if (batchId is null) Download.TaskId = taskId;
        else if (_batches.TryGetValue(batchId.Value, out var batch)) batch.TaskId ??= taskId;
    }

    public void RequestDownloadStop()
    {
        if (!IsDownloading) return;
        Download.Stopping = true;
        RefreshDownload();
    }

    public int BeginDownload(int bookCount, string mode, string fmt)
    {
        var batch = Download;
        batch.Queue.Clear();
        batch.Fractions.Clear();
        // 选多个候选源时，单本模式仍只产生一本成品。
        batch.Count = BackendClient.MapMode(mode) == "merge" || mode == "batch" ? bookCount : 1;
        batch.Index = 0;
        batch.TaskId = null;
        batch.BatchId = null;
        DownloadMode = mode;
        ExportFormat = fmt;
        batch.Status = $"准备下载 {bookCount} 本 ({mode}/{fmt})…";
        batch.Percent = 0;
        batch.Indeterminate = true;
        batch.Stopping = false;
        batch.Running = true;
        int request = ++_nextRequestId;
        _pendingDownloads[request] = batch;
        RefreshDownload();
        AppendLog($"[开始] 下载: {bookCount} 本 · 模式 {mode} · 格式 {fmt}");
        return request;
    }

    private void ApplyDownloadEvent(DownloadState batch, BackendEvent ev)
    {
        var key = ev.TaskId ?? 0;
        switch (ev)
        {
            case DownloadBookEvent book:
                // 单本自动换源的候选序号仅用于日志，不计作多本书。
                if (ev.BatchId is null || batch.Count > 1)
                {
                    batch.Index = book.BookIndex;
                    batch.Count = book.BookCount;
                }
                batch.Status = $"{book.Name} ({book.Source}) {book.Message}";
                AppendLog($"[开始] 下载 [{book.BookIndex + 1}/{book.BookCount}] {book.Name} · {book.Source}");
                break;
            case DownloadProgressEvent progress:
                batch.Status = $"章节 {progress.Done}/{progress.Total} · {progress.Message}";
                if (progress.Total > 0)
                {
                    batch.Indeterminate = false;
                    batch.Fractions[key] = Math.Clamp((double)progress.Done / progress.Total, 0, 1);
                }
                break;
            case DownloadOneEvent one:
                batch.Fractions[key] = 1;
                batch.Queue.Add(new DownloadQueueItem
                {
                    Name = one.Book.Title, Author = one.Book.Author, Source = one.Book.Source,
                    Path = one.Path, Status = "完成",
                });
                AppendLog($"[完成] [{one.BookIndex + 1}/{one.BookCount}] {one.Book.Title} → {one.Path}");
                break;
            case DownloadDoneEvent done:
                FinishBatch(batch, done.OkList, done.FailList);
                return;
            case DownloadCancelEvent canceled:
                FinishBatch(batch, canceled.OkList, canceled.FailList, true);
                return;
            case DownloadErrorEvent error:
                if (ev.BatchId.HasValue && ev.TaskId.HasValue)
                {
                    // 单本报错后仍有同批在途任务。协调器统一在 dldone 中汇总失败。
                    AppendLog("[失败] " + error.Message);
                    return;
                }
                AbortDownload(batch, error.Message);
                return;
        }

        // 章节回调在多本书间交错，按任务分别累计，不能用最后到达的书号估算整批进度。
        var count = Math.Max(1, batch.Count);
        var fraction = batch.Fractions.Values.Sum();
        var percent = Math.Clamp(100 * fraction / count, 0, 100);
        if (percent > batch.Percent) batch.Percent = percent;
        if (batch == Download)
        {
            OnPropertyChanged(nameof(DownloadStatus));
            OnPropertyChanged(nameof(DownloadProgress));
            OnPropertyChanged(nameof(IsDownloadIndeterminate));
            if (ev is DownloadBookEvent) OnPropertyChanged(nameof(DownloadButtonText));
        }
    }

    public void FinishDownload(string mode, string fmt,
        IReadOnlyList<DownloadOkItemDto> okList,
        IReadOnlyList<DownloadFailItemDto> failList)
        => FinishBatch(Download, okList, failList, mode == "cancel");

    private void ReleaseBatch(DownloadState batch)
    {
        if (batch.BatchId is int id) _batches.Remove(id);
        batch.BatchId = null;
        batch.TaskId = null;
        batch.Running = false;
        batch.Stopping = false;
        batch.Indeterminate = false;
    }

    private void FinishBatch(DownloadState batch, IReadOnlyList<DownloadOkItemDto> okList,
        IReadOnlyList<DownloadFailItemDto> failList, bool canceled = false)
    {
        ReleaseBatch(batch);
        var okCount = okList.Count;
        var failCount = failList.Count;
        batch.Status = $"{(canceled ? "已取消" : "下载结束")}: 成功 {okCount} 本, 失败 {failCount} 本";
        if (!canceled) batch.Percent = 100;
        if (batch == Download)
        {
            RefreshDownload();
            DownloadFinished?.Invoke(okCount, failCount);
        }
        AppendLog($"[完成] {batch.Status}");
        foreach (var f in failList)
        {
            AppendLog($"  [失败] [{f.Index}] {f.Name} ({f.Source}): {f.Error}");
        }
    }

    public void AbortAllDownloads(string reason)
    {
        foreach (var batch in _pendingDownloads.Values.Concat(_batches.Values).ToArray())
            AbortDownload(batch, reason);
        _pendingDownloads.Clear();
    }

    public void AbortDownload(string reason) => AbortDownload(Download, reason);

    private void AbortDownload(DownloadState batch, string reason)
    {
        ReleaseBatch(batch);
        batch.Status = reason;
        if (batch == Download) RefreshDownload();
        AppendLog("[失败] " + reason);
    }

}

/// <summary>下载队列中的单条记录 (M2)。</summary>
public sealed class DownloadQueueItem
{
    public string Name { get; init; } = "";
    public string Author { get; init; } = "";
    public string Source { get; init; } = "";
    public string Path { get; init; } = "";
    public string Status { get; init; } = ""; // "下载中" / "完成" / "失败"
}
