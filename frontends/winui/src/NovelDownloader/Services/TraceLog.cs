using System;
using System.IO;

namespace NovelDownloader.Services;

/// <summary>
/// 诊断跟踪 (%TEMP%\novel_ui_trace.log)。常规调用 (<see cref="Write"/>) 仅 DEBUG
/// 构建编译 —— Release 下 UI 线程不再为高频进度/日志逐条写盘; 低频的异常报告
/// 走 <see cref="WriteAlways"/>, Release 也落盘, 否则用户侧出事后无从排查。
/// </summary>
internal static class TraceLog
{
    private static readonly string Path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "novel_ui_trace.log");
    private static readonly object Lock = new();

    [System.Diagnostics.Conditional("DEBUG")]
    public static void Write(string msg) => WriteCore(msg);

    /// <summary>不受条件编译影响的落盘 (只给异常报告这类低频调用用)。</summary>
    public static void WriteAlways(string msg) => WriteCore(msg);

    private static void WriteCore(string msg)
    {
        try
        {
            lock (Lock)
            {
                File.AppendAllText(Path, $"{DateTime.Now:HH:mm:ss.fff} {msg}\n");
            }
        }
        catch
        {
        }
    }
}
