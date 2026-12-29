using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.UI.Xaml.Controls.Primitives;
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
        AccentChoice.SelectedIndex = MainWindow.AccentIndex;
        PageScale.SelectedIndex = MainWindow.TextSizeIndex;
        InitializeCategories();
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
            _activeCategory,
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
        _restoring = true;
        SettingsSearch.Text = location.Query;
        ApplySettingsFilter();
        LogExpander.IsExpanded = location.LogExpanded;
        WorkersExpander.IsExpanded = location.WorkersExpanded;
        Highlight(location.Category);
        var source = location.SourceButton == nameof(AdsButton) ? AdsButton : ReadingRulesButton;

        // 等待 Frame 的默认焦点与展开项布局完成，再按快照还原视口。
        DispatcherQueue.TryEnqueue(Microsoft.UI.Dispatching.DispatcherQueuePriority.Low, () =>
        {
            if (!IsLoaded) return;
            SettingsScroll.UpdateLayout();
            SettingsScroll.ChangeView(null, location.Offset, null, true);
            SettingsScroll.UpdateLayout();
            var top = source.TransformToVisual(SettingsScroll).TransformPoint(default).Y;
            if (source.ActualHeight <= 0 || top < 0 ||
                top + source.ActualHeight > SettingsScroll.ViewportHeight ||
                !FocusWithoutScrolling(source))
                SettingsSearch.Focus(FocusState.Keyboard);
            _restoring = false;
        });
    }

    // 按钮已完整可见。WinUI 可能在下一帧之后才为键盘焦点请求额外边距，
    // 只拦截本次焦点引起的请求；失焦后恢复控件原本的滚动行为。
    private static bool FocusWithoutScrolling(Button source)
    {
        source.BringIntoViewRequested += KeepViewport;
        source.LostFocus += Release;
        if (source.Focus(FocusState.Keyboard)) return true;
        Release(source, null);
        return false;

        void KeepViewport(UIElement sender, BringIntoViewRequestedEventArgs args)
        {
            if (args.TargetElement != source) return;
            args.Handled = true;
            Release(source, null);
        }

        void Release(object sender, RoutedEventArgs? args)
        {
            source.BringIntoViewRequested -= KeepViewport;
            source.LostFocus -= Release;
        }
    }

    private void AccentChoice_Changed(object sender, SelectionChangedEventArgs e)
    {
        if (AccentChoice is { SelectedIndex: >= 0 })
            MainWindow.SetAccent(AccentChoice.SelectedIndex);
    }

    private void PageScale_Changed(object sender, SelectionChangedEventArgs e)
    {
        if (PageScale is { SelectedIndex: >= 0 })
            MainWindow.SetTextSize(PageScale.SelectedIndex);
    }

    private const string CategoriesKey = "settings_categories";
    private static readonly Dictionary<string, string> CategoryNames = new()
    {
        ["appearance"] = "外观",
        ["export"] = "下载与导出",
        ["review"] = "书籍校验",
        ["performance"] = "性能与日志",
        ["storage"] = "数据与存储",
        ["about"] = "关于"
    };

    private readonly Dictionary<string, StackPanel> _sections = new();
    private readonly Dictionary<string, ToggleButton> _links = new();
    private readonly List<string> _order = new();
    private readonly HashSet<string> _hidden = new();
    private string? _activeCategory;
    private bool _restoring;
    private bool _jumping;
    private string _appliedQuery = "";

    private void InitializeCategories()
    {
        var saved = App.Settings?.GetOption(CategoriesKey, "") ?? "";
        foreach (var entry in saved.Split(','))
        {
            var id = entry.TrimStart('-');
            if (!CategoryNames.ContainsKey(id) || _order.Contains(id)) continue;
            _order.Add(id);
            if (entry.StartsWith('-')) _hidden.Add(id);
        }
        _order.AddRange(CategoryNames.Keys.Except(_order).ToArray());
        if (_hidden.Count == _order.Count) _hidden.Clear();

        var cards = SettingsSections.Children.OfType<FrameworkElement>()
            .Where(card => card.Tag is string).ToArray();
        foreach (var card in cards)
            SettingsSections.Children.Remove(card);

        foreach (var (id, title) in CategoryNames)
        {
            var link = new ToggleButton
            {
                Content = title, Tag = id, HorizontalAlignment = HorizontalAlignment.Stretch,
                HorizontalContentAlignment = HorizontalAlignment.Left, MinHeight = 36
            };
            ToolTipService.SetToolTip(link, title);
            Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(link, title);
            link.Click += (_, _) => JumpTo(id);
            _links.Add(id, link);
            var group = new StackPanel { Spacing = 8 };
            group.Children.Add(new TextBlock { Text = title, FontSize = 17,
                FontWeight = Microsoft.UI.Text.FontWeights.SemiBold });
            foreach (var card in cards.Where(c => ((string)c.Tag).StartsWith(id + " ", StringComparison.Ordinal)))
                group.Children.Add(card);
            _sections.Add(id, group);
        }
        ArrangeCategories();
    }

    private void ArrangeCategories()
    {
        SettingsNavigation.Children.Clear();
        foreach (var group in _sections.Values)
            SettingsSections.Children.Remove(group);
        foreach (var id in _order)
            SettingsSections.Children.Add(_sections[id]);
        ApplySettingsFilter();
    }

    private void Body_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        var compact = e.NewSize.Width < 820;
        DirectoryColumn.Width = new GridLength(compact ? 112 : 164);
        SettingsBody.ColumnSpacing = compact ? 8 : 16;
        TitleColumn.Width = DirectoryColumn.Width;
        SettingsHeader.ColumnSpacing = SettingsBody.ColumnSpacing;
        foreach (var link in _links.Values)
            link.Padding = new Thickness(compact ? 6 : 14, 6, 6, 6);
        UpdateLastSection();
    }

    private void SettingRow_Loading(FrameworkElement sender, object args)
    {
        var row = (Grid)sender;
        if (row.ColumnDefinitions.Count > 0) return;
        row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        row.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        row.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        row.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        Grid.SetColumn((FrameworkElement)row.Children[1], 1);
    }

    // 按行测量，标题和控件放不下时换行，单选组用满整行后再改为纵排。
    private void SettingRow_SizeChanged(object sender, SizeChangedEventArgs e)
    {
        var row = (Grid)sender;
        var label = (TextBlock)row.Children[0];
        var value = (FrameworkElement)row.Children[1];
        var available = e.NewSize.Width;
        var natural = new Windows.Foundation.Size(double.PositiveInfinity, double.PositiveInfinity);
        label.Measure(natural);
        double width;
        if (value is StackPanel options)
        {
            width = options.Spacing * (options.Children.Count - 1);
            foreach (var option in options.Children)
            {
                option.Measure(natural);
                width += option.DesiredSize.Width;
            }
            options.Orientation = width <= available ? Orientation.Horizontal : Orientation.Vertical;
        }
        else
        {
            value.Measure(natural);
            width = value.DesiredSize.Width;
        }
        var stacked = label.DesiredSize.Width + 16 + width > available;
        Grid.SetRow(value, stacked ? 1 : 0);
        Grid.SetColumn(value, stacked ? 0 : 1);
        value.HorizontalAlignment = stacked ? HorizontalAlignment.Left : HorizontalAlignment.Right;
        row.ColumnSpacing = stacked ? 0 : 16;
        row.RowSpacing = stacked ? 6 : 0;
    }

    private void Workers_ValueChanged(NumberBox sender, NumberBoxValueChangedEventArgs args)
    {
        // 等数字框完成双向绑定后再回填，否则控件自身会把文字清空。
        if (!double.IsNaN(args.NewValue)) return;
        DispatcherQueue.TryEnqueue(() =>
        {
            if (!double.IsNaN(sender.Value)) return;
            sender.Value = sender == SearchWorkersBox ? ViewModel.SearchWorkers :
                sender == VerifyWorkersBox ? ViewModel.VerifyWorkers : ViewModel.DownloadWorkers;
        });
    }

    private void AdjustWorkers_Click(object sender, RoutedEventArgs e)
    {
        if (sender is Button { Tag: NumberBox box } button)
        {
            var step = Grid.GetColumn(button) == 0 ? -box.SmallChange : box.SmallChange;
            box.Value = Math.Clamp(box.Value + step, box.Minimum, box.Maximum);
        }
    }

    private void UpdateLastSection()
    {
        // 让最后一个短分区也能滚到视口顶端。
        var last = _order.LastOrDefault(id => _sections[id].Visibility == Visibility.Visible);
        foreach (var (id, group) in _sections)
            group.MinHeight = id == last ? SettingsScroll.ActualHeight : 0;
    }

    private void Highlight(string? category)
    {
        _activeCategory = category;
        foreach (var (id, link) in _links)
            link.IsChecked = id == category;
    }

    private void SettingsScroll_ViewChanged(object sender, ScrollViewerViewChangedEventArgs e)
    {
        // 手动滚动逐帧联动。目录动画只在结束时按实际落点校准。
        if (_restoring || (_jumping && e.IsIntermediate)) return;
        _jumping = false;
        var current = _order.LastOrDefault(id => _sections[id].Visibility == Visibility.Visible &&
            _sections[id].TransformToVisual(SettingsScroll).TransformPoint(default).Y <= 2);
        if (current != null && current != _activeCategory) Highlight(current);
    }

    private void JumpTo(string id)
    {
        if (!_hidden.Contains(id))
        {
            SettingsSearch.Text = "";
            if (_appliedQuery.Length > 0) ApplySettingsFilter();
        }
        ScrollToCategory(id, 0, true);
    }

    private void ScrollToCategory(string id, double offset, bool allowAnimation)
    {
        SettingsScroll.UpdateLayout();
        var y = _sections[id].TransformToVisual(SettingsSections).TransformPoint(default).Y + offset;
        Highlight(id);
        var animate = allowAnimation && new Windows.UI.ViewManagement.UISettings().AnimationsEnabled;
        _jumping = animate && Math.Abs(SettingsScroll.VerticalOffset - y) > 1;
        if (!SettingsScroll.ChangeView(null, y, null, !animate))
            _jumping = false;
    }

    private void SearchFocus_Changed(object sender, RoutedEventArgs e) => UpdateSearchClearButton();

    private void UpdateSearchClearButton()
    {
        // 输入时用 TextBox 自带的清除键。移开焦点后才需要额外的按钮。
        ClearSearchButton.Visibility = SettingsSearch.FocusState == FocusState.Unfocused && SettingsSearch.Text.Length > 0
            ? Visibility.Visible : Visibility.Collapsed;
    }

    private void ClearSearch_Click(object sender, RoutedEventArgs e)
    {
        SettingsSearch.Text = "";
        SettingsSearch.Focus(FocusState.Keyboard);
    }

    private void SettingsFilter_Changed(object sender, TextChangedEventArgs e)
    {
        if (_sections.Count == 0 || _restoring || SettingsSearch.Text == _appliedQuery) return;
        var temporary = _activeCategory != null && _hidden.Contains(_activeCategory) ? _activeCategory : null;
        ApplySettingsFilter();
        if (temporary != null && _appliedQuery.Length == 0 && AdjacentCategory(temporary) is { } adjacent)
            ScrollToCategory(adjacent, 0, false);
        else
            SettingsScroll.ChangeView(null, 0, null, true);
    }

    private string? AdjacentCategory(string id)
    {
        var index = _order.IndexOf(id);
        return _order.Skip(index + 1).Concat(_order.Take(index).Reverse())
            .FirstOrDefault(key => _sections[key].Visibility == Visibility.Visible);
    }

    private void ApplySettingsFilter()
    {
        _jumping = false;
        _appliedQuery = SettingsSearch.Text;
        var query = _appliedQuery.Trim();
        UpdateSearchClearButton();
        var linkIndex = 0;
        string? first = null;
        foreach (var id in _order)
        {
            var group = _sections[id];
            var found = false;
            foreach (var card in group.Children.OfType<FrameworkElement>())
            {
                if (card.Tag is not string keywords) continue;
                var hit = query.Length == 0 ? !_hidden.Contains(id) :
                    CategoryNames[id].Contains(query, StringComparison.OrdinalIgnoreCase) ||
                    keywords.Contains(query, StringComparison.OrdinalIgnoreCase);
                card.Visibility = hit ? Visibility.Visible : Visibility.Collapsed;
                if (!_restoring && hit && query.Length > 0 && card is CommunityToolkit.WinUI.Controls.SettingsExpander expander)
                    expander.IsExpanded = true;
                found |= hit;
            }
            group.Visibility = found ? Visibility.Visible : Visibility.Collapsed;
            // 只插入、移除临时项。键入时保留常驻目录项的焦点和原有顺序。
            var link = _links[id];
            if (found || !_hidden.Contains(id))
            {
                if (link.Parent == null) SettingsNavigation.Children.Insert(linkIndex, link);
                linkIndex++;
            }
            else if (link.Parent != null)
            {
                SettingsNavigation.Children.Remove(link);
            }
            // 无匹配仍允许点击目录退出搜索。
            _links[id].Opacity = found ? 1 : 0.48;
            if (found) first ??= id;
        }
        SettingsEmpty.Visibility = first == null ? Visibility.Visible : Visibility.Collapsed;
        UpdateLastSection();
        Highlight(first);
    }

    private async void ManageCategories_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("管理分类", ManageCategoriesAsync);

    private async System.Threading.Tasks.Task ManageCategoriesAsync()
    {
        var origin = _activeCategory;
        var offset = origin == null ? 0 : -_sections[origin].TransformToVisual(SettingsScroll).TransformPoint(default).Y;
        var order = _order.ToList();
        var hidden = new HashSet<string>(_hidden);
        var rows = new StackPanel { Spacing = 6 };
        var dialog = new ContentDialog
        {
            XamlRoot = XamlRoot, Title = "管理分类", Content = rows,
            PrimaryButtonText = "完成", CloseButtonText = "取消"
        };

        void RenderRows()
        {
            rows.Children.Clear();
            foreach (var id in order)
            {
                var row = new Grid { ColumnSpacing = 6 };
                row.ColumnDefinitions.Add(new ColumnDefinition());
                row.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
                row.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
                var check = new CheckBox { Content = CategoryNames[id], IsChecked = !hidden.Contains(id) };
                check.Click += (_, _) =>
                {
                    if (check.IsChecked == true) hidden.Remove(id);
                    else hidden.Add(id);
                    dialog.IsPrimaryButtonEnabled = hidden.Count < order.Count;
                };
                row.Children.Add(check);
                foreach (var step in new[] { -1, 1 })
                {
                    var label = step < 0 ? "上移" : "下移";
                    var next = order.IndexOf(id) + step;
                    var move = new Button { Content = label, IsEnabled = next >= 0 && next < order.Count };
                    Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(move, label + CategoryNames[id]);
                    Grid.SetColumn(move, step < 0 ? 1 : 2);
                    move.Click += (_, _) =>
                    {
                        order.Remove(id);
                        order.Insert(next, id);
                        RenderRows();
                    };
                    row.Children.Add(move);
                }
                rows.Children.Add(row);
            }
            var reset = new Button { Content = "恢复默认" };
            reset.Click += (_, _) =>
            {
                order = CategoryNames.Keys.ToList();
                hidden.Clear();
                dialog.IsPrimaryButtonEnabled = true;
                RenderRows();
            };
            rows.Children.Add(reset);
        }

        RenderRows();
        var accepted = await dialog.ShowAsync() == ContentDialogResult.Primary;
        if (!IsLoaded) return;
        _restoring = true;
        if (accepted && (!_order.SequenceEqual(order) || !_hidden.SetEquals(hidden)))
        {
            _order.Clear();
            _order.AddRange(order);
            _hidden.Clear();
            _hidden.UnionWith(hidden);
            App.Settings?.SetOption(CategoriesKey, string.Join(",", order.Select(id => hidden.Contains(id) ? "-" + id : id)));
            ArrangeCategories();
        }
        // 对话框关闭时焦点回到标题栏。布局稳定后按分类定位，排序变化时旧滚动值已失效。
        DispatcherQueue.TryEnqueue(Microsoft.UI.Dispatching.DispatcherQueuePriority.Low, () =>
        {
            _restoring = false;
            if (!IsLoaded || origin == null) return;
            if (_sections[origin].Visibility == Visibility.Visible)
                ScrollToCategory(origin, Math.Max(0, offset), false);
            else if (AdjacentCategory(origin) is { } adjacent)
                ScrollToCategory(adjacent, 0, false);
        });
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
