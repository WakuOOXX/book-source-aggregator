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
        Click(Children(Page).OfType<Button>().First(button=>button.Content as string=="管理分类"));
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
        controls = await Manage();
        Press(controls,"恢复默认");
        await Wait();
        Press(controls,"完成");
        await Wait();
        Check(Links.Count==6 && Links.First().Tag as string=="appearance", "reset categories");
    }

    private void Layout()
    {
        foreach (var name in new[] {"NormEquivToggle", "NormDigitsToggle", "ZebraToggle"})
        {
            var toggle = Get<ToggleSwitch>(name);
            var panel = (StackPanel)toggle.Parent;
            var label = (TextBlock)panel.Children[panel.Children.IndexOf(toggle)-1];
            var gap = toggle.TransformToVisual(label).TransformPoint(default).Y - label.ActualHeight;
            Check(gap>=0 && label.ActualHeight>0,$"{name} label={label.ActualWidth}×{label.ActualHeight} gap={gap}");
        }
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
        var island = DemoInputSite();
        var center = Scroll.TransformToVisual(RootGrid).TransformPoint(
            new Windows.Foundation.Point(Scroll.ActualWidth / 2, Scroll.ActualHeight / 2));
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

    private async Task Jump(string id)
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
        Check(Search.Text == "" && Active == id, $"jump {id} active={Active} offset={Scroll.VerticalOffset:0.0}");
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
        var before = (Search.Text, Active, Log.IsExpanded, Workers.IsExpanded, Scroll.VerticalOffset);
        if (requireOffset)
            Check(before.VerticalOffset > 0, $"nonzero offset before {name}: {before.VerticalOffset}");
        Click(source);
        await Wait();
        Check(ContentFrame.Content is ReadingRulesPage, $"navigate {name}");
        if (hidden) App.Settings.SetOption("settings_categories","-review");
        ContentFrame.GoBack();
        await Wait();
        var after = (Search.Text, Active, Log.IsExpanded, Workers.IsExpanded, Scroll.VerticalOffset);
        if (hidden)
            Check(Links.All(link => link.Tag as string != "review"), "review hidden on return");
        else
            Check(before == after, $"restore {before} -> {after}");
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
        await RoundTrip("ReadingRulesButton");
        await Jump("review");
        Search.Text = "广告";
        await Wait();
        await Jump("storage");
        await Jump("review");
        await RoundTrip("AdsButton",true);
        Search.Text="并发";
        await Wait();
        Click(Children(Page).OfType<Button>().First(button=>button.Content as string=="清除搜索"));
        await Wait();
        Check(Search.Text=="" && Focused=="SettingsSearch" && Links.All(l=>l.Opacity==1), $"clear search focus {Focused}");
        App.Settings.SetOption("settings_categories","review,-storage");
        ContentFrame.Navigate(typeof(LogSettingsPage));
        await Wait();
        Check(Links.First().Tag as string=="review" && Links.Count==5, $"sort/hide {Links.Count}, first {Links.First().Tag}");
        Search.Text="目录";
        await Wait();
        Check(Get<TextBlock>("SettingsEmpty").Visibility==Visibility.Visible,"hidden storage");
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
        foreach (var (width,height) in new[]{(720,500),(912,525),(1280,800)})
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
        Get<RadioButton>("ThemeLightRadio").IsChecked=true;
        Get<ComboBox>("AccentChoice").SelectedIndex=2;
        App.Settings.SetOption("settings_categories", "review,-storage");
        App.Settings.SetOption(SettingsStore.OptSiteSpeedExpanded,true);
        await Wait();
        Console.WriteLine("End probes");
    }
}
