using System;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace NovelDownloader.Views;

/// <summary>
/// 隔行变色 (v1.45.0)。
///
/// WinUI 3 没有 WPF 的 AlternationIndex, 只能靠 ListView 的
/// ContainerContentChanging 按索引上色。虚拟化回收必须处理: 容器被复用时
/// (args.InRecycleQueue) 要还原背景, 否则滚出去的行会把颜色带到新行上。
///
/// ★ 命中列表不用斑马纹 —— 它已有「同书分组交替色」(HitItem.IsAltGroup),
///   两种语义叠加会打架。开关由设置页的 OptZebra 控制 (默认开)。
/// </summary>
public static class ZebraRowStyle
{
    /// <summary>
    /// 给列表挂隔行变色。enable=false 时只确保背景被还原 (不染色)。
    /// </summary>
    public static void Attach(ListViewBase list, Func<bool> enabled)
    {
        if (list is null)
        {
            return;
        }

        list.ContainerContentChanging -= OnChanging;
        list.ContainerContentChanging += OnChanging;

        void OnChanging(ListViewBase sender, ContainerContentChangingEventArgs args)
        {
            if (args.ItemContainer is not ListViewItem container)
            {
                return;
            }

            // 回收队列里的容器先还原, 免得把上一行的颜色带到下一行。
            if (args.InRecycleQueue)
            {
                container.Background = null;
                return;
            }

            var on = enabled();
            var alt = args.ItemIndex % 2 == 1;
            if (!on || !alt)
            {
                container.Background = null;
                return;
            }

            if (Application.Current?.Resources.TryGetValue("AltRowBrush", out var brush) == true
                && brush is Brush b)
            {
                container.Background = b;
            }
        }
    }

    /// <summary>用当前设置值挂接 (读 SettingsStore.OptZebra, 默认开)。</summary>
    public static void Attach(ListViewBase list)
        => Attach(list, () =>
            App.Settings?.GetOption(Services.SettingsStore.OptZebra, true) ?? true);
}
