using System.Collections.Specialized;
using NovelDownloader.Models;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;
using NovelDownloader.Views;

namespace NovelDownloader.Tests;

public class MarqueeRangeTests
{
    [Theory]
    [InlineData(12.2, 338.7, 12, 339)]
    [InlineData(338.7, 12.2, 12, 339)]
    [InlineData(12.2, 19.0, 12, 19)]
    [InlineData(12.0, 6.0, 6, 12)]
    [InlineData(12.2, 12.2, 0, 0)]
    [InlineData(399.2, 400, 399, 400)]
    [InlineData(400, 400, 0, 0)]
    public void OnlyEndpointsAreNeededToSelectAcrossVirtualizedRows(
        double anchor, double pointer, int first, int end)
    {
        Assert.Equal(new MarqueeRange(first, end), MarqueeRange.Between(anchor, pointer, 400));
    }

    [Fact]
    public void ReversingRemovesRecycledRowsAndCrossesOriginalAnchor()
    {
        var anchor = 90.5;
        var extended = MarqueeRange.Between(anchor, 379.4, 400);
        var contracted = MarqueeRange.Between(anchor, 145.2, 400);
        var reversed = MarqueeRange.Between(anchor, 18.4, 400);

        Assert.Equal(new[] { new MarqueeRange(146, 380) }, MarqueeRange.Except([extended], [contracted]));
        Assert.Equal(new[] { new MarqueeRange(91, 146) }, MarqueeRange.Except([contracted], [reversed]));
        Assert.Equal(new[] { new MarqueeRange(18, 90) }, MarqueeRange.Except([reversed], [contracted]));
    }

    [Fact]
    public void CtrlUnionKeepsBaseDistinctAndCanBeReleasedMidDrag()
    {
        MarqueeRange[] initial = [new(1, 3), new(100, 110), new(390, 393)];
        var dragged = MarqueeRange.Between(100.5, 320.5, 400);
        var withControl = MarqueeRange.Union(initial.Append(dragged));

        Assert.Equal(new MarqueeRange[] { new(1, 3), new(100, 321), new(390, 393) }, withControl);
        Assert.Equal(new MarqueeRange[] { new(1, 3), new(390, 393) }, MarqueeRange.Except(withControl, [dragged]));
        Assert.Equal(new MarqueeRange[] { new(110, 321) }, MarqueeRange.Except(withControl, initial));
        Assert.Equal(new MarqueeRange[] { new(1, 3), new(100, 110), new(390, 393) },
            MarqueeRange.Union(initial.Append(default)));
    }

    [Fact]
    public void RangeDifferencesMatchSetDifferencesAcrossFragmentedSelections()
    {
        var random = new Random(31);
        for (var n = 0; n < 80; n++)
        {
            var source = Enumerable.Range(0, 400).Where(_ => random.Next(4) == 0).ToArray();
            var excluded = Enumerable.Range(0, 400).Where(_ => random.Next(3) == 0).ToArray();
            var actual = MarqueeRange.Except(
                MarqueeRange.Union(source.Select(i => new MarqueeRange(i, i + 1))),
                MarqueeRange.Union(excluded.Select(i => new MarqueeRange(i, i + 1))));
            Assert.Equal(source.Except(excluded), actual.SelectMany(r => Enumerable.Range(r.Start, r.Length)));
        }
    }

    [Fact]
    public void HandledShiftWheelFallsBackOnceOnlyInTheAbsenceOfNativeVerticalMotion()
    {
        var wheel = new MarqueeWheel();
        wheel.Queue(300, 310, 96); // Windows handled the wheel before bubbling to the list.
        Assert.False(wheel.IsPending);
        Assert.Null(wheel.AdvanceFrame());

        wheel.Queue(310, 310, -96);
        Assert.Null(wheel.AdvanceFrame());
        wheel.Observe(290); // Windows applies its scroll after the routed event.
        Assert.Null(wheel.AdvanceFrame());

        wheel.Queue(290, 290, 96); // Shift was handled as horizontal input.
        Assert.Null(wheel.AdvanceFrame());
        wheel.Queue(290, 290, 96);
        Assert.Null(wheel.AdvanceFrame());
        Assert.Equal(192d, wheel.AdvanceFrame());
        Assert.Null(wheel.AdvanceFrame());

        wheel.Queue(290, 290, 96);
        wheel.Cancel();
        Assert.Null(wheel.AdvanceFrame());
    }

    [Fact]
    public void RapidReleaseWaitsForEffectiveScrollAndSettledEnd()
    {
        var release = new MarqueeRelease(control: true);
        Assert.False(release.Observe(40, 19, scrollPending: true));
        Assert.False(release.Observe(320, null, scrollPending: false));
        Assert.False(release.Observe(320, 88.4, scrollPending: false));
        Assert.True(release.Observe(320, 88.4, scrollPending: false));
        Assert.True(release.Control);
    }

    [Fact]
    public void ReleaseDoesNotWaitForeverForAnUnrealizableViewport()
    {
        var release = new MarqueeRelease(control: false);
        for (var i = 1; i < MarqueeRelease.MaxFrames; i++)
            Assert.False(release.Observe(0, null, scrollPending: true));
        Assert.True(release.Observe(0, null, scrollPending: true));
    }

    [Fact]
    public void LiveAppendKeepsAnchorIdentityAndHeadInsertionRebasesCtrlSelection()
    {
        var vm = new MainViewModel();
        vm.BeginSearch("余烬之铳");
        vm.OnSearchTaskAccepted(120, "搜索 余烬之铳");
        var hits = Enumerable.Range(0, 400).Select(i => Hit(i, $"部分匹配 {i}")).ToArray();
        vm.AddHitsRange(hits, 120);
        var anchor = new MarqueeAnchor(80, 0.25);
        MarqueeRange[] baseline = [new(79, 83), new(399, 400)];
        vm.Hits.CollectionChanged += (_, e) =>
        {
            Assert.Equal(NotifyCollectionChangedAction.Add, e.Action);
            anchor = anchor.AfterInsert(e.NewStartingIndex, e.NewItems!.Count);
            baseline = MarqueeRange.AfterInsert(baseline, e.NewStartingIndex, e.NewItems.Count).ToArray();
        };

        vm.AddHitsRange([Hit(400, "部分匹配 400"), Hit(401, "部分匹配 401")], 120);
        Assert.Equal(new MarqueeAnchor(80, 0.25), anchor);
        vm.AddHitsRange([Hit(402, "余烬之铳"), Hit(403, "余烬之铳", "B")], 120);
        Assert.Equal(new MarqueeAnchor(82, 0.25), anchor);
        Assert.Same(hits[80], vm.Hits[anchor.Row]);
        Assert.Equal(new MarqueeRange[] { new(81, 85), new(401, 402) }, baseline);
        Assert.Equal(new MarqueeRange(82, 404), MarqueeRange.Between(anchor.Position, 403.9, vm.Hits.Count));
    }

    [Fact]
    public void InsertionInsideCtrlIntervalDoesNotSelectTheNewRow()
    {
        Assert.Equal(new MarqueeRange[] { new(4, 6), new(8, 11) },
            MarqueeRange.AfterInsert([new(4, 9)], 6, 2));
        var endOfLastRow = new MarqueeAnchor(8, 1);
        Assert.Equal(endOfLastRow, endOfLastRow.AfterInsert(9, 2));
    }

    [Theory]
    [InlineData(5000, true)]
    [InlineData(5001, false)]
    public void SearchSettlementKeepsBExactTitleAndResetBoundary(int count, bool resets)
    {
        var vm = new MainViewModel();
        vm.BeginSearch("亵渎");
        vm.OnSearchTaskAccepted(120, "搜索 亵渎");
        var nonExact = Enumerable.Range(0, count - 1).Select(i => Hit(i, $"长书名 {i} 亵渎")).ToArray();
        var exact = Hit(count, "亵渎");
        vm.AddHitsRange(nonExact, 120);
        vm.AddHitsRange([exact], 120);
        Assert.Same(exact, vm.Hits[0]);
        var actualResets = 0;
        vm.Hits.CollectionChanged += (_, e) =>
        {
            if (e.Action == NotifyCollectionChangedAction.Reset) actualResets++;
        };

        IReadOnlyList<string>[] order = [[nonExact[^1].BookUrl, nonExact[^1].SourceName]];
        vm.FinishSearch(new SearchResultEvent(count, true, order) { TaskId = 120 });

        Assert.Same(exact, vm.Hits[0]);
        Assert.Same(resets ? nonExact[^1] : nonExact[0], vm.Hits[1]);
        Assert.Equal(resets ? 1 : 0, actualResets);
        Assert.Equal(count, vm.Hits.Count);
        Assert.Equal(new MarqueeRange(10, count), MarqueeRange.Between(10.5, count, count));
    }

    private static HitItem Hit(int i, string name, string source = "A") =>
        new() { BookUrl = $"https://example.invalid/{i}", Name = name, SourceName = source };
}
