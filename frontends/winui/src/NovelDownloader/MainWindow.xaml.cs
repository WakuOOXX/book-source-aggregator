using System;
using System.Linq;
using System.Reflection;
using Microsoft.UI;
using Microsoft.UI.Composition.SystemBackdrops;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Windowing;
using NovelDownloader.Views;

namespace NovelDownloader;

/// <summary>
/// NavigationView 管理侧栏和选中状态，Frame 承载内容页。
/// </summary>
public sealed partial class MainWindow : Window
{
    public MainWindow()
    {
        InitializeComponent();

        TrySetMicaBackdrop();
        ExtendsContentIntoTitleBar = true;
        SetTitleBar(AppTitleDrag);
        ApplyCaptionColors();

        if (App.ProcessesVM is { } tasks)
        {
            tasks.PropertyChanged += OnTaskSummaryChanged;
            NavPane.RegisterPropertyChangedCallback(NavigationView.IsPaneOpenProperty, OnPaneChanged);
            Closed += (_, _) => tasks.PropertyChanged -= OnTaskSummaryChanged;
            UpdateTaskSummary();
        }

        NavigateTo("search");

        // 内容加载完成后再弹首启引导 (此时 XamlRoot 已可用)。
        ContentFrame.Loaded += OnContentFrameLoaded;
    }

    private void OnTaskSummaryChanged(object? sender, System.ComponentModel.PropertyChangedEventArgs args)
    {
        if (args.PropertyName == nameof(ViewModels.ProcessesViewModel.SummaryText))
            UpdateTaskSummary();
    }

    private void OnPaneChanged(DependencyObject sender, DependencyProperty property) => UpdateTaskSummary();

    private void UpdateTaskSummary()
    {
        if (App.ProcessesVM is not { } tasks) return;
        var label = $"后台任务 · {tasks.SummaryText}";
        Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(TasksNavItem, label);
        ToolTipService.SetToolTip(TasksNavItem, label);
        TasksNavItem.Content = NavPane.IsPaneOpen ? $"后台任务 · 异常 {tasks.FailedCount}" : "后台任务";
        TaskBadge.Value = tasks.RunningGroupCount;
        TaskBadge.Visibility = NavPane.IsPaneOpen ? Visibility.Visible : Visibility.Collapsed;
        Microsoft.UI.Xaml.Automation.AutomationProperties.SetName(TaskBadge, $"进行中 {tasks.RunningGroupCount}");
    }

    private const string TextSizeKey = "ui_text_size";
    private static readonly double[] TextScales = { 1.0, 1.1, 1.2 };

    public static int TextSizeIndex
    {
        get
        {
            var index = App.Settings?.GetOption(TextSizeKey, 0) ?? 0;
            return index >= 0 && index < TextScales.Length ? index : 0;
        }
    }

    public static void SetTextSize(int index)
    {
        if (index < 0 || index >= TextScales.Length || index == TextSizeIndex)
            return;

        App.Settings?.SetOption(TextSizeKey, index);
        if (App.Window is MainWindow window)
            window.ApplyTextSize();
    }

    public static int AccentIndex => Math.Clamp(App.Settings?.GetOption("ui_accent", 0) ?? 0, 0, 2);

    public static void SetAccent(int index)
    {
        if (index is < 0 or > 2 || index == AccentIndex) return;
        App.Settings?.SetOption("ui_accent", index);
        if (App.Window is MainWindow window) window.ApplyAccent();
    }

    private void ApplyAccent()
    {
        if (new Windows.UI.ViewManagement.AccessibilitySettings().HighContrast) return;
        var dark = RootGrid.ActualTheme == ElementTheme.Dark;
        var resources = Application.Current.Resources.MergedDictionaries
            .FirstOrDefault(d => d.ContainsKey("AccentTextBrush"));
        if (resources == null ||
            !resources.ThemeDictionaries.TryGetValue(dark ? "Dark" : "Light", out var theme) ||
            theme is not ResourceDictionary colors) return;

        // 复用已绑定的画刷实例，让当前页和后续页面同时生效。
        void Paint(string key, uint jade, uint violet)
        {
            if (resources[key + "Brush"] is not SolidColorBrush brush) return;
            var rgb = AccentIndex == 1 ? jade : violet;
            brush.Color = AccentIndex == 0 ? (Windows.UI.Color)colors[key + "Color"] :
                ColorHelper.FromArgb(255, (byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb);
        }

        Paint("Accent", dark ? 0x54C6B1u : 0x007461u, dark ? 0xBCA3FFu : 0x6941B7u);
        Paint("AccentHover", dark ? 0x70D6C4u : 0x07816Cu, dark ? 0xC9B6FFu : 0x7852C5u);
        Paint("AccentPressed", dark ? 0x42B6A1u : 0x006353u, dark ? 0xAF92EEu : 0x57339Du);
        Paint("AccentLight", dark ? 0x113E39u : 0xE0F5F0u, dark ? 0x392D55u : 0xF0EAFBu);
        Paint("AccentText", dark ? 0x93E6D6u : 0x005446u, dark ? 0xD9C9FFu : 0x50298Eu);
    }
    private void ApplyTextSize()
    {
        // RenderTransform 不参与测量。先按缩放反算页面可用空间，保留换行和滚动范围。
        var scale = TextScales[TextSizeIndex];
        if (scale == 1)
        {
            ContentFrame.ClearValue(FrameworkElement.WidthProperty);
            ContentFrame.ClearValue(FrameworkElement.HeightProperty);
            ContentFrame.ClearValue(FrameworkElement.HorizontalAlignmentProperty);
            ContentFrame.ClearValue(FrameworkElement.VerticalAlignmentProperty);
            ContentFrame.ClearValue(UIElement.RenderTransformProperty);
            return;
        }

        ContentFrame.HorizontalAlignment = HorizontalAlignment.Left;
        ContentFrame.VerticalAlignment = VerticalAlignment.Top;
        ContentFrame.RenderTransform = new ScaleTransform { ScaleX = scale, ScaleY = scale };
        FitPageToViewport((Grid)ContentFrame.Parent);
    }

    private void FitPageToViewport(Grid viewport)
    {
        if (ContentFrame.RenderTransform is not ScaleTransform zoom)
            return;

        ContentFrame.Width = viewport.ActualWidth / zoom.ScaleX;
        ContentFrame.Height = viewport.ActualHeight / zoom.ScaleY;
    }

    private void TrySetMicaBackdrop()
    {
        try
        {
            if (MicaController.IsSupported())
            {
                SystemBackdrop = new MicaBackdrop { Kind = MicaKind.BaseAlt };
                // Mica 下让根 Grid 透明, 露出材质
                RootGrid.Background = new SolidColorBrush(Colors.Transparent);
            }
        }
        catch
        {
            // 不支持 Mica 时保持主题纯色底, 不致命。
        }
    }

    /// <summary>
    /// 系统标题栏按钮(最小化/最大化/关闭)系统默认灰几乎看不清 —— 图标改淡蓝
    /// (CaptionGlyphColor, 随主题), 悬停/按压为主题蓝底白字, 非激活淡灰;
    /// 主题切换时由 App.ApplyTheme 重新套用。
    /// Colors.xaml 的颜色键在 ThemeDictionaries 里, 代码取值须按当前主题显式取。
    /// </summary>
    public void ApplyCaptionColors()
    {
        var themeKey = string.Equals((Content as FrameworkElement)?.ActualTheme.ToString(),
            "Dark", StringComparison.Ordinal) ? "Dark" : "Light";
        // 遍历到真正定义 AccentColor 的字典为止 —— XamlControlsResources 也带
        // ThemeDictionaries 且排在前面, FirstOrDefault 会误选它导致取色失败。
        Windows.UI.Color glyph = default, hoverBg = default, inactive = default;
        var resolved = false;
        foreach (var dict in Application.Current.Resources.MergedDictionaries)
        {
            if (!dict.ThemeDictionaries.TryGetValue(themeKey, out var tdObj)
                || tdObj is not ResourceDictionary td
                || !td.TryGetValue("CaptionGlyphColor", out var gObj)
                || gObj is not Windows.UI.Color g)
            {
                continue;
            }
            glyph = g;
            hoverBg = td.TryGetValue("AccentColor", out var aObj)
                      && aObj is Windows.UI.Color ac ? ac : glyph;
            inactive = td.TryGetValue("TextTertiaryColor", out var t3Obj)
                       && t3Obj is Windows.UI.Color tc ? tc : glyph;
            resolved = true;
            break;
        }
        if (!resolved)
        {
            return;   // 资源结构变化时静默放弃, 按钮回系统默认灰
        }

        var tb = this.AppWindow.TitleBar;
        tb.ButtonForegroundColor = glyph;             // 淡蓝图标
        tb.ButtonHoverForegroundColor = Microsoft.UI.Colors.White;
        tb.ButtonHoverBackgroundColor = hoverBg;      // 悬停: 主题蓝底白字
        tb.ButtonPressedForegroundColor = Microsoft.UI.Colors.White;
        tb.ButtonPressedBackgroundColor = hoverBg;
        tb.ButtonInactiveForegroundColor = inactive;
    }

    private void OnContentFrameLoaded(object sender, RoutedEventArgs e)
    {
        ContentFrame.Loaded -= OnContentFrameLoaded;
        var viewport = (Grid)ContentFrame.Parent;
        viewport.SizeChanged += (_, _) => FitPageToViewport(viewport);
        if (TextSizeIndex != 0)
            ApplyTextSize();
        RootGrid.ActualThemeChanged += (_, _) => ApplyAccent();
        if (AccentIndex != 0) ApplyAccent();
        EnforceMinimumSize();
        MaybeShowOnboarding();
    }

    // 页头 + 搜索框 + 表头 + 若干结果行的最低可读排版; 再小就把结果区挤没。
    private const double MinWindowWidthDip = 960;
    private const double MinWindowHeightDip = 600;

    /// <summary>
    /// 锁死窗口最小尺寸。PreferredMinimum* 收的是物理像素, 所以按 XamlRoot.RasterizationScale 换算;
    /// 高 DPI 小屏 (150% × 1366 宽) 下换算结果会大于工作区, 那样窗口直接卡住拖不动,
    /// 因此再按工作区的九成夹一次。
    /// </summary>
    private void EnforceMinimumSize()
    {
        if (this.AppWindow.Presenter is not OverlappedPresenter presenter)
        {
            return;
        }

        var scale = ContentFrame.XamlRoot?.RasterizationScale ?? 1.0;
        if (scale <= 0)
        {
            scale = 1.0;
        }
        var work = DisplayArea.GetFromWindowId(this.AppWindow.Id, DisplayAreaFallback.Primary).WorkArea;

        presenter.PreferredMinimumWidth = ToPhysical(MinWindowWidthDip, scale, work.Width);
        presenter.PreferredMinimumHeight = ToPhysical(MinWindowHeightDip, scale, work.Height);

        static int ToPhysical(double logical, double scale, int workspacePx)
            => (int)Math.Ceiling(Math.Min(logical * scale, workspacePx * 0.9));
    }

    /// <summary>首次启动 (无「已见引导」标记) 弹新手导引; 可在设置页「关于」卡重看。</summary>
    private void MaybeShowOnboarding()
    {
        var settings = App.Settings;
        if (settings is null || settings.SeenOnboarding)
        {
            return;
        }

        settings.MarkOnboardingSeen();
        StartTour();
    }

    // ------------------------------------------------- 新手导引 (v1.43) ----
    // TeachingTip 分步序列: 每步导航到目标页并指向对应元素, 下一步/跳过驱动。

    private Microsoft.UI.Xaml.Controls.TeachingTip? _tourTip;
    private int _tourStep;

    /// <summary>导引步骤表: (导航 tag, 目标元素名, 标题, 说明)。null 元素 = 居中欢迎/结束卡。</summary>
    private static readonly (string? Tag, string Target, string Title, string Text)[] TourSteps =
    {
        (null, "", "欢迎使用书源聚合下载器",
         "导入「阅读」App 的书源，一次搜全网，批量下载成 TXT / EPUB。接下来用 10 步走完核心流程，随时可点「跳过导引」。"),
        ("sources", "AddSourceButton", "第一步：导入书源文件",
         "软件不内置书源，先导入才有内容。点击「添加书源文件」，选择「阅读」（Legado）导出的 JSON 书源文件，可以一次选中多个批量导入。"),
        ("sources", "VerifyButton", "第二步：校验书源",
         "导入后点「校验书源」检查可用性。勾选「深度校验」后还会对有效源试搜和探测分类。"),
        ("search", "SearchButton", "第三步：搜索",
         "书源就绪了。输入书名或作者，点击「搜索」，结果会逐条实时出现。一次搜不完？再点一次「搜索」——新搜索立刻可用，刚才那次会转入后台任务页继续跑。"),
        ("search", "DownloadButton", "第四步：选择并下载",
         "同一个书常有多个来源。点选想要的版本（按住 Ctrl 可多选），然后点「下载选中」。导出格式默认 TXT，想收 EPUB 就去「设置」里改。"),
        ("processes", "TasksView", "第五步：查看后台任务进度",
         "这里实时显示搜索、下载、校验和批量抓取进度。可用操作随任务状态变化，搜索任务可返回搜索页。"),
        ("logs", "LogList", "第六步：出问题看日志",
         "搜索没结果、下载失败时，来这里查原因。顶部按来源筛选：校验、搜索、下载、登录头、AI 联动；右上角可一键导出日志文件。"),
        ("review", "ModeCombo", "第七步：校验下载好的书",
         "下载的书可能有错字、缺章、乱码。选「多源交叉」：先对齐章节，再逐章比对多个版本。报告按类型分组，勾选后可直接应用修复。"),
        ("bridge", "BridgeSwitch", "第八步：让 AI 替你操作",
         "打开开关，把下方「Skill 安装提示词」完整发给 AI 助手，即可搜书、批量下载和跟踪进度。"),
        ("settings", "rdLight", "第九步：按习惯调一调",
         "深浅色主题、默认导出格式（TXT / EPUB）、日志详细程度、并发档位都在这里设置。点「完成」结束导引。"),
    };

    /// <summary>启动新手导引 (设置页「重看新手导引」按钮也走这里)。</summary>
    public void StartTour()
    {
        if (TourSteps.Length == 0)
        {
            return;
        }

        _tourStep = 0;
        NavigateTo(TourSteps[0].Tag ?? "search");
        DispatcherQueue.TryEnqueue(new Microsoft.UI.Dispatching.DispatcherQueueHandler(() => ShowTourStep()));
    }

    private void ShowTourStep()
    {
        if (_tourTip is not null)
        {
            _tourTip.IsOpen = false;
        }

        _tourTip = null;
        if (_tourStep < 0 || _tourStep >= TourSteps.Length)
        {
            return;
        }

        var (tag, target, title, text) = TourSteps[_tourStep];
        if (tag is not null)
        {
            NavigateTo(tag);
        }

        var isLast = _tourStep == TourSteps.Length - 1;
        var nextBtn = new Microsoft.UI.Xaml.Controls.Button
        {
            Content = isLast ? "完成" : (_tourStep == 0 ? "开始导引" : "下一步"),
            Style = (Microsoft.UI.Xaml.Style)Application.Current.Resources["AccentButtonStyle"],
        };
        nextBtn.Click += (_, _) =>
        {
            _tourStep = isLast ? -1 : _tourStep + 1;
            if (_tourStep >= 0)
            {
                ShowTourStep();
            }
        };

        var skipBtn = new Microsoft.UI.Xaml.Controls.Button
        {
            Content = "跳过导引",
            Margin = new Thickness(0, 0, 8, 0),
        };
        skipBtn.Click += (_, _) =>
        {
            if (_tourTip is not null)
            {
                _tourTip.IsOpen = false;
            }

            _tourTip = null;
            _tourStep = -1;
        };

        var body = new StackPanel { Spacing = 10 };
        body.Children.Add(new TextBlock
        {
            Text = text,
            TextWrapping = TextWrapping.Wrap,
            FontSize = 14,
            LineHeight = 22,
        });
        var btnRow = new StackPanel
        {
            Orientation = Orientation.Horizontal,
            Spacing = 8,
            HorizontalAlignment = HorizontalAlignment.Right,
        };
        btnRow.Children.Add(skipBtn);
        btnRow.Children.Add(nextBtn);
        body.Children.Add(btnRow);

        var tip = new Microsoft.UI.Xaml.Controls.TeachingTip
        {
            Title = title,
            Content = body,
            IsLightDismissEnabled = true,
            PlacementMargin = new Thickness(12),
            PreferredPlacement = Microsoft.UI.Xaml.Controls.TeachingTipPlacementMode.Bottom,
        };

        // 目标元素在当前页面内: 通过 Page.FindName 查找 (NameScope 归属页面)。
        if (ContentFrame.Content is Microsoft.UI.Xaml.FrameworkElement page
            && page.FindName(target) is Microsoft.UI.Xaml.FrameworkElement fe)
        {
            tip.Target = fe;
        }

        _tourTip = tip;
        tip.IsOpen = true;
    }

    private static Microsoft.UI.Xaml.Controls.StackPanel BuildTourBody(string text)
        => new()
        {
            Spacing = 0,
            Children =
            {
                new Microsoft.UI.Xaml.Controls.TextBlock
                {
                    Text = text,
                    TextWrapping = Microsoft.UI.Xaml.TextWrapping.Wrap,
                    FontSize = 14,
                    LineHeight = 22,
                },
            },
        };

    // ------------------------------------------------------------ 导航窗格 --

    private void NavPane_ItemInvoked(NavigationView sender, NavigationViewItemInvokedEventArgs args)
    {
        // 设置子页仍选中「设置」，再次点击该项也要能返回设置首页。
        if (args.InvokedItemContainer?.Tag is string tag)
        {
            NavigateTo(tag);
        }
    }

    private void NavigateTo(string tag)
    {
        Type pageType = tag switch
        {
            "search" => typeof(MainPage),
            "sources" => typeof(SourcesPage),
            "downloads" => typeof(DownloadsPage),
            "auth" => typeof(AuthPage),
            "review" => typeof(ReviewPage),
            "bridge" => typeof(BridgePage),
            "processes" => typeof(ProcessesPage),
            "logs" => typeof(LogPage),
            "settings" => typeof(LogSettingsPage),
            _ => typeof(MainPage),
        };

        NavPane.SelectedItem = NavPane.MenuItems.Concat(NavPane.FooterMenuItems)
            .OfType<NavigationViewItem>()
            .FirstOrDefault(item => item.Tag as string == tag);

        if (ContentFrame.CurrentSourcePageType != pageType)
        {
            ContentFrame.Navigate(pageType);
        }
    }

    // ------------------------------------------------------ 跨页导航入口 --

    /// <summary>
    /// 跨页导航入口 (校验页受理后跳进程页 / 进程页「返回搜索/返回校验」)。
    /// tag ∈ search/sources/downloads/auth/review/processes/settings。
    /// </summary>
    public void NavigateToTag(string tag) => NavigateTo(tag);

    /// <summary>
    /// 跳到校验页并加载指定报告 (进程页「返回校验」): reportName 为
    /// reports/ 下的文件名 (书名.review.json)。空名只导航不加载。
    /// </summary>
    public void NavigateToReviewWithReport(string? reportName)
    {
        NavigateTo("review");
        if (!string.IsNullOrWhiteSpace(reportName)
            && ContentFrame.Content is ReviewPage page)
        {
            page.OpenReport(reportName);
        }
    }

    /// <summary>跳到搜索页并把书名填进搜索框 (进程页「返回搜索」; 框名拿不到时只导航)。</summary>
    public void NavigateToSearchWithKeyword(string? keyword)
    {
        if (!string.IsNullOrWhiteSpace(keyword) && App.MainVM is { } mvm)
        {
            mvm.Keyword = keyword;
        }

        NavigateTo("search");
    }

    public void ShowErrorHint(string message)
    {
        ErrorHint.Message = message;
        ErrorHint.IsOpen = true;
    }
}
