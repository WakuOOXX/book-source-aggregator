using System;
using System.Threading.Tasks;

namespace NovelDownloader.Services;

/// <summary>
/// 界面层异常兜底 (v1.44.3): async void 事件处理器没有调用方可接异常, 一旦抛出
/// 就直接冒到应用级 UnhandledException —— 那里只知道"崩了", 不知道是哪个操作。
/// 处理器统一经 <see cref="Run"/> 包一层: 异常转成一条报告 (操作名 + 异常) 并
/// 就地吞掉; 应用级兜底 (App.OnUnhandledException) 也汇到同一个 <see cref="Report"/>。
///
/// 纯逻辑, 不引用 WinUI 类型也不做 I/O: "写跟踪日志 / 进日志页 / 弹提示"由 App
/// 订阅 <see cref="Reported"/> 后接到现有通道, 单测可直接覆盖。
/// </summary>
public static class UiGuard
{
    /// <summary>一条界面异常报告。</summary>
    public sealed record Error(string Op, Exception Exception);

    /// <summary>异常报告出口 (App 订阅); 在抛出异常的线程上同步回调。</summary>
    public static event Action<Error>? Reported;

    /// <summary>包住一个异步操作: 正常完成原样返回, 抛出则转报告并就地吞掉。</summary>
    public static async Task Run(string op, Func<Task> body)
    {
        try
        {
            await body();
        }
        catch (Exception ex)
        {
            Report(op, ex);
        }
    }

    /// <summary>上报一条异常。订阅方出错不能再往外抛 —— 记日志不能成为新的崩溃源。</summary>
    public static void Report(string op, Exception ex)
    {
        try
        {
            Reported?.Invoke(new Error(op, ex));
        }
        catch
        {
        }
    }
}
