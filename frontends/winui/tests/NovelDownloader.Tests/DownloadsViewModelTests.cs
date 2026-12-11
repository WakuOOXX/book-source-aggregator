using System;
using System.Collections.Generic;
using System.Linq;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Tests;

/// <summary>
/// 下载页 VM 单测: downloads.list ack 上屏 / 删除 ack 就地移除 / 错误与忙拒解锁。
/// 纯逻辑 VM, 不依赖 UI 线程 (dispatcher 为 null 时 EventRouter 同步执行)。
/// </summary>
public class DownloadsViewModelTests
{
    private static DownloadsListResult ListResult() => new()
    {
        Dir = "D:/out",
        Items = new[]
        {
            new DownloadItemDto("诡秘之主", "诡秘之主.epub", "D:/out/诡秘之主.epub", "epub", 3_500_000, 1_750_000_000),
            new DownloadItemDto("大王饶命", "大王饶命.txt", "D:/out/大王饶命.txt", "txt", 900_000, 1_749_000_000),
        },
    };

    [Fact]
    public void ApplyList_PopulatesRowsDirAndStatus()
    {
        var vm = new DownloadsViewModel();

        vm.ApplyList(ListResult());

        Assert.Equal(2, vm.Files.Count);
        Assert.Equal("D:/out", vm.Dir);
        Assert.Equal("诡秘之主", vm.Files[0].Name);
        Assert.Equal("epub", vm.Files[0].Ext);
        Assert.Equal("3.3 MB", vm.Files[0].SizeText);
        Assert.Equal("879 KB", vm.Files[1].SizeText);
        Assert.Equal("共 2 本", vm.Status);
        Assert.False(vm.IsBusy);
        Assert.False(vm.IsEmpty);
    }

    [Fact]
    public void ApplyList_Empty_FallsToEmptyStatusAndHint()
    {
        var vm = new DownloadsViewModel();

        vm.ApplyList(new DownloadsListResult { Dir = "D:/out" });

        Assert.Empty(vm.Files);
        Assert.True(vm.IsEmpty);
        Assert.Equal("下载目录里还没有书", vm.Status);
    }

    [Fact]
    public void BeginList_LocksAndFinishList_Fallbacks()
    {
        var vm = new DownloadsViewModel();

        vm.BeginList();
        Assert.True(vm.IsBusy);
        Assert.False(vm.CanEdit);

        vm.FinishList();
        Assert.False(vm.IsBusy);
        Assert.Equal("下载目录读取失败", vm.Status);
    }

    [Fact]
    public void OnDeleteAck_RemovesMatchingRow()
    {
        var vm = new DownloadsViewModel();
        vm.ApplyList(ListResult());

        vm.OnDeleteAck("D:/out/诡秘之主.epub");

        Assert.Single(vm.Files);
        Assert.Equal("大王饶命", vm.Files[0].Name);
        Assert.Contains("已删除", vm.Status);
    }

    [Fact]
    public void OnDeleteAck_WithRowRemovingSubscriber_DefersRemoval()
    {
        var vm = new DownloadsViewModel();
        vm.ApplyList(ListResult());
        DownloadBookRow? removing = null;
        vm.RowRemoving += row => removing = row;

        vm.OnDeleteAck("D:/out/诡秘之主.epub");

        // 页面接管: 先发动画钩子, 行保留到 RemoveRow 才真正移除 (供单行滑出动画)。
        Assert.NotNull(removing);
        Assert.Equal("诡秘之主", removing!.Name);
        Assert.Equal(2, vm.Files.Count);

        vm.RemoveRow(removing);
        Assert.Single(vm.Files);
        Assert.Equal("大王饶命", vm.Files[0].Name);
    }

    [Fact]
    public void ApplyList_RaisesListApplied()
    {
        var vm = new DownloadsViewModel();
        var applied = 0;
        vm.ListApplied += () => applied++;

        vm.ApplyList(ListResult());
        Assert.Equal(1, applied);

        vm.ApplyList(ListResult());
        Assert.Equal(2, applied);
    }

    [Fact]
    public void OnBackendError_UnlocksAndShowsReason()
    {
        var vm = new DownloadsViewModel();
        vm.BeginList();

        vm.OnBackendError("downloads.delete", "路径不在下载目录内");

        Assert.False(vm.IsBusy);
        Assert.Contains("路径不在下载目录内", vm.Status);
    }

    // ------------------------------------------------------- repaired 页签 --

    [Fact]
    public void ShowRepaired_TogglesModeLabelAndRaisesChange()
    {
        var vm = new DownloadsViewModel();
        var changed = new List<string?>();
        vm.PropertyChanged += (_, e) => changed.Add(e.PropertyName);

        Assert.False(vm.ShowRepaired);
        Assert.Equal("已下载", vm.ModeLabel);

        vm.ShowRepaired = true;

        Assert.True(vm.ShowRepaired);
        Assert.Equal("修复版", vm.ModeLabel);
        Assert.Contains(nameof(DownloadsViewModel.ShowRepaired), changed);
        Assert.Contains(nameof(DownloadsViewModel.ModeLabel), changed);
    }

    [Fact]
    public void ShowRepaired_SameValue_NoChangeNotification()
    {
        var vm = new DownloadsViewModel();
        var count = 0;
        vm.PropertyChanged += (_, _) => count++;

        vm.ShowRepaired = false;      // 已经是 false, 不应通知

        Assert.Equal(0, count);
    }

    // ------------------------------------------------------- 表头排序 --

    /// <summary>三条: 时间上 大王(早) < 阿甘(中) < 诡秘(晚); 大小上 阿(1MB) < 诡(3.3MB) < 大(9MB);
    /// 名称拼音序 阿 < 大 < 诡 —— 时间正序/大小倒序/名称序三种口径都能验证出差异。</summary>
    private static DownloadsListResult SortResult() => new()
    {
        Dir = "D:/out",
        Items = new[]
        {
            new DownloadItemDto("诡秘之主", "诡秘之主.epub", "D:/out/诡秘之主.epub", "epub", 3_500_000, 1_750_000_000),
            new DownloadItemDto("大王饶命", "大王饶命.txt", "D:/out/大王饶命.txt", "txt", 9_000_000, 1_749_000_000),
            new DownloadItemDto("阿甘正传", "阿甘正传.txt", "D:/out/阿甘正传.txt", "txt", 1_000_000, 1_748_000_000),
        },
    };

    [Fact]
    public void ApplyList_DefaultsToTimeDescending()
    {
        var vm = new DownloadsViewModel();

        vm.ApplyList(SortResult());

        Assert.Equal(["诡秘之主", "大王饶命", "阿甘正传"], vm.Files.Select(f => f.Name).ToArray());
        Assert.Equal("\uE70D", vm.TimeSortGlyph);
        Assert.Equal("", vm.NameSortGlyph);
    }

    [Fact]
    public void ToggleSort_Name_OrdersByPinyinAndFlipsOnSecondClick()
    {
        var vm = new DownloadsViewModel();
        vm.ApplyList(SortResult());

        vm.ToggleSort("name");

        Assert.Equal(["阿甘正传", "大王饶命", "诡秘之主"], vm.Files.Select(f => f.Name).ToArray());
        Assert.Equal("\uE70E", vm.NameSortGlyph);
        Assert.Equal("", vm.TimeSortGlyph);

        vm.ToggleSort("name");

        Assert.Equal(["诡秘之主", "大王饶命", "阿甘正传"], vm.Files.Select(f => f.Name).ToArray());
        Assert.Equal("\uE70D", vm.NameSortGlyph);
    }

    [Fact]
    public void ToggleSort_Size_OrdersByBytesNotText()
    {
        var vm = new DownloadsViewModel();
        vm.ApplyList(SortResult());

        // 文本排序会把 "9.0 MB" 排到 "879 KB" 附近; 按字节排序必须严格按数值 —— 换列默认降序, 大的在前
        vm.ToggleSort("size");

        Assert.Equal(["大王饶命", "诡秘之主", "阿甘正传"], vm.Files.Select(f => f.Name).ToArray());
        Assert.Equal(9_000_000, vm.Files[0].SizeBytes);
        Assert.Equal(1_000_000, vm.Files[2].SizeBytes);
        Assert.Equal("\uE70D", vm.SizeSortGlyph);

        // 再点翻转: 小的在前
        vm.ToggleSort("size");

        Assert.Equal(["阿甘正传", "诡秘之主", "大王饶命"], vm.Files.Select(f => f.Name).ToArray());
    }

    [Fact]
    public void ApplyList_KeepsCurrentSortAfterRefresh()
    {
        var vm = new DownloadsViewModel();
        vm.ApplyList(SortResult());
        vm.ToggleSort("size");

        vm.ApplyList(SortResult());

        Assert.Equal(["大王饶命", "诡秘之主", "阿甘正传"], vm.Files.Select(f => f.Name).ToArray());
    }

    // ------------------------------------------------------- EventRouter 接线 --

    private static (EventRouter router, DownloadsViewModel vm) Routed()
    {
        var client = new BackendClient();
        var router = new EventRouter(client, dispatcher: null);
        var vm = new DownloadsViewModel();
        router.Attach(vm);
        return (router, vm);
    }

    [Fact]
    public void EventRouter_DownloadsListAck_FillsVm()
    {
        var (router, vm) = Routed();
        vm.BeginList();

        router.RouteRawLine("""{"type":"ack","cmd":"downloads.list","dir":"D:/out","items":[{"name":"A","file":"A.txt","path":"D:/out/A.txt","ext":"txt","size":2048,"mtime":1750000000}]}""");

        Assert.Single(vm.Files);
        Assert.Equal("A", vm.Files[0].Name);
        Assert.False(vm.IsBusy);
    }

    [Fact]
    public void EventRouter_DownloadsDeleteAck_RemovesRow()
    {
        var (router, vm) = Routed();
        vm.ApplyList(ListResult());

        router.RouteRawLine("""{"type":"ack","cmd":"downloads.delete","path":"D:/out/大王饶命.txt","deleted":true}""");

        Assert.Single(vm.Files);
        Assert.Equal("诡秘之主", vm.Files[0].Name);
    }

    [Fact]
    public void EventRouter_DownloadsError_UnlocksVm()
    {
        var (router, vm) = Routed();
        vm.BeginList();

        router.RouteRawLine("""{"type":"error","cmd":"downloads.delete","message":"路径无效"}""");

        Assert.False(vm.IsBusy);
        Assert.Contains("路径无效", vm.Status);
    }

    [Fact]
    public void EventRouter_BusyRejectionOfDownloads_UnlocksVm()
    {
        var (router, vm) = Routed();
        vm.BeginList();

        router.RouteRawLine("""{"type":"busy","cmd":"downloads.delete","running":"download"}""");

        Assert.False(vm.IsBusy);
    }

    // ------------------------------------------------- v1.45.0 旁注 --

    [Fact]
    public void ApplyList_CarriesHasNotesFromDto()
    {
        // 后端 downloads.list 一直下发 has_notes, 此前被前端丢弃 → 无法知道哪本有旁注。
        var vm = new DownloadsViewModel();
        vm.ApplyList(new DownloadsListResult
        {
            Dir = "D:/out",
            Items = new[]
            {
                new DownloadItemDto("甲", "甲_修复版.txt", "D:/out/甲_修复版.txt",
                    "txt", 100, 1_750_000_000, HasNotes: true),
                new DownloadItemDto("乙", "乙_修复版.txt", "D:/out/乙_修复版.txt",
                    "txt", 100, 1_750_000_000, HasNotes: false),
            },
        });

        Assert.True(vm.Files[0].HasNotes);
        Assert.False(vm.Files[1].HasNotes);
    }

    [Fact]
    public void HasNotes_ParticipatesInRecordEquality()
    {
        // R5: DownloadBookRow 的值相等被 ApplySort/RemoveRow 的 IndexOf 依赖。
        // 加 HasNotes 改变了相等语义 —— 同名同大小但有无旁注不再是同一行。
        var withNotes = new DownloadBookRow("甲", "甲.txt", "D:/甲.txt", "txt",
            100, DateTimeOffset.UnixEpoch, "100 B", "2020-01-01 00:00", true);
        var without = withNotes with { HasNotes = false };

        Assert.NotEqual(withNotes, without);
        Assert.Equal(withNotes, withNotes with { });
    }

    [Fact]
    public void ApplyList_SortingStillFindsRowsByValueEquality()
    {
        // 排序用 Files.IndexOf(sorted[i]) 找行 —— HasNotes 改变相等语义后仍须正确。
        var vm = new DownloadsViewModel();
        vm.ApplyList(new DownloadsListResult
        {
            Dir = "D:/out",
            Items = new[]
            {
                new DownloadItemDto("乙", "乙.txt", "D:/out/乙.txt", "txt",
                    200, 1_750_000_000, HasNotes: true),
                new DownloadItemDto("甲", "甲.txt", "D:/out/甲.txt", "txt",
                    100, 1_750_000_000, HasNotes: false),
            },
        });

        vm.ToggleSort("name");     // 名称升序

        Assert.Equal(new[] { "甲", "乙" }, vm.Files.Select(f => f.Name).ToArray());
        Assert.True(vm.Files[1].HasNotes);     // 行对象没被换错
    }

    [Fact]
    public void EventRouter_DownloadsNotesAck_RaisesNotesReady()
    {
        var (router, vm) = Routed();
        string? gotPath = null;
        var gotApplied = -1;
        vm.NotesReady += (path, notes) =>
        {
            gotPath = path;
            gotApplied = notes.GetProperty("applied").GetInt32();
        };

        router.RouteRawLine(
            """{"type":"ack","cmd":"downloads.notes","path":"D:/out/甲_修复版.txt","notes":{"applied":2,"rejected":1,"notes":[]}}""");

        Assert.Equal("D:/out/甲_修复版.txt", gotPath);
        Assert.Equal(2, gotApplied);
    }

    [Fact]
    public void EventRouter_MalformedNotesAck_IsIgnored()
    {
        var (router, vm) = Routed();
        var raised = 0;
        vm.NotesReady += (_, _) => raised++;

        router.RouteRawLine("""{"type":"ack","cmd":"downloads.notes","path":"x"}""");

        Assert.Equal(0, raised);
    }
}
