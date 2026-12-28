using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using NovelDownloader.Models;
using NovelDownloader.ViewModels;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;

namespace NovelDownloader
{
    public partial class App
    {
        public static Window? Window => ((App?)Current)?.window;
        public static MainViewModel MainVM { get; } = new();
        public static ProcessesViewModel ProcessesVM { get; } = new();
        public static SettingsStore Settings { get; } = CreateSettings();
        private static bool IsRestart => Environment.GetEnvironmentVariable("ARGUS_PAGES_PHASE") == "restart";

        private static SettingsStore CreateSettings()
        {
            var session = new DirectoryInfo(AppContext.BaseDirectory);
            while (session.Name != "argus1227-a")
                session = session.Parent ?? throw new InvalidOperationException("Missing demo session");

            if (session.Parent?.Name != ".argus-ui-demo" ||
                !Guid.TryParseExact(Environment.GetEnvironmentVariable("ARGUS_PAGES_RUN"), "N", out var run))
                throw new InvalidOperationException("Missing demo identity");

            var directory = Path.Combine(session.FullName, "data", "pages", run.ToString("N"));
            if (File.Exists(Path.Combine(directory, "settings.json")) != IsRestart)
                throw new InvalidOperationException("Unexpected demo settings state");

            return new SettingsStore(directory);
        }
        private static readonly BackendClient blocker = new();

        // 让搜索页在 BeginSearch / BeginDownload 改变当前视图前走未连接分支。
        // 后台任务页要经过原有确认框，所有命令最后由内存替身阻断。
        public static BackendClient? Backend
        {
            get
            {
                if (Demo.host.Child is not Views.MainPage) return blocker;
                Block();
                return null;
            }
        }

        private const int SessionId = 1234;
        internal static void Seed()
        {
            MainVM.BeginSearch("山海漫游笔记附录与群岛风物志之未解谜题");
            MainVM.OnSearchTaskAccepted(SessionId, "搜索 " + MainVM.Keyword);
            MainVM.BackendStatus = "离线演示";
            MainVM.SearchProgress = "演示 • 正在追加合成结果";
            MainVM.ApplyGroups(["演示组", "馆藏"]);
            Append(12);

            var tasks = ProcessesVM;
            tasks.ApplySiteList([("demo.invalid", "auto", 4)], "auto");
            tasks.Status = "演示 • 所有命令均已隔离";
            tasks.Tasks.Add(new TaskRow(SessionId, "search", $"搜索 {MainVM.Keyword}", "") { StatusRaw="run", Done=45, Total=180 });
            tasks.Tasks.Add(new TaskRow(2, "download", "星海旅途", "single") { StatusRaw="pause", Done=115, Total=202 });
            tasks.Tasks.Add(new TaskRow(3, "download", "中转站", "single") { StatusRaw="fail", Done=3, Total=42, Note="模拟超时" });
            tasks.Tasks.Add(new TaskRow(4, "download", "山海", "single") { StatusRaw="done", Done=75, Total=75 });
            for (var i = 1; i <= 5; i++)
            {
                tasks.Tasks.Add(new TaskRow(i + 4, "download", $"演示批次第 {i} 项 · 沿海风物图志", "batch")
                {
                    BatchId=11, BatchIndex=i, BatchCount=5, Done=i == 1 ? 100 : 35, Total=100,
                    StatusRaw=i == 1 ? "done" : "run"
                });
            }
            tasks.Tasks.Add(new TaskRow(10, "review", "群岛图志校验", "local") { StatusRaw="done", Done=3, Total=3 });
            tasks.RebuildGroups();
        }

        private static void Append(int count)
        {
            var items = new List<HitItem>();
            for (var i = 0; i < count; i++)
            {
                var n = MainVM.Hits.Count + i + 1;
                items.Add(new HitItem {
                    Name = n % 2 == 0 ? $"山海 · {n}" : $"山海漫游笔记第 {n} 卷：群岛地图与东方远古传说的漫长记录",
                    Author = $"作者 {n}", Kind = "幻想",
                    LastChapter = $"第 {n * 11} 章 · 终点与起点之间的未完成航线",
                    SourceName = $"馆藏演示分组 {n}", Blocked = n % 5 == 0
                });
            }
            MainVM.AddHitsRange(items, SessionId);
        }
    }

    public sealed partial class MainWindow : Window
    {
        public void NavigateToSearchWithKeyword(string? keyword) => ((App)Application.Current).OpenSearch(keyword);
        public void NavigateToTag(string tag) => App.Block();
        public void NavigateToReviewWithReport(string? report) => App.Block();
    }
}

namespace NovelDownloader.Views
{
    public sealed partial class MainPage
    {
        public ListView List => ResultsView;
        public MarqueeSelection Selection => _marquee!;
    }
    public sealed partial class ProcessesPage
    {
        public ListView List => TasksView;
    }
    public sealed partial class DownloadsPage
    {
        public DownloadsViewModel ViewModel { get; } = new();
        private BackendClient? Backend => App.Backend;
        public ListView List => FilesView;
        public MarqueeSelection Selection { get; }
        public MenuFlyout Menu => (MenuFlyout)FilesView.RowContextFlyout!;
        public DownloadsPage()
        {
            DataContext = ViewModel;
            InitializeComponent();
            for (int i = 1; i <= 5; i++)
                ViewModel.Files.Add(new DownloadBookRow($"演示卷 {i}", $"演示卷 {i}.txt", $"memory:{i}",
                    "txt", 100, DateTimeOffset.UnixEpoch, "100 B", "仅演示"));
            Selection = new MarqueeSelection(FilesView, ListCard, MarqueeCanvas, MarqueeRect);
        }
        private void FilesView_Sorting(object? sender, WinUI.TableView.TableViewSortingEventArgs e) => e.Handled = true;
        private void OpenDir_Click(object sender, RoutedEventArgs e) => App.Block();
        private void RowOpen_Click(object sender, RoutedEventArgs e) => App.Block();
        private void RowReveal_Click(object sender, RoutedEventArgs e) => App.Block();
        private void RowNotes_Click(object sender, RoutedEventArgs e) => App.Block();
        private void Refresh_Click(object sender, RoutedEventArgs e) => App.Block();
        private void ModeBar_SelectionChanged(SelectorBar sender, SelectorBarSelectionChangedEventArgs args) => App.Block();
        private void FilesView_CellDoubleTapped(object? sender, WinUI.TableView.TableViewCellDoubleTappedEventArgs e) => App.Block();
    }
}

namespace NovelDownloader.ViewModels
{
    public sealed record OptionItem(string Value, string Label);
}

namespace NovelDownloader.Services
{
    public static class TraceLog
    {
        public static void Write(string message) { }
    }
}

namespace NovelDownloader.Services.Backend
{
    public sealed class BackendClient
    {
        public bool IsRunning => true;
        private static Task Block()
        {
            App.Block();
            return Task.CompletedTask;
        }

        public Task TaskPauseAsync(int id, bool value) => Block();
        public Task TaskStopAsync(int id) => Block();
        public Task TaskStopBatchAsync(int batchId) => Block();
        public Task TaskRemoveAsync(int id) => Block();
        public Task TasksClearAsync() => Block();
        public Task PolicySetAsync(string policy) => Block();
        public Task SiteSetAsync(string host, string policy, int? workers) => Block();
        public Task SiteRemoveAsync(string host) => Block();
        public Task SearchAsync(string keyword, bool fuzzy, bool rel, string domain, bool deepOnly,
            string? group, int? workers) => Block();
        public Task DownloadsDeleteAsync(string path, bool repaired) => Block();
        public Task DownloadAsync(IReadOnlyList<HitItem> hits, string mode, string format, string output, int? workers)
            => Block();
        public Task StopAsync() => Block();
        public Task TasksListAsync() => Task.CompletedTask;
        public Task ConfigGetAsync() => Task.CompletedTask;
        public Task SiteListAsync() => Task.CompletedTask;
    }
}
