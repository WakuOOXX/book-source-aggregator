using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;

namespace NovelDownloader.ViewModels;

/// <summary>
/// 日志页 VM (v1.43): 全量运行日志, 按来源(scope)筛选, 支持导出与详细程度。
///
/// 纯逻辑, 不引用任何 WinUI 类型; 所有写入由 EventRouter 在 UI 线程调用。
/// 来源 = log 事件信封的 scope 字段 (search/verify/review/download/auth/bridge,
/// 空串 = 系统级)。详细程度三档: 简洁(仅开始/完成/失败) / 标准 / 详细(毫秒时间戳)。
/// </summary>
public sealed class LogViewModel : ObservableObject
{
    /// <summary>日志容量上限 (v1.45.0: 2000 → 5000, 抗 AI rejected 洪峰冲掉关键日志)。</summary>
    public const int Capacity = 5000;

    /// <summary>来源筛选候选 (Value = scope 线协议值, Label = chips 文案)。</summary>
    public static readonly IReadOnlyList<OptionItem> Sources = new[]
    {
        new OptionItem("", "全部"),
        new OptionItem("verify", "校验"),
        new OptionItem("search", "搜索"),
        new OptionItem("download", "下载"),
        new OptionItem("auth", "登录头"),
        new OptionItem("bridge", "AI 联动"),
    };

    /// <summary>日志行 (不可变, 列表直接持有)。Ms 为 3 位毫秒, 详细档显示。</summary>
    public sealed record LogLine(
        string Time, string Ms, string Scope, string ScopeLabel,
        string Message, bool IsFail);

    private readonly List<LogLine> _all = new();
    private string _filter = "";
    private string _level = "std";
    private string _status = "就绪";
    private readonly Services.SettingsStore? _settings;

    public LogViewModel(Services.SettingsStore? settings = null)
    {
        _settings = settings;
        _level = settings?.GetOption(Services.SettingsStore.OptLogLevel, "std") ?? "std";
        Lines.CollectionChanged += (_, _) =>
        {
            OnPropertyChanged(nameof(IsEmpty));
        };
    }

    /// <summary>当前筛选视图 (已按来源/级别过滤)。批量入集, 一次通知。</summary>
    public RangeObservableCollection<LogLine> Lines { get; } = new();

    /// <summary>来源筛选 ("" = 全部)。</summary>
    public string Filter
    {
        get => _filter;
        set { if (SetProperty(ref _filter, value ?? "")) Rebuild(); }
    }

    /// <summary>详细程度: brief/std/detail (设置页读写, 持久化)。</summary>
    public string Level
    {
        get => _level;
        set
        {
            if (SetProperty(ref _level, value ?? "std"))
            {
                _settings?.SetOption(Services.SettingsStore.OptLogLevel, _level);
                Rebuild();
            }
        }
    }

    /// <summary>页面底部状态行 (当前校验进度等)。</summary>
    public string Status
    {
        get => _status;
        set => SetProperty(ref _status, value);
    }

    public bool IsEmpty => Lines.Count == 0;

    /// <summary>容量说明文案 (日志页标注"仅保留最近 N 条")。</summary>
    public static string CapacityHint => $"仅保留最近 {Capacity} 条";

    /// <summary>当前筛选下的行快照 (导出用)。</summary>
    public IReadOnlyList<LogLine> ExportRows() => Lines.ToList();

    /// <summary>构造一行 (EventRouter 批量路径用, 与 Append 同口径)。</summary>
    public static LogLine MakeLine(string? scope, string message, string time, string ms)
        => new(time, ms, scope ?? "", ScopeLabel(scope), message,
               message.StartsWith("[失败]", StringComparison.Ordinal));

    /// <summary>EventRouter 投递入口 (UI 线程)。time/ms 由路由层取时刻。</summary>
    public void Append(string? scope, string message, string time, string ms)
        => AppendRange(new[] { MakeLine(scope, message, time, ms) });

    /// <summary>
    /// 批量入账 (v1.45.0): 整批**一次**集合通知 + 一次容量裁剪。
    /// 逐条 Add 在日志洪峰下每条都发 CollectionChanged, 4000 条能占满 UI 线程。
    /// </summary>
    public void AppendRange(IReadOnlyList<LogLine> batch)
    {
        if (batch is null || batch.Count == 0)
        {
            return;
        }

        foreach (var line in batch)
        {
            _all.Add(line);
        }

        if (_all.Count > Capacity)
        {
            _all.RemoveRange(0, _all.Count - Capacity);
        }

        var shown = new List<LogLine>(batch.Count);
        foreach (var line in batch)
        {
            if (Passes(line))
            {
                shown.Add(line);
            }
        }

        if (shown.Count == 0)
        {
            return;
        }

        Lines.AddRange(shown);

        // 视图侧同样按容量裁剪 (裁最旧的一段, 一次通知)。
        var over = Lines.Count - Capacity;
        if (over > 0)
        {
            Lines.RemoveRange(0, over);
        }
    }

    /// <summary>筛选变化 / 详细程度变化时整表重建 (本来就该 Reset, 非流式路径)。</summary>
    public void Rebuild()
    {
        var shown = new List<LogLine>(_all.Count);
        foreach (var line in _all)
        {
            if (Passes(line))
            {
                shown.Add(line);
            }
        }

        Lines.ResetRange(shown);
    }

    public void Clear()
    {
        _all.Clear();
        Rebuild();
    }

    private bool Passes(LogLine line)
        => (_filter == "" || line.Scope == _filter)
               && (_level != "brief" || line.IsFail
               || line.Message.StartsWith("[完成]", StringComparison.Ordinal)
               || line.Message.StartsWith("[失败]", StringComparison.Ordinal)
               || line.Message.StartsWith("[操作]", StringComparison.Ordinal)
               || line.Message.StartsWith("[提示]", StringComparison.Ordinal)
               || line.Message.StartsWith("[启动]", StringComparison.Ordinal));

    public static string ScopeLabel(string? scope) => scope switch
    {
        "verify" => "校验",
        "search" => "搜索",
        "download" => "下载",
        "auth" => "登录头",
        "bridge" => "AI 联动",
        _ => "系统",
    };
}
