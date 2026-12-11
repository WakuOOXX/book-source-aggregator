using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Tests;

/// <summary>
/// UiThrottle 节流器单测: 1000 条 hit 洪流下必须整批缓冲、单回合排空,
/// 证明「逐条上屏会卡 UI」的问题被合流/批量路径消除 (配合 EventRouter 的
/// AddHitsRange 整批计数)。
/// </summary>
public class UiThrottleTests
{
    private static string HitLine(string name, string src = "起点") =>
        $$$"""{"type":"event","kind":"hit","payload":{"source":{"bookSourceName":"{{{src}}}"},"name":"{{{name}}}","author":"作者","kind":"都市","book_url":"https://a/{{{name}}}","last_chapter":"第1章","intro":"简介"}}""";

    [Fact]
    public void UiThrottle_Batching_PostsThenFlushesWholeBatch()
    {
        var flushed = new List<IReadOnlyList<ThrottleOp>>();
        var throttle = new UiThrottle(
            batching: true,
            onCallbackThread: () => true,
            postToCallbackThread: _ => { },
            sink: flushed.Add);

        for (var i = 0; i < 1000; i++)
        {
            throttle.Post(new ActionOp(() => { }));
        }

        // 全部积压, 未逐条同步执行。
        Assert.Equal(1000, throttle.PendingCount);

        throttle.FlushNow();

        Assert.Equal(0, throttle.PendingCount);
        Assert.Single(flushed);                 // 整批一次排空
        Assert.Equal(1000, flushed[0].Count);   // 不丢任何一条
    }

    [Fact]
    public void EventRouter_Throttled_1000Hits_ApplyInSingleFlush_CountCorrect()
    {
        var client = new BackendClient();
        var vm = new MainViewModel();
        EventRouter router = null!;
        var throttle = new UiThrottle(
            batching: true,
            onCallbackThread: () => true,
            postToCallbackThread: _ => { },
            sink: ops => router.ApplyOps(ops));

        router = new EventRouter(client, throttle);
        router.Attach(vm);

        for (var i = 0; i < 1000; i++)
        {
            router.RouteRawLine(HitLine($"书{i}"));
        }

        // 洪流尚未排空: 全部积压在节流器里, VM 集合仍是空的 —— 逐条上屏的
        // 布局/动画风暴被缓冲掉, UI 线程留出输入/渲染时间。
        Assert.Equal(1000, throttle.PendingCount);
        Assert.Empty(vm.Hits);

        throttle.FlushNow();

        Assert.Equal(0, throttle.PendingCount);
        Assert.Equal(1000, vm.Hits.Count);
        Assert.Equal(1000, vm.HitCount);
    }

    [Fact]
    public void EventRouter_NoDispatcher_BehavesSynchronouslyLikeOldPath()
    {
        var client = new BackendClient();
        using var router = new EventRouter(client, dispatcher: null);
        var vm = new MainViewModel();
        router.Attach(vm);

        router.RouteRawLine(HitLine("诡秘之主"));
        router.RouteRawLine(HitLine("宿命之环"));

        // 无 DispatcherQueue 时 batching 关闭, 逐条同步执行 (测试/降级路径)。
        Assert.Equal(2, vm.Hits.Count);
        Assert.Equal(2, vm.HitCount);
    }

    // ------------------------- v1.45.0: 批量路径只发一次通知 --

    private static string LogLine(string msg, string scope = "search") =>
        $$$"""{"type":"event","kind":"log","scope":"{{{scope}}}","payload":{{{msg}}}""" + "}";

    private static string ArhitLine(int n) =>
        $$$"""{"type":"event","kind":"arhit","task_id":1,"payload":["书",{"engine":"local","kind":"typo","ch":"第1章","text":"第{{{n}}}处"}]}""";

    [Fact]
    public void EventRouter_HitFlood_RaisesSingleCollectionNotification()
    {
        // DoD: 384 并发搜索不假死 —— 整批 hit 一次性入集, 只触发 1 次通知
        // (逐条 Add 每条都发一次, UI 线程被逐条布局占满就是假死根因)。
        var client = new BackendClient();
        var vm = new MainViewModel();
        EventRouter router = null!;
        var throttle = new UiThrottle(batching: true, onCallbackThread: () => true,
            postToCallbackThread: _ => { }, sink: ops => router.ApplyOps(ops));
        router = new EventRouter(client, throttle);
        router.Attach(vm);

        for (var i = 0; i < 1000; i++)
        {
            router.RouteRawLine(HitLine($"书{i}"));
        }

        var notifications = 0;
        vm.Hits.CollectionChanged += (_, _) => notifications++;

        throttle.FlushNow();

        Assert.Equal(1000, vm.Hits.Count);
        Assert.Equal(1, notifications);
    }

    [Fact]
    public void EventRouter_LogFlood_RaisesSingleCollectionNotification()
    {
        // DoD: 日志 4000 条只触发 1 次通知。
        // 注意: UiThrottle.OverflowCount = 4000 —— 第 4000 条 Post 会触发溢出
        // 硬冲刷(防内存无界的安全阀), 所以必须**先订阅**再投喂, 否则那次冲刷
        // 发生在订阅之前, 计数会是 0。
        var client = new BackendClient();
        var logVm = new LogViewModel();
        EventRouter router = null!;
        var throttle = new UiThrottle(batching: true, onCallbackThread: () => true,
            postToCallbackThread: _ => { }, sink: ops => router.ApplyOps(ops));
        router = new EventRouter(client, throttle);
        router.Attach(logVm);

        var notifications = 0;
        logVm.Lines.CollectionChanged += (_, _) => notifications++;

        for (var i = 0; i < 4000; i++)
        {
            router.RouteRawLine(LogLine($"\"行{i}\""));
        }

        throttle.FlushNow();

        Assert.Equal(4000, logVm.Lines.Count);
        Assert.Equal(1, notifications);
    }

    [Fact]
    public void EventRouter_ArhitFlood_IsCollapsedToLastPerTask()
    {
        // 本地规则改"一处一条"后一次校验能发几千条 arhit, 每条还带各版本全文
        // 片段; 前端对它无消费者 → 合流丢弃, 保留每 task 最后一条。
        var client = new BackendClient();
        var pvm = new ProcessesViewModel();
        EventRouter router = null!;
        var throttle = new UiThrottle(batching: true, onCallbackThread: () => true,
            postToCallbackThread: _ => { }, sink: ops => router.ApplyOps(ops));
        router = new EventRouter(client, throttle);
        router.Attach(pvm);

        for (var i = 0; i < 500; i++)
        {
            router.RouteRawLine(ArhitLine(i));
        }

        throttle.FlushNow();

        // 只建一行占位 (GuessKind 用最后一条), 不是 500 行。
        Assert.Single(pvm.Tasks);
        Assert.Equal("review", pvm.Tasks[0].KindRaw);
    }
}
