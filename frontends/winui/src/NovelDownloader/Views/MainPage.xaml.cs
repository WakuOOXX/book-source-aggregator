using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;

using Microsoft.UI.Xaml.Navigation;
using NovelDownloader.Models;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Views;

/// <summary>
/// 页面一: 搜索 (主页面)。
/// M1: 绑定 BackendClient (经 App.Backend) 与共享 MainViewModel (经 App.MainVM)。
/// 事件 → UI 由 Services/EventRouter 在 UI 线程上驱动 VM, 本页只做交互入口与选择同步。
/// M2: 下载选中按钮 → send download 命令。
/// </summary>
public sealed partial class MainPage : Page
{
    public MainViewModel ViewModel { get; }

    public MainPage()
    {
        ViewModel = App.MainVM ?? new MainViewModel();
        DataContext = ViewModel;
        InitializeComponent();

        // Esc = 取消框选/清空选择 (沿用旧习惯)。
        AddHandler(UIElement.KeyDownEvent, new KeyEventHandler(OnPageKeyDown), true);

        InitMarquee();

        // 下载完成反馈: VM 在 UI 线程上发事件, 页面做徽标淡入淡出 (页面销毁时退订)。
        ViewModel.DownloadFinished += OnDownloadFinished;
        ViewModel.PropertyChanged += OnViewModelChanged;
        UpdateMoreLabel();
    }

    protected override void OnNavigatedFrom(NavigationEventArgs e)
    {
        base.OnNavigatedFrom(e);
        _marquee?.Dispose();
        ViewModel.DownloadFinished -= OnDownloadFinished;
        ViewModel.PropertyChanged -= OnViewModelChanged;
        _doneTimer?.Stop();
        DownloadDoneBadge.IsOpen = false;
    }

    private BackendClient? Backend => App.Backend;

    private void SearchLayout_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        var width = e.NewSize.Width;
        var compact = width < 720;
        var overflow = width < 900;
        SearchHeading.Visibility = e.NewSize.Height < 460 ? Visibility.Collapsed : Visibility.Visible;
        Filters.Visibility = compact ? Visibility.Collapsed : Visibility.Visible;
        SelectionTools.Visibility = overflow ? Visibility.Collapsed : Visibility.Visible;
        MoreButton.Visibility = overflow ? Visibility.Visible : Visibility.Collapsed;
        MoreFilters.Visibility = compact ? Visibility.Visible : Visibility.Collapsed;
        DownloadInfo.MaxWidth = width * 0.44;
        StatusCounter.MaxWidth = width * 0.24;
        UpdateMoreLabel();
    }

    private void OnViewModelChanged(object? sender, System.ComponentModel.PropertyChangedEventArgs args)
    {
        if (args.PropertyName == nameof(ViewModel.Hits)) _marquee?.Cancel();
        if (args.PropertyName is nameof(ViewModel.Fuzzy) or nameof(ViewModel.RelatedOnly)
            or nameof(ViewModel.DeepOnly) or nameof(ViewModel.SourceGroup))
            UpdateMoreLabel();
    }

    private void UpdateMoreLabel()
    {
        var enabled = (ViewModel.Fuzzy ? 1 : 0) + (ViewModel.RelatedOnly ? 1 : 0)
                    + (ViewModel.DeepOnly ? 1 : 0) + (ViewModel.SourceGroup == "全部" ? 0 : 1);
        MoreButton.Content = Filters.Visibility == Visibility.Collapsed ? $"更多 · 已启用 {enabled}" : "更多";
    }

    private void More_Opening(object? sender, object args)
    {
        MorePanel.DataContext = ViewModel;
    }

    // 首次布局及虚拟化回收后的行都按自身视口排版。滚动条占位由真实行宽反映到表头。
    private void ResultGrid_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        var grid = (Grid)sender;
        if (grid != ResultColumns && ResultColumns.Parent is Border header && header.ActualWidth > 0)
        {
            var left = grid.TransformToVisual(header).TransformPoint(default).X;
            var right = header.ActualWidth - left - e.NewSize.Width;
            ResultColumns.Margin = new Thickness(Math.Max(0, left), 0, Math.Max(0, right), 0);
        }

        var width = e.NewSize.Width;
        if (grid.ColumnDefinitions.Count == 0)
        {
            for (var i = 0; i < grid.Children.Count; i++)
                grid.ColumnDefinitions.Add(new ColumnDefinition());
        }
        var weights = new[] { 2.6, 1, width < 640 ? 0 : 0.9, width < 480 ? 0 : 1.5, 1.2 };
        for (var i = 0; i < weights.Length; i++)
        {
            grid.Children[i].Visibility = weights[i] == 0 ? Visibility.Collapsed : Visibility.Visible;
            grid.ColumnDefinitions[i].Width = new GridLength(weights[i], GridUnitType.Star);
        }
    }

    // ----------------------------------------------------------- 搜索入口 --

    private void SearchBox_QuerySubmitted(AutoSuggestBox sender,
                                          AutoSuggestBoxQuerySubmittedEventArgs args)
    {
        _ = StartSearchAsync();
    }

    private void SearchButton_Click(object sender, RoutedEventArgs e)
    {
        // v1.43 多会话: 搜索中再点一次即发起新会话, 旧会话转入进程页继续跑。
        _ = StartSearchAsync();
    }

    /// <summary>停止当前正在查看的会话 (其余会话去进程页逐个停止)。</summary>
    private void StopCurrent_Click(object sender, RoutedEventArgs e)
    {
        if (ViewModel.CurrentSearchTaskId is not { } tid || Backend is not { } backend
            || !backend.IsRunning)
        {
            return;
        }

        ViewModel.StopSearch(tid);
        _ = backend.TaskStopAsync(tid);
    }

    private async System.Threading.Tasks.Task StartSearchAsync()
    {
        var keyword = (SearchBox.Text ?? string.Empty).Trim();
        if (keyword.Length == 0)
        {
            ViewModel.AppendLog("请输入搜索关键词。");
            return;
        }

        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AppendLog("[失败] 后端未运行, 无法搜索。");
            return;
        }

        ViewModel.BeginSearch(keyword);
        SearchBox.Text = keyword;

        await backend.SearchAsync(
            keyword,
            fuzzy: ViewModel.Fuzzy,
            rel: ViewModel.RelatedOnly,
            domain: ViewModel.Domain,
            deepOnly: ViewModel.DeepOnly,
            group: ViewModel.SourceGroup,
            workers: ViewModel.SearchWorkers);

        // 后续进度/命中/结算全部由 EventRouter 的 hit / sprog / sres 事件驱动。
    }

    // v1.43: StopSearchAsync(cmd=stop) 已废弃 —— 停止走 StopCurrent_Click
    // (task.stop 归当前会话) 或进程页逐个停止。

    // ----------------------------------------------------------- 选择操作 --

    private void SelectAll_Click(object sender, RoutedEventArgs e)
    {
        ResultsView.SelectedItems.Clear();
        foreach (var item in ResultsView.Items)
        {
            ResultsView.SelectedItems.Add(item);
        }
    }

    private void InvertSelection_Click(object sender, RoutedEventArgs e)
    {
        var current = ResultsView.SelectedItems.Cast<object>().ToHashSet();
        ResultsView.SelectedItems.Clear();
        foreach (var item in ResultsView.Items)
        {
            if (!current.Contains(item))
            {
                ResultsView.SelectedItems.Add(item);
            }
        }
    }

    private void ClearSelection_Click(object sender, RoutedEventArgs e) => ResultsView.SelectedItems.Clear();

    private void ResultsView_SelectionChanged(object sender, SelectionChangedEventArgs args)
    {
        ViewModel.SelectedCount = ResultsView.SelectedItems.Count;
    }

    private void OnPageKeyDown(object sender, KeyRoutedEventArgs e)
    {
        if (e.Key == Windows.System.VirtualKey.Escape &&
            (!e.Handled || _marquee?.IsRangeGestureActive == true))
        {
            _marquee?.Cancel();
            ResultsView.SelectedItems.Clear();
            e.Handled = true;
        }
    }

    // ------------------------------------------------- 桌面式框选 (B3) --
    // 实现在 MarqueeSelection (搜索页/下载页共用): 行上/行间/卡片内空白按住
    // 拖动起框、按连续结果行选中、贴边自动滚动、Ctrl 并集。

    private MarqueeSelection? _marquee;

    private void InitMarquee() =>
        _marquee = new MarqueeSelection(ResultsView, ResultsCard, MarqueeCanvas, MarqueeRect, useRowRange: true);

    // ------------------------------------------------------------- 下载 (M2) --

    private async void Download_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("下载选中书籍", DownloadSelectionAsync);

    private async System.Threading.Tasks.Task DownloadSelectionAsync()
    {
        if (ViewModel.IsDownloading)
        {
            // 停止下载
            await StopDownloadAsync();
            return;
        }

        var selectedHits = ResultsView.SelectedItems
            .Cast<HitItem>()
            .ToList();

        if (selectedHits.Count == 0)
        {
            ViewModel.AppendLog("请先选中要下载的书目。");
            return;
        }

        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AppendLog("[失败] 后端未运行, 无法下载。");
            return;
        }

        var mode = ViewModel.DownloadMode ?? "万里挑一";
        var fmt = ViewModel.ExportFormat ?? "TXT";
        // 输出目录以后端 hello 的 default_out 为准; 未握手时回退本地 downloads 目录。
        var outDir = string.IsNullOrEmpty(ViewModel.OutDir)
            ? System.IO.Path.Combine(AppContext.BaseDirectory, "downloads")
            : ViewModel.OutDir;

        var requestId = ViewModel.BeginDownload(selectedHits.Count, mode, fmt);
        try
        {
            await backend.DownloadAsync(selectedHits, mode, fmt, outDir,
                workers: ViewModel.DownloadWorkers, requestId: requestId);
        }
        catch (Exception error)
        {
            ViewModel.RejectDownload(requestId, error.Message);
        }
    }

    private async System.Threading.Tasks.Task StopDownloadAsync()
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            return;
        }

        // 未受理时由任务回执处理待发的停止请求。
        ViewModel.RequestDownloadStop();
        if (ViewModel.CurrentDownloadBatchId is { } batchId)
        {
            await backend.TaskStopBatchAsync(batchId);
        }
    }

    private DispatcherTimer? _doneTimer;

    private void OnDownloadFinished(int okCount, int failCount)
    {
        DownloadDoneBadge.Message = failCount > 0
            ? $"下载完成 · 成功 {okCount} 本, 失败 {failCount} 本"
            : $"下载完成 · 成功 {okCount} 本";
        DownloadDoneBadge.Background = (Brush)Application.Current.Resources[failCount > 0 ? "DangerLightBrush" : "AccentLightBrush"];
        DownloadDoneBadge.Foreground = (Brush)Application.Current.Resources[failCount > 0 ? "DangerBrush" : "AccentTextBrush"];

        DownloadDoneBadge.Severity = failCount > 0 ? InfoBarSeverity.Warning : InfoBarSeverity.Success;
        DownloadDoneBadge.IsOpen = true;

        _doneTimer?.Stop();
        if (failCount > 0) return;

        if (_doneTimer is null)
        {
            _doneTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(3) };
            _doneTimer.Tick += (_, _) =>
            {
                _doneTimer.Stop();
                DownloadDoneBadge.IsOpen = false;
            };
        }
        _doneTimer.Start();
    }
}
