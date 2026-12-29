using System;
using System.Linq;
using Microsoft.UI.Dispatching;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Navigation;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Views;

/// <summary>
/// 进程页 (v1.42): 后端下载/校验任务的镜像视图。
/// 进入页面拉 tasks.list 全量刷新 + config.get 回填限流策略; 1 秒心跳刷冷却倒计时
/// (仅页面可见时运行); 带 task_id 的事件由 EventRouter 增量归行, tasks.list 是兜底。
/// 操作按钮全部发命令, 行内状态由 ack/事件回推。
/// </summary>
public sealed partial class ProcessesPage : Page
{
    public ProcessesViewModel ViewModel { get; }

    /// <summary>冷却倒计时心跳 (页面可见时才跑)。</summary>
    private DispatcherQueueTimer? _tickTimer;

    public ProcessesPage()
    {
        ViewModel = App.ProcessesVM ?? new ProcessesViewModel();
        DataContext = ViewModel;
        InitializeComponent();

        // 必须给 SelectedValuePath/DisplayMemberPath: 否则下拉框显示记录原文
        // ("OptionItem { Value = auto, ... }"), 且 SelectedValue 是对象不是 "auto",
        // 切换策略会被 `is not string` 挡掉(v1.44.4)。
        PolicyCombo.DisplayMemberPath = "Label";
        PolicyCombo.SelectedValuePath = "Value";
        PolicyCombo.ItemsSource = ProcessesViewModel.Policies.ToList();
        PolicyCombo.SelectedValue = ViewModel.Policy;
        SpeedToggle.IsChecked = App.Settings?.GetOption(SettingsStore.OptSiteSpeedExpanded, false) ?? false;
        UpdateSpeedPanel();
        SpeedToggle.Checked += SpeedToggle_Changed;
        SpeedToggle.Unchecked += SpeedToggle_Changed;

        // policy.set ack / config.get 的 download_policy 回填后, 同步下拉选中项
        // (SelectionChanged 里值相同会早退, 不会回环)。
        ViewModel.PropertyChanged += OnViewModelPropertyChanged;

        // v1.43: 行内编辑提交 → site.set; 站点表变更 → 整表重拉。
        ViewModel.SiteEdited += OnSiteEdited;
        ViewModel.SiteChanged += OnSiteChanged;

        // v1.45.0: 卡片阴影 (只给卡片, 不给行) + 隔行变色。
        CardElevation.Attach(SitesCard);
        CardElevation.Attach(TasksCard);
        ZebraRowStyle.Attach(TasksView);
    }

    private void PageGrid_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        SitesView.MaxHeight = e.NewSize.Height < 470 ? 52 : 128;
    }

    // 表头跟随实际行宽，包含滚动条占位；列宽和显隐规则由同一处应用。
    private void TaskGrid_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        var grid = (Grid)sender;
        var width = e.NewSize.Width;
        if (grid != TaskHeader && width > 0 && TaskHeader.Parent is Border { ActualWidth: > 0 } header)
        {
            var left = grid.TransformToVisual(header).TransformPoint(default).X;
            var right = header.ActualWidth - left - width;
            var margin = new Thickness(Math.Max(0, left), 0, Math.Max(0, right), 0);
            if (!TaskHeader.Margin.Equals(margin))
            {
                TaskHeader.Margin = margin;
            }
        }

        bool showKind = width >= 730;
        bool showMode = width >= 930;
        var columns = grid.ColumnDefinitions;
        columns[0].Width = new GridLength(showKind ? 60 : 0);
        columns[1].Width = new GridLength(1, GridUnitType.Star);
        columns[2].Width = new GridLength(showMode ? 90 : 0);
        columns[3].Width = new GridLength(width >= 730 ? 124 : 88);
        columns[4].Width = new GridLength(width >= 730 ? 148 : 86);
        columns[5].Width = new GridLength(226);
        foreach (var source in grid.Children.OfType<Grid>().Where(c => Grid.GetColumn(c) == 1))
        {
            source.ColumnDefinitions[1].Width = new GridLength(showMode ? 136 : 0);
        }
        if (grid == TaskHeader)
        {
            SourceHeader.Visibility = showMode ? Visibility.Visible : Visibility.Collapsed;
        }
        foreach (FrameworkElement child in grid.Children)
        {
            int column = Grid.GetColumn(child);
            if (column == 0 || column == 2)
                child.Visibility = (column == 0 ? showKind : showMode) ? Visibility.Visible : Visibility.Collapsed;
        }
    }

    private void SpeedToggle_Changed(object sender, RoutedEventArgs e)
    {
        UpdateSpeedPanel();
        App.Settings?.SetOption(SettingsStore.OptSiteSpeedExpanded, SpeedToggle.IsChecked == true);
    }

    private void UpdateSpeedPanel()
    {
        bool expanded = SpeedToggle.IsChecked == true;
        SpeedContent.Visibility = expanded ? Visibility.Visible : Visibility.Collapsed;
        SpeedChevron.Glyph = expanded ? "\uE70E" : "\uE70D";
    }

    private BackendClient? Backend => App.Backend;

    protected override void OnNavigatedTo(NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);

        _ = RefreshAsync();
        _ = SendConfigGetAsync();
        _ = SendSiteListAsync();

        // 1 秒心跳: 刷新冷却倒计时 (VM.Tick), 页面离开即停。
        var dispatcher = DispatcherQueue.GetForCurrentThread();
        _tickTimer = dispatcher.CreateTimer();
        _tickTimer.Interval = TimeSpan.FromSeconds(1);
        _tickTimer.IsRepeating = true;
        _tickTimer.Tick += (_, _) => ViewModel.Tick();
        _tickTimer.Start();
    }

    protected override void OnNavigatedFrom(NavigationEventArgs e)
    {
        base.OnNavigatedFrom(e);
        if (_tickTimer is not null)
        {
            _tickTimer.Stop();
            _tickTimer = null;
        }

        ViewModel.PropertyChanged -= OnViewModelPropertyChanged;
        // v1.44: 这两个订阅原先只在构造器挂、不退订, 页面实例会被单例 VM 滞留。
        ViewModel.SiteEdited -= OnSiteEdited;
        ViewModel.SiteChanged -= OnSiteChanged;
    }

    // --------------------------------------------------- 站点速度表 (v1.43) --

    private async void OnSiteEdited((string Host, string Policy, int? Workers) edit)
        => await Services.UiGuard.Run("修改站点速度", () => OnSiteEditedAsync(edit));

    private async Task OnSiteEditedAsync((string Host, string Policy, int? Workers) edit)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            return;
        }

        await backend.SiteSetAsync(edit.Host, edit.Policy, edit.Workers);
        // ack → EventRouter OnSiteChanged → 重拉 site.list。
    }

    private void OnSiteChanged()
    {
        _ = SendSiteListAsync();
    }

    private async void AddSite_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("添加站点速度", () => AddSite_ClickAsync(sender, e));

    private async Task AddSite_ClickAsync(object sender, RoutedEventArgs e)
    {
        // 域名输入: 用 ContentDialog 内嵌 TextBox (正式版与演示一致)。
        var input = new TextBox { PlaceholderText = "example.com" };
        var dialog = new ContentDialog
        {
            XamlRoot = XamlRoot,
            Title = "添加站点",
            Content = input,
            PrimaryButtonText = "添加",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Primary,
        };
        var result = await dialog.ShowAsync();
        var host = (input.Text ?? "").Trim().ToLowerInvariant();
        if (result != ContentDialogResult.Primary || host.Length == 0)
        {
            return;
        }

        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            return;
        }

        await backend.SiteSetAsync(host, policy: "auto", workers: 10);
    }

    private async void RemoveSite_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("移除站点速度", () => RemoveSite_ClickAsync(sender, e));

    private async Task RemoveSite_ClickAsync(object sender, RoutedEventArgs e)
    {
        var host = (sender as FrameworkElement)?.DataContext as SiteRow;
        if (host is null || Backend is not { } backend || !backend.IsRunning)
        {
            return;
        }

        await backend.SiteRemoveAsync(host.Host);
    }

    private async System.Threading.Tasks.Task SendSiteListAsync()
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            return;
        }

        await backend.SiteListAsync();
    }

    private void OnViewModelPropertyChanged(object? sender, System.ComponentModel.PropertyChangedEventArgs e)
    {
        if (e.PropertyName == nameof(ProcessesViewModel.Policy))
        {
            PolicyCombo.SelectedValue = ViewModel.Policy;
        }
        else if (e.PropertyName == nameof(ProcessesViewModel.IsEmpty) && ViewModel.IsEmpty)
        {
            TaskHeader.Margin = new Thickness(0);
        }
    }

    private async System.Threading.Tasks.Task RefreshAsync()
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.Status = "后端未运行，无法读取后台任务。";
            return;
        }

        await backend.TasksListAsync();
    }

    private async System.Threading.Tasks.Task SendConfigGetAsync()
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            return;
        }

        // config.get ack 的 download_policy 回填限流策略下拉。
        await backend.ConfigGetAsync();
    }

    // ------------------------------------------------------------ 顶部操作 --

    private async void PolicyCombo_SelectionChanged(object sender, SelectionChangedEventArgs e)
        => await Services.UiGuard.Run("切换限流策略", () => PolicyCombo_SelectionChangedAsync(sender, e));

    private async Task PolicyCombo_SelectionChangedAsync(object sender, SelectionChangedEventArgs e)
    {
        if (PolicyCombo.SelectedValue is not string policy
            || policy == ViewModel.Policy)
        {
            return;
        }

        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.Status = "后端未运行, 无法设置限流策略。";
            return;
        }

        await backend.PolicySetAsync(policy);
        // ack → VM.ApplyPolicy (以服务端确认为准)。
    }

    private async void ClearDone_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("清理已结束任务", () => ClearDone_ClickAsync(sender, e));

    private async Task ClearDone_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.Status = "后端未运行, 无法清理。";
            return;
        }

        await backend.TasksClearAsync();
        // ack (removed 列表) → VM 就地移除对应行。
    }

    // ------------------------------------------------------------ 行内操作 --

    private TaskRow? RowOf(object sender)
        => (sender as FrameworkElement)?.DataContext as TaskRow;

    /// <summary>组头按钮所在分组 (停止整批用)。</summary>
    private TaskGroup? GroupOf(object sender)
        => (sender as FrameworkElement)?.DataContext as TaskGroup;

    private void Expand_Click(object sender, RoutedEventArgs e)
    {
        if (GroupOf(sender) is { } group) group.IsExpanded = !group.IsExpanded;
    }

    private async void PauseBatch_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("暂停或继续批次", async () =>
        {
            if (GroupOf(sender) is { BatchId: { } id } group && Backend is { IsRunning: true } backend)
            {
                await backend.TaskPauseBatchAsync(id, group.ShowBatchPause);
                await backend.TasksListAsync();
            }
        });

    private async void StopBatch_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("停止整批", () => StopBatch_ClickAsync(sender, e));

    private async Task StopBatch_ClickAsync(object sender, RoutedEventArgs e)
    {
        if (GroupOf(sender) is not { BatchId: { } batchId } group
            || Backend is not { } backend || !backend.IsRunning)
        {
            return;
        }

        if (!await Services.ConfirmDialog.ShowAsync(
                $"停止这一批的 {group.RunningCount} 个任务?",
                "整批下载会被取消, 已下载完的书不受影响。",
                "停止整批",
                XamlRoot))
        {
            return;
        }

        await backend.TaskStopBatchAsync(batchId);
        // ack (batch_id/count) → VM.ApplyStopBatchAck; 子任务各自收尾为 cancel。
        await backend.TasksListAsync();
    }

    private async void Pause_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("暂停任务", () => Pause_ClickAsync(sender, e));

    private async Task Pause_ClickAsync(object sender, RoutedEventArgs e)
    {
        if (RowOf(sender) is not { } row || Backend is not { } backend || !backend.IsRunning)
        {
            return;
        }

        if (row.KindRaw == "search")
        {
            App.MainVM?.SetSearchPaused(row.Id, true);
            ViewModel.ApplyPauseAck(row.Id, true);
        }
        await backend.TaskPauseAsync(row.Id, value: true);
    }

    private async void Resume_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("继续任务", () => Resume_ClickAsync(sender, e));

    private async Task Resume_ClickAsync(object sender, RoutedEventArgs e)
    {
        if (RowOf(sender) is not { } row || Backend is not { } backend || !backend.IsRunning)
        {
            return;
        }

        await backend.TaskPauseAsync(row.Id, value: false);
        if (row.KindRaw == "download") await backend.TasksListAsync();
    }

    private async void Stop_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("停止任务", () => Stop_ClickAsync(sender, e));

    private async Task Stop_ClickAsync(object sender, RoutedEventArgs e)
    {
        if (RowOf(sender) is not { } row || Backend is not { } backend || !backend.IsRunning)
        {
            return;
        }

        if (row.KindRaw == "download")
        {
            await backend.TaskSuspendAsync(row.Id);
            await backend.TasksListAsync();
            return;
        }
        if (row.KindRaw == "search")
        {
            App.MainVM?.StopSearch(row.Id);
            ViewModel.ApplyStopAck(row.Id);
        }
        await backend.TaskStopAsync(row.Id);
        // 中断后立即全量刷新一次, 让 cancel 态尽快落表 (后端收尾是异步的)。
        await backend.TasksListAsync();
    }

    private async void Cancel_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("取消下载", async () =>
        {
            if (RowOf(sender) is { } row && Backend is { IsRunning: true } backend)
            {
                await backend.TaskStopAsync(row.Id);
                await backend.TasksListAsync();
            }
        });

    private async void RemoveBatch_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("移除批次记录", async () =>
        {
            if (GroupOf(sender) is not { ShowRemoveBatch: true } group || Backend is not { IsRunning: true } backend)
                return;

            foreach (int id in group.Children.Select(child => child.Id).ToArray())
                await backend.TaskRemoveAsync(id);
        });

    private async void Remove_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("移除任务", () => Remove_ClickAsync(sender, e));

    private async Task Remove_ClickAsync(object sender, RoutedEventArgs e)
    {
        if (RowOf(sender) is not { } row || Backend is not { } backend || !backend.IsRunning)
        {
            return;
        }

        await backend.TaskRemoveAsync(row.Id);
        // removed=false (仍在收尾) 时 ack 不移行, 状态行提示稍后再试。
    }

    private void OpenSearch_Click(object sender, RoutedEventArgs e)
    {
        if (RowOf(sender) is not { } row)
        {
            return;
        }

        if (App.MainVM is not { } vm || vm.SessionOf(row.Id) is null)
        {
            ViewModel.Status = "该搜索会话已失效，请重新搜索。";
            return;
        }
        vm.SwitchSession(row.Id);
        (App.Window as MainWindow)?.NavigateToTag("search");
    }

    /// <summary>返回校验: 带 ardone 记下的报告文件名进校验页并拉报告。</summary>
    private void OpenReview_Click(object sender, RoutedEventArgs e)
    {
        if (RowOf(sender) is not { } row)
        {
            return;
        }

        (App.Window as MainWindow)?.NavigateToReviewWithReport(row.ReportFileName);
    }
}
