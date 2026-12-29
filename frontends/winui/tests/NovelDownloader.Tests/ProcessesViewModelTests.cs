using System;
using System.Linq;
using System.Threading;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Tests;

/// <summary>
/// 进程页 VM 状态机单测 (v1.42): 任务受理/整表刷新/带 task_id 事件归行/限流冷却
/// 叠加与倒计时归零/暂停续跑/移除/清理/策略回填。纯逻辑, 不依赖 UI 线程。
/// </summary>
public class ProcessesViewModelTests
{
    private static DownloadProgressEvent DlProg(int done, int total, int taskId = 1)
        => new(done, total, "第5章") { TaskId = taskId };

    private static TasksListResult ListResult(params (int Id, string Kind, string Title, string Status, int Done, int Total)[] rows)
        => new()
        {
            Items = rows.Select(r => new TaskItemDto(r.Id, r.Kind, r.Title,
                System.Text.Json.JsonSerializer.SerializeToElement(new { mode = r.Kind == "review" ? "deep" : "single" }),
                r.Status, r.Done, r.Total, "")).ToList(),
        };

    // ------------------------------------------------------------ 受理/刷新 --

    [Fact]
    public void CanceledSearchRetainsProgressAndReturnAction()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTaskAck(57, "search", "搜索 亵渎");
        vm.ApplyTaskEvent(new SearchProgressEvent("275/809 源") { TaskId = 57 });
        var row = vm.Tasks.Single();
        vm.ApplyTaskEvent(new SearchResultEvent(0, true, Array.Empty<System.Collections.Generic.IReadOnlyList<string>>(), true) { TaskId = 57 });
        Assert.Equal("cancel", row.StatusRaw);
        Assert.True(row.ShowBackSearch);
        Assert.True(row.ShowRemove);
        Assert.Equal("275/809", row.ProgressText);
    }

    [Fact]
    public void DownloadBatchActionsUpdateAsBooksFinish()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTaskAck(1, "download", "书一", batchId: 2);
        vm.ApplyTaskAck(2, "download", "书二", batchId: 2);
        var group = vm.Groups.Single();
        var first = vm.Tasks[0];
        Assert.True(first.ShowCancel);
        Assert.True(first.ShowStop);
        Assert.True(group.ShowStopBatch);
        Assert.False(group.ShowRemoveBatch);

        vm.ApplyTaskEvent(DlProg(5, 9));
        Assert.True(group.ShowBatchPause);
        vm.ApplyTaskEvent(new DownloadOneEvent(new BookSummaryDto(), "", 0, 2) { TaskId = 1, BatchId = 2 });
        Assert.Equal("1/2 本", group.ProgressText);
        Assert.True(first.ShowRemove);
        Assert.False(first.ShowCancel);
        Assert.False(first.ShowStop);

        vm.ApplyStopAck(2);
        Assert.True(group.ShowRemoveBatch);
        Assert.False(group.ShowStopBatch);
        Assert.Equal("cancel", group.BatchStatus);
    }

    [Fact]
    public void ApplyTaskAck_CreatesQueuedRowWithKindDisplay()
    {
        var vm = new ProcessesViewModel();

        vm.ApplyTaskAck(1, "download", "诡秘之主 等 2 本");
        vm.ApplyTaskAck(2, "review", "校验 1 本");

        Assert.Equal(2, vm.Tasks.Count);
        Assert.Equal("下载", vm.Tasks[0].KindDisplay);
        Assert.Equal("校验", vm.Tasks[1].KindDisplay);
        Assert.All(vm.Tasks, t => Assert.Equal("queued", t.StatusRaw));
        Assert.All(vm.Tasks, t => Assert.Equal("排队中", t.StatusText));
        Assert.Equal("共 2 个任务 · 进行中 2", vm.HeaderText);
    }

    [Fact]
    public void ApplyTasksList_RebuildsRowsInServerOrder()
    {
        var vm = new ProcessesViewModel();

        vm.ApplyTasksList(ListResult(
            (2, "review", "校验 1 本", "run", 3, 10),
            (1, "download", "诡秘之主", "done", 5, 5)));

        Assert.Equal(2, vm.Tasks.Count);
        Assert.Equal(2, vm.Tasks[0].Id);
        Assert.Equal("run", vm.Tasks[0].StatusRaw);
        Assert.Equal("deep", vm.Tasks[0].MetaMode);
        Assert.Equal("深度", vm.Tasks[0].MetaDisplay);
        Assert.Equal("3/10", vm.Tasks[0].ProgressText);
        Assert.Equal(1, vm.RunningCount);
        Assert.True(vm.Tasks[1].IsFinished);
        Assert.True(vm.Tasks[1].ShowRemove);
    }

    // -------------------------------------------------------- 事件归行 (下载) --

    [Fact]
    public void TaskEvent_DownloadFlow_TransitionsStatus()
    {
        var vm = new ProcessesViewModel();

        vm.ApplyTaskAck(1, "download", "诡秘之主 等 2 本");
        vm.ApplyTaskEvent(new DownloadBookEvent(0, 2, "诡秘之主", "起点", "探测目录…") { TaskId = 1 });
        Assert.Equal("run", vm.Tasks[0].StatusRaw);
        Assert.Equal(2, vm.Tasks[0].Total);

        vm.ApplyTaskEvent(DlProg(30, 120));
        Assert.Equal(30, vm.Tasks[0].Done);
        Assert.Equal(120, vm.Tasks[0].Total);
        Assert.Equal("30/120", vm.Tasks[0].ProgressText);
        Assert.False(vm.Tasks[0].IsProgressIndeterminate);

        vm.ApplyTaskEvent(new DownloadDoneEvent("batch", "epub", Array.Empty<DownloadOkItemDto>(), Array.Empty<DownloadFailItemDto>()) { TaskId = 1 });
        Assert.Equal("done", vm.Tasks[0].StatusRaw);
        Assert.Equal(0, vm.RunningCount);
        Assert.True(vm.Tasks[0].ShowRemove);
        Assert.False(vm.Tasks[0].ShowCancel);
        Assert.False(vm.Tasks[0].ShowOpenReview);
    }

    [Fact]
    public void TaskEvent_CancelMarksRow()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTaskAck(1, "download", "书");

        vm.ApplyTaskEvent(new DownloadCancelEvent(Array.Empty<DownloadOkItemDto>(), Array.Empty<DownloadFailItemDto>()) { TaskId = 1 });

        Assert.Equal("cancel", vm.Tasks[0].StatusRaw);
        Assert.Equal("已取消", vm.Tasks[0].StatusText);
        Assert.True(vm.Tasks[0].ShowRemove);
    }

    [Fact]
    public void TaskEvent_DlerrFailsRow()
    {
        // dlerr = 下载线程异常终止, 后端(v1.42.1)随后把任务标 fail 且不发
        // dldone 终结 → 前端同步置 fail, 行不至于卡"进行中"。
        var vm = new ProcessesViewModel();
        vm.ApplyTaskAck(1, "download", "书");

        vm.ApplyTaskEvent(new DownloadErrorEvent("导出目录创建失败") { TaskId = 1 });

        Assert.Equal("fail", vm.Tasks[0].StatusRaw);
        Assert.Equal("导出目录创建失败", vm.Tasks[0].Note);
        Assert.True(vm.Tasks[0].ShowRemove);
    }

    // -------------------------------------------------------- 事件归行 (校验) --

    [Fact]
    public void TaskEvent_ReviewFlow_TracksProgressAndReport()
    {
        var vm = new ProcessesViewModel();
        string? reportedName = null;
        vm.ReportReadyArrived += (_, name) => reportedName = name;

        vm.ApplyTaskAck(2, "review", "校验 1 本");
        vm.ApplyTaskEvent(new ReviewProgressEvent("诡秘之主", 5, 10, "AI 审校") { TaskId = 2 });
        Assert.Equal("run", vm.Tasks[0].StatusRaw);
        Assert.Equal((5, 10), (vm.Tasks[0].Done, vm.Tasks[0].Total));

        vm.ApplyTaskEvent(new ReviewDoneEvent("诡秘之主", 12,
            @"E:\d\reports\诡秘之主.review.json",
            new System.Collections.Generic.Dictionary<string, int> { ["local"] = 5 }) { TaskId = 2 });

        Assert.Equal("done", vm.Tasks[0].StatusRaw);
        Assert.Equal("诡秘之主.review.json", vm.Tasks[0].ReportFileName);
        Assert.Equal("诡秘之主.review.json", reportedName);
        Assert.True(vm.Tasks[0].ShowOpenReview);
    }

    [Fact]
    public void TaskEvent_ReviewError_FailsRow()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTaskAck(3, "review", "校验 1 本");

        vm.ApplyTaskEvent(new ReviewErrorEvent("《书》校验失败: 401") { TaskId = 3 });

        Assert.Equal("fail", vm.Tasks[0].StatusRaw);
        Assert.Equal("失败", vm.Tasks[0].StatusText);
        Assert.Equal("《书》校验失败: 401", vm.Tasks[0].Note);
    }

    [Fact]
    public void TaskEvent_UnknownTaskId_CreatesPlaceholderRow()
    {
        var vm = new ProcessesViewModel();

        // 事件先于 ack/tasks.list 到达: 先建占位行 (标题回落到 #id)。
        vm.ApplyTaskEvent(DlProg(1, 9, taskId: 7));

        var row = Assert.Single(vm.Tasks);
        Assert.Equal(7, row.Id);
        Assert.Equal("任务 #7", row.TitleDisplay);
        Assert.Equal(1, row.Done);
    }

    [Fact]
    public void TaskEvent_WithoutTaskId_IsIgnored()
    {
        var vm = new ProcessesViewModel();

        vm.ApplyTaskEvent(DlProg(1, 9, taskId: 1) with { TaskId = null });

        Assert.Empty(vm.Tasks);
    }

    // -------------------------------------------------------------- 限流冷却 --

    [Fact]
    public void Cooldown_OverlaysStatusAndHidesPause()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTaskAck(1, "download", "书");
        vm.ApplyTaskEvent(new DownloadBookEvent(0, 1, "书", "源", "") { TaskId = 1 });

        vm.ApplyTaskEvent(new DownloadCoolEvent(0, 1, "xx.com", 90, 2) { TaskId = 1 });

        var row = vm.Tasks[0];
        Assert.True(row.IsCooling);
        Assert.Equal("cool", row.StatusKey);
        Assert.StartsWith("限流冷却", row.StatusText);
        Assert.False(row.ShowPause);           // 冷却中不给点暂停
        Assert.Contains("xx.com", row.Note);
        // 状态原值仍是 run, 后端口径不变
        Assert.Equal("run", row.StatusRaw);
    }

    [Fact]
    public void Cooldown_CountdownReachesZero_BackToRunDisplay()
    {
        var row = new TaskRow(1, "download", "书", "single");
        row.UpdateStatus("run");

        row.BeginCooldown(1, 1);
        Assert.True(row.IsCooling);
        Thread.Sleep(1100);

        Assert.False(row.IsCooling);           // 倒计时归零
        Assert.Equal("run", row.StatusKey);
        Assert.Equal("进行中", row.StatusText);
        Assert.False(row.OnTick());            // 心跳不再报冷却
    }

    [Fact]
    public void Cooldown_ZeroSeconds_NeverEntersCooling()
    {
        var row = new TaskRow(1, "download", "书", "single");
        row.UpdateStatus("run");

        row.BeginCooldown(0, 0);

        Assert.False(row.IsCooling);
        Assert.Equal("进行中", row.StatusText);
    }

    // -------------------------------------------------------------- 暂停/移除 --

    [Fact]
    public void PauseAck_TogglesRowStatus()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTaskAck(1, "download", "书");

        vm.ApplyPauseAck(1, paused: true);
        Assert.Equal("pause", vm.Tasks[0].StatusRaw);
        Assert.True(vm.Tasks[0].ShowResume);
        Assert.True(vm.Tasks[0].ShowStop);

        vm.ApplyPauseAck(1, paused: false);
        Assert.Equal("run", vm.Tasks[0].StatusRaw);
    }

    [Fact]
    public void RemoveAck_RemovesRowOrNotesCleanup()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTaskAck(1, "download", "书");

        vm.ApplyRemoveAck(1, removed: false);
        Assert.Single(vm.Tasks);
        Assert.Contains("收尾", vm.Tasks[0].Note);

        vm.ApplyRemoveAck(1, removed: true);
        Assert.Empty(vm.Tasks);
        Assert.True(vm.IsEmpty);
    }

    [Fact]
    public void TasksClearAck_DropsOnlyClearedRows()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTasksList(ListResult(
            (1, "download", "甲", "done", 1, 1),
            (2, "download", "乙", "run", 0, 5),
            (3, "review", "丙", "fail", 0, 0)));

        vm.ApplyTasksClearAck(new[] { 1, 3 });

        var left = Assert.Single(vm.Tasks);
        Assert.Equal(2, left.Id);
    }

    // ---------------------------------------------------------------- 策略 --

    [Fact]
    public void Policy_BackfilledFromConfigAndAck_IgnoresUnknown()
    {
        var vm = new ProcessesViewModel();
        Assert.Equal("auto", vm.Policy);

        vm.ApplyPolicy("gentle");
        Assert.Equal("gentle", vm.Policy);
        Assert.Equal("温和 · 3.5 秒/请求", vm.PolicyLabel);

        vm.ApplyPolicy("bogus");
        Assert.Equal("gentle", vm.Policy);     // 未知值忽略
    }

    // -------------------------------------------------------- 路由集成 (EventRouter) --

    [Fact]
    public void Router_SiteListAckCarriesHostAndPolicy()
    {
        // v1.44.4: SiteRow 构造函数漏赋 Host, 站点表域名列一直是空白。
        using var client = new BackendClient();
        EventRouter? routerRef = null;
        var router = new EventRouter(client, new UiThrottle(
            batching: false,
            onCallbackThread: () => true,
            postToCallbackThread: _ => { },
            sink: ops => routerRef?.ApplyOps(ops)));
        routerRef = router;

        try
        {
            var pvm = new ProcessesViewModel();
            router.Attach(pvm);

            router.RouteRawLine(
                """{"type":"ack","cmd":"site.list","sites":[{"host":"demo.test","policy":"gentle","workers":3}],"default":"std"}""");

            var row = Assert.Single(pvm.Sites);
            Assert.Equal("demo.test", row.Host);
            Assert.Equal("温和 · 3.5 秒/请求", row.PolicyText);
            Assert.Equal("3", row.WorkersText);
            Assert.Equal("gentle", row.PolicyWire);
        }
        finally
        {
            router.Dispose();
        }
    }

    [Fact]
    public void Router_FeedsTaskAcksAndEventsToBothVms()
    {
        using var client = new BackendClient();

        // batching=false: RouteRawLine 同步走完 解析 → 路由 → ApplyOps → VM 全链路。
        EventRouter? routerRef = null;
        var router = new EventRouter(client, new UiThrottle(
            batching: false,
            onCallbackThread: () => true,
            postToCallbackThread: _ => { },
            sink: ops => routerRef?.ApplyOps(ops)));
        routerRef = router;

        try
        {
            var pvm = new ProcessesViewModel();
            var rvm = new ReviewViewModel();
            router.Attach(pvm);
            router.Attach(rvm);

            // tasks.list ack → 进程页整表
            router.RouteRawLine(
                """{"type":"ack","cmd":"tasks.list","items":[{"id":1,"kind":"download","title":"书","meta":{"mode":"single"},"status":"run","done":1,"total":9,"note":""}]}""");
            Assert.Single(pvm.Tasks);

            // dlcool 带 task_id → 进程页叠加冷却
            router.RouteRawLine(
                """{"type":"event","kind":"dlcool","payload":[0,1,"xx.com",30,1],"task_id":1}""");
            Assert.True(pvm.Tasks[0].IsCooling);

            // ardone 带 task_id → 进程页完结 + 校验页待拉报告 (双消费者)
            router.RouteRawLine(
                """{"type":"event","kind":"ardone","payload":["书",2,"E:/d/reports/书.review.json",{"local":2}],"task_id":1}""");
            Assert.Equal("书.review.json", rvm.PendingReportName);

            // downloads.list ack → 下载页与校验页双消费 (校验页按版本归组)
            router.RouteRawLine(
                """{"type":"ack","cmd":"downloads.list","dir":"D:\\d\\downloads","items":[{"name":"书_源A","file":"书_源A.txt","path":"D:\\d\\downloads\\书_源A.txt","ext":"txt","size":10,"mtime":1750000000},{"name":"书_源B","file":"书_源B.txt","path":"D:\\d\\downloads\\书_源B.txt","ext":"txt","size":20,"mtime":1749990000}]}""");
            var book = Assert.Single(rvm.Books);
            Assert.Equal("书", book.Name);
            Assert.Equal(2, book.VersionCount);
        }
        finally
        {
            router.Dispose();
        }
    }

    // ------------------------------------------------- v1.45.0 批次分组 --

    private static TasksListResult BatchList(
        params (int Id, int? Batch, int? Index, int? Count, string Status)[] rows)
        => new()
        {
            Items = rows.Select(r => new TaskItemDto(r.Id, "download", $"《书{r.Id}》",
                System.Text.Json.JsonSerializer.SerializeToElement(new
                {
                    mode = "batch",
                    book_index = r.Index,
                    book_count = r.Count,
                }),
                r.Status, 0, 10, "", r.Batch)).ToList(),
        };

    [Fact]
    public void ApplyTasksList_GroupsTasksByBatchId()
    {
        // 一次「全部下载」8 本 = 8 个子任务, 平铺时看不出归属; 分组后归一组。
        var vm = new ProcessesViewModel();
        vm.ApplyTasksList(BatchList(
            (1, 7, 0, 2, "run"), (2, 7, 1, 2, "queued")));

        var g = Assert.Single(vm.Groups);
        Assert.True(g.IsBatch);
        Assert.Equal(7, g.BatchId);
        Assert.Equal(2, g.Children.Count);
        Assert.Equal("下载 2 本", g.Title);
    }

    [Fact]
    public void ApplyTasksList_TasksFlatCollectionStaysIntact()
    {
        // 派生视图不得破坏平铺集合 —— 现有 41 处 Tasks[...] 断言与事件流都依赖它。
        var vm = new ProcessesViewModel();
        vm.ApplyTasksList(BatchList(
            (1, 7, 0, 2, "run"), (2, 7, 1, 2, "queued")));

        Assert.Equal(2, vm.Tasks.Count);
        Assert.Equal(1, vm.Tasks[0].Id);
        Assert.Equal(2, vm.Tasks[1].Id);
    }

    [Fact]
    public void ApplyTasksList_TasksWithoutBatchBecomeOwnGroups()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTasksList(BatchList(
            (1, null, null, null, "run"), (2, null, null, null, "run")));

        Assert.Equal(2, vm.Groups.Count);
        Assert.All(vm.Groups, g => Assert.False(g.IsBatch));
    }

    [Fact]
    public void TaskRow_BatchIndexTextShowsPosition()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTasksList(BatchList(
            (1, 7, 0, 3, "run"), (2, 7, 2, 3, "run")));

        Assert.Equal("1/3", vm.Tasks[0].BatchIndexText);
        Assert.Equal("3/3", vm.Tasks[1].BatchIndexText);
    }

    [Fact]
    public void TaskGroup_StopBatchVisibleOnlyWhileRunning()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTasksList(BatchList(
            (1, 7, 0, 2, "run"), (2, 7, 1, 2, "queued")));
        var g = vm.Groups[0];

        Assert.True(g.ShowStopBatch);
        Assert.Equal(2, g.RunningCount);

        vm.ApplyTasksList(BatchList(
            (1, 7, 0, 2, "done"), (2, 7, 1, 2, "cancel")));

        Assert.False(vm.Groups[0].ShowStopBatch);
        Assert.True(vm.Groups[0].IsFinished);
    }

    [Fact]
    public void ApplyRemoveAck_DropsEmptyGroup()
    {
        var vm = new ProcessesViewModel();
        vm.ApplyTasksList(BatchList((1, 7, 0, 1, "done")));

        vm.ApplyRemoveAck(1, removed: true);

        Assert.Empty(vm.Groups);
        Assert.Empty(vm.Tasks);
    }

    [Fact]
    public void ApplyStopBatchAck_ReportsCount()
    {
        var vm = new ProcessesViewModel();

        vm.ApplyStopBatchAck(7, 3);

        Assert.Contains("批次 #7", vm.Status);
        Assert.Contains("3", vm.Status);
    }

    [Fact]
    public void ApplyTaskAck_CarriesBatchIdToRow()
    {
        var vm = new ProcessesViewModel();

        vm.ApplyTaskAck(5, "download", "《书》· 源A", batchId: 9);

        Assert.Equal(9, vm.Tasks[0].BatchId);
        Assert.True(vm.Groups[0].IsBatch is false);   // 单本不成组
    }

    [Fact]
    public void Router_TaskStopBatchAckUpdatesStatus()
    {
        using var router = new EventRouter(new BackendClient(), dispatcher: null);
        var pvm = new ProcessesViewModel();
        router.Attach(pvm);

        router.RouteRawLine(
            """{"type":"ack","cmd":"task.stop","batch_id":7,"stopping":true,"count":3}""");

        Assert.Contains("批次 #7", pvm.Status);
    }
}
