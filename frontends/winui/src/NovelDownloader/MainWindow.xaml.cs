using System;
using System.Collections.Specialized;
using System.Linq;
using System.Reflection;
using Microsoft.UI;
using Microsoft.UI.Composition.SystemBackdrops;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Animation;
using Microsoft.UI.Windowing;
using NovelDownloader.ViewModels;
using NovelDownloader.Views;

namespace NovelDownloader;

/// <summary>
/// 主窗口壳: 自定义 TitleBar (内容延伸, 左上汉堡) + Frame + 全局日志 + 右侧滑入导航面板。
/// Mica 背景在 Win11 生效, Win10 1809+ 自动退化为主题纯色 (#f3f6fa / #202020)。
/// 导航入口全部收进滑入面板 (搜索/书源/下载/登录头/日志与设置)。
/// 全局日志面板固定在 Frame 下方, 任何页面切换时可见。
/// 首启引导 (SettingsStore.SeenOnboarding 标记) 用 ContentDialog 展示三连提示。
/// </summary>
public sealed partial class MainWindow : Window
{
    private bool _paneExpanded = false;                 // 启动默认折叠 (窄条), 用户点汉堡再展开
    private bool _suppressNavEvent;
    private Storyboard? _paneAnim;

    public MainWindow()
    {
        InitializeComponent();

        TrySetMicaBackdrop();
        ExtendsContentIntoTitleBar = true;
        SetTitleBar(AppTitleDrag);
        ApplyCaptionColors();

        // 窗格裁剪: 宽度动画期间把子元素始终裁在窗格内 (Border 不裁子元素, 不裁则文字溢出到内容区),
        // 文字因此可以全程可见, 随宽度动画擦入/擦出。初始按折叠宽度占位, 首次布局后 SizeChanged 校正。
        var paneClip = new RectangleGeometry { Rect = new Windows.Foundation.Rect(0, 0, PaneCompactWidth, 2000) };
        NavPane.Clip = paneClip;
        NavPane.SizeChanged += (s, e) =>
            paneClip.Rect = new Windows.Foundation.Rect(0, 0, e.NewSize.Width, e.NewSize.Height);

        // 启动默认折叠: 藏文字 (窄条只留图标, 残边由裁剪吃掉), 与 XAML 的 Width=48 配对。
        SetNavTexts(visible: false);

        // 默认落在搜索页。
        SelectNavItem("search");
        NavigateTo("search");

        // 内容加载完成后再弹首启引导 (此时 XamlRoot 已可用)。
        ContentFrame.Loaded += OnContentFrameLoaded;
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
         "导入后点「校验书源」：自动测试每个源能否搜索，打不开的失效源会标红。书源很多时勾选「深度校验」，给有效源标注质量等级。"),
        ("search", "SearchButton", "第三步：搜索",
         "书源就绪了。输入书名或作者，点击「搜索」，结果会逐条实时出现。一次搜不完？再点一次「搜索」——新搜索立刻可用，刚才那次会转入进程页继续跑。"),
        ("search", "DownloadButton", "第四步：选择并下载",
         "同一个书常有多个来源。点选想要的版本（按住 Ctrl 可多选），然后点「下载选中」。导出格式默认 TXT，想收 EPUB 就去「设置」里改。"),
        ("processes", "TasksView", "第五步：进程页盯着进度",
         "所有耗时的操作都在这里：搜索、下载、校验、批量抓取，进度条实时刷新。任何任务都能暂停、停止；搜索任务还能一键返回当时的搜索界面。"),
        ("logs", "LogList", "第六步：出问题看日志",
         "搜索没结果、下载失败时，来这里查原因。顶部按来源筛选：校验、搜索、下载、登录头、AI 联动；右上角可一键导出日志文件。"),
        ("review", "ModeCombo", "第七步：校验下载好的书",
         "下载的书可能有错字、缺章、乱码。选「多源交叉」：先对齐章节，再逐章比对多个版本。报告按类型分组，勾选后可直接应用修复。"),
        ("bridge", "BridgeSwitch", "第八步：让 AI 替你操作",
         "打开这个开关，复制下方「安装提示词」发给 AI 助手——之后一句话就能让它帮你搜书、批量下载、盯进度。"),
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

    private void Hamburger_Click(object sender, RoutedEventArgs e)
    {
        if (_paneExpanded)
        {
            CollapsePane();
        }
        else
        {
            ExpandPane();
        }
    }

    /// <summary>窗格展开宽度 (DIP): 图标 + 文字完整态。</summary>
    private const double PaneExpandedWidth = 300;

    /// <summary>窗格折叠宽度 (DIP): 窄条只留图标 (资源管理器导航栏式)。</summary>
    private const double PaneCompactWidth = 48;

    private void ExpandPane()
    {
        if (_paneExpanded)
        {
            return;
        }

        _paneExpanded = true;
        // 文字立即显示: 窗格裁剪把它压在宽度内, 随动画逐步"擦出", 无先消失再出现
        SetNavTexts(visible: true);
        AnimatePane(NavPane.ActualWidth, PaneExpandedWidth, 300, EasingMode.EaseOut, null);
    }

    private void CollapsePane()
    {
        if (!_paneExpanded)
        {
            return;
        }

        _paneExpanded = false;
        // 文字保持可见, 被裁剪随动画逐步"擦掉", 到位后才置 Collapsed
        AnimatePane(NavPane.ActualWidth, PaneCompactWidth, 200, EasingMode.EaseIn,
            () => SetNavTexts(visible: false));
    }

    /// <summary>折叠/展开时只切换导航文字显隐; 图标原地不动, 不做居中切换。</summary>
    private void SetNavTexts(bool visible)
    {
        var textVis = visible ? Visibility.Visible : Visibility.Collapsed;
        foreach (var row in new[] { NavRowSearch, NavRowSources, NavRowDownloads, NavRowAuth, NavRowReview, NavRowBridge, NavRowProcesses, NavRowLogs, NavRowSettings })
        {
            ((TextBlock)row.Children[1]).Visibility = textVis;
        }
    }

    /// <summary>
    /// 窗格宽度动画 (资源管理器式折叠/展开, Auto 列随动推开内容)。
    /// EasingFunction 必须显式赋值: 只加 EasingDoubleKeyFrame 而不给 EasingFunction,
    /// 关键帧就按线性插值跑, 看着像没有动画。
    /// </summary>
    private void AnimatePane(double widthFrom, double widthTo,
        int durationMs, EasingMode mode, Action? onCompleted)
    {
        _paneAnim?.Stop();
        NavPane.Width = widthFrom;

        var easing = new CubicEase { EasingMode = mode };
        var span = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(durationMs));

        var anim = new DoubleAnimationUsingKeyFrames();
        // Width 是影响布局的"依赖动画"(UI 线程逐帧重排), WinUI 默认静默不跑,
        // 必须显式开启 —— 否则窗格永远停在初始宽度, 按钮看起来点了没反应。
        anim.EnableDependentAnimation = true;
        anim.KeyFrames.Add(new EasingDoubleKeyFrame { Value = widthFrom, KeyTime = KeyTime.FromTimeSpan(TimeSpan.Zero), EasingFunction = easing });
        anim.KeyFrames.Add(new EasingDoubleKeyFrame { Value = widthTo, KeyTime = span, EasingFunction = easing });
        Storyboard.SetTarget(anim, NavPane);
        Storyboard.SetTargetProperty(anim, "Width");

        var sb = new Storyboard();
        sb.Children.Add(anim);
        if (onCompleted is not null)
        {
            sb.Completed += (_, _) => onCompleted();
        }

        _paneAnim = sb;
        sb.Begin();
    }

    private void NavList_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_suppressNavEvent)
        {
            return;
        }

        // 上下两个导航列表选中互斥: 一方选中就清空另一方 (设置项固定底部, 同属一 nav)
        var changed = (ListBox)sender;
        var other = changed == NavList ? NavListBottom : NavList;
        if (changed.SelectedItem is ListBoxItem item && item.Tag is string tag)
        {
            _suppressNavEvent = true;
            other.SelectedItem = null;
            _suppressNavEvent = false;
            NavigateTo(tag);
        }
    }

    /// <summary>把导航选中项同步到指定 Tag (不触发导航回调); 上下两个列表按 tag 落位。</summary>
    private void SelectNavItem(string tag)
    {
        _suppressNavEvent = true;
        NavList.SelectedItem = null;
        NavListBottom.SelectedItem = null;
        foreach (var list in new[] { NavList, NavListBottom })
        {
            foreach (object? obj in list.Items)
            {
                if (obj is ListBoxItem item && item.Tag as string == tag)
                {
                    list.SelectedItem = item;
                    break;
                }
            }
        }

        _suppressNavEvent = false;
        SyncNavPills();
    }

    /// <summary>
    /// 选中项左侧的 3×16 指示条, 只亮当前页那一条。
    /// 按 Tag 匹配而非下标: 面板收起时容器还没 realized, 但条目内容元素随 XAML 一次性建好,
    /// 直接置 Visibility 就行, 不需要等布局。
    /// </summary>
    private void SyncNavPills()
    {
        var current = (NavList.SelectedItem as ListBoxItem)?.Tag as string;
        NavPillSearch.Visibility = PillOn(current, "search");
        NavPillSources.Visibility = PillOn(current, "sources");
        NavPillDownloads.Visibility = PillOn(current, "downloads");
        NavPillAuth.Visibility = PillOn(current, "auth");
        NavPillReview.Visibility = PillOn(current, "review");
        NavPillBridge.Visibility = PillOn(current, "bridge");
        NavPillProcesses.Visibility = PillOn(current, "processes");
        NavPillLogs.Visibility = PillOn(current, "logs");
        NavPillSettings.Visibility = PillOn(current, "settings");
    }

    private static Visibility PillOn(string? tag, string self)
        => tag == self ? Visibility.Visible : Visibility.Collapsed;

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

        SelectNavItem(tag);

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

    // ------------------------------------------------- 界面异常提示条 (v1.44.3) --

    private Storyboard? _errorHintAnim;

    /// <summary>
    /// 界面异常提示 (UiGuard 报告的界面出口): 内容区底部居中淡入 → 停留 ~4s →
    /// 淡出收起。动效写法同搜索页「下载完成」徽章 (只动 Opacity/TranslateTransform,
    /// 不碰布局属性); 连发时后一条覆盖前一条, 收尾只认当前这轮动画。
    /// </summary>
    public void ShowErrorHint(string message)
    {
        ErrorHintText.Text = message;
        _errorHintAnim?.Stop();

        var tt = ErrorHint.RenderTransform as TranslateTransform ?? new TranslateTransform();
        ErrorHint.RenderTransform = tt;

        var sb = new Storyboard();

        var opacity = new DoubleAnimationUsingKeyFrames();
        Storyboard.SetTarget(opacity, ErrorHint);
        Storyboard.SetTargetProperty(opacity, "Opacity");
        opacity.KeyFrames.Add(new EasingDoubleKeyFrame { Value = 0, KeyTime = KeyTime.FromTimeSpan(TimeSpan.Zero) });
        opacity.KeyFrames.Add(new EasingDoubleKeyFrame
            { Value = 1, KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(200)) });
        opacity.KeyFrames.Add(new EasingDoubleKeyFrame
            { Value = 1, KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(4200)) });
        opacity.KeyFrames.Add(new EasingDoubleKeyFrame
        {
            Value = 0,
            KeyTime = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(4600)),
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

        sb.Completed += (_, _) =>
        {
            if (ReferenceEquals(_errorHintAnim, sb))
            {
                ErrorHint.Visibility = Visibility.Collapsed;
            }
        };

        _errorHintAnim = sb;
        ErrorHint.Opacity = 0;
        ErrorHint.Visibility = Visibility.Visible;
        sb.Begin();
    }
}
