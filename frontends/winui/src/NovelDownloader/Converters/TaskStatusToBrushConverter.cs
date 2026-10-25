using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Data;
using Microsoft.UI.Xaml.Media;

namespace NovelDownloader.Converters;

/// <summary>
/// 进程状态 → 徽标颜色 (主题感知): run=强调蓝, queued=弱灰, pause/cool=琥珀,
/// done=绿, cancel=次级灰, fail=红。从 Application.Current.Resources 取
/// ThemeResource 对应的 Brush, 深浅主题自动适配 (同 VerifyStateToBrushConverter)。
/// </summary>
public sealed class TaskStatusToBrushConverter : IValueConverter
{
    public object Convert(object value, System.Type targetType, object parameter, string language)
    {
        var key = value is string s ? s : "";
        var brushKey = key switch
        {
            "run" => "AccentBrush",
            "queued" => "TextTertiaryBrush",
            "pause" => "WarningBrush",
            "cool" => "WarningBrush",
            "done" => "SuccessBrush",
            "fail" => "DangerBrush",
            _ => "TextSecondaryBrush",   // cancel 与未知状态
        };

        if (Application.Current?.Resources.TryGetValue(brushKey, out var res) == true && res is Brush brush)
        {
            return brush;
        }

        return new SolidColorBrush(Windows.UI.Color.FromArgb(255, 140, 140, 140));
    }

    public object ConvertBack(object value, System.Type targetType, object parameter, string language)
        => throw new System.NotSupportedException();
}
