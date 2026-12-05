using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Windows.ApplicationModel.DataTransfer;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Views;

/// <summary>
/// AI 联动页 (v1.43): 本机回环桥开关/连接信息/安装提示词/最近调用。
/// 开关切 bridge.start/stop (ack 校正状态); 提示词一键复制发给 AI。
/// </summary>
public sealed partial class BridgePage : Page
{
    /// <summary>安装提示词全文 (demo 定稿文案; {port}/{token} 由 AI 从发现文件读取)。</summary>
    private const string InstallPrompt =
        "你可以通过本机回环接口操控正在运行的桌面软件「书源聚合下载器」(bookdl)。\n\n" +
        "【前置检查】\n" +
        "读取发现文件 bridge.json（内容含 port / token / pid / version）：安装版在 %LOCALAPPDATA%\\BookSourceAggregator\\，直接跑 python server.py 的开发形态在仓库根。\n" +
        "文件不存在或 pid 已退出 → 软件未运行或未开启联动：请提示用户：\"请启动软件，并在侧边栏「AI 联动」页打开开关\"。然后停止。严禁猜测端口或令牌。\n\n" +
        "【调用方式】\n" +
        "命令：POST http://127.0.0.1:{port}/cmd，请求头 Authorization: Bearer {token}，body 为 JSON，如 {\"cmd\":\"search\",\"keyword\":\"诡秘之主\"}。\n" +
        "事件轮询：GET http://127.0.0.1:{port}/events?since=序号，返回增量事件（进度/命中/完成）。\n" +
        "所有响应均为 JSON；收到 {\"type\":\"busy\"} 表示有同类任务在跑，等待轮询结果即可。\n\n" +
        "【命令清单】\n" +
        "search 搜索（可并发多次，各自独立会话）| download 下载（须传完整命中对象）|\n" +
        "verify 书源校验（deep=深度）| review 书籍校验（mode=local/cross，ai=是否 AI 定夺）|\n" +
        "tasks.list / task.stop / task.pause 进程控制 | sources.list / add / remove 书源管理 |\n" +
        "auth.list / auth.save 登录头 | downloads.list / open / delete 书籍管理 |\n" +
        "ai.config AI 配置 | reports.get 校验报告 | cache.clear / data.clear 清理（危险，必须先向用户确认）。\n\n" +
        "【行为约束】\n" +
        "1. 长任务（搜索/下载/校验）受理后用 tasks.list 轮询进度，完成前不要重复下发。\n" +
        "2. 涉及删除/清空的命令必须先向用户确认再执行。\n" +
        "3. 软件未运行或命令失败时明确告知用户，不得静默失败。\n" +
        "4. 任务完成后把结果汇总成清单汇报（成功几本 / 失败几本 / 失败原因）。";

    public BridgeViewModel ViewModel { get; }

    public BridgePage()
    {
        ViewModel = App.BridgeVM ?? new BridgeViewModel();
        DataContext = ViewModel;
        InitializeComponent();
        PromptBox.Text = InstallPrompt;
        SyncSwitchFromVm();
    }

    private BackendClient? Backend => App.Backend;

    /// <summary>VM 状态 → 开关 (避免 Toggled 回环; 值相同不触发)。</summary>
    private void SyncSwitchFromVm()
    {
        BridgeSwitch.IsOn = ViewModel.Running;
    }

    private async void BridgeSwitch_Toggled(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("切换 AI 联动开关", () => BridgeSwitch_ToggledAsync(sender, e));

    private async Task BridgeSwitch_ToggledAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.Status = "后端未运行, 无法开启联动";
            SyncSwitchFromVm();
            return;
        }

        ViewModel.SetPending(BridgeSwitch.IsOn);
        if (BridgeSwitch.IsOn)
        {
            await backend.BridgeStartAsync();
        }
        else
        {
            await backend.BridgeStopAsync();
        }
        // ack → EventRouter → VM.ApplyStartAck/ApplyStopAck 校正状态。
    }

    private void TokenToggle_Click(object sender, RoutedEventArgs e)
    {
        ViewModel.TokenShown = !ViewModel.TokenShown;
    }

    private void TokenCopy_Click(object sender, RoutedEventArgs e)
    {
        var package = new DataPackage();
        package.SetText(ViewModel.Token);
        Clipboard.SetContent(package);
        ViewModel.Status = "令牌已复制";
    }

    private async void TokenReset_Click(object sender, RoutedEventArgs e)
        => await Services.UiGuard.Run("重置联动令牌", () => TokenReset_ClickAsync(sender, e));

    private async Task TokenReset_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            return;
        }

        // 重置 = 关闭再开启 (生成新令牌)。
        await backend.BridgeStopAsync();
        await backend.BridgeStartAsync();
        ViewModel.Status = "令牌已重置，旧令牌立即失效";
    }

    private void CopyPrompt_Click(object sender, RoutedEventArgs e)
    {
        var package = new DataPackage();
        package.SetText(InstallPrompt);
        Clipboard.SetContent(package);
        ViewModel.Status = "安装提示词已复制";
    }
}
