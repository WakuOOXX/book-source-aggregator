using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;

namespace NovelDownloader.ViewModels;

/// <summary>ComboBox 选项 (Value=线协议值, Label=显示文案); 命名元组运行时只剩 Item1/Item2, 绑定需真属性。</summary>
public sealed record OptionItem(string Value, string Label);

/// <summary>
/// 校验页 VM (v1.42): 已下载书籍的正文校验 (本地规则 / 多源交叉 + AI 审校)。
///
/// 纯逻辑, 不引用任何 WinUI 类型, 所有写入由 EventRouter 在 UI 线程调用。
///   - 校验方式 local/deep (记忆到 settings.json);
///   - AI 服务配置: ai.config 读取回填 / 测试 / 保存 (保存成功后整卡折叠为摘要行);
///   - 校验对象: downloads.list 的书按「书名_源名」剥后缀分组, 同名多版本带徽标;
///   - 报告: reports.get 的 report 按 kind 分组渲染; ardone 到达时记下报告文件名
///     并发 ReportReady 事件 (页面在位时立即拉报告, 不在位时留待「返回校验」进入)。
/// </summary>
public sealed class ReviewViewModel : ObservableObject
{
    /// <summary>校验方式候选 (值 = 线协议, 文案 = 页面 ComboBox 显示)。</summary>
    public static readonly IReadOnlyList<OptionItem> Modes = new[]
    {
        new OptionItem("local", "本地规则"),
        new OptionItem("cross", "多源交叉"),
    };

    /// <summary>AI 服务商候选 (选中即填地址与模型; 自定义 = 清空手填)。</summary>
    public static readonly IReadOnlyList<string> Providers = new[]
    {
        "DeepSeek", "Kimi", "智谱GLM", "通义千问", "自定义",
    };

    /// <summary>服务商预设: 名称 → (API 地址, 模型)。</summary>
    public static readonly IReadOnlyDictionary<string, (string Url, string Model)> ProviderPresets
        = new Dictionary<string, (string, string)>
        {
            ["DeepSeek"] = ("https://api.deepseek.com", "deepseek-chat"),
            ["Kimi"] = ("https://api.moonshot.cn/v1", "kimi-k2-0905-preview"),
            ["智谱GLM"] = ("https://open.bigmodel.cn/api/paas/v4", "glm-4.6"),
            ["通义千问"] = ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
        };

    /// <summary>issue kind → 中文分组名 (报告渲染与 arhit 口径一致; 顺序即展示顺序)。</summary>
    public static readonly IReadOnlyList<(string Kind, string Display)> KindDisplayOrder = new[]
    {
        ("typo", "错别字"),
        ("duplicate", "重复段落"),
        ("gap", "缺章断号"),
        ("watermark", "广告"),
        ("quote", "引号异常"),
        ("empty", "短章空壳"),
        ("short", "短章空壳"),
        ("garbled", "乱码"),
        ("para", "整段差异"),
        ("mismatch", "章节错位"),
        ("missing", "漏段"),
        ("contradiction", "前后矛盾"),
    };

    private static readonly Dictionary<string, string> KindDisplayMap
        = KindDisplayOrder.ToDictionary(p => p.Kind, p => p.Display, StringComparer.Ordinal);

    private readonly SettingsStore? _settings;

    private string _mode = "local";
    private string _status = "就绪";

    // AI 配置态
    private bool _aiEditing = true;
    private string _provider = "DeepSeek";
    private string _url = "";
    private string _model = "";
    private string _keyInput = "";
    private bool _hasKey;
    private string _aiStatus = "";
    private bool _aiConfigured;

    // 报告态
    private string? _pendingReportName;
    private bool _hasReport;
    private string _reportTitle = "";
    private string _reportCountsText = "";
    private IReadOnlyList<string> _reportVersions = Array.Empty<string>();
    private IReadOnlyList<string> _reportPaths = Array.Empty<string>();

    public ReviewViewModel(SettingsStore? settings = null)
    {
        _settings = settings;
        if (settings is not null)
        {
            var saved = settings.GetOption(SettingsStore.OptReviewMode, "local");
            _mode = saved == "cross" ? "cross" : "local";
            _normEquiv = settings.GetOption(SettingsStore.OptNormEquiv, true);
            _normDigits = settings.GetOption(SettingsStore.OptNormDigits, false);
        }
    }

    // ------------------------------------------------------- 归一化口径 (v1.45.0) --
    // 设置页的两个开关必须真正下传给 review/repair.apply: offset 坐标依赖归一化
    // 口径, 校验时用一套、修复时按另一套就是错位事故 (后端文档明文要求复用)。

    private bool _normEquiv = true;
    private bool _normDigits;

    /// <summary>归一化等价层 (默认开; 关掉只关繁简这类语义级等价, 排版层仍抹平)。</summary>
    public bool NormEquiv
    {
        get => _normEquiv;
        set
        {
            if (SetProperty(ref _normEquiv, value))
            {
                _settings?.SetOption(SettingsStore.OptNormEquiv, value);
                OnPropertyChanged(nameof(IsNormDigitsEnabled));
            }
        }
    }

    /// <summary>数字写法等价 (十二 = 12; 默认关)。</summary>
    public bool NormDigits
    {
        get => _normDigits;
        set
        {
            if (SetProperty(ref _normDigits, value))
            {
                _settings?.SetOption(SettingsStore.OptNormDigits, value);
            }
        }
    }

    /// <summary>子开关随总开关联动 (总关时数字等价无意义)。</summary>
    public bool IsNormDigitsEnabled => _normEquiv;

    /// <summary>当前口径 → repair.apply 的 norm 载荷。</summary>
    public Dictionary<string, object?> NormPayload()
        => new()
        {
            ["enabled"] = _normEquiv,
            ["digits"] = _normDigits,
        };

    // ------------------------------------------------------------- 校验方式 --

    /// <summary>当前校验方式 (local/deep)。</summary>
    public string Mode
    {
        get => _mode;
        set
        {
            var norm = value == "cross" ? "cross" : "local";
            if (!SetProperty(ref _mode, norm))
            {
                return;
            }

            OnPropertyChanged(nameof(ModeLabel));
            OnPropertyChanged(nameof(IsDeep));
            OnPropertyChanged(nameof(IsAiJudgeEnabled));
            OnPropertyChanged(nameof(ModeDescription));
            _settings?.SetOption(SettingsStore.OptReviewMode, norm);
        }
    }

    /// <summary>ComboBox 选中项回写入口 (取显示文案映射回值)。</summary>
    public string ModeLabel
    {
        get => Modes.FirstOrDefault(m => m.Value == _mode)?.Label ?? "本地规则";
        set
        {
            var match = Modes.FirstOrDefault(m => m.Label == value);
            if (match is not null)
            {
                Mode = match.Value;
            }
        }
    }

    /// <summary>是否深度校验 (AI 服务卡片仅此模式可见)。</summary>
    public bool IsDeep => _mode == "cross";

    /// <summary>方式说明文字 (随选项切换)。</summary>
    public string ModeDescription => _mode == "cross"
        ? "先按规则对齐章节，再逐章交叉比对；勾选「AI 审校定夺」可将差异交 AI 判定，否则按类型分组交人工处理。单版本书的章号或页数差异不报告。"
        : "广告、引号配对、错别字候选对、章号断档、异常短章、乱码与重复段落。";

    private bool _aiJudge;

    /// <summary>v1.43: AI 审校定夺独立开关 (仅多源交叉可用; 关闭时差异按类型分组交人工)。</summary>
    public bool AiJudge
    {
        get => _aiJudge;
        set
        {
            if (SetProperty(ref _aiJudge, value))
            {
                _settings?.SetOption("review_ai", value);
            }
        }
    }

    /// <summary>AI 开关仅多源交叉时可用 (XAML IsEnabled 绑定)。</summary>
    public bool IsAiJudgeEnabled => _mode == "cross";

    // ------------------------------------------------------------ AI 服务卡 --

    /// <summary>AI 卡是否处于编辑态 (false = 折叠为一行摘要)。</summary>
    public bool IsAiEditing
    {
        get => _aiEditing;
        set
        {
            if (SetProperty(ref _aiEditing, value))
            {
                OnPropertyChanged(nameof(IsAiCollapsed));
            }
        }
    }

    /// <summary>AI 卡是否处于折叠摘要态 (与编辑态互补, XAML 双容器切换)。</summary>
    public bool IsAiCollapsed => !_aiEditing;

    /// <summary>已配置摘要行文案: 「已配置 &lt;服务商&gt; · &lt;模型&gt;」。</summary>
    public string AiSummaryText
        => $"已配置 {_provider} · {(string.IsNullOrWhiteSpace(_model) ? "未填模型" : _model)}";

    /// <summary>是否已配置过 AI (决定启动时折叠还是展开; 未配置时摘要行不出现)。</summary>
    public bool AiConfigured
    {
        get => _aiConfigured;
        private set => SetProperty(ref _aiConfigured, value);
    }

    /// <summary>选中的服务商名称。</summary>
    public string Provider
    {
        get => _provider;
        set => SetProperty(ref _provider, value);
    }

    /// <summary>API 地址。</summary>
    public string Url
    {
        get => _url;
        set => SetProperty(ref _url, value);
    }

    /// <summary>模型名。</summary>
    public string Model
    {
        get => _model;
        set => SetProperty(ref _model, value);
    }

    /// <summary>密钥输入 (PasswordBox, 不回显; has_key 时占位提示留空不改)。</summary>
    public string KeyInput
    {
        get => _keyInput;
        set => SetProperty(ref _keyInput, value);
    }

    /// <summary>后端是否已存有密钥。</summary>
    public bool HasKey
    {
        get => _hasKey;
        private set => SetProperty(ref _hasKey, value);
    }

    private bool _allowPrivate;

    /// <summary>允许内网/本机 AI 端点(本地网关用户; 对应 ai_config 的 allow_private)。</summary>
    public bool AllowPrivate
    {
        get => _allowPrivate;
        set => SetProperty(ref _allowPrivate, value);
    }

    /// <summary>密钥框占位提示。</summary>
    public string KeyPlaceholder => _hasKey ? "已保存，留空则不修改" : "sk-…";

    /// <summary>测试/保存结果与操作提示文字。</summary>
    public string AiStatus
    {
        get => _aiStatus;
        set => SetProperty(ref _aiStatus, value);
    }

    /// <summary>选中服务商预设 → 填地址与模型 (自定义 = 清空手填)。</summary>
    public void ApplyProviderPreset(string? providerName)
    {
        if (string.IsNullOrWhiteSpace(providerName))
        {
            return;
        }

        Provider = providerName;
        if (ProviderPresets.TryGetValue(providerName, out var preset))
        {
            Url = preset.Url;
            Model = preset.Model;
        }
        else
        {
            Url = "";
            Model = "";
        }
    }

    /// <summary>ai.config ack (读取/保存/测试三形态共用)。</summary>
    public void ApplyAiConfig(AiConfigResult result)
    {
        if (result.Saved)
        {
            // 保存成功: 记住已存值, 整卡折叠为摘要。
            _hasKey = _hasKey || !string.IsNullOrWhiteSpace(_keyInput);
            _keyInput = "";
            AiConfigured = true;
            IsAiEditing = false;
            AiStatus = "已保存。";
            OnPropertyChanged(nameof(HasKey));
            OnPropertyChanged(nameof(KeyPlaceholder));
            OnPropertyChanged(nameof(AiSummaryText));
            return;
        }

        if (result.Tested)
        {
            AiStatus = result.Ok ? $"连接成功。{result.Note}" : $"连接失败: {result.Note}";
            return;
        }

        // 读取形态: 回填表单。已配置 (有 key 或填过模型) → 折叠摘要; 否则保持展开。
        Provider = string.IsNullOrWhiteSpace(result.Provider) ? "自定义" : result.Provider;
        Url = result.Url;
        Model = result.Model;
        HasKey = result.HasKey;
        AllowPrivate = result.AllowPrivate;
        KeyInput = "";
        OnPropertyChanged(nameof(KeyPlaceholder));
        if (result.HasKey || (!string.IsNullOrWhiteSpace(result.Model) && !string.IsNullOrWhiteSpace(result.Url)))
        {
            AiConfigured = true;
            IsAiEditing = false;
            OnPropertyChanged(nameof(AiSummaryText));
        }
    }

    /// <summary>点「修改」: 展开编辑态 (保留现值, 密钥框清空走占位)。</summary>
    public void BeginAiEdit()
    {
        KeyInput = "";
        IsAiEditing = true;
    }

    // ------------------------------------------------------------ 校验对象 --

    /// <summary>已下载的书 (同名多版本合成一行)。</summary>
    public ObservableCollection<ReviewBookRow> Books { get; } = new();

    /// <summary>书目区空态。</summary>
    public bool IsBooksEmpty => Books.Count == 0;

    private int _selectedCount;

    /// <summary>勾选的书目行数。</summary>
    public int SelectedCount
    {
        get => _selectedCount;
        private set
        {
            if (SetProperty(ref _selectedCount, value))
            {
                OnPropertyChanged(nameof(SelectedBadgeText));
                OnPropertyChanged(nameof(CanStart));
            }
        }
    }

    /// <summary>「开始校验」按钮文案。</summary>
    public string StartButtonText => $"开始校验({_selectedCount})";

    /// <summary>选中 0 本时禁用开始按钮。</summary>
    public bool CanStart => _selectedCount > 0;

    public string SelectedBadgeText => $"已选 {_selectedCount} 本";

    /// <summary>downloads.list ack 落到校验页: 按「书名_源名」剥后缀分组重建行 (默认全不选)。</summary>
    public void ApplyDownloads(DownloadsListResult result)
    {
        foreach (var row in Books)
        {
            row.PropertyChanged -= OnRowSelectionChanged;
        }

        Books.Clear();

        var groups = new List<(string BookName, List<DownloadItemDto> Files)>();
        var index = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var item in result.Items)
        {
            // 同名多版本: 文件名剥掉「_源名」后缀 (只剥一段), 剥后相同视为同一本书。
            var bookName = StripSourceSuffix(item.Name);
            if (index.TryGetValue(bookName, out var gi))
            {
                groups[gi].Files.Add(item);
            }
            else
            {
                index[bookName] = groups.Count;
                groups.Add((bookName, new List<DownloadItemDto> { item }));
            }
        }

        foreach (var (bookName, files) in groups)
        {
            // 单版本行保留原始名 (书名自带下划线时不吞字), 多版本行用剥后公共名。
            var display = files.Count == 1 ? files[0].Name : bookName;
            var primary = files[0];
            var row = new ReviewBookRow(
                display,
                files.Select(f => f.Path).ToList(),
                files.Count,
                FormatSize(primary.Size),
                primary.Modified.ToString("yyyy-MM-dd HH:mm"));
            row.PropertyChanged += OnRowSelectionChanged;
            Books.Add(row);
        }

        SelectedCount = 0;
        OnPropertyChanged(nameof(IsBooksEmpty));
        Status = Books.Count == 0 ? "下载目录里还没有书, 先去「搜索」页下载。" : $"已加载 {Books.Count} 本";
    }

    /// <summary>勾选的书的全部文件路径 (同名多版本全部带上, 供交叉比对)。</summary>
    public List<string> SelectedPaths()
        => Books.Where(b => b.IsSelected).SelectMany(b => b.Paths).ToList();

    private void OnRowSelectionChanged(object? sender, System.ComponentModel.PropertyChangedEventArgs e)
    {
        if (e.PropertyName == nameof(ReviewBookRow.IsSelected))
        {
            SelectedCount = Books.Count(b => b.IsSelected);
            OnPropertyChanged(nameof(StartButtonText));
        }
    }

    /// <summary>
    /// 勾选行 → repair.apply 的 fixes (决策表条目**原样回传**, 不重组字段)。
    ///
    /// 后端 build_repair_variant 只认决策表口径: offset/offset_end 缺失的条目
    /// 会被逐条 warning 跳过 —— 那正是此前"修复版=骨架原样复制"的根因。
    /// 因此这里只接受 HasDecision 的行。
    /// </summary>
    public List<Dictionary<string, object?>> BuildFixes()
    {
        var fixes = new List<Dictionary<string, object?>>();
        foreach (var g in ReportGroups)
        {
            foreach (var row in g.Issues.Where(r => r.Selected && !r.IsDone))
            {
                if (row.Decision is not { } d)
                {
                    continue;
                }

                fixes.Add(new Dictionary<string, object?>
                {
                    ["id"] = d.Id,
                    ["ch"] = d.Ch,
                    ["ch_occ"] = d.ChOcc,
                    ["scope"] = d.Scope,
                    ["action"] = d.Action,
                    ["source"] = d.Source,
                    ["text"] = d.Text,
                    ["offset"] = d.Offset,
                    ["offset_end"] = d.OffsetEnd,
                    ["norm_offset"] = d.NormOffset,
                    ["context"] = d.Context is null
                        ? null
                        : new Dictionary<string, object?>
                        {
                            ["before"] = d.Context.Before,
                            ["after"] = d.Context.After,
                        },
                    ["versions"] = d.Versions?.Select(v => new Dictionary<string, object?>
                    {
                        ["id"] = v.Id,
                        ["file"] = v.File,
                        ["text"] = v.Text,
                        ["is_skeleton"] = v.IsSkeleton,
                    }).ToList(),
                    ["excluded"] = d.Excluded?.Select(v => new Dictionary<string, object?>
                    {
                        ["id"] = v.Id,
                        ["file"] = v.File,
                        ["reason"] = v.Reason,
                    }).ToList(),
                    ["note"] = d.Note,
                    ["confidence"] = d.Confidence,
                });
            }
        }

        return fixes;
    }

    /// <summary>
    /// 勾选且动作 refetch 的行 → 补章指令 [{ch, from_file}]。
    ///
    /// from_file **必须是 paths 里的绝对路径** (后端用 paths 的绝对路径当键,
    /// 传文件名会直接 warning 跳过)。缺映射的行丢弃并计数。
    /// </summary>
    public (List<Dictionary<string, object?>> Refetch, int Unmapped) BuildRefetch()
    {
        var refetch = new List<Dictionary<string, object?>>();
        var unmapped = 0;
        foreach (var g in ReportGroups)
        {
            foreach (var row in g.Issues.Where(r => r.Selected && !r.IsDone))
            {
                if (row.Action != "refetch")
                {
                    continue;
                }

                // 缺章类 issue 的 file 是"缺这一章的版本"; 来源取该章存在的那个版本
                // (报告里 file 缺的项由后端从组内补), 这里优先按 file 映射。
                var src = row.File?.FirstOrDefault() is { } f
                          && VersionPathMap.TryGetValue(f, out var p) ? p : null;
                if (src is null)
                {
                    unmapped++;
                    continue;
                }

                refetch.Add(new Dictionary<string, object?>
                {
                    ["ch"] = row.Chapter,
                    ["from_file"] = src,
                });
            }
        }

        return (refetch, unmapped);
    }

    /// <summary>修复时用的归一化口径: 报告里记录优先 (offset 是按它算出来的)。</summary>
    public Dictionary<string, object?> RepairNormPayload()
        => ReportNorm is { } n
            ? new Dictionary<string, object?> { ["enabled"] = n.Enabled, ["digits"] = n.Digits,
                ["chapter_rules"] = n.ChapterRules }
            : NormPayload();

    // ---------------------------------------------------------- 报告区 --

    /// <summary>报告分组 (按 kind 归组, 组内按报告原序)。</summary>
    public ObservableCollection<ReportGroup> ReportGroups { get; } = new();

    public bool HasReport
    {
        get => _hasReport;
        private set => SetProperty(ref _hasReport, value);
    }

    /// <summary>报告头部: 书名。</summary>
    public string ReportTitle
    {
        get => _reportTitle;
        private set => SetProperty(ref _reportTitle, value);
    }

    /// <summary>报告头部: 总问题数 + 各引擎计数 (本地/交叉/AI)。</summary>
    public string ReportCountsText
    {
        get => _reportCountsText;
        private set => SetProperty(ref _reportCountsText, value);
    }

    /// <summary>报告涉及的版本文件名。</summary>
    public IReadOnlyList<string> ReportVersions
    {
        get => _reportVersions;
        private set => SetProperty(ref _reportVersions, value);
    }

    /// <summary>各版本绝对路径 (服务端写入报告); 旧报告为空。</summary>
    public IReadOnlyList<string> ReportPaths
    {
        get => _reportPaths;
        private set => SetProperty(ref _reportPaths, value);
    }

    /// <summary>
    /// 版本文件名 → 绝对路径 (refetch 的 from_file 必须是 paths 里的绝对路径,
    /// 后端用 paths 的绝对路径当键, 传文件名会直接 warning 跳过)。
    /// versions 与 paths 在后端同源同序 (core.review 逐一下标写出), 按下标对齐。
    /// </summary>
    public IReadOnlyDictionary<string, string> VersionPathMap { get; private set; }
        = new Dictionary<string, string>(StringComparer.Ordinal);

    /// <summary>生成本报告时的归一化口径 (修复时必须复用, 否则 offset 坐标错位)。</summary>
    public ReviewNormDto? ReportNorm { get; private set; }

    /// <summary>ardone 到达后待拉取的报告文件名 (reports.get 的 name 参数)。</summary>
    public string? PendingReportName
    {
        get => _pendingReportName;
        private set => SetProperty(ref _pendingReportName, value);
    }

    /// <summary>报告文件就绪 (ardone 到达): 页面在位时立即用文件名调 reports.get。</summary>
    public event Action<string>? ReportReady;

    /// <summary>校验事件入口 (arprog/ardone/arerr; arhit 不上屏, 以报告为准)。</summary>
    public void ApplyReviewEvent(BackendEvent ev)
    {
        switch (ev)
        {
            case ReviewProgressEvent prog:
                Status = $"校验中 《{prog.Title}》 {prog.Done}/{prog.Total} · {prog.Stage}";
                break;

            case ReviewDoneEvent done:
            {
                var name = ProcessesViewModel.ReportNameFromPath(done.ReportPath);
                PendingReportName = name;
                Status = $"《{done.Title}》校验完成: {done.IssueCount} 个问题";
                ReportReady?.Invoke(name);
                break;
            }

            case ReviewErrorEvent err:
                Status = "[失败] " + err.Message;
                break;
        }
    }

    /// <summary>取走待拉取的报告文件名 (页面 OnNavigatedTo 一次性取, 取后清空)。</summary>
    public string? TakePendingReportName()
    {
        var name = _pendingReportName;
        _pendingReportName = null;
        return name;
    }

    /// <summary>reports.get ack: 报告按 kind 分组渲染。</summary>
    public void ApplyReport(ReportDto report)
    {
        ReportGroups.Clear();

        // 归组: 按分组显示名归组 —— "empty"/"short" 两个 kind 同叫"短章空壳"
        // 自然合成一组 (保持 KindDisplayOrder 的展示顺序, 未知 kind 追加在后)。
        var groups = new Dictionary<string, ReportGroup>(StringComparer.Ordinal);
        var ordered = new List<ReportGroup>();
        ReportGroup GroupOf(string kind, string engine)
        {
            var name = KindDisplay(kind, engine);
            if (groups.TryGetValue(name, out var g))
            {
                return g;
            }

            g = new ReportGroup(name, kind);
            groups[name] = g;
            ordered.Add(g);
            return g;
        }

        // 先按组收集, 再一次性入集 (v1.45.0): 一处一条后单组可达数千行,
        // 逐条 Add 每条都发一次 CollectionChanged, 报告页会被通知洪流占满。
        var pending = new Dictionary<ReportGroup, List<ReportIssueRow>>();
        foreach (var issue in report.Issues)
        {
            var g = GroupOf(issue.Kind, issue.Engine);
            if (!pending.TryGetValue(g, out var list))
            {
                list = new List<ReportIssueRow>();
                pending[g] = list;
            }

            list.Add(new ReportIssueRow(
                issue.Ch, EngineDisplay(issue.Engine), issue.Text,
                issue.Fix ?? "", issue.Action ?? "manual", issue.Pair,
                issue.Ctx, issue.File, issue.Decision, issue.Local));
        }

        foreach (var (g, rows) in pending)
        {
            g.Issues.AddRange(rows);
        }

        // 组排序: 按静态表的 display 顺序, 未知分组排最后。
        var rank = new Dictionary<string, int>(StringComparer.Ordinal);
        for (var i = 0; i < KindDisplayOrder.Count; i++)
        {
            rank.TryAdd(KindDisplayOrder[i].Display, i);
        }

        foreach (var g in ordered.OrderBy(g => rank.TryGetValue(g.KindName, out var r) ? r : int.MaxValue)
                                 .ThenBy(g => g.KindName, StringComparer.Ordinal))
        {
            ReportGroups.Add(g);
        }

        ReportTitle = report.Title;
        ReportVersions = report.Versions ?? Array.Empty<string>();
        ReportPaths = report.Paths ?? Array.Empty<string>();
        ReportNorm = report.Norm;
        // versions 与 paths 同源同序 (core.review 按 group 顺序逐一下标写出)。
        var map = new Dictionary<string, string>(StringComparer.Ordinal);
        var versions = report.Versions ?? Array.Empty<string>();
        var paths = report.Paths ?? Array.Empty<string>();
        for (var i = 0; i < versions.Count && i < paths.Count; i++)
        {
            map[versions[i]] = paths[i];
        }

        VersionPathMap = map;
        var engineText = string.Join(" · ",
            report.Counts.Select(kv => $"{EngineDisplay(kv.Key)} {kv.Value}"));
        ReportCountsText = $"《{report.Title}》 共 {report.Issues.Count} 个问题"
                           + (engineText.Length > 0 ? $" ({engineText})" : "");
        HasReport = report.Issues.Count > 0;
        Status = HasReport
            ? $"报告已加载: 《{report.Title}》{ReportCountsText}"
            : $"报告已加载: 《{report.Title}》没有发现问题。";
    }

    /// <summary>
    /// kind → 中文分组名 (已知 kind 按静态字典; 未知 kind: AI 引擎回「AI 建议」,
    /// 其余回「其他问题」)。engine 仅在 kind 未知时参与兜底判断。
    /// </summary>
    public static string KindDisplay(string kind, string? engine = null)
        => KindDisplayMap.TryGetValue(kind ?? "", out var name) ? name
           : string.Equals(engine, "ai", StringComparison.OrdinalIgnoreCase) ? "AI 建议"
           : "其他问题";

    /// <summary>engine → 徽标文案 (本地/交叉/AI)。</summary>
    public static string EngineDisplay(string engine) => engine switch
    {
        "local" => "本地",
        "cross" => "交叉",
        "ai" => "AI",
        _ => engine,
    };

    // ------------------------------------------------------------- 状态行 --

    /// <summary>页面底部状态行。</summary>
    public string Status
    {
        get => _status;
        set => SetProperty(ref _status, value);
    }

    /// <summary>校验命令被拒或出错 (review/ai.config/reports.get): 状态行显示原因。</summary>
    public void OnBackendError(string message)
    {
        Status = "[失败] " + message;
    }

    // ---------------------------------------------------------------- 助手 --

    /// <summary>「书名_源名」→「书名」: 剥掉最后一段 _ 后缀 (无 _ 原样返回)。</summary>
    public static string StripSourceSuffix(string name)
    {
        var idx = name.LastIndexOf('_');
        return idx > 0 ? name[..idx] : name;
    }

    private static string FormatSize(long bytes)
    {
        if (bytes >= 1024 * 1024)
        {
            return $"{bytes / 1024.0 / 1024.0:F1} MB";
        }

        return bytes >= 1024 ? $"{bytes / 1024.0:F0} KB" : $"{bytes} B";
    }
}

/// <summary>校验对象一行: 一本书 (同名多版本合成一行, Paths 含全部版本)。</summary>
public sealed class ReviewBookRow : ObservableObject
{
    public ReviewBookRow(string name, IReadOnlyList<string> paths,
        int versionCount, string sizeText, string modifiedText)
    {
        Name = name;
        Paths = paths;
        VersionCount = versionCount;
        SizeText = sizeText;
        ModifiedText = modifiedText;
    }

    /// <summary>显示名 (单版本 = 文件名, 多版本 = 剥后公共书名)。</summary>
    public string Name { get; }

    /// <summary>该书全部版本文件路径 (review 命令的 paths)。</summary>
    public IReadOnlyList<string> Paths { get; }

    /// <summary>版本数 (同名多版本 &gt; 1)。</summary>
    public int VersionCount { get; }

    /// <summary>多版本徽标文案 (单版本为空串)。</summary>
    public string VersionBadge => VersionCount > 1 ? $"{VersionCount} 个版本" : "";

    public bool HasVersions => VersionCount > 1;

    /// <summary>主文件大小文字。</summary>
    public string SizeText { get; }

    /// <summary>主文件修改时间文字。</summary>
    public string ModifiedText { get; }

    private bool _isSelected;

    /// <summary>是否勾选 (默认全不选)。</summary>
    public bool IsSelected
    {
        get => _isSelected;
        set => SetProperty(ref _isSelected, value);
    }
}

/// <summary>报告的一个分组 (显示名 + 组内问题行; "短章空壳"一类的同名 kind 自动合组)。</summary>
public sealed class ReportGroup
{
    public ReportGroup(string kindName, string kindWire)
    {
        KindName = kindName;
        KindWire = kindWire;
    }

    /// <summary>分组中文名 (错别字/缺章断号/…)。</summary>
    public string KindName { get; }

    /// <summary>分组 kind 线协议值 (repair.apply 按 kind 定位分类型动作)。</summary>
    public string KindWire { get; }

    /// <summary>
    /// 组内问题行。批量入集 (v1.45.0): 一处一条后单组可达数千行, 逐条 Add
    /// 会让报告页卡死; 组内 ListView 虚拟化 + 一次性入集两头兜底。
    /// </summary>
    public RangeObservableCollection<ReportIssueRow> Issues { get; } = new();
}

/// <summary>报告一行问题: 章节 + 引擎徽标 + 描述 + 分类型修复动作 (v1.43)。</summary>
public sealed class ReportIssueRow : ObservableObject
{
    public ReportIssueRow(string chapter, string engineDisplay, string text,
        string note = "", string action = "manual",
        IReadOnlyList<string>? pair = null,
        IReadOnlyList<string>? ctx = null,
        IReadOnlyList<string>? file = null,
        ReviewDecisionDto? decision = null,
        bool local = false)
    {
        Chapter = chapter;
        EngineDisplay = engineDisplay;
        Text = text;
        Note = note;
        Action = action;
        Pair = pair;
        Ctx = ctx;
        File = file;
        Decision = decision;
        IsLocal = local;
    }

    public string Chapter { get; }
    public string EngineDisplay { get; }
    public string Text { get; }

    /// <summary>修复说明 (补章来源/水印策略等, demo 同款 note)。</summary>
    public string Note { get; }

    /// <summary>分类型动作: replace/refetch/manual (后端 repair.apply 按 此分派)。
    /// 人工裁决会把它从 manual 改成 keep/replace, 所以是可写的。</summary>
    public string Action { get; private set; }

    /// <summary>v1.44.1 typo 目标词 [错, 对]; repair.apply 缺它会拒绝执行。</summary>
    public IReadOnlyList<string>? Pair { get; }

    /// <summary>v1.44.4 目标词在出错版正文里的上下文 [前文, 后文]; 交叉校验的
    /// 单字差异靠它定位到唯一一处, 缺它后端拒绝执行。</summary>
    public IReadOnlyList<string>? Ctx { get; }

    /// <summary>v1.44.4 这条问题所属的版本文件名; repair.apply 按它分发到对应的文件。</summary>
    public IReadOnlyList<string>? File { get; }

    /// <summary>
    /// v1.45.0 决策表条目 (原样持有, 修复时原样回传 —— 不重组字段)。
    /// offset/offset_end 只存在这里; 没有它后端逐条 warning 跳过。
    /// v1.46.0: 人工裁决会**整体替换**它(保留 offset, 只改 action/text/note)。
    /// </summary>
    public ReviewDecisionDto? Decision { get; private set; }

    /// <summary>本地规则产出的决策 (量太大且无歧义, 不经 AI 裁决)。</summary>
    public bool IsLocal { get; }

    /// <summary>有决策表条目 = 修复时能带上 offset (否则勾选也没用)。</summary>
    public bool HasDecision => Decision is not null;

    /// <summary>AI 裁决结论 (note): "AI 选 B" / "未采纳 AI(...)" / "AI 自写" 等。</summary>
    public string DecisionSummary => Decision?.Note is { Length: > 0 } n ? n : "";

    /// <summary>
    /// 裁决状态 (驱动药丸配色): accepted=AI 采纳 / rejected=未采纳 / local=本地规则 /
    /// manual=只报不改 / none=无决策。
    /// </summary>
    public string DecisionState
    {
        get
        {
            if (Decision is null)
            {
                return "none";
            }

            var note = Decision.Note ?? "";
            if (note.StartsWith("未采纳", StringComparison.Ordinal))
            {
                return "rejected";
            }

            return Decision.Source == "AI" ? "accepted" : "local";
        }
    }

    /// <summary>可自动修复: 必须**有决策表**且动作可执行 (manual 项只报不动)。</summary>
    public bool CanRepair => HasDecision && Action is "replace" or "refetch";

    /// <summary>
    /// v1.46.0 需要人工裁决 = 有决策表但动作是 manual (AI 未开或裁决被安全
    /// 校验拒收的大段/超长差异、章节错位除外)。这些行进不了自动修复, 必须
    /// 由用户选一版才能继续。
    /// </summary>
    public bool CanDecideManually => HasDecision && Action == "manual";

    /// <summary>
    /// 人工裁决: 选定某版本后把该行改写为可执行决策。
    ///
    /// body: 骨架侧原文切片(保留不动); version: 用户选中的版本片段。
    /// 选骨架 → keep(不改); 选某版 → replace(用该版文本)。决策表条目**原地**
    /// 替换, offset 保持不变(仍是骨架原文坐标), 因此走现有 BuildFixes 即可。
    /// </summary>
    public void ApplyManualDecision(string? versionId)
    {
        if (Decision is not { } d)
        {
            return;
        }
        if (string.IsNullOrEmpty(versionId)
            || versionId == (d.Versions?.FirstOrDefault(v => v.IsSkeleton)?.Id))
        {
            Decision = d with { Action = "keep", Note = "人工裁决: 保留骨架" };
            Action = "keep";
        }
        else
        {
            var v = d.Versions?.FirstOrDefault(x => x.Id == versionId);
            if (v is null)
            {
                return;
            }
            Decision = d with { Action = "replace", Text = v.Text,
                                Note = "人工裁决: 采用 " + v.File };
            Action = "replace";
        }
        OnPropertyChanged(nameof(Decision));
        OnPropertyChanged(nameof(DecisionState));
        OnPropertyChanged(nameof(DecisionSummary));
        OnPropertyChanged(nameof(CanRepair));
        OnPropertyChanged(nameof(CanDecideManually));
        Selected = false;      // 交回用户复核, 不自动勾选
    }

    /// <summary>人工裁决下拉项: 每个候选版本一条(含骨架)。</summary>
    public IReadOnlyList<string> DecisionOptions =>
        Decision?.Versions?.Select(v => v.Id + " · " + v.File).ToList()
        ?? (IReadOnlyList<string>)Array.Empty<string>();

    /// <summary>调试用: 决策落点 (章@offset..offset_end)。</summary>
    public string OffsetText => Decision is { Offset: int o } d
        ? $"{d.Ch}@{o}..{d.OffsetEnd?.ToString() ?? "?"}"
        : "";

    private bool _selected;
    public bool Selected
    {
        get => _selected;
        set => SetProperty(ref _selected, value);
    }

    private string _result = "";
    /// <summary>修复结果 (空 = 未处理)。</summary>
    public string Result
    {
        get => _result;
        set
        {
            if (SetProperty(ref _result, value))
            {
                OnPropertyChanged(nameof(IsDone));
            }
        }
    }

    public bool IsDone => Result.Length > 0;
}
