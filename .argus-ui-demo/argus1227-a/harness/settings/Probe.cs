using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Automation.Peers;
using Microsoft.UI.Xaml.Automation.Provider;
using Microsoft.UI.Xaml.Controls.Primitives;
using Microsoft.UI.Xaml.Input;
using NovelDownloader.Views;
using CommunityToolkit.WinUI.Controls;
using System.Runtime.InteropServices;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using Microsoft.UI.Xaml.Automation;
namespace NovelDownloader;

public sealed partial class MainWindow
{
    private LogSettingsPage Page => (LogSettingsPage)ContentFrame.Content;
    private T Get<T>(string name) where T:FrameworkElement =>
        (T)typeof(LogSettingsPage).GetField(name,System.Reflection.BindingFlags.Instance |
            System.Reflection.BindingFlags.NonPublic)!.GetValue(Page)!;
    private ScrollViewer Scroll => Get<ScrollViewer>("SettingsScroll");
    private TextBox Search => Get<TextBox>("SettingsSearch");
    private SettingsExpander Log => Get<SettingsExpander>("LogExpander");
    private SettingsExpander Workers => Get<SettingsExpander>("WorkersExpander");
    private static async Task Wait() => await Task.Delay(560);
    private static void Click(Button button)
        => ((IInvokeProvider)new ButtonAutomationPeer(button)).Invoke();

    private List<ToggleButton> Links => Get<StackPanel>("SettingsNavigation").Children.OfType<ToggleButton>().ToList();
    private string? Active => Links.SingleOrDefault(link => link.IsChecked == true)?.Tag as string;
    private string? Focused => (FocusManager.GetFocusedElement(Page.XamlRoot) as FrameworkElement)?.Name;
    private static void Check(bool ok, string message)
    {
        Console.WriteLine($"{(ok ? "PASS" : "FAIL")} {message}");
        if (!ok) Environment.ExitCode = 1;
    }
    private static IEnumerable<FrameworkElement> Children(DependencyObject root)
    {
        for (int i=0;i<VisualTreeHelper.GetChildrenCount(root);i++)
        {
            var child=VisualTreeHelper.GetChild(root,i);
            if (child is FrameworkElement fe) yield return fe;
            foreach(var nested in Children(child)) yield return nested;
        }
    }

    private async Task<List<FrameworkElement>> Manage()
    {
        Click(Get<Button>("ManageCategoriesButton"));
        await Wait();
        return DialogControls();
    }
    private List<FrameworkElement> DialogControls() => VisualTreeHelper.GetOpenPopupsForXamlRoot(Page.XamlRoot)
            .SelectMany(p=>Children(p.Child)).ToList();
    private static void Press(IEnumerable<FrameworkElement> controls, string label)
        => Click(controls.OfType<Button>().First(b=>b.Content as string==label));
    private async Task ManageAndReset()
    {
        var controls = await Manage();
        var labels = controls.OfType<CheckBox>().Select(c=>c.Content as string).ToArray();
        Console.WriteLine("before: "+string.Join(",",labels));
        Press(controls,"下移");
        await Wait();
        var checks = DialogControls().OfType<CheckBox>().ToList();
        Check(checks[0].Content as string==labels[1] && checks[1].Content as string==labels[0], "move down "+string.Join(",",checks.Select(c=>c.Content)));
        Click(DialogControls().OfType<Button>().First(b=>b.Content as string=="上移" && b.IsEnabled));
        await Wait();
        var review = DialogControls().OfType<CheckBox>().First(c=>c.Content as string=="书籍校验");
        ((IToggleProvider)new CheckBoxAutomationPeer(review)).Toggle();
        await Wait();
        Press(controls,"完成");
        await Wait();
        Check(Links.Count==4 && Links.First().Tag as string=="appearance", $"hide review {Links.Count}");
        controls = await Manage();
        var first = controls.OfType<CheckBox>().First(c=>c.Content as string=="书籍校验");
        ((IToggleProvider)new CheckBoxAutomationPeer(first)).Toggle();
        await Wait();
        Press(controls,"完成");
        await Wait();
        Check(Links.Count==5 && Links.First().Tag as string=="review", $"show review {Links.Count}");
        await ResetCategories();
        Check(Links.Count==6 && Links.First().Tag as string=="appearance", "reset categories");
    }

    private async Task VerifyCategoryReturn()
    {
        await Jump("about");
        var guide = Get<Button>("RetourButton");
        double GuideY() => guide.TransformToVisual(Scroll).TransformPoint(default).Y;
        var y = GuideY();
        Check(y >= 0 && y < Scroll.ViewportHeight, $"tour in about at {y}");
        Press(await Manage(), "取消");
        await Wait();
        Check(Active == "about" && Math.Abs(GuideY()-y) < 2, $"cancel about y={GuideY()} active={Active}");

        var controls = await Manage();
        var about = controls.OfType<CheckBox>().Single(c => c.Content as string == "关于");
        Press(((Grid)about.Parent).Children.OfType<Button>(), "上移");
        await Wait();
        Press(controls,"完成");
        await Wait();
        Check(Links[^2].Tag as string == "about" && Active == "about" && Math.Abs(GuideY()-y) < 2,
            $"move about y={GuideY()} active={Active}");
        await HideAboutAndCheckStorage();
        await ResetCategories();
        await Jump("about");
        await HideAboutAndCheckStorage();
        Search.Text = "新手";
        await Wait();
        Check(Links.Last().Tag as string == "about" && Active == "about" && guide.ActualHeight > 0,
            $"tour hit in hidden about, active={Active}");
        await Jump("about", "新手");
        await ClearQuery();
        Check(Links.All(l=>l.Tag as string!="about") && Active=="storage", $"hide again after clear {Active}");
        await ResetCategories();
    }

    private async Task ResetCategories()
    {
        Press(await Manage(),"恢复默认");
        await Wait();
        Press(DialogControls(),"完成");
        await Wait();
    }

    // “数据与存储”紧随上移后的“关于”，恢复排序后又是最后一项“关于”的前一项。
    private async Task HideAboutAndCheckStorage()
    {
        var controls = await Manage();
        var about = controls.OfType<CheckBox>().Single(c => c.Content as string == "关于");
        ((IToggleProvider)new CheckBoxAutomationPeer(about)).Toggle();
        await Wait();
        Press(controls, "完成");
        await Wait();
        Check(Links.All(l=>l.Tag as string!="about") && Active=="storage", $"hide about -> {Active}");
    }

    private async Task ClearQuery(bool whileTyping = false)
    {
        var clear = Get<Button>("ClearSearchButton");
        Get<Button>("ManageCategoriesButton").Focus(FocusState.Keyboard);
        await Wait();
        Check(clear.Visibility == Visibility.Visible && clear.ActualWidth > 0, "clear visible while unfocused");
        if (whileTyping)
        {
            Search.Focus(FocusState.Keyboard);
            await Wait();
            var native = Children(Search).OfType<Button>().SingleOrDefault(b =>
                b.Visibility == Visibility.Visible && b.ActualWidth > 0 && b.Opacity > 0);
            Check(clear.Visibility == Visibility.Collapsed && native != null, "one clear button while typing");
            if (native == null) throw new InvalidOperationException("Missing native clear button");
            Click(native);
        }
        else
        {
            Click(clear);
        }
        await Wait();
        Check(Search.Text=="" && Focused=="SettingsSearch" && Links.All(l=>l.Opacity==1)
            && clear.Visibility==Visibility.Collapsed, $"clear search focus {Focused}");
    }

    private readonly HashSet<Orientation> _themeLayouts = new();
    private void Layout()
    {
        var options = Get<StackPanel>("ThemeOptions");
        var first = Get<RadioButton>("ThemeSystemRadio");
        var last = Get<RadioButton>("ThemeDarkRadio");
        var delta = last.TransformToVisual(first).TransformPoint(default);
        _themeLayouts.Add(options.Orientation);
        var themeRow = (Grid)options.Parent;
        if (Scroll.ActualWidth >= 500)
            Check(options.Orientation == Orientation.Horizontal && Grid.GetRow(options) == 0,
                $"wide theme inline width={themeRow.ActualWidth}");
        if (Scroll.ActualWidth < 260)
            Check(options.Orientation == Orientation.Vertical && Grid.GetRow(options) == 1,
                $"narrow theme stacked width={themeRow.ActualWidth}");
        Check(options.Orientation == Orientation.Horizontal
            ? delta.X >= first.ActualWidth && Math.Abs(delta.Y)<2
            : delta.Y >= first.ActualHeight && Math.Abs(delta.X)<2,
            $"theme {options.Orientation} row={((Grid)options.Parent).ActualWidth} first to last ({delta.X:0},{delta.Y:0})");
        var x = Search.TransformToVisual(Scroll).TransformPoint(default).X;
        Check(Math.Abs(x)<2, $"search left offset {x:0.0}");
        var directory = Get<Button>("ManageCategoriesButton");
        var rightGap = directory.TransformToVisual(Search).TransformPoint(default).X - Search.ActualWidth;
        Check(rightGap>=0 && directory.ActualWidth>0, $"category button gap {rightGap:0.0}");
        foreach (var control in new FrameworkElement[] {options, Get<ComboBox>("AccentChoice"), Get<ComboBox>("PageScale"),
            Get<ToggleSwitch>("NormEquivToggle"), Get<ToggleSwitch>("NormDigitsToggle"), Get<ToggleSwitch>("ZebraToggle")})
        {
            var row = (Grid)control.Parent;
            var label = (TextBlock)row.Children[0];
            var position = control.TransformToVisual(label).TransformPoint(default);
            var stacked = position.Y >= label.ActualHeight - 0.5;
            var right = control.TransformToVisual(Scroll).TransformPoint(default).X + control.ActualWidth;
            if (Scroll.ActualWidth >= 500)
                Check(!stacked, $"wide {control.Name} inline");
            Check((stacked || position.X >= label.ActualWidth - 0.5) && label.ActualHeight > 0
                && control.ActualWidth > 0 && right <= Scroll.ActualWidth + 1,
                $"{control.Name} {(stacked ? "stacked" : "inline")} label={label.ActualWidth}×{label.ActualHeight} right={right:0.0}/{Scroll.ActualWidth}");
        }
    }

    private async Task VerifyWorkers()
    {
        await Jump("performance");
        Workers.IsExpanded = true;
        await Wait();
        foreach (var (name, value, step) in new[] {("SearchWorkersBox",400,16), ("VerifyWorkersBox",384,16), ("DownloadWorkersBox",10,2)})
        {
            var box = Get<NumberBox>(name);
            box.StartBringIntoView(new BringIntoViewOptions { AnimationDesired = false });
            await Wait();
            var buttons = ((Grid)box.Parent).Children.OfType<Button>().OrderBy(Grid.GetColumn).ToArray();
            var left = buttons[0];
            var right = buttons[1];
            var x = box.TransformToVisual(left).TransformPoint(default).X;
            var gap = right.TransformToVisual(box).TransformPoint(default).X - box.ActualWidth;
            Check(box.SpinButtonPlacementMode==NumberBoxSpinButtonPlacementMode.Hidden && box.Value==value
                && box.Text==value.ToString() && x >= left.ActualWidth && gap>=0 && left.ActualWidth>0 && right.ActualWidth>0,
                $"{name} default={box.Text}, buttons {left.ActualWidth}/{right.ActualWidth}");
            Click(left);
            await Wait();
            Check(box.Value==value-step, $"{name} decrement {box.Value}");
            Click(right);
            await Wait();
            Check(box.Value==value, $"{name} increment {box.Value}");
        }
        var searchWorkers = Get<NumberBox>("SearchWorkersBox");
        var input = Children(searchWorkers).OfType<TextBox>().First();
        foreach (var text in new[] { "64", "", "128" })
        {
            input.Focus(FocusState.Keyboard);
            input.Text = text;
            await Wait();
            if (text=="64")
            {
                foreach (var width in new[] { 1024, 580 })
                {
                    AppWindow.Resize(new Windows.Graphics.SizeInt32(width,540));
                    await Wait();
                    Check(input.FocusState!=FocusState.Unfocused && input.Text==text,
                        $"resize {width} editing '{input.Text}' focus={input.FocusState}");
                }
            }
            Search.Focus(FocusState.Keyboard);
            await Wait();
            var expected = text=="" ? "400" : text;
            Check(searchWorkers.Text == expected && input.Text == expected, $"commit '{text}' -> {searchWorkers.Text} / {input.Text}");
        }
        Workers.IsExpanded = false;
        await Jump("appearance");
    }
    [DllImport("user32.dll")]
    private static extern nint SendMessageW(nint hwnd, uint message, nint wParam, nint lParam);
    [DllImport("user32.dll")]
    private static extern bool EnumChildWindows(nint parent, EnumChildProc action, nint data);
    private delegate bool EnumChildProc(nint hwnd, nint data);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int GetClassNameW(nint handle, System.Text.StringBuilder name, int size);

    private nint DemoInputSite()
    {
        var hwnd = WinRT.Interop.WindowNative.GetWindowHandle(this);
        nint island = 0;
        EnumChildWindows(hwnd,(child,_)=>{
            var cls = new System.Text.StringBuilder(256);
            GetClassNameW(child,cls,256);
            if (cls.ToString()=="InputSiteWindowClass") island=child;
            return true;
        },0);
        if (island==0) throw new InvalidOperationException("Missing demo input site");
        return island;
    }

    [DllImport("user32.dll")]
    private static extern bool ClientToScreen(nint hwnd, ref System.Drawing.Point point);

    private async Task Wheel()
    {
        var start = Scroll.VerticalOffset;
        Scroll.Focus(FocusState.Keyboard);
        await Wait();
        var island = DemoInputSite();
        var center = Scroll.TransformToVisual(RootGrid).TransformPoint(
            new Windows.Foundation.Point(10, Scroll.ActualHeight / 2));
        var scale = Scroll.XamlRoot.RasterizationScale;
        var pixel = new System.Drawing.Point((int)(center.X * scale), (int)(center.Y * scale));
        SendMessageW(island, 0x0200, 0, (pixel.Y << 16) | (pixel.X & 0xffff));
        if (!ClientToScreen(island, ref pixel)) throw new InvalidOperationException("Missing client origin");
        var point = (pixel.Y << 16) | (pixel.X & 0xffff);
        await Wait();
        for (int i=0;i<3;i++)
        {
            SendMessageW(island,0x020A,-120*6<<16,point);
            await Wait();
            Console.WriteLine($"WM_MOUSEWHEEL demo HWND {start}->{Scroll.VerticalOffset} active={Active}");
        }
        Check(Active!="appearance" && Scroll.VerticalOffset>0, $"down scroll {Active} {Scroll.VerticalOffset}");
        Scroll.ChangeView(null, 0, null, true);
        await Wait();
    }

    private async Task ClickDirectory()
    {
        var link = Links.Single(x => (string)x.Tag == "review");
        var center = link.TransformToVisual(RootGrid).TransformPoint(new Windows.Foundation.Point(link.ActualWidth / 2, link.ActualHeight / 2));
        var scale = link.XamlRoot.RasterizationScale;
        var point = ((int)Math.Round(center.Y * scale) << 16) | ((int)Math.Round(center.X * scale) & 0xffff);
        var island = DemoInputSite();
        SendMessageW(island, 0x0200, 0, point);
        SendMessageW(island, 0x0201, 1, point);
        SendMessageW(island, 0x0202, 0, point);
        await Wait();
        Console.WriteLine($"WM_LBUTTON demo HWND active={Active} offset={Scroll.VerticalOffset}");
        if (Active != "review")
        {
            Check(link.Focus(FocusState.Keyboard), "directory focus");
            SendMessageW(island, 0x0100, 32, 0x390001);
            SendMessageW(island, 0x0101, 32, unchecked((int)0xC0390001));
            await Wait();
            Console.WriteLine($"WM_KEYDOWN Space active={Active} offset={Scroll.VerticalOffset}");
        }
        Check(Active == "review" && Scroll.VerticalOffset > 0, "directory activation");
    }

    private async Task Jump(string id, string expectedQuery = "")
    {
        var link = Links.Single(item => item.Tag as string == id);
        var transient = new List<string?>();
        void Watch(object? sender, ScrollViewerViewChangedEventArgs args)
        {
            if (args.IsIntermediate) transient.Add(Active);
        }
        Scroll.ViewChanged += Watch;
        typeof(LogSettingsPage).GetMethod("JumpTo",System.Reflection.BindingFlags.Instance |
            System.Reflection.BindingFlags.NonPublic)!.Invoke(Page,new object[]{id});
        await Wait();
        Scroll.ViewChanged -= Watch;
        if (!App.MotionAllowed) Check(transient.Count==0,$"direct {id} intermediate={transient.Count}");
        if (transient.Count > 0)
            Check(transient.All(a=>a==id),$"during jump {id} events {transient.Count}: {string.Join(",",transient.Distinct())}");
        Check(Search.Text == expectedQuery && Active == id, $"jump {id} query='{Search.Text}' active={Active} offset={Scroll.VerticalOffset:0.0}");
    }

    private async Task RoundTrip(string name, bool hidden=false, bool requireOffset=false)
    {
        var source = Get<Button>(name);
        source.StartBringIntoView(new BringIntoViewOptions { VerticalAlignmentRatio = 0.4, AnimationDesired = false });
        await Wait();
        source.Focus(FocusState.Keyboard);
        await Wait();
        if (Search.Text != "" && Scroll.ScrollableHeight > 0)
        {
            Scroll.ChangeView(null, 32, null, true);
            await Wait();
        }
        if (Search.Text.Length > 0 && !hidden)
            Check(Scroll.VerticalOffset == 32, $"rule entry {name} offset={Scroll.VerticalOffset}");
        var before = (Search.Text, Active, Log.IsExpanded, Workers.IsExpanded, Scroll.VerticalOffset);
        if (requireOffset)
            Check(before.VerticalOffset > 0, $"nonzero offset before {name}: {before.VerticalOffset}");
        Click(source);
        await Wait();
        Check(ContentFrame.Content is ReadingRulesPage, $"navigate {name}");
        if (hidden) App.Settings.SetOption("settings_categories","-review");
        // 记录恢复位置后的每次滚动，捕获先跳到 28 再弹回 32 的情况。
        var offsets = new List<double>();
        ContentFrame.Navigated += WatchReturn;
        void WatchReturn(object sender, Microsoft.UI.Xaml.Navigation.NavigationEventArgs e)
        {
            ContentFrame.Navigated -= WatchReturn;
            Scroll.ViewChanged += RecordOffset;
        }

        void RecordOffset(object? sender, ScrollViewerViewChangedEventArgs args)
        {
            offsets.Add(((ScrollViewer)sender!).VerticalOffset);
        }
        ContentFrame.GoBack();
        await Wait();
        var after = (Search.Text, Active, Log.IsExpanded, Workers.IsExpanded, Scroll.VerticalOffset);
        if (hidden)
            Check(Links.All(link => link.Tag as string != "review"), "review hidden on return");
        else
            Check(before == after, $"restore {before} -> {after}");
        if (!hidden)
        {
            await Wait();
            Check(Scroll.VerticalOffset == before.VerticalOffset && Active == before.Active,
                $"settled {name} {before.VerticalOffset} -> {Scroll.VerticalOffset}, active={Active}");
        }
        Scroll.ViewChanged -= RecordOffset;
        if (!hidden && Search.Text.Length > 0)
        {
            var restored = offsets.IndexOf(before.VerticalOffset);
            Check(restored >= 0 && offsets.Skip(restored).All(y => y == before.VerticalOffset),
                $"rule offsets {name} [{string.Join(", ", offsets)}]");
        }
        Check(Focused == (hidden ? "SettingsSearch" : name), $"focus {Focused}, hidden={hidden}");
    }

    private async Task VerifySummary(string stage, int active, int failed)
    {
        foreach(var open in new[]{true,false})
        {
            NavPane.IsPaneOpen = open;
            await Wait();
            var tooltip = ToolTipService.GetToolTip(TasksNavItem);
            var description = (tooltip as ToolTip)?.Content as string ?? tooltip as string;
            var name = AutomationProperties.GetName(TasksNavItem);
            var caption = TasksNavItem.Content as string;
            var expected = $"后台任务 · 进行中 {active} · 异常 {failed}";
            Check(TasksNavItem.IsLoaded && NavPane.IsPaneOpen==open &&
                description==expected && name==expected &&
                caption==(open ? $"后台任务 · 异常 {failed}" : "后台任务") &&
                TaskBadge.Value==active && TaskBadge.Visibility==(open ? Visibility.Visible : Visibility.Collapsed) &&
                AutomationProperties.GetName(TaskBadge)==$"进行中 {active}",
                $"{stage} pane={NavPane.IsPaneOpen} content={caption} badge={TaskBadge.Value}/{TaskBadge.Visibility} tooltip={description} name={name}");
        }
    }

    private async Task NavigationSummary()
    {
        var vm = App.ProcessesVM;
        ContentFrame.Visibility = Visibility.Collapsed;
        NavPane.Visibility = Visibility.Visible;
        await Wait();
        await VerifySummary("empty",0,0);
        vm.ApplyTaskAck(1,"download","演示一",7);
        vm.ApplyTaskAck(2,"download","演示二",7);
        vm.ApplyTaskEvent(new DownloadProgressEvent(1,2,"演示"){TaskId=1});
        vm.ApplyPauseAck(2,true);
        await VerifySummary("single batch running/paused",1,0);
        vm.ApplyTaskEvent(new DownloadErrorEvent("演示异常"){TaskId=1});
        await VerifySummary("single batch failed/paused",1,1);
        vm.ApplyTasksList(new TasksListResult { Items = new[]
        {
            new TaskItemDto(1,"download","演示一",default,"fail",0,1,"",7),
            new TaskItemDto(2,"download","演示二",default,"pause",0,1,"",7),
            new TaskItemDto(3,"download","演示三",default,"fail",0,1,"",7),
            new TaskItemDto(4,"download","演示四",default,"run",0,1,""),
            new TaskItemDto(5,"download","演示五",default,"fail",0,1,""),
            new TaskItemDto(6,"download","演示六",default,"done",1,1,""),
        }});
        await VerifySummary("mixed snapshot",2,2);
        vm.ApplyTaskEvent(new DownloadDoneEvent("","",[],[]){TaskId=4});
        await VerifySummary("single finished",1,2);
        vm.ApplyTaskEvent(new DownloadErrorEvent("演示异常"){TaskId=2});
        await VerifySummary("batch all failed",0,2);
        vm.ApplyTasksClearAck(new[]{1,2,3,4,5,6});
        await VerifySummary("clear",0,0);
        NavPane.Visibility = Visibility.Collapsed;
        ContentFrame.Visibility = Visibility.Visible;
        await Wait();
    }

    public async Task Exercise()
    {
        if (!App.Restart) await NavigationSummary();
        ContentFrame.Navigate(typeof(LogSettingsPage));
        for (int i=0;i<60 && Page.ActualWidth == 0;i++) await Task.Delay(250);
        await Wait();
        Console.WriteLine($"Page {Page.ActualWidth}x{Page.ActualHeight} Scroll {Scroll.ScrollableHeight}");
        if (Page.ActualWidth == 0) throw new InvalidOperationException("No layout");
        if (App.Restart)
        {
            Check(App.LogSettingsVM.SearchWorkers==128, $"read custom search workers {App.LogSettingsVM.SearchWorkers}");
            Check(App.Settings.Theme==ThemeMode.Light && Get<RadioButton>("ThemeLightRadio").IsChecked==true, $"read theme {App.Settings.Theme}");
            Check(AccentIndex==2 && Get<ComboBox>("AccentChoice").SelectedIndex==2, $"read accent {AccentIndex}");
            Check(TextSizeIndex==2 && Get<ComboBox>("PageScale").SelectedIndex==2, $"read size {TextSizeIndex}");
            Check(Links.Count==5 && Links[0].Tag as string=="review" && Links.All(l=>l.Tag as string!="storage"), $"read order {string.Join(",",Links.Select(l=>l.Tag))}");
            Check(App.Settings.GetOption(SettingsStore.OptSiteSpeedExpanded, false),"read SiteSpeedExpanded=true");
            return;
        }
        Check(!App.Settings.GetOption(SettingsStore.OptSiteSpeedExpanded,false), "speed collapsed default");
        Check(Links.Count==6, $"links {string.Join(",",Links.Select(item=>item.Tag))}, width {Links[0].ActualWidth}");
        Layout();
        foreach(var theme in new[]{ElementTheme.Light,ElementTheme.Dark,ElementTheme.Default})
        {
            Get<RadioButton>(theme switch {ElementTheme.Light=>"ThemeLightRadio",ElementTheme.Dark=>"ThemeDarkRadio",_=>"ThemeSystemRadio"}).IsChecked=true;
            await Wait();
            Check(RootGrid.RequestedTheme==theme,$"theme {theme} -> {RootGrid.ActualTheme}");
        }
        var accent = Get<ComboBox>("AccentChoice");
        var brush = (SolidColorBrush)Application.Current.Resources["AccentBrush"];
        var original = brush.Color;
        foreach (var index in new[] {1,2,0})
        {
            accent.SelectedIndex = index;
            await Wait();
            Check(AccentIndex==index && ((brush.Color==original)==(index==0)), $"accent {index} {brush.Color}");
        }
        foreach (var id in Links.Select(l => l.Tag.ToString()!).ToArray()) await Jump(id);
        Scroll.ChangeView(null, 0, null, true);
        await Wait();
        Check(Active=="appearance", $"scroll top {Active}");
        if (Environment.GetEnvironmentVariable("DEMO_WHEEL") == "manual")
            Console.WriteLine("MANUAL wheel left to operator");
        else
            await Wheel();
        await ClickDirectory();
        var enabled = App.MotionAllowed;
        App.MotionAllowed = false;
        await Jump("storage");
        await Jump("appearance");
        App.MotionAllowed = enabled;
        await Jump("review");
        Log.IsExpanded = false;
        Workers.IsExpanded = true;
        await Wait();
        await RoundTrip("AdsButton", requireOffset: true);
        Search.Text = "校验";
        await Wait();
        Check(Links.Count(item => item.Opacity==1)==2, $"filter hits={Links.Count(item => item.Opacity==1)}");
        Check(Links.All(item=>item.ActualWidth==Links[0].ActualWidth && item.Visibility==Visibility.Visible), "search links fixed");
        Check(Workers.IsExpanded && Workers.Visibility == Visibility.Visible, "workers expanded before collapse");
        Workers.IsExpanded = false;
        await Wait();
        Check(!Workers.IsExpanded, "workers collapsed before navigation");
        // 32 曾在焦点回到规则按钮时变为 28。连续往返，覆盖新页面和重复导航。
        for (var pass = 0; pass < 3; pass++)
            await RoundTrip("ReadingRulesButton", requireOffset: true);
        await Jump("review");
        Search.Text = "广告";
        await Wait();
        await Jump("storage");
        await Jump("review");
        await RoundTrip("AdsButton",true);
        Search.Text="并发";
        await Wait();
        await ClearQuery(whileTyping: true);
        App.Settings.SetOption("settings_categories","review,-storage");
        ContentFrame.Navigate(typeof(LogSettingsPage));
        await Wait();
        Check(Links.First().Tag as string=="review" && Links.Count==5, $"sort/hide {Links.Count}, first {Links.First().Tag}");
        Search.Text="没有这样的设置";
        await Wait();
        Check(Get<TextBlock>("SettingsEmpty").Visibility==Visibility.Visible && Links.Count==5, "no search hit");
        Search.Text="目录";
        await Wait();
        Check(Links.Count==6 && Links[1].Tag as string=="storage" && Active=="storage"
            && Get<TextBlock>("SettingsEmpty").Visibility==Visibility.Collapsed,$"temporary storage hit in saved order {string.Join(',',Links.Select(l=>l.Tag))} active={Active}");
        await Jump("storage", "目录");
        await ClearQuery();
        Check(Links.Count==5 && Links.All(l=>l.Tag as string!="storage"), "restore hidden storage");
        Search.Text="分章";
        await Wait();
        Click(Get<Button>("ReadingRulesButton"));
        await Wait();
        ContentFrame.Navigate(typeof(Page));
        await Wait();
        ContentFrame.Navigate(typeof(LogSettingsPage));
        await Wait();
        Check(Search.Text=="" && Scroll.VerticalOffset==0, $"other entry '{Search.Text}' {Scroll.VerticalOffset}");
        await ManageAndReset();
        await VerifyCategoryReturn();
        await VerifyWorkers();
        foreach (var (width,height) in new[]{(500,500),(720,500),(912,525),(1280,800)})
        {
            AppWindow.Resize(new Windows.Graphics.SizeInt32(width,height));
            await Wait();
            foreach(var size in new[]{0,1,2})
            {
                Get<ComboBox>("PageScale").SelectedIndex=size;
                await Wait();
                Check(Math.Abs(Page.ActualWidth*(1.0+size*0.1) - RootGrid.ActualWidth)<2, $"{width}×{height} zoom {100+size*10}% {Page.ActualWidth} / {RootGrid.ActualWidth}");
                Layout();
            }
        }
        Check(_themeLayouts.Count==2, "theme switches between horizontal and vertical");
        Get<RadioButton>("ThemeLightRadio").IsChecked=true;
        Get<ComboBox>("AccentChoice").SelectedIndex=2;
        App.Settings.SetOption("settings_categories", "review,-storage");
        App.Settings.SetOption(SettingsStore.OptSiteSpeedExpanded,true);
        await Wait();
        Console.WriteLine("End probes");
    }
}
