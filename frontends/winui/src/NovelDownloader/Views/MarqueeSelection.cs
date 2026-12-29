using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Shapes;

namespace NovelDownloader.Views;

/// <summary>
/// 桌面式框选(资源管理器观感)的通用封装, 搜索结果页与下载页共用。
/// 行为口径 (v1.34 B3 定案):
///   1) 起框区域 = card 整块卡片, 行上/行间/空白统一处理; 起点沿可视树上溯
///      命中交互控件(按钮/下拉/输入框/滑块/滚动条)则放行给控件本身。
///   2) 拖动超过 3px 才激活并捕获指针 —— 纯点击仍由列表原生处理, 点击语义
///      不会被拖动误触发。
///   3) 搜索结果用数据行区间选中, 下载文件列表沿用容器命中。
///   4) 指针贴列表视口上下边缘 32px 内自动滚动 (16ms/帧, 5→14px 随贴边深度),
///      每帧重画+重拾取, 可"边滚边扫"未入屏行。
///   5) Ctrl 拖动 = 与按下时的选择快照取并集; 松手按最后框选目标复刻选择
///      (防行容器 release 时机的原生切换覆盖框选结果)。
/// </summary>
public sealed partial class MarqueeSelection : IDisposable
{
    private readonly ListView _list;
    private readonly FrameworkElement _card;
    private readonly Canvas _canvas;
    private readonly Rectangle _rect;
    private readonly bool _useRowRange;

    private Windows.Foundation.Point? _start;   // 按下点 (canvas 页面坐标系); null=未在按下态
    private Windows.Foundation.Point _cur;      // 指针最近位置 (自动滚动 tick 复用)
    private double _anchorOffset;
    private bool _active;
    private uint _pointerId;
    private HashSet<object> _base = new();      // 按下瞬间的选择快照 (Ctrl 并集基)
    private HashSet<object> _last = new();      // 本轮框选最后一次套用的目标
    private ScrollViewer? _scroll;
    private DispatcherTimer? _timer;
    private bool _disposed;

    private const double EdgeZone = 32;         // 贴边触发自动滚动的边缘宽度 (px)
    private const double ScrollMin = 5;         // 贴边最浅处滚动速度 (px/tick, ≈300px/s)
    private const double ScrollMax = 14;        // 压到最边缘的滚动速度 (px/tick, ≈870px/s)
    private const double ActivatePx = 3;        // 起框位移阈值

    public MarqueeSelection(ListView list, FrameworkElement card, Canvas canvas, Rectangle rect,
        bool useRowRange = false)
    {
        _list = list;
        _card = card;
        _canvas = canvas;
        _rect = rect;
        _useRowRange = useRowRange;
        Hook();
    }

    private void Hook()
    {
        _list.AddHandler(UIElement.PointerWheelChangedEvent,
            new PointerEventHandler(OnWheel), true);
        _card.AddHandler(UIElement.PointerPressedEvent,
            new PointerEventHandler(OnPressed), true);
        _card.AddHandler(UIElement.PointerMovedEvent,
            new PointerEventHandler(OnMoved), true);
        _card.AddHandler(UIElement.PointerReleasedEvent,
            new PointerEventHandler(OnEnded), true);
        _card.AddHandler(UIElement.PointerCanceledEvent,
            new PointerEventHandler(OnCanceled), true);
        if (_useRowRange)
            _list.AddHandler(UIElement.PointerCaptureLostEvent,
                new PointerEventHandler(OnCaptureLost), true);
    }

    /// <summary>页面离开时调用: 停自动滚动并解除事件挂接 (VM 是单例, 页面会重建)。</summary>
    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }
        _disposed = true;
        Cancel();
        _timer?.Stop();
        _list.RemoveHandler(UIElement.PointerWheelChangedEvent, new PointerEventHandler(OnWheel));
        _card.RemoveHandler(UIElement.PointerPressedEvent, new PointerEventHandler(OnPressed));
        _card.RemoveHandler(UIElement.PointerMovedEvent, new PointerEventHandler(OnMoved));
        _card.RemoveHandler(UIElement.PointerReleasedEvent, new PointerEventHandler(OnEnded));
        _card.RemoveHandler(UIElement.PointerCanceledEvent, new PointerEventHandler(OnCanceled));
        if (_useRowRange)
            _list.RemoveHandler(UIElement.PointerCaptureLostEvent, new PointerEventHandler(OnCaptureLost));
    }

    private void OnPressed(object sender, PointerRoutedEventArgs e)
    {
        if (!_useRowRange)
        {
            _start = null;
            _active = false;
            _last = new HashSet<object>();
        }
        if (e.Pointer.PointerDeviceType != Microsoft.UI.Input.PointerDeviceType.Mouse) return;

        var rel = e.GetCurrentPoint(_canvas);
        if (!rel.Properties.IsLeftButtonPressed) return;
        if (_useRowRange)
        {
            if (rel.Properties.PointerUpdateKind != Microsoft.UI.Input.PointerUpdateKind.LeftButtonPressed)
                return;
            Cancel();
        }
        if (ShouldYield(e.OriginalSource as DependencyObject)) return;

        // 行上/空白处一律先记起点: 纯点击仍由原生处理 (未标 handled), 拖动超
        // 阈值才激活框选并捕获指针 —— 行容器随后收不到 release, 点击语义不被
        // 拖动误触发。
        _pointerId = rel.PointerId;
        _start = rel.Position;
        _cur = rel.Position;
        if (_useRowRange)
        {
            if (!ArmRange()) _start = null;
        }
        else
        {
            _base = _list.SelectedItems.Cast<object>().ToHashSet();
        }
    }

    /// <summary>起点落在交互控件上 → 放行给控件本身, 不做框选。</summary>
    private bool ShouldYield(DependencyObject? node)
    {
        while (node is not null)
        {
            if (node is WinUI.TableView.TableViewColumnHeader ||
                node is Microsoft.UI.Xaml.Controls.Primitives.ScrollBar ||
                node is Microsoft.UI.Xaml.Controls.Primitives.ButtonBase or ComboBox or
                    TextBox or Slider or Microsoft.UI.Xaml.Controls.Primitives.Thumb)
            {
                return true;
            }
            if (ReferenceEquals(node, _card)) break;     // 走出框选区即止
            node = VisualTreeHelper.GetParent(node);
        }
        return false;
    }

    private static bool RectsIntersect(Windows.Foundation.Rect a, Windows.Foundation.Rect b) =>
        a.Left < b.Right && b.Left < a.Right && a.Top < b.Bottom && b.Top < a.Bottom;

    private static bool CtrlDown() =>
        Microsoft.UI.Input.InputKeyboardSource
            .GetKeyStateForCurrentThread(Windows.System.VirtualKey.Control)
            .HasFlag(Windows.UI.Core.CoreVirtualKeyStates.Down);

    private ScrollViewer? Scroll() => _scroll ??= FindDescendant<ScrollViewer>(_list);

    private static T? FindDescendant<T>(DependencyObject root) where T : DependencyObject
    {
        int n = VisualTreeHelper.GetChildrenCount(root);
        for (int i = 0; i < n; i++)
        {
            var c = VisualTreeHelper.GetChild(root, i);
            if (c is T hit) return hit;
            var sub = FindDescendant<T>(c);
            if (sub is not null) return sub;
        }
        return null;
    }

    private void OnWheel(object sender, PointerRoutedEventArgs e)
    {
        if (!_active || _disposed || _rangeRelease is not null || Scroll() is not { } scroll) return;
        var point = e.GetCurrentPoint(_canvas);
        _cur = point.Position;
        if (_useRowRange)
        {
            ScrollRangeWheel(scroll, point.Properties.MouseWheelDelta, e);
            return;
        }
        if (!e.Handled || e.KeyModifiers.HasFlag(Windows.System.VirtualKeyModifiers.Shift))
        {
            var offset = scroll.VerticalOffset - point.Properties.MouseWheelDelta * 0.8;
            scroll.ChangeView(null, Math.Clamp(offset, 0, scroll.ScrollableHeight), null, true);
            e.Handled = true;
        }
        Update();
    }

    private void OnMoved(object sender, PointerRoutedEventArgs e)
    {
        if (_start is null || _rangeRelease is not null || e.Pointer.PointerId != _pointerId) return;
        _cur = e.GetCurrentPoint(_canvas).Position;

        if (!_active)
        {
            var s = _start.Value;
            if (Math.Abs(_cur.X - s.X) < ActivatePx && Math.Abs(_cur.Y - s.Y) < ActivatePx) return;
            if (_useRowRange && !_list.CapturePointer(e.Pointer))
            {
                Cancel();
                return;
            }
            _active = true;
            if (_useRowRange)
            {
                StartRange(e.Pointer);
            }
            else
            {
                _anchorOffset = Scroll()?.VerticalOffset ?? 0;
                _list.CapturePointer(e.Pointer);
            }
            _rect.Visibility = Visibility.Visible;
            StartAutoScroll();
        }

        if (_useRowRange) e.Handled = true;
        else Update();
    }

    /// <summary>重算选框(屏幕锚定) → 夹取绘制 → 重算框内命中并套用选择。</summary>
    private void Update()
    {
        if (_start is null || !_active) return;
        var s = _start.Value;
        s.Y += _anchorOffset - (Scroll()?.VerticalOffset ?? _anchorOffset);
        var rect = new Windows.Foundation.Rect(
            Math.Min(s.X, _cur.X), Math.Min(s.Y, _cur.Y),
            Math.Abs(_cur.X - s.X), Math.Abs(_cur.Y - s.Y));

        // 绘制: 夹取到卡片内, 拖出列表时选框不外溢页面其它区域。
        var card = _card.TransformToVisual(_canvas)
            .TransformBounds(new Windows.Foundation.Rect(0, 0, _card.ActualWidth, _card.ActualHeight));
        double l = Math.Max(card.Left, rect.Left);
        double r = Math.Min(card.Right, rect.Right);
        double t = Math.Max(card.Top, rect.Top);
        double b = Math.Min(card.Bottom, rect.Bottom);
        Canvas.SetLeft(_rect, l);
        Canvas.SetTop(_rect, t);
        _rect.Width = Math.Max(0, r - l);
        _rect.Height = Math.Max(0, b - t);

        var picked = ItemsInRect(rect);
        // 已滚出视口的行可能已被虚拟化，按滚动前的选区保留它们。
        if (Scroll() is { } viewer && viewer.VerticalOffset != _anchorOffset)
        {
            var bounds = viewer.TransformToVisual(_canvas).TransformBounds(
                new Windows.Foundation.Rect(0, 0, viewer.ActualWidth, viewer.ActualHeight));
            if (s.Y < bounds.Top || s.Y > bounds.Bottom)
            {
                foreach (var item in _last)
                    if (_list.ContainerFromItem(item) is null) picked.Add(item);
            }
        }
        var target = CtrlDown() ? new HashSet<object>(_base) : new HashSet<object>();
        target.UnionWith(picked);
        var applied = _list.SelectedItems.Cast<object>().ToHashSet();
        if (!target.SetEquals(applied))
        {
            ApplySelection(target);
        }
        _last = target;
    }

    private HashSet<object> ItemsInRect(Windows.Foundation.Rect rect)
    {
        var picked = new HashSet<object>();
        for (int i = 0; i < _list.Items.Count; i++)
        {
            if (_list.ContainerFromIndex(i) is not ListViewItem c || c.Content is null) continue;
            var b = c.TransformToVisual(_canvas)
                     .TransformBounds(new Windows.Foundation.Rect(0, 0, c.ActualWidth, c.ActualHeight));
            if (RectsIntersect(rect, b)) picked.Add(c.Content);
        }
        return picked;
    }

    // ------------------------------------------------------ 贴边自动滚动 --
    private void StartAutoScroll()
    {
        if (Scroll() is null) return;
        _timer ??= CreateTimer();
        _timer.Start();
    }

    private DispatcherTimer CreateTimer()
    {
        var t = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(16) };
        t.Tick += Timer_Tick;
        return t;
    }

    private void Timer_Tick(object? sender, object e)
    {
        if (_disposed || !_active || _start is null)
        {
            _timer?.Stop();
            return;
        }
        if (_useRowRange && (_rangeRelease is not null || HasPendingRangeWheel)) return;
        var sv = Scroll();
        if (sv is not null)
        {
            // 贴边判定相对列表视口在页面中的实时位置 (窗口/卡片布局变化也能跟)。
            var view = _useRowRange ? RangeViewport() : _list.TransformToVisual(_canvas)
                .TransformBounds(new Windows.Foundation.Rect(0, 0, _list.ActualWidth, _list.ActualHeight));
            if (view.Height <= 0) return;
            double y = _cur.Y;
            double dy = 0;
            if (_cur.X >= view.Left && _cur.X <= view.Right)
            {
                if (y < view.Top + EdgeZone)
                    dy = -ScrollSpeed((y - view.Top) / EdgeZone);
                else if (y > view.Bottom - EdgeZone)
                    dy = ScrollSpeed((view.Bottom - y) / EdgeZone);
            }
            if (dy != 0)
            {
                if (_useRowRange) ChangeRangeView(sv, sv.VerticalOffset + dy);
                else sv.ChangeView(null, sv.VerticalOffset + dy, null, true);
            }
        }
        if (!_useRowRange) Update();
    }

    private static double ScrollSpeed(double depthRatio) =>
        ScrollMin + (ScrollMax - ScrollMin) * (1 - Math.Clamp(depthRatio, 0, 1));

    private void ApplySelection(HashSet<object> target)
    {
        // 按 Items 顺序重建, 保持选中列表稳定。
        _list.SelectedItems.Clear();
        foreach (var item in _list.Items)
        {
            if (item is not null && target.Contains(item))
            {
                _list.SelectedItems.Add(item);
            }
        }
    }

    private void OnCanceled(object sender, PointerRoutedEventArgs e)
    {
        if (!_useRowRange) OnEnded(sender, e);
        else if (e.Pointer.PointerId == _pointerId) Cancel();
    }

    private void OnEnded(object sender, PointerRoutedEventArgs e)
    {
        if (e.Pointer.PointerId != _pointerId) return;
        if (_useRowRange)
        {
            ReleaseRange(e);
            return;
        }
        if (_active)
        {
            _list.ReleasePointerCapture(e.Pointer);
            _active = false;
            // 行容器可能在此时机收到 release 的原生切换, 按最后一次框选目标
            // 复刻选择, 保证松手结果 = 框选结果。
            ApplySelection(_last);
        }
        _timer?.Stop();
        _rect.Visibility = Visibility.Collapsed;
        _start = default;
        _base = new HashSet<object>();
    }
}
