using System;
using System.Collections.ObjectModel;
using System.Linq;

namespace NovelDownloader.ViewModels;

/// <summary>
/// AI 联动页 VM (v1.43): 本机回环桥的开关、连接信息、安装提示词与最近调用。
///
/// 纯逻辑, 不引用任何 WinUI 类型; 所有写入由 EventRouter 在 UI 线程调用。
/// 数据来源: bridge.start/stop/status 的 ack (EventRouter 按 cmd 路由) 与
/// scope=bridge 的 log 事件 (每次 AI 调用一行)。
/// </summary>
public sealed class BridgeViewModel : ObservableObject
{
    /// <summary>最近调用列表容量。</summary>
    public const int CallCapacity = 30;

    /// <summary>最近调用一行 (时间 + 命令摘要)。</summary>
    public sealed record CallRow(string Time, string Command);

    private readonly Services.SettingsStore? _settings;

    /// <summary>
    /// settings 用于把开关状态持久化到 settings.json (App 注入; 单测可传 null)。
    /// 持久化在 ack 确认时写入 (SetPending 不写) —— 记忆的是"后端确认过的状态",
    /// 启动时 App.RestoreBridgeAsync 据此自动恢复 (v1.44, 修"重启须手动开桥")。
    /// </summary>
    public BridgeViewModel(Services.SettingsStore? settings = null)
    {
        _settings = settings;
    }

    private bool _running;
    private int _port;
    private string _token = "";
    private bool _tokenShown;
    private string _startedAt = "";
    private string _status = "未启用";

    /// <summary>最近调用 (新在上)。</summary>
    public ObservableCollection<CallRow> Calls { get; } = new();

    public bool Running
    {
        get => _running;
        private set
        {
            if (SetProperty(ref _running, value))
            {
                OnPropertyChanged(nameof(IsIdle));
            }
        }
    }

    /// <summary>未运行 (开关可开)。</summary>
    public bool IsIdle => !_running;

    public int Port { get => _port; private set => SetProperty(ref _port, value); }

    /// <summary>令牌显示串 (遮罩 / 明文随 TokenShown 切换)。</summary>
    public string TokenDisplay => _token == "" ? "—"
        : (_tokenShown ? _token : _token.Length > 13
            ? _token[..9] + "…" + _token[^4..]
            : _token);

    public string StartedAt { get => _startedAt; private set => SetProperty(ref _startedAt, value); }

    /// <summary>状态行 (页面顶部统计徽标)。</summary>
    public string Status
    {
        get => _status;
        set => SetProperty(ref _status, value);
    }

    /// <summary>令牌明文/遮罩切换 (页面按钮)。</summary>
    public bool TokenShown
    {
        get => _tokenShown;
        set
        {
            if (SetProperty(ref _tokenShown, value))
            {
                OnPropertyChanged(nameof(TokenDisplay));
            }
        }
    }

    /// <summary>令牌明文 (复制按钮用)。</summary>
    public string Token => _token;

    /// <summary>监听地址完整串 (http://127.0.0.1:{port})。</summary>
    public string ListenAddress => $"http://127.0.0.1:{Port}";

    /// <summary>开关状态被用户切换 (页面先改本地态再发命令, ack 校正)。</summary>
    public void SetPending(bool on)
    {
        Running = on;
        Status = on ? "启动中…" : "关闭中…";
    }

    /// <summary>bridge.start ack: 连接信息回填。</summary>
    public void ApplyStartAck(int port, string token, string startedAt)
    {
        _port = port;
        _token = token;
        _tokenShown = false;
        StartedAt = startedAt;
        Running = true;
        OnPropertyChanged(nameof(TokenDisplay));
        OnPropertyChanged(nameof(Port));
        // ListenAddress 由 Port 派生: 不通知的话页面一直显示 http://127.0.0.1:0。
        OnPropertyChanged(nameof(ListenAddress));
        OnPropertyChanged(nameof(StartedAt));
        _settings?.SetOption(Services.SettingsStore.OptBridgeEnabled, true);
        Status = "运行中";
    }

    /// <summary>bridge.stop ack: 复位。</summary>
    public void ApplyStopAck()
    {
        Running = false;
        _token = "";
        OnPropertyChanged(nameof(TokenDisplay));
        _settings?.SetOption(Services.SettingsStore.OptBridgeEnabled, false);
        Status = "未启用";
    }

    /// <summary>bridge.status ack: 状态校正 (开关与后端不一致时对齐)。</summary>
    public void ApplyStatusAck(bool enabled, int port, string token, string startedAt)
    {
        if (enabled && port > 0)
        {
            ApplyStartAck(port, token, startedAt);
        }
        else
        {
            ApplyStopAck();
        }
    }

    /// <summary>bridge.* 命令错误: 状态行显示原因。</summary>
    public void OnBridgeError(string cmd, string message)
    {
        Status = $"[失败] {message}";
    }

    /// <summary>scope=bridge 的 log 事件 → 最近调用 (AI 命令行)。</summary>
    public void ApplyCall(string message, string time)
    {
        // log 文本形如 "[AI 联动] 调用 search {...}"; 只留命令本体。
        var cmd = message.StartsWith("[AI 联动]", StringComparison.Ordinal)
            ? message["[AI 联动]".Length..].Trim()
            : message;
        Calls.Insert(0, new CallRow(time, cmd));
        while (Calls.Count > CallCapacity)
        {
            Calls.RemoveAt(Calls.Count - 1);
        }
    }
}
