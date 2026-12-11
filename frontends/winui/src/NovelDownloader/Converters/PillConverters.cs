using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Data;
using Microsoft.UI.Xaml.Media;

namespace NovelDownloader.Converters;

/// <summary>
/// 状态 → 药丸底色/前景 (v1.45.0)。与既有 TaskStatusToBrushConverter 同键,
/// 但成对返回底色与前景 —— 药丸靠"浅底 + 深字"区分状态, 不是纯色块。
///
/// 键: run/queued/pause/cool/done/fail/cancel (cool 由前端叠加, 后端无此态)。
/// </summary>
public sealed class TaskStatusToPillBrushConverter : IValueConverter
{
    /// <summary>parameter = "bg" 取底色, 否则取前景。</summary>
    public object Convert(object value, System.Type targetType, object parameter, string language)
    {
        var key = value is string s ? s : "";
        var wantBg = parameter is string p
                     && p.Equals("bg", System.StringComparison.OrdinalIgnoreCase);

        var brushKey = key switch
        {
            "run" => wantBg ? "PillRunBgBrush" : "PillRunFgBrush",
            "done" => wantBg ? "PillDoneBgBrush" : "PillDoneFgBrush",
            "fail" => wantBg ? "PillFailBgBrush" : "PillFailFgBrush",
            "pause" or "cool" => wantBg ? "PillPauseBgBrush" : "PillPauseFgBrush",
            _ => wantBg ? "PillIdleBgBrush" : "PillIdleFgBrush",   // queued / cancel / 未知
        };

        if (Application.Current?.Resources.TryGetValue(brushKey, out var res) == true
            && res is Brush brush)
        {
            return brush;
        }

        return new SolidColorBrush(Windows.UI.Color.FromArgb(255, 140, 140, 140));
    }

    public object ConvertBack(object value, System.Type targetType, object parameter, string language)
        => throw new System.NotSupportedException();
}

/// <summary>
/// 裁决状态 → 药丸底色/前景 (v1.45.0)。
/// accepted=AI 采纳(绿) / rejected=未采纳(琥珀) / local=本地规则(蓝) / none=不显示。
/// </summary>
public sealed class DecisionStateToPillBrushConverter : IValueConverter
{
    public object Convert(object value, System.Type targetType, object parameter, string language)
    {
        var key = value is string s ? s : "none";
        var wantBg = parameter is string p
                     && p.Equals("bg", System.StringComparison.OrdinalIgnoreCase);

        var brushKey = key switch
        {
            "accepted" => wantBg ? "PillDoneBgBrush" : "PillDoneFgBrush",
            "rejected" => wantBg ? "PillPauseBgBrush" : "PillPauseFgBrush",
            "local" => wantBg ? "PillRunBgBrush" : "PillRunFgBrush",
            _ => wantBg ? "PillIdleBgBrush" : "PillIdleFgBrush",
        };

        if (Application.Current?.Resources.TryGetValue(brushKey, out var res) == true
            && res is Brush brush)
        {
            return brush;
        }

        return new SolidColorBrush(Windows.UI.Color.FromArgb(255, 140, 140, 140));
    }

    public object ConvertBack(object value, System.Type targetType, object parameter, string language)
        => throw new System.NotSupportedException();
}

/// <summary>裁决状态 → 中文标签 (药丸文案)。</summary>
public sealed class DecisionStateToTextConverter : IValueConverter
{
    public object Convert(object value, System.Type targetType, object parameter, string language)
        => value is string s ? s switch
        {
            "accepted" => "AI 采纳",
            "rejected" => "未采纳",
            "local" => "本地规则",
            _ => "",
        } : "";

    public object ConvertBack(object value, System.Type targetType, object parameter, string language)
        => throw new System.NotSupportedException();
}
