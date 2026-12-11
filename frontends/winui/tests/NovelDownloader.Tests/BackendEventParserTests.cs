using System.Text.Json;
using NovelDownloader.Services.Backend;

namespace NovelDownloader.Tests;

/// <summary>
/// JSONL 事件解析的往返测试: 用与 server.py 逐字一致的线格式喂给解析器。
/// M1 起扩充为「事件 → 状态机」全量用例。
/// </summary>
public class BackendEventParserTests
{
    [Fact]
    public void ParseLine_Log_ReturnsLogEvent()
    {
        const string line = """{"type":"event","kind":"log","payload":"已加载 shuyuan/x.json:12 源"}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var log = Assert.IsType<LogEvent>(ev);
        Assert.Equal("已加载 shuyuan/x.json:12 源", log.Message);
        Assert.Equal("log", log.Kind);
    }

    [Fact]
    public void ParseLine_Hit_ReadsObjectPayloadAndSourceName()
    {
        const string line = """
        {"type":"event","kind":"hit","payload":{"source":{"bookSourceName":"起点"},"name":"某某书","author":"作者","kind":"都市","book_url":"https://a/b","last_chapter":"第10章 尾","intro":"简介"}}
        """;

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var hit = Assert.IsType<HitEvent>(ev);
        Assert.Equal("某某书", hit.Hit.Name);
        Assert.Equal("都市", hit.Hit.Kind);
        Assert.Equal("起点", hit.Hit.SourceName);
    }

    [Fact]
    public void ParseLine_VerifyProgress_ReadsTuplePayloadInOrder()
    {
        // vprog: [file_index, file_count, file_name, done, total, ok, bad] —— 1-based
        const string line = """{"type":"event","kind":"vprog","payload":[2,5,"a.json",50,120,40,10]}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var p = Assert.IsType<VerifyProgressEvent>(ev);
        Assert.Equal(2, p.FileIndex);
        Assert.Equal(5, p.FileCount);
        Assert.Equal("a.json", p.FileName);
        Assert.Equal(50, p.Done);
        Assert.Equal(120, p.Total);
        Assert.Equal(40, p.OkCount);
        Assert.Equal(10, p.BadCount);
    }

    [Fact]
    public void ParseLine_SearchResult_MapsCountAndFuzzy()
    {
        const string line = """{"type":"event","kind":"sres","payload":[128,true]}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var sres = Assert.IsType<SearchResultEvent>(ev);
        Assert.Equal(128, sres.HitCount);
        Assert.True(sres.Fuzzy);
        Assert.Empty(sres.Order);       // 旧后端无第 3 元素 → 空表 = 保持到达序
    }

    [Fact]
    public void ParseLine_SearchResult_WithOrder_ParsesHitOrderPairs()
    {
        const string line = """{"type":"event","kind":"sres","payload":[128,true,[["u1","源A"],["u2","源B"]]]}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var sres = Assert.IsType<SearchResultEvent>(ev);
        Assert.Equal(2, sres.Order.Count);
        Assert.Equal("u1", sres.Order[0][0]);
        Assert.Equal("源A", sres.Order[0][1]);
        Assert.Equal("u2", sres.Order[1][0]);
        Assert.Equal("源B", sres.Order[1][1]);
    }

    [Fact]
    public void ParseLine_Hit_ReadsBlockedFlag()
    {
        const string line = """
        {"type":"event","kind":"hit","payload":{"source":{"bookSourceName":"源A"},"name":"某某书","book_url":"https://a/b","blocked":true}}
        """;

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var hit = Assert.IsType<HitEvent>(ev);
        Assert.True(hit.Hit.Blocked);
    }

    [Fact]
    public void ParseLine_AuthBatchEvents_MapPayloadsInOrder()
    {
        var pp = BackendEventParser.ParseLine(
            """{"type":"event","kind":"pprog","payload":[3,12,8]}""", out _);
        var para = Assert.IsType<ParaProgressEvent>(pp);
        Assert.Equal((3, 12, 8), (para.Done, para.Total, para.K));

        var ls = BackendEventParser.ParseLine(
            """{"type":"event","kind":"login_stage","payload":[5,9,10,8]}""", out _);
        var stage = Assert.IsType<LoginStageEvent>(ls);
        Assert.Equal((5, 9, 10, 8),
            (stage.Instant, stage.Para, stage.Left, stage.K));

        var lp = BackendEventParser.ParseLine(
            """{"type":"event","kind":"lprog","payload":[2,10,8,3,1,"xx.com",5]}""", out _);
        var login = Assert.IsType<LoginProgressEvent>(lp);
        Assert.Equal((2, 10, 8, 3, 1),
            (login.Done, login.Total, login.K, login.Got, login.Skip));
        Assert.Equal("xx.com", login.CurHost);
        Assert.Equal(5, login.Idle);

        var ad = BackendEventParser.ParseLine(
            """{"type":"event","kind":"auto_done","payload":{"n_instant":4,"n_para":7,"n_login":9,"n_login_got":6,"stopped":false}}""",
            out _);
        var done = Assert.IsType<AutoDoneEvent>(ad);
        Assert.Equal((4, 7, 9, 6, false),
            (done.Summary.Instant, done.Summary.Para, done.Summary.Login,
             done.Summary.LoginGot, done.Summary.Stopped));
    }

    [Fact]
    public void ParseLine_DownloadDone_ProjectsOkAndFailLists()
    {
        const string line = """
        {"type":"event","kind":"dldone","payload":["batch","epub",[[{"title":"A","ok":9,"total":10},"out/A.epub"]],[[3,"B","源X","403"]]]}
        """;

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var done = Assert.IsType<DownloadDoneEvent>(ev);
        Assert.Equal("batch", done.Mode);
        Assert.Equal("epub", done.Format);
        Assert.Single(done.OkList);
        Assert.Equal("A", done.OkList[0].Book.Title);
        Assert.Equal(9, done.OkList[0].Book.Ok);
        Assert.Equal("out/A.epub", done.OkList[0].Path);
        Assert.Single(done.FailList);
        Assert.Equal(3, done.FailList[0].Index);
        Assert.Equal("403", done.FailList[0].Error);
    }

    [Theory]
    [InlineData("""{"type":"event","kind":"sprog","payload":"3/10 源 · 抓取中"}""", "sprog")]
    [InlineData("""{"type":"event","kind":"vfile","payload":[1,2,"a.json"]}""", "vfile")]
    [InlineData("""{"type":"event","kind":"vdeep","payload":[1,2,"a.json","试搜",0,8]}""", "vdeep")]
    [InlineData("""{"type":"event","kind":"vdone","payload":[2,10,1,3.5,false]}""", "vdone")]
    [InlineData("""{"type":"event","kind":"dlbook","payload":[0,3,"A","源X","探测目录…"]}""", "dlbook")]
    [InlineData("""{"type":"event","kind":"dlprog","payload":[5,100,"第5章"]}""", "dlprog")]
    [InlineData("""{"type":"event","kind":"dlcancel","payload":[[],[[0,"A","源X","取消"]]]}""", "dlcancel")]
    [InlineData("""{"type":"event","kind":"dlerr","payload":"导出目录创建失败"}""", "dlerr")]
    public void ParseLine_AllKinds_ReturnMatchingKind(string line, string expectedKind)
    {
        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        Assert.NotNull(ev);
        Assert.Equal(expectedKind, ev!.Kind);
    }

    [Fact]
    public void ParseLine_NonEventMessage_ReturnsNull()
    {
        const string line = """{"type":"hello","cmd":"init","version":"1.9.1"}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(ev);
        Assert.Null(error);
    }

    [Fact]
    public void ParseSourcesListAck_ReadsFilesCheckedDirFromArrayShape()
    {
        // sources.list ack 的 files/checked 是数组 (hello 的 files/checked 才是数字)。
        // 信封共用同名字段, 必须两种形态都能反序列化 (回归: 曾因 int 绑定数组而崩)。
        const string line = """
        {"type":"ack","cmd":"sources.list","files":[{"name":"a.json","checked":true,"exists":true},{"name":"b.json","checked":false,"exists":false}],"checked":["a.json"],"dir":"D:\\booksrc\\shuyuan"}
        """;

        var env = BackendEventParser.ParseEnvelope(line, out var error);

        Assert.Null(error);
        Assert.NotNull(env);
        var result = BackendEventParser.ParseSourcesListAck(env!);

        Assert.NotNull(result);
        Assert.Equal(2, result!.Files.Count);
        Assert.Equal("a.json", result.Files[0].Name);
        Assert.True(result.Files[0].Checked);
        Assert.True(result.Files[0].Exists);
        Assert.False(result.Files[1].Exists);
        Assert.Single(result.Checked);
        Assert.Equal("a.json", result.Checked[0]);
        Assert.Equal("D:\\booksrc\\shuyuan", result.Dir);
    }

    [Fact]
    public void ParseLine_BrokenJson_ReportsErrorWithoutThrowing()
    {
        const string line = """{"type":"event","kind":"log",""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(ev);
        Assert.NotNull(error);
    }

    [Fact]
    public void ParseLine_UnknownKind_ReportsError()
    {
        const string line = """{"type":"event","kind":"does_not_exist","payload":1}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(ev);
        Assert.NotNull(error);
    }

    // ------------------------------------------- data.* / 清理 / downloads ack -------------------------------------------

    [Fact]
    public void Hello_CarriesDataDirAndDefaultOut()
    {
        const string line =
            """{"type":"hello","cmd":"init","version":"1.31","js":true,"sources":12,"files":3,"checked":2,"auth":1,"source_dir":"D:\\d\\shuyuan","data_dir":"D:\\d","default_source":"D:\\d\\shuyuan\\bookSource.json","default_out":"D:\\d\\downloads","state_file":"D:\\d\\sel_state.json","auth_profile_dir":"D:\\d\\auth_profile"}""";

        var env = BackendEventParser.ParseEnvelope(line, out var error);
        Assert.Null(error);
        var hello = env!.ToHello();

        Assert.Equal(@"D:\d", hello.DataDir);
        Assert.Equal(@"D:\d\downloads", hello.DefaultOut);
    }

    [Fact]
    public void ParseDataGetDirAck_ReadsPaths()
    {
        const string line =
            """{"type":"ack","cmd":"data.getdir","data_dir":"D:\\d","source_dir":"D:\\d\\shuyuan","default_source":"D:\\d\\shuyuan\\bookSource.json","default_out":"D:\\d\\downloads","state_file":"D:\\d\\sel_state.json","auth_profile_dir":"D:\\d\\auth_profile"}""";

        var paths = BackendEventParser.ParseDataGetDirAck(BackendEventParser.ParseEnvelope(line, out _)!);

        Assert.NotNull(paths);
        Assert.Equal(@"D:\d", paths!.DataDir);
        Assert.Equal(@"D:\d\downloads", paths.DefaultOut);
        Assert.Equal(@"D:\d\auth_profile", paths.AuthProfileDir);
    }

    [Fact]
    public void ParseDataSetDirAck_ReadsMovedKeptOldAndPaths()
    {
        const string line =
            """{"type":"ack","cmd":"data.setdir","moved":["shuyuan","downloads"],"kept_old":["auth_profile"],"migrate":true,"unchanged":false,"data_dir":"E:\\new","source_dir":"E:\\new\\shuyuan","default_source":"","default_out":"E:\\new\\downloads","state_file":"","auth_profile_dir":""}""";

        var r = BackendEventParser.ParseDataSetDirAck(BackendEventParser.ParseEnvelope(line, out _)!);

        Assert.NotNull(r);
        Assert.False(r!.Unchanged);
        Assert.True(r.Migrate);
        Assert.Equal(new[] { "shuyuan", "downloads" }, r.Moved);
        Assert.Equal(new[] { "auth_profile" }, r.KeptOld);
        Assert.Equal(@"E:\new", r.Paths.DataDir);
    }

    [Fact]
    public void ParseClearAck_CacheAndData()
    {
        var cache = BackendEventParser.ParseClearAck(
            BackendEventParser.ParseEnvelope(
                """{"type":"ack","cmd":"cache.clear","deleted":["a.good.json"],"failed":[],"freed_bytes":2048,"note":"清了"}""", out _)!,
            "cache.clear");
        Assert.NotNull(cache);
        Assert.Equal(2048, cache!.FreedBytes);
        Assert.Single(cache.Deleted);
        Assert.Empty(cache.Failed);
        Assert.Equal("清了", cache.Note);

        var data = BackendEventParser.ParseClearAck(
            BackendEventParser.ParseEnvelope(
                """{"type":"ack","cmd":"cache.clear","deleted":[],"failed":[],"freed_bytes":0}""", out _)!,
            "data.clear");
        Assert.Null(data); // cmd 不匹配不误吃
    }

    [Fact]
    public void ParseDownloadsListAck_ReadsItems()
    {
        const string line =
            """{"type":"ack","cmd":"downloads.list","dir":"D:\\d\\downloads","items":[{"name":"诡秘之主","file":"诡秘之主.epub","path":"D:\\d\\downloads\\诡秘之主.epub","ext":"epub","size":123456,"mtime":1750000000}]}""";

        var r = BackendEventParser.ParseDownloadsListAck(BackendEventParser.ParseEnvelope(line, out _)!);

        Assert.NotNull(r);
        Assert.Equal(@"D:\d\downloads", r!.Dir);
        var item = Assert.Single(r.Items);
        Assert.Equal("诡秘之主", item.Name);
        Assert.Equal("epub", item.Ext);
        Assert.Equal(123456, item.Size);
        Assert.True(item.Modified.Year >= 2025);
    }

    // ------------------------------------------- v1.42 任务化/校验审查事件 -------------------------------------------

    [Fact]
    public void ParseLine_Dlcool_ReadsTuplePayload()
    {
        // dlcool: [book_idx, n_books, host, cooldown_seconds, retry_count] (0-based)
        const string line = """{"type":"event","kind":"dlcool","payload":[1,3,"xx.com",30,2],"task_id":4}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var cool = Assert.IsType<DownloadCoolEvent>(ev);
        Assert.Equal((1, 3, "xx.com", 30, 2),
            (cool.BookIndex, cool.BookCount, cool.Host, cool.CooldownSeconds, cool.RetryCount));
        Assert.Equal(4, cool.TaskId);
    }

    [Fact]
    public void ParseLine_Arprog_ReadsTitleDoneTotalStage()
    {
        const string line = """{"type":"event","kind":"arprog","payload":["诡秘之主",5,10,"多源交叉"],"task_id":2}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var prog = Assert.IsType<ReviewProgressEvent>(ev);
        Assert.Equal("诡秘之主", prog.Title);
        Assert.Equal(5, prog.Done);
        Assert.Equal(10, prog.Total);
        Assert.Equal("多源交叉", prog.Stage);
        Assert.Equal(2, prog.TaskId);
    }

    [Fact]
    public void ParseLine_Arhit_ReadsIssueObject()
    {
        const string line = """
        {"type":"event","kind":"arhit","payload":["诡秘之主",{"engine":"local","kind":"typo","ch":"第12章","text":"「在次」疑似错字","fix":"改为「再次」"}],"task_id":2}
        """;

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var hit = Assert.IsType<ReviewHitEvent>(ev);
        Assert.Equal("诡秘之主", hit.Title);
        Assert.Equal("local", hit.Issue.Engine);
        Assert.Equal("typo", hit.Issue.Kind);
        Assert.Equal("第12章", hit.Issue.Ch);
        Assert.Equal("「在次」疑似错字", hit.Issue.Text);
        Assert.Equal("改为「再次」", hit.Issue.Fix);
    }

    [Fact]
    public void ParseLine_Arhit_NullFix_StaysNull()
    {
        const string line = """
        {"type":"event","kind":"arhit","payload":["书",{"engine":"ai","kind":"mismatch","ch":"第3章","text":"文不对题","fix":null}],"task_id":9}
        """;

        var ev = BackendEventParser.ParseLine(line, out _);

        var hit = Assert.IsType<ReviewHitEvent>(ev);
        Assert.Null(hit.Issue.Fix);
    }

    [Fact]
    public void ParseLine_Ardone_ReadsCountsMap()
    {
        const string line =
            """{"type":"event","kind":"ardone","payload":["诡秘之主",12,"E:\\d\\reports\\诡秘之主.review.json",{"local":5,"cross":4,"ai":3}],"task_id":2}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var done = Assert.IsType<ReviewDoneEvent>(ev);
        Assert.Equal("诡秘之主", done.Title);
        Assert.Equal(12, done.IssueCount);
        Assert.Contains("诡秘之主.review.json", done.ReportPath);
        Assert.Equal(3, done.Counts.Count);
        Assert.Equal((5, 4, 3), (done.Counts["local"], done.Counts["cross"], done.Counts["ai"]));
    }

    [Fact]
    public void ParseLine_Arerr_ReadsMessage()
    {
        const string line = """{"type":"event","kind":"arerr","payload":"没有可校验的文件","task_id":3}""";

        var ev = BackendEventParser.ParseLine(line, out var error);

        Assert.Null(error);
        var err = Assert.IsType<ReviewErrorEvent>(ev);
        Assert.Equal("没有可校验的文件", err.Message);
        Assert.Equal(3, err.TaskId);
    }

    [Fact]
    public void ParseLine_EventWithoutTaskId_TaskIdStaysNull()
    {
        const string line = """{"type":"event","kind":"log","payload":"普通日志"}""";

        var ev = BackendEventParser.ParseLine(line, out _);

        var log = Assert.IsType<LogEvent>(ev);
        Assert.Null(log.TaskId);
    }

    [Fact]
    public void ParseTaskAck_ReadsIdKindTitle()
    {
        const string line = """{"type":"ack","cmd":"task","id":3,"kind":"download","title":"诡秘之主 等 2 本"}""";

        var env = BackendEventParser.ParseEnvelope(line, out var error);
        Assert.Null(error);
        var task = BackendEventParser.ParseTaskAck(env!);

        Assert.NotNull(task);
        Assert.Equal((3, "download", "诡秘之主 等 2 本", (int?)null), task!.Value);
    }

    [Fact]
    public void ParseTaskAck_ReadsBatchId()
    {
        // v1.45.0: 一次 download 拆出的 N 个任务共用 batch_id (前端据此归组/整批停)。
        const string line = """{"type":"ack","cmd":"task","id":7,"kind":"download","title":"《甲》· 源A","batch_id":2}""";

        var env = BackendEventParser.ParseEnvelope(line, out var error);
        Assert.Null(error);
        var task = BackendEventParser.ParseTaskAck(env!);

        Assert.NotNull(task);
        Assert.Equal(7, task!.Value.Id);
        Assert.Equal(2, task.Value.BatchId);
    }

    [Fact]
    public void ParseTaskAck_NonTaskCmd_ReturnsNull()
    {
        const string line = """{"type":"ack","cmd":"download"}""";

        var env = BackendEventParser.ParseEnvelope(line, out _);

        Assert.Null(BackendEventParser.ParseTaskAck(env!));
    }

    [Fact]
    public void ParseTasksListAck_ReadsItems()
    {
        const string line = """
        {"type":"ack","cmd":"tasks.list","items":[{"id":2,"kind":"review","title":"校验 1 本","meta":{"mode":"deep","n":1},"status":"run","done":3,"total":10,"note":""},{"id":1,"kind":"download","title":"诡秘之主","meta":{"mode":"single","fmt":"epub"},"status":"done","done":5,"total":5,"note":""}]}
        """;

        var env = BackendEventParser.ParseEnvelope(line, out var error);
        Assert.Null(error);
        var r = BackendEventParser.ParseTasksListAck(env!);

        Assert.NotNull(r);
        Assert.Equal(2, r!.Items.Count);
        Assert.Equal(2, r.Items[0].Id);
        Assert.Equal("review", r.Items[0].Kind);
        Assert.Equal("deep", r.Items[0].MetaMode);
        Assert.Equal("run", r.Items[0].Status);
        Assert.Equal((3, 10), (r.Items[0].Done, r.Items[0].Total));
        Assert.Equal("download", r.Items[1].Kind);
        Assert.Equal("single", r.Items[1].MetaMode);
    }

    [Fact]
    public void ParseAiConfigAck_ReadForms()
    {
        var get = BackendEventParser.ParseAiConfigAck(BackendEventParser.ParseEnvelope(
            """{"type":"ack","cmd":"ai.config","provider":"DeepSeek","url":"https://api.deepseek.com","model":"deepseek-chat","has_key":true,"allow_private":true}""", out _)!);
        Assert.NotNull(get);
        Assert.Equal(("DeepSeek", "https://api.deepseek.com", "deepseek-chat", true, true, false, false),
            (get!.Provider, get.Url, get.Model, get.HasKey, get.AllowPrivate, get.Saved, get.Tested));

        var saved = BackendEventParser.ParseAiConfigAck(BackendEventParser.ParseEnvelope(
            """{"type":"ack","cmd":"ai.config","saved":true}""", out _)!);
        Assert.NotNull(saved);
        Assert.True(saved!.Saved);
        Assert.False(saved.AllowPrivate);      // 未带字段回默认 false

        var tested = BackendEventParser.ParseAiConfigAck(BackendEventParser.ParseEnvelope(
            """{"type":"ack","cmd":"ai.config","tested":true,"ok":false,"note":"401"}""", out _)!);
        Assert.NotNull(tested);
        Assert.True(tested!.Tested);
        Assert.False(tested.Ok);
        Assert.Equal("401", tested.Note);
    }

    [Fact]
    public void ParseReportAck_ReadsReportBody()
    {
        const string line = """
        {"type":"ack","cmd":"reports.get","report":{"title":"诡秘之主","mode":"deep","time":"2026-10-26 10:00:00","versions":["诡秘之主_源A.epub","诡秘之主_源B.epub"],"counts":{"local":1,"ai":1},"issues":[{"engine":"local","kind":"typo","ch":"第1章","text":"错字","fix":null},{"engine":"ai","kind":"contradiction","ch":"第2章","text":"前后矛盾","fix":"核对"}]}}
        """;

        var env = BackendEventParser.ParseEnvelope(line, out var error);
        Assert.Null(error);
        var r = BackendEventParser.ParseReportAck(env!);

        Assert.NotNull(r);
        Assert.Equal("诡秘之主", r!.Title);
        Assert.Equal("deep", r.Mode);
        Assert.Equal(2, r.Versions.Count);
        Assert.Equal(2, r.Issues.Count);
        Assert.Equal("typo", r.Issues[0].Kind);
        Assert.Null(r.Issues[0].Fix);
        Assert.Equal("contradiction", r.Issues[1].Kind);
        Assert.Equal(1, r.Counts["local"]);
    }
}
