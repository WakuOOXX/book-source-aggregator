using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using NovelDownloader.Views;
using Windows.Foundation;

namespace NovelDownloader;

public partial class App : Application
{
    private readonly Grid root = new();
    private readonly TextBlock notice = new() { Text = "仅演示 · 合成数据" };
    private static App Demo => (App)Current;
    private Window window = null!;
    private readonly bool probe = Environment.GetEnvironmentVariable("ARGUS_PROBE") == "1";

    public App()
    {
        InitializeComponent();
        UnhandledException += (_, e) => { Console.WriteLine(e.Exception); Environment.Exit(3); };
    }

    public static void Block()
    {
        Demo.notice.Text = "仅演示，操作已阻止";
        Console.WriteLine(Demo.notice.Text);
    }

    protected override async void OnLaunched(LaunchActivatedEventArgs args)
    {
        try
        {
            window = new Window { Title = "ARGUS 演示 • 内存样本", Content = root };
            root.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
            root.RowDefinitions.Add(new RowDefinition());
            var bar = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
            var tasks = new ProcessesPage();
            var search = new MainPage();
            var host = new Border { Child = tasks };
            Grid.SetRow(host, 1);
            root.Children.Add(bar);
            root.Children.Add(host);
            void Add(string label, Action action)
            {
                var button = new Button { Content = label };
                button.Click += (_, _) => action();
                bar.Children.Add(button);
            }
            Add("后台任务", () => host.Child = tasks);
            Add("搜索", () => host.Child = search);
            Add("追加样本", () => { host.Child = search; search.Sample.Append(8); });
            Add("站点样本", () => {
                host.Child = tasks;
                if (tasks.Sample.Sites.Count > 0) tasks.Sample.ApplySiteList([], "auto");
                else tasks.Sample.ApplySiteList([("demo.invalid", "auto", 4)], "auto");
            });
            bar.Children.Add(notice);
            window.Activate();
            await Task.Delay(300);
            void Resize(int width, int height)
            {
                var scale = root.XamlRoot.RasterizationScale;
                window.AppWindow.ResizeClient(new Windows.Graphics.SizeInt32((int)Math.Round(width * scale),
                    (int)Math.Round((height + bar.ActualHeight) * scale)));
            }
            Resize(int.Parse(Environment.GetEnvironmentVariable("ARGUS_WIDTH") ?? "912"),
                int.Parse(Environment.GetEnvironmentVariable("ARGUS_HEIGHT") ?? "525"));
            if (!probe) return;
            await Task.Delay(550);
            Report(tasks, tasks.List);
            await ProbeButton(tasks, "暂停");
            tasks.Sample.ApplySiteList([], "auto");
            await Task.Delay(350);
            Report(tasks, tasks.List);
            tasks.List.ScrollIntoView(tasks.List.Items.Last(), ScrollIntoViewAlignment.Leading);
            await Task.Delay(600);
            Console.WriteLine("batch after scrolling");
            Report(tasks, tasks.List);
            await ProbeButton(tasks, "停止整批");
            host.Child = search;
            await Task.Delay(450);
            Report(search, search.List);
            await ProbeButton(search, "搜索");
            await ProbeButton(search, "下载选中 (2)");
            var kept = search.List.SelectedItems.ToArray();
            var viewer = Children(search.List).OfType<ScrollViewer>().First();
            viewer.ChangeView(null, 72, null, true);
            await Task.Delay(200);
            var offset = viewer.VerticalOffset;
            search.Sample.Append(8);
            await Task.Delay(450);
            Report(search, search.List);
            var after = viewer.VerticalOffset;
            Console.WriteLine($"append same={kept.SequenceEqual(search.List.SelectedItems)} offset={offset} -> {after}");
            if (search.List.SelectedItems.Count != 2 || search.List.Items.Count != 20 ||
                !kept.SequenceEqual(search.List.SelectedItems) || offset <= 0 || offset != after)
                throw new InvalidOperationException("结果追加后多选丢失");
            window.Close();
        }
        catch (Exception e)
        {
            Console.WriteLine(e);
            Environment.Exit(2);
        }
    }

    private async Task ProbeButton(Page page, string label)
    {
        notice.Text = "演示";
        var button = Children(page).OfType<Button>().First(b => Equals(b.Content, label));
        Console.WriteLine($"probe {label}");
        var peer = new Microsoft.UI.Xaml.Automation.Peers.ButtonAutomationPeer(button);
        ((Microsoft.UI.Xaml.Automation.Provider.IInvokeProvider)peer).Invoke();
        await Task.Delay(150);
        if (notice.Text == "演示") throw new InvalidOperationException(label + " 没有显示阻断提示");
    }

    private static IEnumerable<FrameworkElement> Children(FrameworkElement node)
    {
        for (var i = 0; i < VisualTreeHelper.GetChildrenCount(node); i++)
        {
            if (VisualTreeHelper.GetChild(node, i) is not FrameworkElement child || child.Visibility != Visibility.Visible) continue;
            yield return child;
            foreach (var descendant in Children(child)) yield return descendant;
        }
    }

    private static void Report(Page page, ListView list)
    {
        Console.WriteLine($"{page.GetType().Name} {page.ActualWidth}x{page.ActualHeight} items={list.Items.Count} selected={list.SelectedItems.Count}");
        Rect Bounds(FrameworkElement el) => el.TransformToVisual(page).TransformBounds(new Rect(0, 0, el.ActualWidth, el.ActualHeight));
        var bounds = Bounds(list);
        Console.WriteLine($"list y={bounds.Y:F0} height={bounds.Height:F0}");
        if (page is MainPage)
        {
            var hint = Children(page).OfType<TextBlock>().Single(t => t.Text.Contains("Shift"));
            var all = Children(page).OfType<Button>().Single(b => Equals(b.Content, "全选"));
            var gap = Bounds(hint).Top - Bounds(all).Bottom;
            var badge = Children(page).OfType<TextBlock>().Single(t => t.Text.StartsWith("会话 #"));
            var selected = Children(page).OfType<TextBlock>().Single(t => t.Text.StartsWith("已选 "));
            var room = Bounds(all).Left - Bounds(selected).Right;
            if (room < 0 || selected.IsTextTrimmed)
                throw new InvalidOperationException("选择计数与全选控件冲突");
            Console.WriteLine($"toolbar gap={room:F0} session trim={badge.IsTextTrimmed} tip={ToolTipService.GetToolTip(badge) ?? ToolTipService.GetToolTip((FrameworkElement)badge.Parent)}");
            Console.WriteLine($"hint gap={gap:F0} trim={hint.IsTextTrimmed}");
            if (gap < 0 || hint.IsTextTrimmed) throw new InvalidOperationException("框选提示被遮挡");
        }
        foreach (var el in Children(page))
        {
            if (el.ActualWidth <= 0 || el.ActualHeight <= 0) continue;
            var box = Bounds(el);
            if (box.Top >= page.ActualHeight || box.Bottom < 0) continue;
            if (box.Top >= bounds.Bottom && Children(list).Contains(el)) continue;
            if (el is TextBlock t && !string.IsNullOrWhiteSpace(t.Text) && !t.Text.StartsWith("第 "))
                Console.WriteLine($"{box.X:F0},{box.Y:F0} {box.Width:F0}x{box.Height:F0} {(t.IsTextTrimmed ? "trim" : "")} {t.Text}");
            if (el is Button b)
                Console.WriteLine($"button {box.Left:F0}..{box.Right:F0} y={box.Top:F0}..{box.Bottom:F0} {b.Content}");
        }
    }
}
