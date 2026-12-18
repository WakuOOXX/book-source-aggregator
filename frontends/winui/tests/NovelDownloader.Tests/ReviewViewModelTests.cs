using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Tests;

/// <summary>
/// 校验页 VM 单测 (v1.42): 校验方式切换与 AI 卡显隐 / 服务商预设 / ai.config 三形态
/// / 书目分组与勾选 / 报告 kind 分组映射 / ardone → 待拉报告。纯逻辑, 不依赖 UI 线程。
/// </summary>
public class ReviewViewModelTests
{
    private static string TempDir()
    {
        var dir = Path.Combine(Path.GetTempPath(), "novel-review-test-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        return dir;
    }

    private static DownloadsListResult Downloads(params (string Name, string File, long Size)[] items)
        => new()
        {
            Dir = @"D:\d\downloads",
            Items = items.Select(i => new DownloadItemDto(
                i.Name, i.File, $@"D:\d\downloads\{i.File}", "txt", i.Size, 1_750_000_000)).ToList(),
        };

    // ------------------------------------------------------------- 校验方式 --

    [Fact]
    public void Mode_DefaultLocal_SwitchToDeepTogglesAiCard()
    {
        var vm = new ReviewViewModel();

        Assert.Equal("local", vm.Mode);
        Assert.False(vm.IsDeep);
        Assert.Contains("水印", vm.ModeDescription);

        vm.Mode = "cross";
        Assert.True(vm.IsDeep);
        Assert.Contains("交叉", vm.ModeDescription);
        Assert.Contains("AI", vm.ModeDescription);
    }

    [Fact]
    public void Mode_UnknownValueFallsToLocal_AndPersists()
    {
        var dir = TempDir();
        var vm = new ReviewViewModel(new SettingsStore(dir)) { Mode = "cross" };

        var reloaded = new ReviewViewModel(new SettingsStore(dir));
        Assert.Equal("cross", reloaded.Mode);

        reloaded.Mode = "bogus";
        Assert.Equal("local", reloaded.Mode);
    }

    // ------------------------------------------------------------- AI 服务 --

    [Fact]
    public void ProviderPreset_FillsUrlAndModel_CustomClears()
    {
        var vm = new ReviewViewModel();

        vm.ApplyProviderPreset("DeepSeek");
        Assert.Equal(("https://api.deepseek.com", "deepseek-chat"), (vm.Url, vm.Model));

        vm.ApplyProviderPreset("智谱GLM");
        Assert.Equal(("https://open.bigmodel.cn/api/paas/v4", "glm-4.6"), (vm.Url, vm.Model));

        vm.ApplyProviderPreset("自定义");
        Assert.Equal(("", ""), (vm.Url, vm.Model));

        vm.ApplyProviderPreset("Kimi");
        Assert.Equal(("https://api.moonshot.cn/v1", "kimi-k2-0905-preview"), (vm.Url, vm.Model));
    }

    [Fact]
    public void AiConfig_GetWithKey_CollapsesToSummary()
    {
        var vm = new ReviewViewModel();

        vm.ApplyAiConfig(new AiConfigResult
        {
            Provider = "DeepSeek", Url = "https://api.deepseek.com",
            Model = "deepseek-chat", HasKey = true, AllowPrivate = true,
        });

        Assert.True(vm.AiConfigured);
        Assert.False(vm.IsAiEditing);          // 折叠为摘要
        Assert.Equal("已配置 DeepSeek · deepseek-chat", vm.AiSummaryText);
        Assert.Equal("已保存，留空则不修改", vm.KeyPlaceholder);
        Assert.True(vm.HasKey);
        Assert.True(vm.AllowPrivate);          // 内网端点开关随配置回填
    }

    [Fact]
    public void AiConfig_GetWithoutConfig_KeepsEditingOpen()
    {
        var vm = new ReviewViewModel();

        vm.ApplyAiConfig(new AiConfigResult());

        Assert.False(vm.AiConfigured);
        Assert.True(vm.IsAiEditing);
        Assert.Equal("sk-…", vm.KeyPlaceholder);
    }

    [Fact]
    public void AiConfig_Saved_CollapsesCard()
    {
        var vm = new ReviewViewModel { Url = "https://api.deepseek.com", Model = "deepseek-chat" };
        vm.ApplyProviderPreset("DeepSeek");
        vm.KeyInput = "sk-test";

        vm.ApplyAiConfig(new AiConfigResult { Saved = true });

        Assert.True(vm.AiConfigured);
        Assert.False(vm.IsAiEditing);
        Assert.Equal("", vm.KeyInput);         // 保存后清空输入
        Assert.True(vm.HasKey);
        Assert.Contains("已保存", vm.AiStatus);

        vm.BeginAiEdit();                      // 「修改」展开再编辑
        Assert.True(vm.IsAiEditing);
    }

    [Fact]
    public void AiConfig_Tested_ShowsOkOrFailureNote()
    {
        var vm = new ReviewViewModel();

        vm.ApplyAiConfig(new AiConfigResult { Tested = true, Ok = true, Note = "200 OK" });
        Assert.Contains("成功", vm.AiStatus);

        vm.ApplyAiConfig(new AiConfigResult { Tested = true, Ok = false, Note = "401" });
        Assert.Contains("401", vm.AiStatus);
    }

    // ------------------------------------------------------------- 校验对象 --

    [Fact]
    public void ApplyDownloads_GroupsMultiVersionBooks()
    {
        var vm = new ReviewViewModel();

        vm.ApplyDownloads(Downloads(
            ("诡秘之主", "诡秘之主.txt", 100),
            ("诡秘之主_源A", "诡秘之主_源A.txt", 200),
            ("诡秘之主_源B", "诡秘之主_源B.txt", 300),
            ("大王饶命", "大王饶命.txt", 400)));

        Assert.Equal(2, vm.Books.Count);
        var multi = vm.Books[0];
        Assert.Equal("诡秘之主", multi.Name);
        Assert.Equal(3, multi.VersionCount);
        Assert.Equal("3 个版本", multi.VersionBadge);
        Assert.True(multi.HasVersions);
        Assert.Equal(3, multi.Paths.Count);
        Assert.All(multi.Paths, p => Assert.StartsWith(@"D:\d\downloads\诡秘之主", p));

        var single = vm.Books[1];
        Assert.Equal("大王饶命", single.Name);  // 单版本保留原始名
        Assert.Equal("", single.VersionBadge);
        Assert.Single(single.Paths);
        Assert.False(vm.IsBooksEmpty);
    }

    [Fact]
    public void ApplyDownloads_SelectionDrivesCanStart()
    {
        var vm = new ReviewViewModel();
        vm.ApplyDownloads(Downloads(
            ("甲", "甲.txt", 1),
            ("乙", "乙.txt", 2)));

        Assert.False(vm.CanStart);
        Assert.Equal("开始校验(0)", vm.StartButtonText);

        vm.Books[0].IsSelected = true;
        Assert.Equal(1, vm.SelectedCount);
        Assert.True(vm.CanStart);
        Assert.Equal("开始校验(1)", vm.StartButtonText);

        vm.Books[1].IsSelected = true;
        var paths = vm.SelectedPaths();
        Assert.Equal(2, paths.Count);
        Assert.Equal(@"D:\d\downloads\甲.txt", paths[0]);

        vm.Books[0].IsSelected = false;
        Assert.Single(vm.SelectedPaths());
    }

    [Fact]
    public void ApplyDownloads_Restart_ClearsSelection()
    {
        var vm = new ReviewViewModel();
        vm.ApplyDownloads(Downloads(("甲", "甲.txt", 1)));
        vm.Books[0].IsSelected = true;

        vm.ApplyDownloads(Downloads(("甲", "甲.txt", 1)));

        Assert.False(vm.Books[0].IsSelected);  // 重建后默认全不选
        Assert.Equal(0, vm.SelectedCount);
    }

    [Fact]
    public void StripSourceSuffix_StripsOnlyOneTrailingSegment()
    {
        Assert.Equal("诡秘之主", ReviewViewModel.StripSourceSuffix("诡秘之主_源A"));
        Assert.Equal("诡秘之主", ReviewViewModel.StripSourceSuffix("诡秘之主"));
        Assert.Equal("A_B", ReviewViewModel.StripSourceSuffix("A_B_C"));
        Assert.Equal("_x", ReviewViewModel.StripSourceSuffix("_x"));   // 前下划线不剥
    }

    // ------------------------------------------------------------- 报告渲染 --

    [Fact]
    public void ApplyReport_CarriesCtxAndFileToTheRepairRow()
    {
        // v1.44.4: 上下文与所属版本文件必须从报告一路带到修复行 ——
        // 缺 ctx 后端拒绝执行, 缺 file 修复会落到别的版本上。
        var vm = new ReviewViewModel();

        vm.ApplyReport(new ReportDto(
            "书", "cross", "t",
            new[] { "书_源A.txt", "书_源B.txt" },
            new Dictionary<string, int> { ["cross"] = 1 },
            new[]
            {
                new ReviewIssueDto("cross", "typo", "第二章 承",
                    "单源差异[书_源B.txt]: 「她」→「他」", "采用基准版", null, "replace",
                    new[] { "她", "他" }, new[] { "", "推开门走了进去她笑了笑" },
                    new[] { "书_源B.txt" }),
            }));

        var row = Assert.Single(vm.ReportGroups[0].Issues);
        Assert.Equal(new[] { "她", "他" }, row.Pair!);
        Assert.Equal(new[] { "", "推开门走了进去她笑了笑" }, row.Ctx!);
        Assert.Equal(new[] { "书_源B.txt" }, row.File!);
        Assert.Equal("replace", row.Action);
    }

    // ------------------------------------------------- v1.45.0 决策表贯通 --

    private static ReviewDecisionDto Decision(
        string id = "l0-t1", string ch = "第1章", int off = 5, int end = 7,
        string action = "replace", string source = "本地", string text = "其他",
        string note = "错字替换", int? occ = 0, string skelText = "其它",
        string skelFile = "书_源A.txt")
        => new(
            Id: id, Ch: ch, Scope: "处", Action: action, Source: source,
            Text: text, Offset: off, OffsetEnd: end, ChOcc: occ,
            Context: new ReviewDecisionContextDto("他做了", "安排。"),
            Versions: new[]
            {
                new ReviewDecisionVersionDto("A", skelFile, skelText, IsSkeleton: true),
            },
            Note: note);

    private static ReportDto ReportWith(params ReviewIssueDto[] issues)
        => new("书", "cross", "t",
            new[] { "书_源A.txt", "书_源B.txt" },
            new Dictionary<string, int> { ["local"] = issues.Length },
            issues,
            new[] { @"D:\d\书_源A.txt", @"D:\d\书_源B.txt" });

    [Fact]
    public void ApplyReport_CarriesDecisionToTheRow()
    {
        // 生死线: offset/offset_end 只存在 decision 里, 前端不解析则后端逐条跳过,
        // 产出的"修复版"= 骨架原样复制。
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "local", "typo", "第1章", "「其它」应为「其他」", null, null, "replace",
            null, null, new[] { "书_源A.txt" }, Decision())));

        var row = Assert.Single(vm.ReportGroups[0].Issues);
        Assert.True(row.HasDecision);
        Assert.Equal(5, row.Decision!.Offset);
        Assert.Equal(7, row.Decision.OffsetEnd);
        Assert.Equal(0, row.Decision.ChOcc);
        Assert.True(row.CanRepair);
    }

    [Fact]
    public void IssueWithoutDecision_CannotBeRepaired()
    {
        // manual 项只报不动: 没有决策表 → 勾选也没用 (后端会逐条 warning 跳过)。
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "local", "quote", "第1章", "引号不配对", null, null, "manual")));

        var row = Assert.Single(vm.ReportGroups[0].Issues);
        Assert.False(row.HasDecision);
        Assert.False(row.CanRepair);
    }

    [Fact]
    public void BuildFixes_SendsDecisionFieldsVerbatim()
    {
        // fixes 必须是决策表条目原样回传 —— 不能重组字段 (旧实现只发 kind/ch/action/
        // pair/ctx, 缺 offset 后端一条都应用不了)。
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "local", "typo", "第1章", "「其它」应为「其他」", null, null, "replace",
            null, null, new[] { "书_源A.txt" }, Decision())));
        vm.ReportGroups[0].Issues[0].Selected = true;

        var fix = Assert.Single(vm.BuildFixes());
        Assert.Equal("l0-t1", fix["id"]);
        Assert.Equal("第1章", fix["ch"]);
        Assert.Equal(0, fix["ch_occ"]);
        Assert.Equal(5, fix["offset"]);
        Assert.Equal(7, fix["offset_end"]);
        Assert.Equal("其他", fix["text"]);
        Assert.NotNull(fix["versions"]);

        // versions 里必须带 is_skeleton 的原文切片 —— 后端切片守卫只认它。
        var versions = Assert.IsAssignableFrom<IEnumerable<Dictionary<string, object?>>>(fix["versions"]);
        var skel = Assert.Single(versions);
        Assert.Equal("其它", skel["text"]);
        Assert.Equal(true, skel["is_skeleton"]);
    }

    [Fact]
    public void BuildFixes_SkipsRowsWithoutDecision()
    {
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "local", "quote", "第1章", "引号不配对", null, null, "manual")));
        vm.ReportGroups[0].Issues[0].Selected = true;

        Assert.Empty(vm.BuildFixes());
    }

    [Fact]
    public void BuildRefetch_UsesAbsolutePathFromVersionMap()
    {
        // from_file 必须是 paths 里的绝对路径 (后端用绝对路径当键, 传文件名直接跳过)。
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "cross", "gap", "第3章", "缺章", null, null, "refetch",
            null, null, new[] { "书_源B.txt" }, Decision(action: "refetch"))));
        vm.ReportGroups[0].Issues[0].Selected = true;

        var (refetch, unmapped) = vm.BuildRefetch();
        var rf = Assert.Single(refetch);
        Assert.Equal(0, unmapped);
        Assert.Equal("第3章", rf["ch"]);
        Assert.Equal(@"D:\d\书_源B.txt", rf["from_file"]);
    }

    [Fact]
    public void BuildRefetch_CountsUnmappedRows()
    {
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "cross", "gap", "第3章", "缺章", null, null, "refetch",
            null, null, new[] { "不存在的版本.txt" }, Decision(action: "refetch"))));
        vm.ReportGroups[0].Issues[0].Selected = true;

        var (refetch, unmapped) = vm.BuildRefetch();
        Assert.Empty(refetch);
        Assert.Equal(1, unmapped);
    }

    [Fact]
    public void DecisionState_DistinguishesAcceptedRejectedLocal()
    {
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(
            new ReviewIssueDto("cross", "typo", "第1章", "a", null, null, "replace",
                null, null, null, Decision(source: "AI", note: "AI 选 B")),
            new ReviewIssueDto("cross", "typo", "第1章", "b", null, null, "replace",
                null, null, null, Decision(source: "AI", note: "未采纳 AI(长度超过原文 3 倍)")),
            new ReviewIssueDto("local", "typo", "第1章", "c", null, null, "replace",
                null, null, null, Decision())));

        var states = vm.ReportGroups[0].Issues.Select(r => r.DecisionState).ToArray();
        Assert.Equal(new[] { "accepted", "rejected", "local" }, states);
    }

    // --------------------------------------- v1.46.0 人工裁决 (manual 项) --

    [Fact]
    public void ManualRow_OffersManualDecisionNotAutoRepair()
    {
        // 未开 AI 的大段差异: 有 decision(带 offset 与各版本文本) 但动作是
        // manual —— 不能自动修, 必须由人选一版。
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "cross", "para", "第1章", "大段差异(120 字), 需人工裁决", null, null,
            "manual", null, null, new[] { "书_源A.txt" },
            Decision(action: "manual", note: "需人工裁决"))));

        var row = Assert.Single(vm.ReportGroups[0].Issues);
        Assert.True(row.HasDecision);
        Assert.False(row.CanRepair, "manual 项不该能直接修复");
        Assert.True(row.CanDecideManually, "manual 项应提供人工裁决入口");
        Assert.NotEmpty(row.DecisionOptions);
    }

    [Fact]
    public void ManualDecision_ChooseNonNullSkeleton_BecomesReplace()
    {
        // 两个版本: A 是骨架, B 是差异版 (人工裁决要能选到 B)。
        var decision = Decision(action: "manual", note: "需人工裁决") with
        {
            Versions = new[]
            {
                new ReviewDecisionVersionDto("A", "书_源A.txt", "原骨架", IsSkeleton: true),
                new ReviewDecisionVersionDto("B", "书_源B.txt", "另一版正文"),
            },
        };
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "cross", "para", "第1章", "大段差异", null, null, "manual",
            null, null, new[] { "书_源A.txt" }, decision)));
        var row = Assert.Single(vm.ReportGroups[0].Issues);

        row.ApplyManualDecision("B");       // 选非骨架版

        Assert.Equal("replace", row.Action);
        Assert.True(row.CanRepair);
        Assert.False(row.CanDecideManually);
        Assert.Contains("采用", row.Decision!.Note);
        Assert.Equal("另一版正文", row.Decision.Text);
        // offset 必须原样保留 (修复靠它切片)
        Assert.Equal(5, row.Decision.Offset);
    }

    [Fact]
    public void ManualDecision_ChooseSkeleton_BecomesKeep()
    {
        var vm = new ReviewViewModel();
        vm.ApplyReport(ReportWith(new ReviewIssueDto(
            "cross", "para", "第1章", "大段差异", null, null, "manual",
            null, null, new[] { "书_源A.txt" },
            Decision(action: "manual", note: "需人工裁决", text: "原骨架文本"))));
        var row = Assert.Single(vm.ReportGroups[0].Issues);

        row.ApplyManualDecision("A");       // 骨架版

        Assert.Equal("keep", row.Action);
        Assert.False(row.CanRepair, "keep 不改文本, 无需修复");
        Assert.Contains("保留骨架", row.Decision!.Note);
    }

    [Fact]
    public void Norm_TogglesPersistToSettings()
    {
        var dir = TempDir();
        try
        {
            var store = new SettingsStore(dir);
            var vm = new ReviewViewModel(store);

            Assert.True(vm.NormEquiv);      // 默认开
            Assert.False(vm.NormDigits);    // 默认关
            Assert.True(vm.IsNormDigitsEnabled);

            vm.NormEquiv = false;
            vm.NormDigits = true;

            Assert.False(vm.IsNormDigitsEnabled);
            var reread = new SettingsStore(dir);
            Assert.False(reread.GetOption(SettingsStore.OptNormEquiv, true));
            Assert.True(reread.GetOption(SettingsStore.OptNormDigits, false));
        }
        finally
        {
            Directory.Delete(dir, true);
        }
    }

    [Fact]
    public void RepairNormPayload_PrefersReportNorm()
    {
        // offset 是按报告记录的口径算出来的 —— 修复时必须复用它, 否则坐标错位。
        var vm = new ReviewViewModel();
        vm.NormEquiv = false;
        var report = ReportWith();
        vm.ApplyReport(report with { Norm = new ReviewNormDto(true, true) });

        var norm = vm.RepairNormPayload();
        Assert.Equal(true, norm["enabled"]);
        Assert.Equal(true, norm["digits"]);
    }

    [Fact]
    public void RepairNormPayload_FallsBackToSettingsWithoutReportNorm()
    {
        var vm = new ReviewViewModel();
        vm.NormEquiv = true;
        vm.NormDigits = true;
        vm.ApplyReport(ReportWith());

        var norm = vm.RepairNormPayload();
        Assert.Equal(true, norm["enabled"]);
        Assert.Equal(true, norm["digits"]);
    }

    [Fact]
    public void AiJudge_IsOnlyEnabledInCrossMode()
    {
        // v1.44.4: XAML 现在绑定了这个开关; 本地规则模式没有 AI 环节, 必须禁用。
        var vm = new ReviewViewModel { Mode = "local" };
        Assert.False(vm.IsAiJudgeEnabled);
        vm.Mode = "cross";
        Assert.True(vm.IsAiJudgeEnabled);
    }

    [Fact]
    public void ApplyReport_GroupsByKindInCanonicalOrder()
    {
        var vm = new ReviewViewModel();

        vm.ApplyReport(new ReportDto(
            "诡秘之主", "cross", "2026-10-26 10:00:00",
            new[] { "诡秘之主_源A.epub", "诡秘之主_源B.epub" },
            new Dictionary<string, int> { ["local"] = 2, ["ai"] = 1, ["cross"] = 1 },
            new[]
            {
                new ReviewIssueDto("ai", "contradiction", "第9章", "前后矛盾", null),
                new ReviewIssueDto("local", "typo", "第1章", "「在次」", "「再次」"),
                new ReviewIssueDto("cross", "typo", "第2章", "单源差异", "采用基准版"),
                new ReviewIssueDto("local", "watermark", "全书", "水印", null),
            }));

        // 组顺序: 错别字(typo) → 水印残留(watermark) → 前后矛盾(contradiction)
        Assert.Equal(3, vm.ReportGroups.Count);
        Assert.Equal(new[] { "错别字", "水印残留", "前后矛盾" },
                     vm.ReportGroups.Select(g => g.KindName).ToArray());

        var typo = vm.ReportGroups[0];
        Assert.Equal(2, typo.Issues.Count);
        Assert.Equal("本地", typo.Issues[0].EngineDisplay);
        Assert.Equal("交叉", typo.Issues[1].EngineDisplay);
        Assert.Equal("第1章", typo.Issues[0].Chapter);

        Assert.True(vm.HasReport);
        Assert.Contains("共 4 个问题", vm.ReportCountsText);
        Assert.Contains("本地 2", vm.ReportCountsText);
        Assert.Contains("AI 1", vm.ReportCountsText);
        Assert.Equal("诡秘之主", vm.ReportTitle);
    }

    [Fact]
    public void ApplyReport_EmptyIssues_MarksNoProblem()
    {
        var vm = new ReviewViewModel();

        vm.ApplyReport(new ReportDto("甲", "local", "t", Array.Empty<string>(),
            new Dictionary<string, int>(), Array.Empty<ReviewIssueDto>()));

        Assert.False(vm.HasReport);
        Assert.Empty(vm.ReportGroups);
        Assert.Contains("没有发现问题", vm.Status);
    }

    [Fact]
    public void ApplyReport_EmptyAndShortKinds_MergeIntoOneGroup()
    {
        // "empty"/"short" 两个 kind 同叫"短章空壳" → 报告里合成一组, 不重复。
        var vm = new ReviewViewModel();

        vm.ApplyReport(new ReportDto("乙", "local", "t", Array.Empty<string>(),
            new Dictionary<string, int> { ["local"] = 2 },
            new[]
            {
                new ReviewIssueDto("local", "empty", "第3章", "正文仅 120 字", null),
                new ReviewIssueDto("local", "short", "第9章", "正文仅 260 字", null),
            }));

        var g = Assert.Single(vm.ReportGroups);
        Assert.Equal("短章空壳", g.KindName);
        Assert.Equal(2, g.Issues.Count);
    }

    [Fact]
    public void KindDisplay_MapsKnownKindsAndFallsBack()
    {
        Assert.Equal("错别字", ReviewViewModel.KindDisplay("typo"));
        Assert.Equal("重复段落", ReviewViewModel.KindDisplay("duplicate"));
        Assert.Equal("缺章断号", ReviewViewModel.KindDisplay("gap"));
        Assert.Equal("短章空壳", ReviewViewModel.KindDisplay("empty"));
        Assert.Equal("短章空壳", ReviewViewModel.KindDisplay("short"));
        Assert.Equal("章节错位", ReviewViewModel.KindDisplay("mismatch"));
        // 未知 kind: 按引擎兜底 (AI → AI 建议, 其余 → 其他问题)。
        Assert.Equal("AI 建议", ReviewViewModel.KindDisplay("unknown_x", "ai"));
        Assert.Equal("其他问题", ReviewViewModel.KindDisplay("unknown_x", "cross"));
        Assert.Equal("其他问题", ReviewViewModel.KindDisplay("unknown_x"));
    }

    // ----------------------------------------------------------- 事件入口 --

    [Fact]
    public void ApplyReviewEvent_Ardone_PendingReportAndReadyEvent()
    {
        var vm = new ReviewViewModel();
        string? readyName = null;
        vm.ReportReady += name => readyName = name;

        vm.ApplyReviewEvent(new ReviewProgressEvent("甲", 1, 3, "本地规则") { TaskId = 5 });
        Assert.Contains("本地规则", vm.Status);

        vm.ApplyReviewEvent(new ReviewDoneEvent("甲", 2,
            @"E:\d\reports\甲.review.json", new Dictionary<string, int>()) { TaskId = 5 });

        Assert.Equal("甲.review.json", vm.PendingReportName);
        Assert.Equal("甲.review.json", readyName);
        Assert.Equal("甲.review.json", vm.TakePendingReportName());
        Assert.Null(vm.TakePendingReportName());       // 一次性取走

        vm.ApplyReviewEvent(new ReviewErrorEvent("AI 未配置") { TaskId = 5 });
        Assert.StartsWith("[失败]", vm.Status);
    }
}
