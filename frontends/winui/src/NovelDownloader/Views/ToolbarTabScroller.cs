using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace NovelDownloader.Views;

/// <summary>窄工具栏按完整标签分配可见宽度，右侧操作区独立占列。</summary>
public static class ToolbarTabScroller
{
    public static void FitTabs(object sender, SizeChangedEventArgs args)
    {
        if (sender is not ScrollViewer { Content: SelectorBar bar } || bar.Items.Count == 0)
        {
            return;
        }

        // 最长标签为三个汉字，保留左右各 6 DIP。使用 MinWidth 以容纳放大字体。
        const double minTabWidth = 56;
        const double defaultTabWidth = 66;
        var width = args.NewSize.Width;
        var count = Math.Max(1, Math.Floor(width / minTabWidth));
        // 各项单独取整会在 100% 缩放下多出 1 像素的滚动范围。
        var scale = bar.XamlRoot.RasterizationScale;
        var tabWidth = Math.Floor(Math.Round(width * scale) / count) / scale;
        foreach (var item in bar.Items)
        {
            if (width >= bar.Items.Count * defaultTabWidth)
            {
                item.ClearValue(FrameworkElement.MinWidthProperty);
                item.ClearValue(Control.PaddingProperty);
            }
            else
            {
                item.MinWidth = tabWidth;
                item.Padding = new Thickness(6, 10, 6, 7);
            }
        }
    }
}
