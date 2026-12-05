using System;
using System.Threading.Tasks;
using Microsoft.UI.Dispatching;
using Microsoft.UI.Xaml;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader;

/// <summary>
/// 应用入口。M1: 负责后端进程 (BackendClient) 与事件路由 (EventRouter) 的生命周期,
/// 并给搜索页注入共享的 MainViewModel。
///
/// 启动顺序 (关键 —— 先建 VM/路由再建窗口, 页面才能拿到已接线的 VM):
///   1. 建 BackendClient + EventRouter (编组到当前 UI 线程的 DispatcherQueue);
///   2. 建 MainViewModel, Router.Attach(vm);
///   3. 建 MainWindow 并 Activate;
///   4. 异步 StartAsync + InitAsync —— 后端就绪后回 hello, 走 log 进日志区。
/// 退出: 窗口关闭 → 释放 Router/BackendClient (杀 Python 进程树)。
/// </summary>
public partial class App : Application
{
    private Window? _window;

    /// <summary>共享搜索页 VM (MainPage 直接取用)。</summary>
    public static MainViewModel? MainVM { get; private set; }

    /// <summary>共享书源页 VM (SourcesPage 直接取用; 校验进行中切页不中断)。</summary>
    public static SourcesViewModel? SourcesVM { get; private set; }

    /// <summary>共享登录头页 VM (AuthPage 直接取用; 批量抓取进行中切页不中断)。</summary>
    public static AuthViewModel? AuthVM { get; private set; }

    /// <summary>日志与设置页 VM (LogSettingsPage 直接取用)。</summary>
    public static LogSettingsViewModel? LogSettingsVM { get; private set; }

    /// <summary>下载页 VM (DownloadsPage 直接取用; downloads.* ack 路由目标)。</summary>
    public static DownloadsViewModel? DownloadsVM { get; private set; }

    /// <summary>校验页 VM (ReviewPage 直接取用; ai.config/reports.get ack + ar* 事件路由目标)。</summary>
    public static ReviewViewModel? ReviewVM { get; private set; }

    /// <summary>进程页 VM (ProcessesPage 直接取用; tasks.*/policy.set ack + 带 task_id 事件路由目标)。</summary>
    public static ProcessesViewModel? ProcessesVM { get; private set; }

    /// <summary>日志页 VM (v1.43): 全量运行日志按来源分组。</summary>
    public static LogViewModel? LogVM { get; private set; }

    /// <summary>AI 联动页 VM (v1.43): 本机回环桥开关与连接信息。</summary>
    public static BridgeViewModel? BridgeVM { get; private set; }

    /// <summary>本地设置存储 (主题 / 首启引导, %LOCALAPPDATA%\NovelDownloader\settings.json)。</summary>
    public static Services.SettingsStore? Settings { get; private set; }

    /// <summary>主窗口 (文件选择器等需要窗口句柄的场景用)。</summary>
    public static Window? Window { get; private set; }

    /// <summary>后端进程客户端。</summary>
    public static BackendClient? Backend { get; private set; }

    /// <summary>事件路由 (后台行 → UI 线程 → VM)。</summary>
    public static EventRouter? Router { get; private set; }

    public App()
    {
        InitializeComponent();

        // 界面层异常统一出口 (v1.44.3): 页面里的 async void 处理器经 UiGuard.Run 包住,
        // 漏网的异常由应用级 UnhandledException 兜底 —— 两路都汇到 OnUiError:
        // 记跟踪日志 + 进日志页 + 主窗口底部提示条, 标记已处理、不退出进程。
        UiGuard.Reported += OnUiError;
        UnhandledException += OnUnhandledException;
    }

    private static void OnUiError(UiGuard.Error err)
    {
        // 跟踪日志留全栈 (异常是低频事件, Release 也写); 日志页留一行可读文案。
        TraceLog.WriteAlways($"[异常] {err.Op}: {err.Exception}");
        try
        {
            MainVM?.AppendLog($"[失败] {err.Op}出错: {err.Exception.Message}");
            (Window as MainWindow)?.ShowErrorHint($"{err.Op}出错: {err.Exception.Message}");
        }
        catch
        {
            // 窗口已关闭/尚未建好时提示条画不出来, 日志已落盘即可。
        }
    }

    private void OnUnhandledException(object sender, Microsoft.UI.Xaml.UnhandledExceptionEventArgs e)
    {
        // 内存耗尽一类进程级崩溃留给系统: 这类异常之后进程状态已不可信, 不硬撑。
        if (e.Exception is OutOfMemoryException or StackOverflowException)
        {
            return;                     // 不标 Handled = 按系统默认行为终止
        }

        UiGuard.Report("界面操作", e.Exception);
        e.Handled = true;
    }

    protected override void OnLaunched(LaunchActivatedEventArgs args)
    {
        var dispatcher = DispatcherQueue.GetForCurrentThread();

        // 设置存储先建 (MainWindow 首启引导 / LogSettingsPage 主题初值都要读)。
        Settings = new Services.SettingsStore();

        Backend = new BackendClient();
        Router = new EventRouter(Backend, dispatcher);

        MainVM = new MainViewModel(Settings);
        Router.Attach(MainVM);

        SourcesVM = new SourcesViewModel(Settings);
        Router.Attach(SourcesVM);

        AuthVM = new AuthViewModel();
        Router.Attach(AuthVM);

        // 设置页 VM 独立接线: hello → 关于区/数据目录; data.*/清理 ack → 忙态与结果事件。
        LogSettingsVM = new LogSettingsViewModel(Settings);
        Router.Attach(LogSettingsVM);

        // 下载页 VM: downloads.list/delete ack + 错误/忙拒 解锁。
        DownloadsVM = new DownloadsViewModel();
        Router.Attach(DownloadsVM);

        // 校验页 VM: ai.config/reports.get ack + ar* 事件 (进度/完成/错误)。
        ReviewVM = new ReviewViewModel(Settings);
        Router.Attach(ReviewVM);

        // 进程页 VM: tasks.*/policy.set ack + 带 task_id 事件 (按 id 归行)。
        ProcessesVM = new ProcessesViewModel();
        Router.Attach(ProcessesVM);

        // 日志页 VM (v1.43): 全量 log 事件按 scope 分组; 详细程度持久化。
        LogVM = new LogViewModel(Settings);
        Router.Attach(LogVM);

        // AI 联动页 VM (v1.43): bridge.* ack + scope=bridge 调用记录; v1.44 起注入
        // Settings 把开关状态持久化到 settings.json (启动自动恢复)。
        BridgeVM = new BridgeViewModel(Settings);
        Router.Attach(BridgeVM);

        Router.HelloReceived += OnHelloReceived;

        _window = new MainWindow();
        Window = _window;
        _window.Closed += OnWindowClosed;
        _window.Activate();

        // 记忆主题即时生效 (设置页三选, 无需重启)。在 Activate 前设 RequestedTheme 同样有效。
        ApplySavedTheme();

        // 启动后端并握手。fire-and-forget; 失败/异常都经 EventRouter 落到日志区。
        _ = StartBackendAsync();
    }

    private static void OnHelloReceived(Services.Backend.BackendHello hello)
        => LogSettingsVM?.ApplyHello(hello);

    /// <summary>把本地记忆的主题应用到窗口根 (ElementTheme.Default = 跟随系统)。</summary>
    private static void ApplySavedTheme()
    {
        var mode = Settings?.Theme ?? Services.ThemeMode.System;
        ApplyTheme(mode switch
        {
            Services.ThemeMode.Light => ElementTheme.Light,
            Services.ThemeMode.Dark => ElementTheme.Dark,
            _ => ElementTheme.Default,
        });
    }

    private static async Task StartBackendAsync()
    {
        var backend = Backend;
        var vm = MainVM;
        if (backend is null)
        {
            return;
        }

        vm?.AppendLog("正在启动后端服务…");
        try
        {
            var ok = await backend.StartAsync();
            if (!ok)
            {
                vm?.AppendLog("[失败] 后端启动失败, 后续操作不可用。");
                return;
            }

            await backend.InitAsync();
            await RestoreBridgeAsync();     // v1.44: 桥开关状态恢复 (记忆开启→自动重启桥)
        }
        catch (Exception ex)
        {
            vm?.AppendLog($"[失败] 后端启动异常: {ex.Message}");
        }
    }

    /// <summary>
    /// 桥状态恢复 (v1.44): 先 bridge.status 校正开关与后端真实状态 (ack 走
    /// EventRouter → BridgeVM.ApplyStatusAck); settings.json 记忆上次退出前
    /// 桥为开 → 自动 bridge.start 重建, 修掉"重启软件须手动开桥"缺口。
    /// </summary>
    private static async Task RestoreBridgeAsync()
    {
        var backend = Backend;
        var settings = Settings;
        if (backend is null || settings is null)
        {
            return;
        }

        try
        {
            await backend.BridgeStatusAsync();
        }
        catch
        {
        }

        if (settings.GetOption(Services.SettingsStore.OptBridgeEnabled, false))
        {
            try
            {
                await backend.BridgeStartAsync();
            }
            catch (Exception ex)
            {
                MainVM?.AppendLog($"[失败] AI 联动桥自动恢复失败: {ex.Message}");
            }
        }
    }

    private void OnWindowClosed(object sender, WindowEventArgs args)
    {
        try
        {
            Router?.Dispose();
        }
        catch
        {
        }

        try
        {
            Backend?.Dispose();
        }
        catch
        {
        }

        Router = null;
        Backend = null;
    }

    /// <summary>供设置页切换主题时调用, 即时生效不重启。</summary>
    public static void ApplyTheme(ElementTheme theme)
    {
        if ((Application.Current as App)?._window?.Content is FrameworkElement root)
        {
            root.RequestedTheme = theme;
            (((App)Application.Current)._window as MainWindow)?.ApplyCaptionColors();
        }
    }
}
