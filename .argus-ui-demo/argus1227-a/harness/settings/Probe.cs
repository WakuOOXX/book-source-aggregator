using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Automation.Peers;
using Microsoft.UI.Xaml.Automation.Provider;
using Microsoft.UI.Xaml.Controls.Primitives;
using Microsoft.UI.Xaml.Input;
using NovelDownloader.Views;
using CommunityToolkit.WinUI.Controls;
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
        if (transient.Count > 0)
            Check(transient.All(a=>a==id),$"during jump {id} events {transient.Count}: {string.Join(",",transient.Distinct())}");
        Check(Search.Text == "" && Active == id, $"jump {id} active={Active} offset={Scroll.VerticalOffset:0.0}");
    }

    private async Task RoundTrip(string name, bool hidden=false)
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
        Click(source);
        await Wait();
        Check(ContentFrame.Content is ReadingRulesPage, $"navigate {name}");
        if (hidden) App.Settings.SetOption("settings_categories","-review");
        ContentFrame.GoBack();
        await Wait();
        var after = (Search.Text, Active, Log.IsExpanded, Workers.IsExpanded, Scroll.VerticalOffset);
        Check(before == after || hidden, $"restore {before} -> {after}");
        Check(Focused == (hidden ? "SettingsSearch" : name), $"focus {Focused}, hidden={hidden}");
    }

    public async Task Exercise()
    {
        ContentFrame.Navigate(typeof(LogSettingsPage));
        for (int i=0;i<60 && Page.ActualWidth == 0;i++) await Task.Delay(250);
        await Wait();
        Console.WriteLine($"Page {Page.ActualWidth}x{Page.ActualHeight} Scroll {Scroll.ScrollableHeight}");
        if (Page.ActualWidth == 0) throw new InvalidOperationException("No layout");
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
        await Jump("review");
        Log.IsExpanded = false;
        Workers.IsExpanded = true;
        await Wait();
        await RoundTrip("AdsButton");
        Search.Text = "校验";
        await Wait();
        Check(Links.Count(item => item.Opacity==1)==2, $"filter hits={Links.Count(item => item.Opacity==1)}");
        Workers.IsExpanded = false;
        await Wait();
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
        Get<ComboBox>("PageScale").SelectedIndex=2;
        await Wait();
        Check(Math.Abs(Page.ActualWidth*1.2 - ((Grid)Content).ActualWidth)<2, $"zoom {Page.ActualWidth} / {((Grid)Content).ActualWidth}");
        Layout();
        Console.WriteLine("End probes");
    }
}
