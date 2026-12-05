using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using NovelDownloader.Services;

namespace NovelDownloader.Tests;

/// <summary>
/// 界面层异常兜底 (UiGuard, v1.44.3)。
///
/// async void 处理器没有调用方可接异常, 抛出即冒到应用级 UnhandledException。
/// 这组断言守两件事: Run 确实把异常转成带操作名的报告并吞掉; Views 下不存在
/// 漏包的 async void 处理器 (漏一处, 那个处理器抛异常时就绕过了记日志 + 提示)。
/// </summary>
public class UiGuardTests
{
    /// <summary>Reported 是静态事件: 订阅/退订成对, 用完清空, 免得串到其它用例。</summary>
    private sealed class Sink : IDisposable
    {
        public List<UiGuard.Error> Items { get; } = new();

        public Sink()
        {
            UiGuard.Reported += On;
        }

        private void On(UiGuard.Error e) => Items.Add(e);

        public void Dispose() => UiGuard.Reported -= On;
    }

    [Fact]
    public async Task Run_SwallowsException_AndReportsOperationName()
    {
        using var sink = new Sink();
        var ex = new InvalidOperationException("boom");

        await UiGuard.Run("保存登录头", () => Task.FromException(ex));

        var got = Assert.Single(sink.Items);
        Assert.Equal("保存登录头", got.Op);
        Assert.Same(ex, got.Exception);
    }

    [Fact]
    public async Task Run_SwallowsExceptionThrownAfterAwait()
    {
        // async void 处理器最常见的出错位置: await 之后的续体里。
        using var sink = new Sink();

        await UiGuard.Run("刷新下载列表", async () =>
        {
            await Task.Yield();
            throw new InvalidOperationException("late");
        });

        var got = Assert.Single(sink.Items);
        Assert.Equal("刷新下载列表", got.Op);
        Assert.Equal("late", got.Exception.Message);
    }

    [Fact]
    public async Task Run_Success_DoesNotReport()
    {
        using var sink = new Sink();
        var done = false;

        await UiGuard.Run("导出日志", () =>
        {
            done = true;
            return Task.CompletedTask;
        });

        Assert.True(done);
        Assert.Empty(sink.Items);
    }

    [Fact]
    public async Task Run_EachFailureIsReportedSeparately()
    {
        using var sink = new Sink();

        for (var i = 0; i < 3; i++)
        {
            await UiGuard.Run("开始校验", () => Task.FromException(new ApplicationException(i.ToString())));
        }

        Assert.Equal(3, sink.Items.Count);
    }

    [Fact]
    public void Report_SwallowsSubscriberException()
    {
        // 订阅方 (App 的记日志/提示) 出错不能成为新的崩溃源。
        void Boom(UiGuard.Error _) => throw new ApplicationException("sink");
        UiGuard.Reported += Boom;
        try
        {
            UiGuard.Report("任意操作", new InvalidOperationException("x"));
        }
        finally
        {
            UiGuard.Reported -= Boom;
        }
    }

    [Fact]
    public void EveryAsyncVoidHandlerInViews_GoesThroughUiGuard()
    {
        var views = LocateViewsDir();
        var decl = new Regex(@"^\s*(?:(?:public|private|protected|internal)\s+)?async\s+void\s+\w+\s*\(");
        var offenders = new List<string>();

        foreach (var file in Directory.EnumerateFiles(views, "*.xaml.cs"))
        {
            var lines = File.ReadAllLines(file);
            for (var i = 0; i < lines.Length; i++)
            {
                if (!decl.IsMatch(lines[i]))
                {
                    continue;
                }

                // 包装形态固定: 声明行或其下一行紧跟 "=> await [Services.]UiGuard.Run("。
                var head = lines[i][lines[i].IndexOf("async", StringComparison.Ordinal)..];
                var next = i + 1 < lines.Length ? lines[i + 1].TrimStart() : "";
                var wrapped = head.Contains("=> await UiGuard.Run(", StringComparison.Ordinal)
                              || head.Contains("=> await Services.UiGuard.Run(", StringComparison.Ordinal)
                              || next.StartsWith("=> await UiGuard.Run(", StringComparison.Ordinal)
                              || next.StartsWith("=> await Services.UiGuard.Run(", StringComparison.Ordinal);
                if (!wrapped)
                {
                    offenders.Add($"{Path.GetFileName(file)}:{i + 1} {lines[i].Trim()}");
                }
            }
        }

        Assert.True(offenders.Count == 0,
            "未经 UiGuard.Run 包裹的 async void 处理器 (抛异常会绕过记日志 + 提示):\n"
            + string.Join("\n", offenders));
    }

    private static string LocateViewsDir()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir is not null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "src", "NovelDownloader", "Views");
            if (Directory.Exists(candidate))
            {
                return candidate;
            }
        }

        throw new DirectoryNotFoundException($"未能从 {AppContext.BaseDirectory} 向上找到 src/NovelDownloader/Views");
    }
}
