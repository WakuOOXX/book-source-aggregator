using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Animation;
using Microsoft.UI.Xaml.Navigation;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;
using WinUI.TableView;

namespace NovelDownloader.Views;

/// <summary>
/// 下载页: 展示下载目录里的 TXT/EPUB (downloads.list ack), 支持刷新 / 打开目录 /
/// 双击打开文件 / 行级右键菜单 (打开 · 打开所在文件夹 · 删除) / 表头点击排序
/// (书名/大小/下载时间, 同列再点翻转)。删除一律走确认框。
/// 数据写入全部经 EventRouter 回调 DownloadsViewModel, 这里只发命令。
/// </summary>
public sealed partial class DownloadsPage : Page
{
    public DownloadsViewModel ViewModel { get; }

    public DownloadsPage()
    {
        ViewModel = App.DownloadsVM ?? new DownloadsViewModel();
        DataContext = ViewModel;
        InitializeComponent();

        // 列表落定 → 整卡淡入; 删除 ack → 单行滑出后再移除。页面销毁时退订 (VM 是单例)。
        ViewModel.ListApplied += OnListApplied;
        ViewModel.RowRemoving += OnRowRemoving;
        // v1.45.0: 旁注 ack 到达 → 弹窗展示 (AI 裁决依据只在旁注里)。
        ViewModel.NotesReady += OnNotesReady;

        // 桌面式框选 (与搜索页同一套行为): 卡片内按住拖动多选, 删除选中可批量。
        _marquee = new MarqueeSelection(FilesView, ListCard, MarqueeCanvas, MarqueeRect);

        // v1.45.0: 卡片阴影 (只给卡片, 不给行) + 隔行变色。
        CardElevation.Attach(ListCard);
        if ((App.Settings?.GetOption(SettingsStore.OptZebra, true) ?? true)
            && Application.Current.Resources.TryGetValue("AltRowBrush", out var brush) && brush is Brush alternate)
        {
            FilesView.AlternateRowBackground = alternate;
        }
        SyncSortDirection();
    }

    private MarqueeSelection? _marquee;

    protected override void OnNavigatedFrom(Microsoft.UI.Xaml.Navigation.NavigationEventArgs e)
    {
        base.OnNavigatedFrom(e);
        _marquee?.Dispose();
        ViewModel.ListApplied -= OnListApplied;
        ViewModel.RowRemoving -= OnRowRemoving;
        ViewModel.NotesReady -= OnNotesReady;
    }

    private BackendClient? Backend => App.Backend;

    protected override void OnNavigatedTo(Microsoft.UI.Xaml.Navigation.NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);
        _ = RefreshAsync("进入下载页");
    }

    private async Task RefreshAsync(string why)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.OnBackendError("downloads.list", $"后端未运行, 无法刷新 ({why})");
            return;
        }

        ViewModel.BeginList();
        await backend.DownloadsListAsync(repaired: ViewModel.ShowRepaired);
    }

    private async void ModeBar_SelectionChanged(SelectorBar sender, SelectorBarSelectionChangedEventArgs args)
        => await UiGuard.Run("切换下载页签", async () =>
        {
            ViewModel.ShowRepaired = ReferenceEquals(sender.SelectedItem, TabRepaired);
            await RefreshAsync("切换页签");
        });

    private async void Refresh_Click(object sender, RoutedEventArgs e) => await UiGuard.Run("刷新下载列表", async () => await RefreshAsync("点刷新"));

    // ------------------------------------------------------- 表头排序 --

    private void FilesView_Sorting(object? sender, TableViewSortingEventArgs e)
    {
        // 使用文件原始字节数和时间戳排序，并沿用跨页保存的排序方向。
        e.Handled = true;
        ViewModel.ToggleSort(e.Column.SortMemberPath switch
        {
            nameof(DownloadBookRow.Name) => "name",
            nameof(DownloadBookRow.SizeBytes) => "size",
            nameof(DownloadBookRow.ModifiedAt) => "time",
            _ => ""
        });
        SyncSortDirection();
    }

    private void SyncSortDirection()
    {
        foreach (var column in FilesView.Columns)
        {
            column.SortDirection = column.SortMemberPath == ViewModel.SortMember
                ? ViewModel.SortDescending ? SortDirection.Descending : SortDirection.Ascending
                : null;
        }
    }

    private void FilesView_RowContextFlyoutOpening(object? sender, TableViewRowContextFlyoutEventArgs e)
    {
        if (e.Flyout is MenuFlyout menu)
        {
            foreach (var item in menu.Items)
            {
                item.DataContext = e.Item;
            }
        }
    }

    private void OpenDir_Click(object sender, RoutedEventArgs e)
    {
        var dir = ViewModel.Dir;
        if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir))
        {
            ViewModel.OnBackendError("downloads", "下载目录还不存在, 先下载一本书或到设置页检查数据目录。");
            return;
        }

        try
        {
            Process.Start(new ProcessStartInfo("explorer.exe", $"\"{dir}\"") { UseShellExecute = true });
        }
        catch
        {
            ViewModel.OnBackendError("downloads", "打开下载目录失败。");
        }
    }

    private async void FilesView_CellDoubleTapped(object? sender, TableViewCellDoubleTappedEventArgs e)
        => await UiGuard.Run("打开已下载的书", async () =>
        {
            if (e.Item is DownloadBookRow row) await OpenRowAsync(row);
        });

    // ------------------------------------------------------- 行级右键菜单 --

    /// <summary>菜单项所在行: 先取 flyout 继承下来的 DataContext, 取不到再退回当前选中行。</summary>
    private DownloadBookRow? RowOf(object sender)
        => (sender as FrameworkElement)?.DataContext as DownloadBookRow ?? FilesView.SelectedItem as DownloadBookRow;

    private async void RowOpen_Click(object sender, RoutedEventArgs e) => await UiGuard.Run("打开已下载的书", async () => await OpenRowAsync(RowOf(sender)));

    private async Task OpenRowAsync(DownloadBookRow? row)
    {
        var backend = Backend;
        if (row is null || backend is null || !backend.IsRunning)
        {
            return;
        }

        await backend.DownloadsOpenAsync(row.Path, repaired: ViewModel.ShowRepaired);
    }

    private void RowReveal_Click(object sender, RoutedEventArgs e)
    {
        if (RowOf(sender) is not { } row)
        {
            return;
        }

        try
        {
            // /select, 让资源管理器打开目录并把这一本高亮出来
            Process.Start(new ProcessStartInfo("explorer.exe", $"/select,\"{row.Path}\"") { UseShellExecute = true });
        }
        catch
        {
            ViewModel.OnBackendError("downloads", "打开所在文件夹失败。");
        }
    }

    private async void RowDelete_Click(object sender, RoutedEventArgs e) => await UiGuard.Run("删除已下载的书", async () => await DeleteRowAsync(RowOf(sender)));

    /// <summary>
    /// v1.45.0 查看旁注: 发 downloads.notes (门禁只放行 repaired/), ack → 弹窗。
    /// 页面不在位时 ack 会静默丢 (弹窗无从展示), 所以点击才发, 不预取。
    /// </summary>
    private async void RowNotes_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("查看修复旁注", () => RowNotes_ClickAsync(sender, e));

    private async Task RowNotes_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (RowOf(sender) is not { } row || backend is null || !backend.IsRunning)
        {
            return;
        }

        ViewModel.Status = $"正在读取「{row.Name}」的旁注…";
        await backend.DownloadsNotesAsync(row.Path);
    }

    /// <summary>旁注 ack 到达: 弹窗展示 (核心.repair 写的 payload)。</summary>
    private async void OnNotesReady(string path, System.Text.Json.JsonElement notes)
        => await UiGuard.Run("展示修复旁注", async () =>
        {
            var name = ViewModel.Files.FirstOrDefault(f =>
                string.Equals(f.Path, path, StringComparison.OrdinalIgnoreCase))?.Name ?? "修复版";
            await NotesDialog.ShowAsync(name, notes, XamlRoot);
        });

    private async void Delete_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("删除选中的书", () => Delete_ClickAsync(sender, e));

    private async Task Delete_ClickAsync(object sender, RoutedEventArgs e)
    {
        // 框选/Ctrl/Shift 可多选: 0 本提示, 1 本走单本确认, 多本一次确认后逐个删除。
        var rows = FilesView.SelectedItems.OfType<DownloadBookRow>().ToList();
        if (rows.Count == 0)
        {
            ViewModel.OnBackendError("downloads.delete", "先在列表里选中要删除的书。");
            return;
        }
        if (rows.Count == 1)
        {
            await DeleteRowAsync(rows[0]);
            return;
        }

        if (!await ConfirmDialog.ShowAsync(
                $"删除这 {rows.Count} 本书?",
                $"「{rows[0].File}」等 {rows.Count} 个文件将从下载目录永久删除, 无法恢复。",
                "删除",
                XamlRoot))
        {
            return;
        }

        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.OnBackendError("downloads.delete", "后端未运行, 无法删除。");
            return;
        }
        foreach (var row in rows)
        {
            await backend.DownloadsDeleteAsync(row.Path, repaired: ViewModel.ShowRepaired);
        }
    }

    private async Task DeleteRowAsync(DownloadBookRow? row)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.OnBackendError("downloads.delete", "后端未运行, 无法删除。");
            return;
        }

        if (row is null)
        {
            ViewModel.OnBackendError("downloads.delete", "先在列表里选中要删除的书。");
            return;
        }

        if (!await ConfirmDialog.ShowAsync(
                "删除这本书?",
                $"「{row.File}」将从下载目录永久删除, 无法恢复。",
                "删除",
                XamlRoot))
        {
            return;
        }

        await backend.DownloadsDeleteAsync(row.Path, repaired: ViewModel.ShowRepaired);
    }

    // ------------------------------------------------------- 列表动画 --
    // ItemContainerTransitions 保持置空: 刷新是整表重建, 逐条入场动画正是当年
    // 撞过的 UI 线程洪流 (见 MainPage 同名注释)。这里只做两次「单对象」动画。

    private Storyboard? _listAnim;

    /// <summary>一轮列表数据落定: 整卡淡入+上滑, 无论行数多少只有一次动画。</summary>
    private void OnListApplied() => PlayListEntrance();

    private void PlayListEntrance()
    {
        _listAnim?.Stop();

        var tt = ListCard.RenderTransform as TranslateTransform ?? new TranslateTransform();
        ListCard.RenderTransform = tt;

        var sb = new Storyboard();

        var fade = new DoubleAnimationUsingKeyFrames();
        Storyboard.SetTarget(fade, ListCard);
        Storyboard.SetTargetProperty(fade, "Opacity");
        fade.KeyFrames.Add(new EasingDoubleKeyFrame { Value = 0, KeyTime = KeyTime.FromTimeSpan(TimeSpan.Zero) });
        fade.KeyFrames.Add(new EasingDoubleKeyFrame
            { Value = 1, KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(220)) });
        sb.Children.Add(fade);

        var rise = new DoubleAnimationUsingKeyFrames();
        Storyboard.SetTarget(rise, tt);
        Storyboard.SetTargetProperty(rise, "Y");
        rise.KeyFrames.Add(new EasingDoubleKeyFrame { Value = 14, KeyTime = KeyTime.FromTimeSpan(TimeSpan.Zero) });
        rise.KeyFrames.Add(new EasingDoubleKeyFrame
        {
            Value = 0,
            KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(240)),
            EasingFunction = new CubicEase { EasingMode = EasingMode.EaseOut },
        });
        sb.Children.Add(rise);

        _listAnim = sb;
        ListCard.Opacity = 0;
        sb.Begin();
    }

    /// <summary>删除 ack: 行容器淡出+左滑后再真正移除; 行未 realized (如已离开页面) 时直接移除兜底。</summary>
    private void OnRowRemoving(DownloadBookRow row)
    {
        if (FilesView.ContainerFromItem(row) is not ListViewItem container)
        {
            ViewModel.RemoveRow(row);
            return;
        }

        var tt = new TranslateTransform();
        container.RenderTransform = tt;

        var sb = new Storyboard();

        var fade = new DoubleAnimation { To = 0, Duration = new Duration(TimeSpan.FromMilliseconds(160)) };
        Storyboard.SetTarget(fade, container);
        Storyboard.SetTargetProperty(fade, "Opacity");
        sb.Children.Add(fade);

        var slide = new DoubleAnimation
        {
            To = -28,
            Duration = new Duration(TimeSpan.FromMilliseconds(180)),
            EasingFunction = new CubicEase { EasingMode = EasingMode.EaseIn },
        };
        Storyboard.SetTarget(slide, tt);
        Storyboard.SetTargetProperty(slide, "X");
        sb.Children.Add(slide);

        sb.Completed += (_, _) => ViewModel.RemoveRow(row);
        sb.Begin();
    }
}
