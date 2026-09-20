using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Data;
using Microsoft.UI.Xaml.Media;

namespace NovelDownloader.Converters;

/// <summary>
/// bool → SolidColorBrush: true → DangerBrush (红), false → TextPrimaryBrush (默认)。
/// 用于书源列, 被封源标红。
/// 画刷按 key 从 Application.Current.Resources 取: 那些画刷自身的 Color 绑的是 ThemeResource,
/// 所以取一次就随主题切换自动变色, 不能再写死 ARGB (写死会让深色主题下黑字压黑底)。
/// </summary>
public sealed class BlockedToForegroundConverter : IValueConverter
{
    private static SolidColorBrush? fallbackBrush;

    public object Convert(object value, Type targetType, object parameter, string language)
        => Resolve(value is true ? "DangerBrush" : "TextPrimaryBrush");

    public object ConvertBack(object value, Type targetType, object parameter, string language)
        => throw new NotSupportedException();

    private static Brush Resolve(string key)
    {
        if (Application.Current?.Resources.TryGetValue(key, out var res) == true && res is Brush brush)
        {
            return brush;
        }

        return fallbackBrush ??= new SolidColorBrush(Windows.UI.Color.FromArgb(255, 140, 140, 140));
    }
}
