using System;
using System.Collections.ObjectModel;
using System.Linq;
using System.Text.Json;
using NovelDownloader.Services.Backend;

namespace NovelDownloader.ViewModels;

/// <summary>
/// 下载页 VM: 展示下载目录里的 TXT/EPUB 文件 (downloads.list ack)。
/// 纯逻辑, 不引用 WinUI 类型, 所有写入由 EventRouter 在 UI 线程调用。
///
/// 路由 (EventRouter):
///   downloads.list ack  → ApplyList / FinishList
///   downloads.delete ack → OnDeleteAck (就地移除该行)
///   downloads.* error/busy → OnBackendError (解锁 + 状态栏显示原因)
/// </summary>
public sealed class DownloadsViewModel : ObservableObject
{
    private string _dir = "";
    private bool _isBusy;
    private string _status = "就绪";
    private SortKey _sortKey = SortKey.Modified;
    private bool _sortDescending = true;

    /// <summary>排序维度 (表头点击切换)。</summary>
    private enum SortKey { Modified, Name, Size }

    public bool SortDescending => _sortDescending;

    public string SortMember => _sortKey switch
    {
        SortKey.Name => nameof(DownloadBookRow.Name),
        SortKey.Size => nameof(DownloadBookRow.SizeBytes),
        _ => nameof(DownloadBookRow.ModifiedAt)
    };

    /// <summary>已下载文件行 (初始为下载时间倒序, 表头可改排序)。</summary>
    public ObservableCollection<DownloadBookRow> Files { get; } = new();

    /// <summary>表头箭头: 当前列显示 ↑/↓, 其余为空 (E70D=下三角, E70E=上三角)。</summary>
    public string NameSortGlyph => SortGlyph(SortKey.Name);
    public string SizeSortGlyph => SortGlyph(SortKey.Size);
    public string TimeSortGlyph => SortGlyph(SortKey.Modified);

    private string SortGlyph(SortKey key)
        => key != _sortKey ? "" : _sortDescending ? "\uE70D" : "\uE70E";

    public DownloadsViewModel()
    {
        Files.CollectionChanged += (_, _) => OnPropertyChanged(nameof(IsEmpty));
    }

    /// <summary>空目录提示 (列表为空时显示)。</summary>
    public bool IsEmpty => Files.Count == 0;

    /// <summary>一轮 downloads.list 数据落定 (供页面做一次性列表入场动画; 无订阅者时无副作用)。</summary>
    public event Action? ListApplied;

    /// <summary>
    /// 删除 ack 命中行、移除之前发出 (供页面先做单行滑出动画)。
    /// 订阅者负责随后调用 <see cref="RemoveRow"/> 完成移除; 无订阅者时立即移除, 单测不受影响。
    /// </summary>
    public event Action<DownloadBookRow>? RowRemoving;

    /// <summary>下载目录 (downloads.list ack 的 dir)。</summary>
    public string Dir
    {
        get => _dir;
        private set => SetProperty(ref _dir, value);
    }

    private bool _showRepaired;

    /// <summary>当前页签: false = 已下载, true = 修复版(repaired/ 子目录)。
    /// 切换后由页面重新发 downloads.list(repaired=...)。</summary>
    public bool ShowRepaired
    {
        get => _showRepaired;
        set
        {
            if (SetProperty(ref _showRepaired, value))
            {
                OnPropertyChanged(nameof(ModeLabel));
            }
        }
    }

    /// <summary>当前页签文案(状态栏/日志用)。</summary>
    public string ModeLabel => _showRepaired ? "修复版" : "已下载";

    /// <summary>
    /// downloads.notes ack 到达 (v1.45.0): 抛出给页面弹窗展示。
    /// AI 裁决依据与被拒原因只在旁注里, 报告 issues 中没有。
    /// </summary>
    public event Action<string, JsonElement>? NotesReady;

    /// <summary>记录待展示的旁注 (ack 路由入口)。</summary>
    public void OnNotesAck(string path, JsonElement notes) => NotesReady?.Invoke(path, notes);

    /// <summary>是否有 downloads.* 命令在途 (刷新/删除期间锁按钮)。</summary>
    public bool IsBusy
    {
        get => _isBusy;
        private set
        {
            if (SetProperty(ref _isBusy, value))
            {
                OnPropertyChanged(nameof(CanEdit));
            }
        }
    }

    public bool CanEdit => !_isBusy;

    /// <summary>状态栏文字。</summary>
    public string Status
    {
        get => _status;
        set => SetProperty(ref _status, value);
    }

    /// <summary>发出 downloads.list 前调用。</summary>
    public void BeginList()
    {
        IsBusy = true;
        Status = "正在读取下载目录…";
    }

    /// <summary>ack 形状不符 (解析失败) 时兜底解锁。</summary>
    public void FinishList()
    {
        IsBusy = false;
        if (Status == "正在读取下载目录…")
        {
            Status = "下载目录读取失败";
        }
    }

    public void ApplyList(DownloadsListResult result)
    {
        Dir = result.Dir;
        Files.Clear();
        foreach (var dto in result.Items)
        {
            Files.Add(DownloadBookRow.From(dto));
        }

        ApplySort();
        IsBusy = false;
        Status = Files.Count == 0 ? "下载目录里还没有书" : $"共 {Files.Count} 本";
        ListApplied?.Invoke();
    }

    /// <summary>表头点击: 同列翻转方向, 换列落到该列的默认方向 (名称升序 / 大小与时间降序)。</summary>
    public void ToggleSort(string column)
    {
        SortKey key;
        switch (column)
        {
            case "name": key = SortKey.Name; break;
            case "size": key = SortKey.Size; break;
            case "time": key = SortKey.Modified; break;
            default: return;
        }

        if (key == _sortKey)
        {
            _sortDescending = !_sortDescending;
        }
        else
        {
            _sortKey = key;
            _sortDescending = key != SortKey.Name;
        }

        ApplySort();
        OnPropertyChanged(nameof(NameSortGlyph));
        OnPropertyChanged(nameof(SizeSortGlyph));
        OnPropertyChanged(nameof(TimeSortGlyph));
    }

    private void ApplySort()
    {
        // ObservableCollection 无 Sort: 按 LINQ 结果重建, 条数不大 (<下载过的书) 重建成本可忽略
        var sorted = _sortKey switch
        {
            SortKey.Name => _sortDescending
                ? Files.OrderByDescending(r => r.Name, StringComparer.CurrentCulture).ToList()
                : Files.OrderBy(r => r.Name, StringComparer.CurrentCulture).ToList(),
            SortKey.Size => _sortDescending
                ? Files.OrderByDescending(r => r.SizeBytes).ToList()
                : Files.OrderBy(r => r.SizeBytes).ToList(),
            _ => _sortDescending
                ? Files.OrderByDescending(r => r.ModifiedAt).ToList()
                : Files.OrderBy(r => r.ModifiedAt).ToList(),
        };

        for (var i = 0; i < sorted.Count; i++)
        {
            if (!ReferenceEquals(Files[i], sorted[i]))
            {
                Files.Move(Files.IndexOf(sorted[i]), i);
            }
        }
    }

    /// <summary>downloads.delete ack: 按路径移除对应行。</summary>
    public void OnDeleteAck(string path)
    {
        IsBusy = false;
        for (var i = 0; i < Files.Count; i++)
        {
            if (string.Equals(Files[i].Path, path, StringComparison.OrdinalIgnoreCase))
            {
                Status = $"已删除「{Files[i].Name}」";
                if (RowRemoving is not null)
                {
                    // 页面接管移除: 先做滑出动画, 动画完成后回调 RemoveRow。
                    RowRemoving(Files[i]);
                }
                else
                {
                    Files.RemoveAt(i);
                }

                return;
            }
        }
    }

    /// <summary>按行对象移除 (删除滑出动画的收尾回调; 行不存在时静默)。</summary>
    public void RemoveRow(DownloadBookRow row)
    {
        var index = Files.IndexOf(row);
        if (index >= 0)
        {
            Files.RemoveAt(index);
        }
    }

    public void OnBackendError(string cmd, string message)
    {
        IsBusy = false;
        Status = $"操作失败: {message}";
    }

    /// <summary>后端进程退出等全局中断: 复位忙碌态。</summary>
    public void AbortAll(string reason)
    {
        IsBusy = false;
        Status = reason;
    }
}

/// <summary>
/// 下载页列表一行: 书名 / 格式徽标 / 大小 / 下载时间 (SizeBytes/ModifiedAt 供排序, 其余供显示)。
///
/// ★ HasNotes 参与 record 值相等 —— 而 ApplySort/RemoveRow 用 Files.IndexOf(row) 找行,
///   靠的正是值相等。新增字段会改变相等语义: 同名同大小但一个有旁注的修复版
///   不再被判为同一行 (这正是期望行为, 排序/删除仍按引用命中的那一行)。
/// </summary>
public sealed record DownloadBookRow(string Name, string File, string Path, string Ext, long SizeBytes, DateTimeOffset ModifiedAt, string SizeText, string ModifiedText, bool HasNotes = false)
{
    public static DownloadBookRow From(DownloadItemDto dto) => new(
        dto.Name, dto.File, dto.Path, dto.Ext, dto.Size, dto.Modified, FormatSize(dto.Size), dto.Modified.ToString("yyyy-MM-dd HH:mm"), dto.HasNotes);

    private static string FormatSize(long bytes)
    {
        if (bytes >= 1024 * 1024)
        {
            return $"{bytes / 1024.0 / 1024.0:F1} MB";
        }

        return bytes >= 1024 ? $"{bytes / 1024.0:F0} KB" : $"{bytes} B";
    }
}
