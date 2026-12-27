using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using NovelDownloader.Models;
using NovelDownloader.ViewModels;
using System.Collections.ObjectModel;

namespace NovelDownloader.ViewModels
{
    public sealed record OptionItem(string Value, string Label);

    public sealed class DemoResults : ObservableObject
    {
        public ObservableCollection<HitItem> Hits { get; } = new();
        public string Keyword { get; set; } = "山海";
        public string[] Domains { get; } = ["书名 / 作者"];
        public string Domain { get; set; } = "书名 / 作者";
        public string[] SourceGroups { get; } = ["全部", "演示组"];
        public string SourceGroup { get; set; } = "全部";
        public bool Fuzzy { get; set; } = true;
        public bool RelatedOnly { get; set; }
        public bool DeepOnly { get; set; }
        public string SessionBadge => $"会话 #1234「{Keyword}」· 搜索中";
        public string HitBadgeText => $"命中 {Hits.Count} 本";
        public string SelectedBadgeText => $"已选 {Selected} 本";
        public bool HasCurrentSearch => true;
        public bool IsSearching => true;
        public bool ShowEmptyHint => Hits.Count == 0;
        public string ExportFormat { get; set; } = "TXT";
        public string DownloadMode { get; set; } = "全部下载";
        public string DownloadButtonText => $"下载选中 ({Selected})";
        public bool CanDownload => Selected > 0;
        public string SearchProgress => "演示 • 正在追加合成结果";
        public string BackendStatus => "离线演示";
        public bool IsDownloading => false;
        public double DownloadProgress => 0;
        public bool IsDownloadIndeterminate => false;
        public string DownloadStatus => "";
        public int Selected { get; private set; }

        public void SetSelection(int count)
        {
            Selected = count;
            OnPropertyChanged(nameof(SelectedBadgeText));
            OnPropertyChanged(nameof(DownloadButtonText));
            OnPropertyChanged(nameof(CanDownload));
        }

        public void Append(int count)
        {
            if (Hits.Count > 0)
            {
                Keyword = "山海漫游笔记附录与群岛风物志之未解谜题";
                OnPropertyChanged(nameof(Keyword));
                OnPropertyChanged(nameof(SessionBadge));
            }
            for (var i = 0; i < count; i++)
            {
                var n = Hits.Count + 1;
                Hits.Add(new HitItem {
                    Name = n % 2 == 0 ? $"山海 · {n}" : $"山海漫游笔记第 {n} 卷：群岛地图与东方远古传说的漫长记录",
                    Author = $"作者 {n}", Kind = "幻想",
                    LastChapter = $"第 {n * 11} 章 · 终点与起点之间的未完成航线",
                    SourceName = $"馆藏演示分组 {n}", Blocked = n % 5 == 0
                });
            }
            OnPropertyChanged(nameof(HitBadgeText));
            OnPropertyChanged(nameof(ShowEmptyHint));
        }
    }
}

namespace NovelDownloader.Views
{
    public sealed partial class MainPage : Page
    {
        public DemoResults Sample { get; } = new();
        public ListView List => ResultsView;
        private MarqueeSelection? marquee;
        public MainPage()
        {
            InitializeComponent();
            DataContext = Sample;
            Sample.Append(12);
            var seeded = false;
            Loaded += (_, _) =>
            {
                marquee ??= new MarqueeSelection(ResultsView, ResultsCard, MarqueeCanvas, MarqueeRect);
                if (seeded) return;
                seeded = true;
                ResultsView.SelectedItems.Add(Sample.Hits[0]);
                ResultsView.SelectedItems.Add(Sample.Hits[2]);
            };
        }
        private void ResultsView_SelectionChanged(object sender, SelectionChangedEventArgs e)
            => Sample.SetSelection(ResultsView.SelectedItems.Count);
        private void SearchBox_QuerySubmitted(AutoSuggestBox sender, AutoSuggestBoxQuerySubmittedEventArgs args) => App.Block();
        private void SearchButton_Click(object sender, RoutedEventArgs e) => App.Block();
        private void StopCurrent_Click(object sender, RoutedEventArgs e) => App.Block();
        private void Download_Click(object sender, RoutedEventArgs e) => App.Block();
        private void SelectAll_Click(object sender, RoutedEventArgs e) => ResultsView.SelectAll();
        private void ClearSelection_Click(object sender, RoutedEventArgs e) => ResultsView.SelectedItems.Clear();
        private void InvertSelection_Click(object sender, RoutedEventArgs e)
        {
            var previous = ResultsView.SelectedItems.ToHashSet();
            ResultsView.SelectedItems.Clear();
            foreach (var item in Sample.Hits.Where(item => !previous.Contains(item)))
                ResultsView.SelectedItems.Add(item);
        }
    }

    public sealed partial class ProcessesPage : Page
    {
        public ProcessesViewModel Sample { get; } = new();
        public ListView List => TasksView;
        public ProcessesPage()
        {
            InitializeComponent();
            Sample.ApplySiteList([("demo.invalid", "auto", 4)], "auto");
            Sample.Status = "演示 • 所有命令均已隔离";
            Sample.Tasks.Add(new TaskRow(1, "search", "山海漫游笔记 · 长关键词的单独任务", "") { StatusRaw="run", Done=45, Total=180 });
            Sample.Tasks.Add(new TaskRow(2, "download", "星海旅途", "single") { StatusRaw="pause", Done=115, Total=202 });
            Sample.Tasks.Add(new TaskRow(3, "download", "中转站", "single") { StatusRaw="fail", Done=3, Total=42, Note="模拟超时" });
            Sample.Tasks.Add(new TaskRow(4, "download", "山海", "single") { StatusRaw="done", Done=75, Total=75 });
            for (var i = 1; i <= 5; i++)
            {
                Sample.Tasks.Add(new TaskRow(i + 4, "download", $"演示批次第 {i} 项 · 沿海风物图志", "batch")
                {
                    BatchId=11, BatchIndex=i, BatchCount=5, Done=35, Total=100,
                    StatusRaw=i == 1 ? "done" : "run"
                });
            }
            Sample.RebuildGroups();
            DataContext = Sample;
            PolicyCombo.ItemsSource = SiteRow.PolicyList;
            PolicyCombo.SelectedIndex = 0;
        }

        private void PolicyCombo_SelectionChanged(object sender, SelectionChangedEventArgs e)
        {
            if (IsLoaded) App.Block();
        }
        private void ClearDone_Click(object sender, RoutedEventArgs e) => App.Block();
        private void AddSite_Click(object sender, RoutedEventArgs e) => App.Block();
        private void RemoveSite_Click(object sender, RoutedEventArgs e) => App.Block();
        private void Pause_Click(object sender, RoutedEventArgs e) => App.Block();
        private void Resume_Click(object sender, RoutedEventArgs e) => App.Block();
        private void Stop_Click(object sender, RoutedEventArgs e) => App.Block();
        private void Remove_Click(object sender, RoutedEventArgs e) => App.Block();
        private void OpenSearch_Click(object sender, RoutedEventArgs e) => App.Block();
        private void OpenBook_Click(object sender, RoutedEventArgs e) => App.Block();
        private void OpenReview_Click(object sender, RoutedEventArgs e) => App.Block();
        private void StopBatch_Click(object sender, RoutedEventArgs e) => App.Block();
    }
}
