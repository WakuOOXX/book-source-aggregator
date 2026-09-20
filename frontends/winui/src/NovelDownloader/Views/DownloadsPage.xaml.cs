using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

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
        await backend.DownloadsListAsync();
    }

    private async void Refresh_Click(object sender, RoutedEventArgs e) => await RefreshAsync("点刷新");

    // ------------------------------------------------------- 表头排序 --

    private void SortName_Click(object sender, RoutedEventArgs e) => ViewModel.ToggleSort("name");

    private void SortSize_Click(object sender, RoutedEventArgs e) => ViewModel.ToggleSort("size");

    private void SortTime_Click(object sender, RoutedEventArgs e) => ViewModel.ToggleSort("time");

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

    private async void FilesView_DoubleTapped(object sender, DoubleTappedRoutedEventArgs e)
        => await OpenRowAsync(FilesView.SelectedItem as DownloadBookRow);

    // ------------------------------------------------------- 行级右键菜单 --

    /// <summary>菜单项所在行: 先取 flyout 继承下来的 DataContext, 取不到再退回当前选中行。</summary>
    private DownloadBookRow? RowOf(object sender)
        => (sender as FrameworkElement)?.DataContext as DownloadBookRow ?? FilesView.SelectedItem as DownloadBookRow;

    private async void RowOpen_Click(object sender, RoutedEventArgs e) => await OpenRowAsync(RowOf(sender));

    private async Task OpenRowAsync(DownloadBookRow? row)
    {
        var backend = Backend;
        if (row is null || backend is null || !backend.IsRunning)
        {
            return;
        }

        await backend.DownloadsOpenAsync(row.Path);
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

    private async void RowDelete_Click(object sender, RoutedEventArgs e) => await DeleteRowAsync(RowOf(sender));

    private async void Delete_Click(object sender, RoutedEventArgs e)
        => await DeleteRowAsync(FilesView.SelectedItem as DownloadBookRow);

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

        await backend.DownloadsDeleteAsync(row.Path);
    }
}
