using System.Collections.Specialized;
using System.Linq;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Tests;

/// <summary>
/// RangeObservableCollection 单测 (v1.45.0 防卡顿基建)。
///
/// 守的核心: 批量操作**只发一次** CollectionChanged —— 逐条 Add 的通知洪流
/// 正是 384 并发搜索时 UI 假死的根因。同时锁死"流式上屏绝不 Reset"这条硬约束:
/// Reset 会清空 ListView 的选中项与滚动位置, 用户勾选到一半的下载列表会被清掉。
/// </summary>
public class RangeObservableCollectionTests
{
    private static (RangeObservableCollection<int> Col, List<NotifyCollectionChangedAction> Actions)
        Track()
    {
        var col = new RangeObservableCollection<int>();
        var actions = new List<NotifyCollectionChangedAction>();
        col.CollectionChanged += (_, e) => actions.Add(e.Action);
        return (col, actions);
    }

    [Fact]
    public void AddRange_RaisesSingleAddNotification()
    {
        var (col, actions) = Track();

        col.AddRange(new[] { 1, 2, 3 });

        Assert.Equal(new[] { 1, 2, 3 }, col);
        Assert.Equal(new[] { NotifyCollectionChangedAction.Add }, actions);
    }

    [Fact]
    public void AddRange_CarriesAllNewItemsAndStartIndex()
    {
        var col = new RangeObservableCollection<int>();
        col.AddRange(new[] { 1, 2 });
        NotifyCollectionChangedEventArgs? captured = null;
        col.CollectionChanged += (_, e) => captured = e;

        col.AddRange(new[] { 3, 4, 5 });

        Assert.NotNull(captured);
        Assert.Equal(NotifyCollectionChangedAction.Add, captured!.Action);
        Assert.Equal(2, captured.NewStartingIndex);
        Assert.Equal(new[] { 3, 4, 5 }, captured.NewItems!.Cast<int>());
    }

    [Fact]
    public void AddRange_NeverRaisesReset()
    {
        // 硬约束: 流式上屏不能 Reset (会清掉 ListView 选中与滚动位置)。
        var (col, actions) = Track();

        col.AddRange(new[] { 1, 2, 3 });
        col.AddRange(new[] { 4, 5 });

        Assert.DoesNotContain(NotifyCollectionChangedAction.Reset, actions);
    }

    [Fact]
    public void AddRange_EmptyRaisesNothing()
    {
        var (col, actions) = Track();

        col.AddRange(Enumerable.Empty<int>());
        col.AddRange(null!);

        Assert.Empty(actions);
        Assert.Empty(col);
    }

    [Fact]
    public void AddRange_AfterSingleAddKeepsOrder()
    {
        var col = new RangeObservableCollection<int>();
        col.Add(1);
        col.AddRange(new[] { 2, 3 });
        col.Add(4);

        Assert.Equal(new[] { 1, 2, 3, 4 }, col);
    }

    [Fact]
    public void RemoveRange_RaisesSingleRemoveNotification()
    {
        var col = new RangeObservableCollection<int>();
        col.AddRange(new[] { 1, 2, 3, 4, 5 });
        var actions = new List<NotifyCollectionChangedAction>();
        col.CollectionChanged += (_, e) => actions.Add(e.Action);

        col.RemoveRange(0, 2);

        Assert.Equal(new[] { 3, 4, 5 }, col);
        Assert.Equal(new[] { NotifyCollectionChangedAction.Remove }, actions);
    }

    [Fact]
    public void RemoveRange_CarriesOldItemsAndStartIndex()
    {
        var col = new RangeObservableCollection<int>();
        col.AddRange(new[] { 1, 2, 3, 4 });
        NotifyCollectionChangedEventArgs? captured = null;
        col.CollectionChanged += (_, e) => captured = e;

        col.RemoveRange(1, 2);

        Assert.NotNull(captured);
        Assert.Equal(NotifyCollectionChangedAction.Remove, captured!.Action);
        Assert.Equal(1, captured.OldStartingIndex);
        Assert.Equal(new[] { 2, 3 }, captured.OldItems!.Cast<int>());
    }

    [Fact]
    public void RemoveRange_OutOfRangeIsNoOp()
    {
        var (col, actions) = Track();
        col.AddRange(new[] { 1, 2 });
        actions.Clear();

        col.RemoveRange(-1, 1);
        col.RemoveRange(1, 5);
        col.RemoveRange(0, 0);

        Assert.Empty(actions);
        Assert.Equal(new[] { 1, 2 }, col);
    }

    [Fact]
    public void ResetRange_RaisesSingleReset()
    {
        var (col, actions) = Track();
        col.AddRange(new[] { 1, 2, 3 });
        actions.Clear();

        col.ResetRange(new[] { 7, 8 });

        Assert.Equal(new[] { 7, 8 }, col);
        Assert.Equal(new[] { NotifyCollectionChangedAction.Reset }, actions);
    }

    [Fact]
    public void ResetRange_NullClears()
    {
        var col = new RangeObservableCollection<int>();
        col.AddRange(new[] { 1, 2 });

        col.ResetRange(null!);

        Assert.Empty(col);
    }

    [Fact]
    public void BulkLoad_OnlyOneNotificationForThousandItems()
    {
        // 防卡顿的直接证据: 4000 条日志/命中整批上屏只触发 1 次通知。
        var (col, actions) = Track();

        col.AddRange(Enumerable.Range(0, 4000));

        Assert.Equal(4000, col.Count);
        Assert.Single(actions);
    }
}
