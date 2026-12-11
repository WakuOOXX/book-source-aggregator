using System.Collections.Specialized;
using System.Linq;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Tests;

/// <summary>
/// 日志页 VM 单测 (v1.45.0 批量基建)。此前 Lines 零测试引用 —— 是个空白区。
///
/// 守两条:
///   · 批量入集只发**一次**通知 (逐条 Add 在日志洪峰下会占满 UI 线程);
///   · 容量裁剪按批一次完成, 不逐条 RemoveAt。
/// </summary>
public class LogViewModelTests
{
    private static LogViewModel.LogLine Line(string msg, string scope = "")
        => LogViewModel.MakeLine(scope, msg, "2026-12-11 10:00:00", "123");

    [Fact]
    public void Capacity_Is5000()
    {
        // 2000 → 5000: 抗 AI rejected 洪峰冲掉关键日志。
        Assert.Equal(5000, LogViewModel.Capacity);
        Assert.Contains("5000", LogViewModel.CapacityHint);
    }

    [Fact]
    public void AppendRange_RaisesSingleNotification()
    {
        var vm = new LogViewModel();
        var raised = 0;
        vm.Lines.CollectionChanged += (_, _) => raised++;

        vm.AppendRange(Enumerable.Range(0, 4000).Select(i => Line($"行 {i}")).ToList());

        Assert.Equal(4000, vm.Lines.Count);
        Assert.Equal(1, raised);
    }

    [Fact]
    public void AppendRange_EmptyBatchRaisesNothing()
    {
        var vm = new LogViewModel();
        var raised = 0;
        vm.Lines.CollectionChanged += (_, _) => raised++;

        vm.AppendRange(System.Array.Empty<LogViewModel.LogLine>());
        vm.AppendRange(null!);

        Assert.Equal(0, raised);
        Assert.True(vm.IsEmpty);
    }

    [Fact]
    public void AppendRange_TrimsOldestBeyondCapacity()
    {
        var vm = new LogViewModel();
        vm.AppendRange(Enumerable.Range(0, LogViewModel.Capacity + 100)
                                .Select(i => Line($"行 {i}")).ToList());

        Assert.Equal(LogViewModel.Capacity, vm.Lines.Count);
        // 最旧的被裁掉, 保留最新一段。
        Assert.Equal("行 100", vm.Lines[0].Message);
        Assert.Equal($"行 {LogViewModel.Capacity + 99}", vm.Lines[^1].Message);
    }

    [Fact]
    public void AppendRange_RespectsFilter()
    {
        var vm = new LogViewModel();
        vm.Filter = "search";

        vm.AppendRange(new[]
        {
            Line("搜索行", "search"),
            Line("下载行", "download"),
        });

        var only = Assert.Single(vm.Lines);
        Assert.Equal("搜索行", only.Message);
    }

    [Fact]
    public void AppendRange_BriefLevelKeepsOnlyKeyLines()
    {
        var vm = new LogViewModel();
        vm.Level = "brief";

        vm.AppendRange(new[]
        {
            Line("普通行"),
            Line("[失败] 炸了"),
            Line("[完成] 好了"),
        });

        Assert.Equal(2, vm.Lines.Count);
        Assert.All(vm.Lines, l => Assert.True(l.Message.StartsWith('[')));
    }

    [Fact]
    public void Append_SingleLineStillWorks()
    {
        var vm = new LogViewModel();
        vm.Append("download", "下载行", "t", "1");

        var only = Assert.Single(vm.Lines);
        Assert.Equal("下载行", only.Message);
        Assert.Equal("下载", only.ScopeLabel);
    }

    [Fact]
    public void Rebuild_KeepsAllMatchingLines()
    {
        var vm = new LogViewModel();
        vm.AppendRange(new[] { Line("a", "search"), Line("b", "download") });

        vm.Filter = "download";

        var only = Assert.Single(vm.Lines);
        Assert.Equal("b", only.Message);

        vm.Filter = "";
        Assert.Equal(2, vm.Lines.Count);
    }

    [Fact]
    public void Clear_EmptiesEverything()
    {
        var vm = new LogViewModel();
        vm.AppendRange(new[] { Line("a"), Line("b") });

        vm.Clear();

        Assert.True(vm.IsEmpty);
    }

    [Fact]
    public void MakeLine_FlagsFailurePrefix()
    {
        Assert.True(Line("[失败] x").IsFail);
        Assert.False(Line("普通").IsFail);
    }

    [Fact]
    public void ExportRows_SnapshotsCurrentView()
    {
        var vm = new LogViewModel();
        vm.AppendRange(new[] { Line("a"), Line("b") });

        var rows = vm.ExportRows();

        Assert.Equal(2, rows.Count);
        vm.Clear();
        Assert.Equal(2, rows.Count);      // 快照不受后续清空影响
    }
}
