using System.Numerics;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Media;

namespace NovelDownloader.Services;

/// <summary>
/// 卡片层级阴影 (v1.45.0)。
///
/// WinUI 3 的 <see cref="UIElement"/> 自带 <c>Shadow</c> 与 <c>Translation</c>
/// 依赖属性, ThemeShadow 直接挂元素即可 —— 无需经 ElementCompositionPreview
/// 取 Visual (那条路拿到的 Visual 上并没有 Shadow/Translation 成员)。
///
/// ★ 只给卡片加, 绝不给虚拟化列表的行加: 每行一个阴影会拖垮合成管线,
///   在几千行的报告/命中列表上直接掉帧。
/// </summary>
public static class CardElevation
{
    /// <summary>已附加过阴影的元素 (防重复挂载; 弱引用表, 元素回收后自然释放)。</summary>
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<UIElement, object> Attached = new();

    /// <summary>给卡片挂一层轻微阴影 (高度取主题里的 CardElevation, 默认 8)。</summary>
    public static void Attach(UIElement element)
    {
        if (element is null || Attached.TryGetValue(element, out _))
        {
            return;
        }

        Attached.Add(element, new object());

        // 未加载的元素没有合成视觉, 等 Loaded 再挂。
        if (element is FrameworkElement fe && !fe.IsLoaded)
        {
            fe.Loaded += OnLoaded;
            return;
        }

        Apply(element);
    }

    private static void OnLoaded(object sender, RoutedEventArgs e)
    {
        if (sender is not FrameworkElement fe)
        {
            return;
        }

        fe.Loaded -= OnLoaded;
        Apply(fe);
    }

    private static void Apply(UIElement element)
    {
        try
        {
            var elevation = 8.0;
            if (Application.Current?.Resources.TryGetValue("CardElevation", out var v) == true
                && v is double d)
            {
                elevation = d;
            }

            // Translation 抬高元素, ThemeShadow 才有投影落点。
            element.Translation = new Vector3(0, 0, (float)elevation);
            element.Shadow = new ThemeShadow();
        }
        catch
        {
            // 合成层不可用 (极老显卡/远程桌面) 时静默降级: 只是少一层阴影, 不影响功能。
        }
    }
}
