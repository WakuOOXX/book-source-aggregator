using System;
using System.Linq;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Controls.Primitives;
using Microsoft.UI.Xaml.Navigation;
using Windows.Storage;
using Windows.Storage.Pickers;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Views;

/// <summary>
/// 日志页 (v1.43): 全量运行日志, 来源 chips 筛选 + 导出 txt + 清空。
/// 数据由 EventRouter 投入 LogViewModel; 详细程度在设置页调整。
/// </summary>
public sealed partial class LogPage : Page
{
    public LogViewModel ViewModel { get; }

    public LogPage()
    {
        ViewModel = App.LogVM ?? new LogViewModel();
        DataContext = ViewModel;
        InitializeComponent();
    }

    protected override void OnNavigatedTo(NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);
        ViewModel.Rebuild();
        ScrollToBottom();
    }

    // ------------------------------------------------------------ 筛选/操作 --

    private void Chip_Click(object sender, RoutedEventArgs e)
    {
        if (sender is not ToggleButton chip)
        {
            return;
        }

        // chips 单选互斥: 点击已选中的保持, 其余取消。
        foreach (var tb in new[] { ChipAll, ChipVerify, ChipSearch, ChipDownload, ChipAuth, ChipBridge })
        {
            tb.IsChecked = tb == chip;
        }

        ViewModel.Filter = chip.Tag as string ?? "";
        ScrollToBottom();
    }

    private void Clear_Click(object sender, RoutedEventArgs e)
    {
        ViewModel.Clear();
    }

    private async void Export_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("导出日志", () => Export_ClickAsync(sender, e));

    private async Task Export_ClickAsync(object sender, RoutedEventArgs e)
    {
        var rows = ViewModel.ExportRows();
        if (rows.Count == 0)
        {
            ViewModel.Status = "当前筛选下没有日志可导出";
            return;
        }

        try
        {
            var picker = new FileSavePicker
            {
                SuggestedFileName = $"bookdl-运行日志-{DateTime.Now:yyyy-MM-dd-HHmmss}",
                SuggestedStartLocation = PickerLocationId.DocumentsLibrary,
            };
            picker.FileTypeChoices.Add("文本文件", new[] { ".txt" });

            // FileSavePicker 需要窗口句柄关联 (桌面应用)。
            var hwnd = WinRT.Interop.WindowNative.GetWindowHandle(App.Window);
            WinRT.Interop.InitializeWithWindow.Initialize(picker, hwnd);

            var file = await picker.PickSaveFileAsync();
            if (file is null)
            {
                return;
            }

            var lines = rows.Select(r =>
                $"[{r.Time}.{r.Ms}] [{r.ScopeLabel}] {r.Message}");
            await Windows.Storage.FileIO.WriteTextAsync(
                file, "\ufeff" + string.Join("\r\n", lines));
            ViewModel.Status = $"已导出 {rows.Count} 行日志";
        }
        catch (Exception ex)
        {
            ViewModel.Status = $"[失败] 导出失败: {ex.Message}";
        }
    }

    private void ScrollToBottom()
    {
        if (AutoScrollCheck?.IsChecked == true && LogList.Items.Count > 0)
        {
            LogList.ScrollIntoView(LogList.Items[^1]);
        }
    }
}
