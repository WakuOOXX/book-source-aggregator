using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using NovelDownloader.Views;
using NovelDownloader.Services;
using Windows.Foundation;

namespace NovelDownloader;

public partial class App : Application
{
    private readonly Grid root = new();
    private readonly Border host = new();
    private readonly TextBlock notice = new() { Text = "仅演示 · 合成数据", VerticalAlignment = VerticalAlignment.Center };
    private static App Demo => (App)Current;
    private MainWindow window = null!;
    private readonly bool probe = Environment.GetEnvironmentVariable("ARGUS_PROBE") == "1";
    private MainPage search = null!;
    private ProcessesPage tasks = null!;
    private DownloadsPage files = null!;
    private int blocked;
    private string? returned;
    private Exception? error;

    public App()
    {
        InitializeComponent();
        UnhandledException += (_, e) => { Console.WriteLine(e.Exception); Environment.Exit(3); };
        UiGuard.Reported += e => { error = e.Exception; Console.WriteLine(error); };
    }

    public static void Block()
    {
        Demo.blocked++;
        Demo.notice.Text = "仅演示，操作已阻止";
        Console.WriteLine(Demo.notice.Text);
    }

    public void OpenSearch(string? keyword)
    {
        returned = keyword;
        host.Child = search;
        if (keyword != null) MainVM.Keyword = keyword;
    }

    protected override async void OnLaunched(LaunchActivatedEventArgs args)
    {
        try
        {
            window = new MainWindow { Title = "ARGUS 演示 • 内存样本", Content = root };
            root.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
            root.RowDefinitions.Add(new RowDefinition());
            var bar = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
            Seed();
            tasks = new ProcessesPage();
            search = new MainPage();
            files = new DownloadsPage();
            host.Child = tasks;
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
            Add("追加样本", () => { host.Child = search; Append(8); });
            Add("下载中", () => { host.Child = search; ToggleDownload(); });
            Add("文件", () => host.Child = files);
            bar.Children.Add(notice);
            window.Activate();
            await Task.Delay(300);
            void Resize(int width, int height)
            {
                var scale = root.XamlRoot.RasterizationScale;
                window.AppWindow.ResizeClient(new Windows.Graphics.SizeInt32((int)Math.Round(width * scale),
                    (int)Math.Round((height + bar.ActualHeight) * scale)));
            }
            var w = int.Parse(Environment.GetEnvironmentVariable("ARGUS_WIDTH") ?? "912");
            var h = int.Parse(Environment.GetEnvironmentVariable("ARGUS_HEIGHT") ?? "525");
            Resize(w, h);
            if (!probe) return;
            if (IsRestart)
            {
                await Task.Delay(550);
                CheckSpeedPanel(expanded: true);
                Console.WriteLine($"PASS 站点速度重启读回，进程 {Environment.ProcessId}");
                window.Close();
                return;
            }
            var sizes = Environment.GetEnvironmentVariable("ARGUS_ALL") == "1"
                ? new[] { (720,500), (912,525), (1248,720) } : new[] { (w,h) };
            foreach (var size in sizes)
            {
                host.Child = tasks;
                Resize(size.Item1, size.Item2);
                await Task.Delay(550);
                Console.WriteLine($"tasks {tasks.ActualWidth}x{tasks.ActualHeight} {ProcessesVM.SummaryText}");
                await ExerciseSpeedPanel();
                await ExerciseTasks();
                host.Child = search;
                await Task.Delay(450);
                Console.WriteLine($"search {search.ActualWidth}x{search.ActualHeight} {MainVM.SessionBadge}");
                await ExerciseSearch();
                host.Child = files;
                await Task.Delay(450);
                await ExerciseFiles();
            }
            if (Environment.GetEnvironmentVariable("ARGUS_ALL") == "1")
                await ExerciseScale();
            host.Child = tasks;
            await Task.Delay(450);
            ToggleSpeedPanel();
            await Task.Delay(300);
            CheckSpeedPanel(expanded: true);
            Console.WriteLine($"PASS 站点速度保存，进程 {Environment.ProcessId}");
            if (error != null) throw error;
            window.Close();
        }
        catch (Exception e)
        {
            Console.WriteLine(e);
            Environment.Exit(2);
        }
    }

    private static void ToggleDownload()
    {
        if (MainVM.IsDownloading) MainVM.AbortDownload("演示结束");
        else
        {
            MainVM.BeginDownload(2, "全部下载", "TXT");
            MainVM.DownloadStatus = "第 1/2 本 · 山海漫游笔记附录与群岛风物志之未解谜题 · 正在追加模拟章节 72/132";
            MainVM.ApplyEvent(new Services.Backend.DownloadProgressEvent(72, 132, MainVM.DownloadStatus));
        }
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
}
