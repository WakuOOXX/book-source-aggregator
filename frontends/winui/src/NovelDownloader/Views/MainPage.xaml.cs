using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Animation;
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
        KeyDown += OnPageKeyDown;

        InitMarquee();

        // 下载完成反馈: VM 在 UI 线程上发事件, 页面做徽标淡入淡出 (页面销毁时退订)。
        ViewModel.DownloadFinished += OnDownloadFinished;
    }

    protected override void OnNavigatedFrom(NavigationEventArgs e)
    {
        base.OnNavigatedFrom(e);
        _marquee?.Dispose();
        ViewModel.DownloadFinished -= OnDownloadFinished;
    }

    private BackendClient? Backend => App.Backend;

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
        if (e.Key == Windows.System.VirtualKey.Escape)
        {
            ResultsView.SelectedItems.Clear();
            e.Handled = true;
        }
    }

    // ------------------------------------------------- 桌面式框选 (B3) --
    // 实现在 MarqueeSelection (搜索页/下载页共用): 行上/行间/卡片内空白按住
    // 拖动起框、屏幕锚定选框、贴边自动滚动、Ctrl 并集、交互控件让路。

    private MarqueeSelection? _marquee;

    private void InitMarquee() =>
        _marquee = new MarqueeSelection(ResultsView, ResultsCard, MarqueeCanvas, MarqueeRect);

    // ------------------------------------------------------------- 下载 (M2) --

    private void Download_Click(object sender, RoutedEventArgs e)
    {
        if (ViewModel.IsDownloading)
        {
            // 停止下载
            _ = StopDownloadAsync();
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

        ViewModel.BeginDownload(selectedHits.Count, mode, fmt);
        _ = backend.DownloadAsync(selectedHits, mode, fmt, outDir,
            workers: ViewModel.DownloadWorkers);
    }

    private async System.Threading.Tasks.Task StopDownloadAsync()
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            return;
        }

        // v1.43 修复: 下载是任务, 停止发 task.stop (旧 cmd=stop 只停单槽重操作)。
        ViewModel.RequestDownloadStop();
        if (ViewModel.CurrentDownloadTaskId is { } tid)
        {
            await backend.TaskStopAsync(tid);
        }
        else
        {
            await backend.StopAsync();      // 兜底: 任务 id 未知时停单槽重操作
        }
    }

    // ------------------------------------------------- 下载完成徽标 (纯文字) --

    private Storyboard? _doneBadgeAnim;

    private void OnDownloadFinished(int okCount, int failCount)
    {
        DownloadDoneText.Text = failCount > 0
            ? $"下载完成 · 成功 {okCount} 本, 失败 {failCount} 本"
            : $"下载完成 · 成功 {okCount} 本";
        DownloadDoneBadge.Background = (Brush)Application.Current.Resources[failCount > 0 ? "DangerLightBrush" : "AccentLightBrush"];
        DownloadDoneText.Foreground = (Brush)Application.Current.Resources[failCount > 0 ? "DangerBrush" : "AccentTextBrush"];

        ShowDoneBadge();
    }

    /// <summary>
    /// 徽标淡入 → 停留 ~2.3s → 淡出收起。只动 Opacity/RenderTransform, 不碰布局属性。
    /// </summary>
    private void ShowDoneBadge()
    {
        _doneBadgeAnim?.Stop();

        var tt = DownloadDoneBadge.RenderTransform as TranslateTransform ?? new TranslateTransform();
        DownloadDoneBadge.RenderTransform = tt;

        var sb = new Storyboard();

        var opacity = new DoubleAnimationUsingKeyFrames();
        Storyboard.SetTarget(opacity, DownloadDoneBadge);
        Storyboard.SetTargetProperty(opacity, "Opacity");
        opacity.KeyFrames.Add(new EasingDoubleKeyFrame { Value = 0, KeyTime = KeyTime.FromTimeSpan(TimeSpan.Zero) });
        opacity.KeyFrames.Add(new EasingDoubleKeyFrame
            { Value = 1, KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(200)) });
        opacity.KeyFrames.Add(new EasingDoubleKeyFrame
            { Value = 1, KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(2500)) });
        opacity.KeyFrames.Add(new EasingDoubleKeyFrame
        {
            Value = 0,
            KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(2900)),
            EasingFunction = new CubicEase { EasingMode = EasingMode.EaseIn },
        });
        sb.Children.Add(opacity);

        var rise = new DoubleAnimationUsingKeyFrames();
        Storyboard.SetTarget(rise, tt);
        Storyboard.SetTargetProperty(rise, "Y");
        rise.KeyFrames.Add(new EasingDoubleKeyFrame { Value = 8, KeyTime = KeyTime.FromTimeSpan(TimeSpan.Zero) });
        rise.KeyFrames.Add(new EasingDoubleKeyFrame
        {
            Value = 0,
            KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(220)),
            EasingFunction = new CubicEase { EasingMode = EasingMode.EaseOut },
        });
        sb.Children.Add(rise);

        var captured = sb;
        sb.Completed += (_, _) =>
        {
            // 快速连发时只认当前这轮动画的收尾, 防止旧 Completed 把新徽标藏掉。
            if (ReferenceEquals(_doneBadgeAnim, captured))
            {
                DownloadDoneBadge.Visibility = Visibility.Collapsed;
            }
        };

        _doneBadgeAnim = sb;
        DownloadDoneBadge.Opacity = 0;
        DownloadDoneBadge.Visibility = Visibility.Visible;
        sb.Begin();
    }
}
