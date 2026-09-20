using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace NovelDownloader.Services;

/// <summary>
/// 破坏性操作确认框: Primary=执行, 取消=放弃 (默认焦点在取消, 回车不会误触发)。
/// XamlRoot 优先取主窗口 Content —— 页面正在切换时 page 自己的 XamlRoot 可能还是 null。
/// </summary>
public static class ConfirmDialog
{
    public static async Task<bool> ShowAsync(
        string title, string detail, string primaryText, XamlRoot? fallbackRoot = null)
    {
        var root = App.Window?.Content is FrameworkElement fe ? fe.XamlRoot : fallbackRoot;
        if (root is null)
        {
            return false;
        }

        var dialog = new ContentDialog
        {
            XamlRoot = root,
            Title = title,
            Content = new TextBlock { Text = detail, TextWrapping = TextWrapping.Wrap },
            PrimaryButtonText = primaryText,
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Close,
        };
        return await dialog.ShowAsync() == ContentDialogResult.Primary;
    }
}
