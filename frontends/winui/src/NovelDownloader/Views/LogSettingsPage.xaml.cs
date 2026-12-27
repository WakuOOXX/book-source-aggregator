using System;
using System.Diagnostics;
using System.IO;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Navigation;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Views;

/// <summary>
/// 日志与设置页: 外观区主题三选经 App.ApplyTheme 即时生效并持久化;
/// 关于区读后端 hello; 数据区接后端 data.setdir / cache.clear / data.clear
/// (破坏性操作先弹确认框列清删什么留什么)。
/// 日志区已移至 MainWindow 全局面板, 任何页面可见。
/// </summary>
public sealed partial class LogSettingsPage : Page
{
    public LogSettingsViewModel ViewModel { get; }

    public LogSettingsPage()
    {
        ViewModel = App.LogSettingsVM ?? new LogSettingsViewModel(App.Settings);
        DataContext = ViewModel;
        ViewModel.DirMigrated += OnDirMigrated;
        ViewModel.ClearFinished += OnClearFinished;
        InitializeComponent();
        SettingsNavigation.SelectedIndex = 0;
    }

    protected override void OnNavigatedFrom(Microsoft.UI.Xaml.Navigation.NavigationEventArgs e)
    {
        base.OnNavigatedFrom(e);
        // VM 是 App 级单例、页面每次导航新建: 离开即退订防实例滞留 (v1.44 对齐成对纪律)。
        ViewModel.DirMigrated -= OnDirMigrated;
        ViewModel.ClearFinished -= OnClearFinished;
    }

    protected override void OnNavigatedTo(Microsoft.UI.Xaml.Navigation.NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);

        // 主题 RadioButton 初值 = 当前记忆主题 (Checked 处理器在初值设置时同步执行, 无害)。
        switch (ViewModel.Theme)
        {
            case ThemeMode.Light:
                ThemeLightRadio.IsChecked = true;
                break;
            case ThemeMode.Dark:
                ThemeDarkRadio.IsChecked = true;
                break;
            default:
                ThemeSystemRadio.IsChecked = true;
                break;
        }

        // v1.43: 日志详细程度 / 导出格式 radio 初值 = 当前 VM 记忆值。
        switch (App.LogVM?.Level ?? "std")
        {
            case "brief":
                LogLevelBrief.IsChecked = true;
                break;
            case "detail":
                LogLevelDetail.IsChecked = true;
                break;
            default:
                LogLevelStd.IsChecked = true;
                break;
        }

        if (App.MainVM?.ExportFormat == "EPUB")
        {
            ExportEpubRadio.IsChecked = true;
        }
        else
        {
            ExportTxtRadio.IsChecked = true;
        }

        // v1.45.0: 归一化开关初值 = settings 记忆(等价层默认开, 数字写法默认关)。
        if (App.Settings is { } st)
        {
            NormEquivToggle.IsOn = st.GetOption(SettingsStore.OptNormEquiv, true);
            NormDigitsToggle.IsOn = st.GetOption(SettingsStore.OptNormDigits, false);
            ZebraToggle.IsOn = st.GetOption(SettingsStore.OptZebra, true);
        }
    }

    // --------------------------------------------------------- 文本归一化 --

    private void Ads_Click(object sender, RoutedEventArgs e)
        => OpenRules("ads", AdsButton);

    private void ReadingRules_Click(object sender, RoutedEventArgs e)
        => OpenRules("reading", ReadingRulesButton);

    private sealed record SettingsLocation(
        string? Category, string Query, bool LogExpanded, bool WorkersExpanded,
        double Offset, string SourceButton);

    private void OpenRules(string tab, Button source)
    {
        var location = new SettingsLocation(
            (SettingsNavigation.SelectedItem as ListBoxItem)?.Tag as string,
            SettingsSearch.Text, LogExpander.IsExpanded, WorkersExpander.IsExpanded,
            SettingsScroll.VerticalOffset, source.Name);
        var frame = Frame;
        if (!frame.Navigate(typeof(ReadingRulesPage), tab))
            return;

        // 返回会创建新的设置页。只在规则页的下一次导航中使用快照，避免串到其他入口。
        frame.Navigated += OnLeavingRules;
        void OnLeavingRules(object sender, NavigationEventArgs args)
        {
            frame.Navigated -= OnLeavingRules;
            if (args.NavigationMode == NavigationMode.Back && args.Content is LogSettingsPage page)
                page.Loaded += RestoreOnLoad;
        }

        void RestoreOnLoad(object sender, RoutedEventArgs args)
        {
            var page = (LogSettingsPage)sender;
            page.Loaded -= RestoreOnLoad;
            page.RestoreLocation(location);
        }
    }

    private void RestoreLocation(SettingsLocation location)
    {
        // 先选分类再填查询，避免分类变更清空搜索。最后覆盖搜索触发的自动展开。
        foreach (ListBoxItem item in SettingsNavigation.Items)
        {
            if (item.Tag as string != location.Category) continue;
            SettingsNavigation.SelectedItem = item;
            break;
        }
        SettingsSearch.Text = location.Query;
        ApplySettingsFilter();
        var source = location.SourceButton == nameof(AdsButton) ? AdsButton : ReadingRulesButton;
        // Frame 在返回过渡中会将默认焦点给首个输入框。仅重定向本次进入页面的焦点。
        GettingFocus += OnInitialFocus;
        void OnInitialFocus(UIElement sender, Microsoft.UI.Xaml.Input.GettingFocusEventArgs args)
        {
            GettingFocus -= OnInitialFocus;
            if (args.NewFocusedElement == SettingsSearch && source.ActualHeight > 0)
                args.TrySetNewFocusedElement(source);
        }

        DispatcherQueue.TryEnqueue(Microsoft.UI.Dispatching.DispatcherQueuePriority.Low, () =>
        {
            GettingFocus -= OnInitialFocus;
            if (!IsLoaded) return;
            LogExpander.IsExpanded = location.LogExpanded;
            WorkersExpander.IsExpanded = location.WorkersExpanded;
            SettingsScroll.UpdateLayout();
            if (source.ActualHeight <= 0 || !source.Focus(FocusState.Keyboard))
                SettingsSearch.Focus(FocusState.Keyboard);
            SettingsScroll.ChangeView(null, location.Offset, null, true);
        });
    }

    private void SettingsFilter_Changed(object sender, RoutedEventArgs e)
    {
        if (SettingsSections is null || SettingsSearch is null || SettingsNavigation is null)
            return;
        if (ReferenceEquals(sender, SettingsNavigation) && SettingsSearch.Text.Length > 0)
            SettingsSearch.Text = "";
        ApplySettingsFilter();
    }

    private void ApplySettingsFilter()
    {
        var query = SettingsSearch.Text.Trim();
        var selected = (SettingsNavigation.SelectedItem as ListBoxItem)?.Tag as string ?? "appearance";
        var found = false;
        foreach (var section in SettingsSections.Children)
        {
            if (section is not FrameworkElement { Tag: string keywords } card)
                continue;
            var visible = query.Length > 0
                ? keywords.Contains(query, StringComparison.OrdinalIgnoreCase)
                : keywords.StartsWith(selected + " ", StringComparison.Ordinal);
            card.Visibility = visible ? Visibility.Visible : Visibility.Collapsed;
            if (visible && query.Length > 0 && card is CommunityToolkit.WinUI.Controls.SettingsExpander expander)
                expander.IsExpanded = true;
            found |= visible;
        }
        SettingsEmpty.Visibility = found ? Visibility.Collapsed : Visibility.Visible;
    }

    private void NormEquiv_Toggled(object sender, RoutedEventArgs e)
    {
        App.Settings?.SetOption(SettingsStore.OptNormEquiv, NormEquivToggle.IsOn);
        // 子开关随总开关联动: 总关时数字等价无意义。
        NormDigitsToggle.IsEnabled = NormEquivToggle.IsOn;
    }

    private void NormDigits_Toggled(object sender, RoutedEventArgs e)
        => App.Settings?.SetOption(SettingsStore.OptNormDigits, NormDigitsToggle.IsOn);

    /// <summary>v1.45.0 列表隔行变色开关 (各列表的 ContainerContentChanging 实时读取)。</summary>
    private void Zebra_Toggled(object sender, RoutedEventArgs e)
        => App.Settings?.SetOption(SettingsStore.OptZebra, ZebraToggle.IsOn);

    // ------------------------------------------------------------- 主题 --

    /// <summary>任一主题 RadioButton 选中时触发 (真实点击与程序化 IsChecked=true 都会走这里)。</summary>
    private void ThemeRadio_Checked(object sender, RoutedEventArgs e)
    {
        if (sender is not RadioButton { IsChecked: true } rb || rb.Tag is not string tag)
        {
            return;
        }

        var mode = tag switch
        {
            "Light" => ThemeMode.Light,
            "Dark" => ThemeMode.Dark,
            _ => ThemeMode.System,
        };

        ViewModel.SetTheme(mode);
        App.ApplyTheme(mode switch
        {
            ThemeMode.Light => ElementTheme.Light,
            ThemeMode.Dark => ElementTheme.Dark,
            _ => ElementTheme.Default,
        });
    }

    // -------------------------------------------- 日志/导出/导引 (v1.43) --

    private void LogLevel_Checked(object sender, RoutedEventArgs e)
    {
        if (sender is not RadioButton { IsChecked: true } rb || rb.Tag is not string tag)
        {
            return;
        }

        if (App.LogVM is { } logVm)
        {
            logVm.Level = tag;            // std/brief/detail, 日志页立即生效
        }
    }

    private void ExportFmt_Checked(object sender, RoutedEventArgs e)
    {
        if (sender is not RadioButton { IsChecked: true } rb || rb.Tag is not string tag)
        {
            return;
        }

        if (App.MainVM is { } main)
        {
            main.ExportFormat = tag;      // txt/epub, 搜索页格式下拉同步
        }
    }

    private void Retour_Click(object sender, RoutedEventArgs e)
        => (App.Window as MainWindow)?.StartTour();

    // ------------------------------------------------------------- 数据区 --

    private void OpenDataDirButton_Click(object sender, RoutedEventArgs e)
    {
        var dir = ViewModel.DataDir;
        if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir))
        {
            Log("[提示] 数据目录还不存在, 先搜索或下载一次书就会建出来。");
            return;
        }

        try
        {
            Process.Start(new ProcessStartInfo("explorer.exe", $"\"{dir}\"") { UseShellExecute = true });
        }
        catch (Exception ex)
        {
            Log($"[失败] 打开数据目录失败: {ex.Message}");
        }
    }

    private async void ChangeDataDirButton_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("更改数据目录", () => ChangeDataDirButton_ClickAsync(sender, e));

    private async Task ChangeDataDirButton_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = App.Backend;
        if (backend is null || !backend.IsRunning)
        {
            Log("[失败] 后端未运行, 无法更改数据目录。");
            return;
        }

        if (ViewModel.IsBusy)
        {
            return;
        }

        var target = await PickFolderAsync();
        if (string.IsNullOrEmpty(target))
        {
            return;
        }

        var ok = await ConfirmDialog.ShowAsync(
            "更改数据存储目录",
            $"新目录: {target}\n\n" +
            "书源文件、下载的书、登录头和运行记录会一起搬过去; " +
            "新目录里已有同名内容的会留在原处不覆盖。\n\n" +
            "搬家期间请等待完成提示, 不要关闭应用。",
            "开始搬家",
            XamlRoot);
        if (!ok)
        {
            return;
        }

        Log($"[开始] 数据目录搬家 → {target}");
        ViewModel.BeginCommand("data.setdir");
        await backend.DataSetDirAsync(target, migrate: true);
    }

    private async void ClearCacheButton_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("清除缓存", async () => await RunClearAsync("cache.clear",
            "清除缓存",
            "将删除: 校验产生的中间文件、校验记录、上次的选择和选项。\n" +
            "保留: 书源文件、书源勾选清单、登录头、已下载的书。\n" +
            "清除后需要重新校验书源。",
            "清除缓存"));

    private async void ClearDataButton_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("清除数据", async () => await RunClearAsync("data.clear",
            "清除数据",
            "将删除: 登录头、Cookie、抓取浏览器配置、全部书源文件 (内置和你导入的)、运行记录。\n" +
            "删除后书源恢复成出厂自带的那一份。\n" +
            "保留: 已下载的书。",
            "清除数据"));

    /// <summary>确认 → 发清理命令的公共流程 (VM 忙态锁按钮, ack 回来解锁并汇报)。</summary>
    private async System.Threading.Tasks.Task RunClearAsync(
        string cmd, string title, string detail, string primaryText)
    {
        var backend = App.Backend;
        if (backend is null || !backend.IsRunning)
        {
            Log("[失败] 后端未运行, 无法执行清理。");
            return;
        }

        if (ViewModel.IsBusy)
        {
            return;
        }

        if (!await ConfirmDialog.ShowAsync(title, detail, primaryText, XamlRoot))
        {
            return;
        }

        Log($"[开始] {title}…");
        ViewModel.BeginCommand(cmd);
        if (cmd == "cache.clear")
        {
            await backend.CacheClearAsync();
        }
        else
        {
            await backend.DataClearAsync();
        }
    }

    // ------------------------------------------------------------- ack 回调 --

    private void OnDirMigrated(DataSetDirResult result)
    {
        if (result.Unchanged)
        {
            Log("[提示] 新目录和当前目录相同, 没有搬家。");
            return;
        }

        ViewModel.SaveDataDir(result.Paths.DataDir);
        var moved = result.Moved.Count > 0 ? string.Join("、", result.Moved) : "无";
        var kept = result.KeptOld.Count > 0
            ? $"; 新目录已有同名内容、保留在原处的: {string.Join("、", result.KeptOld)}"
            : "";
        Log($"[完成] 数据目录已切换到 {result.Paths.DataDir} · 搬走: {moved}{kept}");
    }

    private void OnClearFinished(string cmd, ClearResult result)
    {
        var what = cmd == "cache.clear" ? "缓存" : "数据";
        var freed = cmd == "cache.clear" && result.FreedBytes > 0
            ? $" · 释放 {FormatSize(result.FreedBytes)}"
            : "";
        Log($"[完成] 清除{what}完成: 删除 {result.Deleted.Count} 项{freed}。{result.Note}");
        foreach (var f in result.Failed)
        {
            Log($"  [失败] 未能删除: {f}");
        }
    }

    // ------------------------------------------------------------- 助手 --

    private static string FormatSize(long bytes) => bytes switch
    {
        >= 1024 * 1024 => $"{bytes / 1024.0 / 1024.0:0.#} MB",
        >= 1024 => $"{bytes / 1024.0:0.#} KB",
        _ => $"{bytes} B",
    };

    private void Log(string message) => App.MainVM?.AppendLog(message);

    /// <summary>文件夹选择器。非打包应用需先 InitializeWithWindow 绑定窗口句柄。</summary>
    private async System.Threading.Tasks.Task<string> PickFolderAsync()
    {
        try
        {
            var picker = new Windows.Storage.Pickers.FolderPicker();
            picker.FileTypeFilter.Add("*");
            if (App.Window is not null)
            {
                var hwnd = WinRT.Interop.WindowNative.GetWindowHandle(App.Window);
                WinRT.Interop.InitializeWithWindow.Initialize(picker, hwnd);
            }

            var folder = await picker.PickSingleFolderAsync();
            return folder?.Path ?? "";
        }
        catch (Exception ex)
        {
            Log($"[失败] 文件夹选择器不可用: {ex.Message}");
            return "";
        }
    }
}
