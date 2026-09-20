using System;
using System.Collections.Specialized;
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
    private readonly ShellViewModel _shell = new();
    private bool _paneOpen;
    private bool _suppressNavEvent;
    private Storyboard? _paneAnim;

    public MainWindow()
    {
        InitializeComponent();

        TrySetMicaBackdrop();
        ExtendsContentIntoTitleBar = true;
        SetTitleBar(AppTitleDrag);

        PaneVersionText.Text = "书源聚合下载器 " + AppVersionText();

        // Escape 关导航面板: 键事件由焦点元素向上冒泡到根 Grid, handledEventsToo 才收得到
        // 已被 TextBox 等控件吃掉的 Escape。
        RootGrid.AddHandler(UIElement.KeyDownEvent, new KeyEventHandler(OnRootKeyDown), handledEventsToo: true);

        // 默认落在搜索页。
        SelectNavItem("search");
        NavigateTo("search");

        // 全局日志面板: 绑定到 MainVM.LogBuffer, 自动滚到底。
        if (App.MainVM is { } mvm)
        {
            GlobalLogList.ItemsSource = mvm.LogBuffer;
            mvm.LogBuffer.CollectionChanged += OnGlobalLogChanged;
        }

        // 内容加载完成后再弹首启引导 (此时 XamlRoot 已可用)。
        ContentFrame.Loaded += OnContentFrameLoaded;
    }

    private static string AppVersionText()
    {
        var v = Assembly.GetExecutingAssembly().GetName().Version;
        return v is null ? "v?" : $"v{v.Major}.{v.Minor}";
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

    /// <summary>首次启动 (无「已见引导」标记) 用 ContentDialog 展示三连提示; 可手动关, 关后落标记。</summary>
    private void MaybeShowOnboarding()
    {
        // TeachingTip 将在后续提交中实现; 当前先用 ContentDialog 保持兼容。
        var settings = App.Settings;
        if (settings is null || settings.SeenOnboarding)
        {
            return;
        }

        try
        {
            var tips = new StackPanel { Spacing = 10 };
            tips.Children.Add(TipRow("1", "先准备书源文件", "到「书源」页点「+ 添加书源文件」, 选择自备的 Legado 格式书源 JSON, 加入后即可参与搜索。"));
            tips.Children.Add(TipRow("2", "点「校验书源」或「深度校验」", "校验后有效源会标记为绿色状态点, 失效源标红。"));
            tips.Children.Add(TipRow("3", "回「搜索」页输入书名开始下载", "搜索 → 勾选结果 → 点「下载选中」, 支持 TXT / EPUB。"));
            tips.Children.Add(new TextBlock
            {
                Text = "提示仅此一次, 之后可在「日志与设置」页随时查看关于信息。",
                FontSize = 12,
                Opacity = 0.7,
                TextWrapping = TextWrapping.Wrap,
            });

            var dialog = new ContentDialog
            {
                Title = "欢迎使用书源聚合下载器",
                Content = tips,
                PrimaryButtonText = "开始使用",
                DefaultButton = ContentDialogButton.Primary,
                XamlRoot = ContentFrame.XamlRoot,
            };
            _ = dialog.ShowAsync();
            settings.MarkOnboardingSeen();
        }
        catch
        {
            // 弹窗异常不致命: 下次启动仍会尝试引导。
        }
    }

    private static StackPanel TipRow(string num, string title, string desc)
        => new()
        {
            Spacing = 2,
            Children =
            {
                new TextBlock
                {
                    Text = $"{num}. {title}",
                    FontWeight = Microsoft.UI.Text.FontWeights.SemiBold,
                    TextWrapping = TextWrapping.Wrap,
                },
                new TextBlock
                {
                    Text = desc,
                    Opacity = 0.8,
                    TextWrapping = TextWrapping.Wrap,
                },
            },
        };

    private void OnGlobalLogChanged(object? sender, NotifyCollectionChangedEventArgs e)
    {
        if (e.Action == NotifyCollectionChangedAction.Add && GlobalLogList is { Items.Count: > 0 })
        {
            GlobalLogList.ScrollIntoView(GlobalLogList.Items[^1]);
        }
    }

    // ------------------------------------------------------------ 导航面板 --

    private void Hamburger_Click(object sender, RoutedEventArgs e)
    {
        if (_paneOpen)
        {
            ClosePane();
        }
        else
        {
            OpenPane();
        }
    }

    private void PaneMask_Tapped(object sender, Microsoft.UI.Xaml.Input.TappedRoutedEventArgs e) => ClosePane();

    private void OnRootKeyDown(object sender, KeyRoutedEventArgs e)
    {
        if (e.Key == Windows.System.VirtualKey.Escape && _paneOpen)
        {
            ClosePane();
            e.Handled = true;
        }
    }

    private void OpenPane()
    {
        if (_paneOpen)
        {
            return;
        }

        _paneOpen = true;
        PaneMask.Opacity = 0;
        PaneMask.Visibility = Visibility.Visible;
        NavPane.Visibility = Visibility.Visible;
        HamburgerButton.Visibility = Visibility.Collapsed;   // 面板顶栏 ☰ 原位接管
        SyncNavPills();
        AnimatePane(-300, 0, 0, 1, 300, EasingMode.EaseOut, null);
    }

    private void ClosePane()
    {
        if (!_paneOpen)
        {
            return;
        }

        _paneOpen = false;
        AnimatePane(0, -300, 1, 0, 200, EasingMode.EaseIn, () =>
        {
            // 快速连点时可能又有 OpenPane 在跑: 只有仍处于关闭态才收尾。
            if (_paneOpen)
            {
                return;
            }

            PaneMask.Visibility = Visibility.Collapsed;
            NavPane.Visibility = Visibility.Collapsed;
            HamburgerButton.Visibility = Visibility.Visible;
        });
    }

    /// <summary>
    /// 面板滑入/滑出 + 面板与遮罩同步淡入/淡出。
    /// EasingFunction 必须显式赋值: 只加 EasingDoubleKeyFrame 而不给 EasingFunction,
    /// 关键帧就按线性插值跑, 看着像没有动画。
    /// </summary>
    private void AnimatePane(
        double xFrom, double xTo, double opacityFrom, double opacityTo,
        int durationMs, EasingMode mode, Action? onCompleted)
    {
        _paneAnim?.Stop();
        NavPaneShift.X = xFrom;
        NavPane.Opacity = opacityFrom;

        var easing = new CubicEase { EasingMode = mode };
        var span = KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(durationMs));

        DoubleAnimationUsingKeyFrames Track(DependencyObject target, string property, double from, double to)
        {
            var anim = new DoubleAnimationUsingKeyFrames();
            anim.KeyFrames.Add(new EasingDoubleKeyFrame { Value = from, KeyTime = KeyTime.FromTimeSpan(TimeSpan.Zero), EasingFunction = easing });
            anim.KeyFrames.Add(new EasingDoubleKeyFrame { Value = to, KeyTime = span, EasingFunction = easing });
            Storyboard.SetTarget(anim, target);
            Storyboard.SetTargetProperty(anim, property);
            return anim;
        }

        var sb = new Storyboard();
        sb.Children.Add(Track(NavPaneShift, "X", xFrom, xTo));
        sb.Children.Add(Track(NavPane, "Opacity", opacityFrom, opacityTo));
        sb.Children.Add(Track(PaneMask, "Opacity", opacityFrom, opacityTo));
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

        if (NavList.SelectedItem is ListBoxItem item && item.Tag is string tag)
        {
            NavigateTo(tag);
            ClosePane();
        }
    }

    /// <summary>把 NavList 选中项同步到指定 Tag (不触发导航回调)。</summary>
    private void SelectNavItem(string tag)
    {
        _suppressNavEvent = true;
        foreach (object? obj in NavList.Items)
        {
            if (obj is ListBoxItem item && item.Tag as string == tag)
            {
                NavList.SelectedItem = item;
                break;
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
            "settings" => typeof(LogSettingsPage),
            _ => typeof(MainPage),
        };

        _shell.CurrentTag = tag;
        SelectNavItem(tag);

        if (ContentFrame.CurrentSourcePageType != pageType)
        {
            ContentFrame.Navigate(pageType);
        }
    }
}
