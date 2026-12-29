using System;
using System.Collections.Specialized;
using System.Linq;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Data;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Windows.Foundation;

namespace NovelDownloader.Views;

public sealed partial class MarqueeSelection
{
    private ItemsStackPanel? _rangePanel;
    private FrameworkElement? _rangeViewport;
    private INotifyCollectionChanged? _rangeSource;
    private ScrollViewer? _rangeScroll;
    private Pointer? _rangePointer;
    private MarqueeAnchor _rangeAnchor;
    private object? _rangeAnchorItem;
    private MarqueeRange[] _rangeBase = [];
    private MarqueeRelease? _rangeRelease;
    private double? _rangeScrollTarget;
    private int _rangeScrollFrames;
    private readonly MarqueeWheel _rangeWheel = new();
    private double _rangeWheelReference;
    private double _queuedRangeWheel;
    private (MarqueeRange Range, bool Control)? _rangeApplied;

    public bool IsRangeGestureActive => _useRowRange && _active;
    private bool HasPendingRangeWheel => _rangeWheel.IsPending || _queuedRangeWheel != 0;

    private bool ArmRange()
    {
        if (Scroll() is not { } scroll || _list.ItemsPanelRoot is not ItemsStackPanel panel ||
            _list.ItemsSource is not INotifyCollectionChanged source)
            return false;

        _rangePanel = panel;
        _rangeViewport = FindDescendant<ScrollContentPresenter>(scroll) ?? (FrameworkElement)scroll;
        _rangeScroll = scroll;
        var viewport = RangeViewport();
        var point = _start!.Value;
        if (viewport.Height <= 0 || point.Y < viewport.Top || point.Y > viewport.Bottom ||
            point.X <= viewport.Left || point.X >= viewport.Right ||
            PositionAt(point.Y, viewport) is not { } anchor)
        {
            Cancel();
            return false;
        }

        _rangeAnchor = anchor;
        _rangeAnchorItem = _list.Items[anchor.Row];
        _rangeBase = ReadSelection();
        _rangeSource = source;
        source.CollectionChanged += RangeSourceChanged;
        return true;
    }

    private void StartRange(Pointer pointer)
    {
        _rangePointer = pointer;
        _rangeWheelReference = _rangeScroll!.VerticalOffset;
        _rangeScroll.ViewChanged += RangeViewChanged;
        CompositionTarget.Rendering += UpdateRangeOnRender;
    }

    private Rect RangeViewport()
    {
        if (_rangeViewport is not { } view || _rangeScroll is not { } scroll)
            return default;

        // The presenter can include scrollbar space in some templates. Its clip is the viewport.
        var width = Math.Min(view.ActualWidth, scroll.ViewportWidth);
        var height = Math.Min(view.ActualHeight, scroll.ViewportHeight);
        return view.TransformToVisual(_canvas).TransformBounds(new Rect(0, 0, width, height));
    }

    private Rect? RangeRowBounds(int index)
    {
        if (index < 0 || index >= _list.Items.Count ||
            _list.ContainerFromIndex(index) is not ListViewItem row || row.ActualHeight <= 0 ||
            _list.IndexFromContainer(row) != index)
            return null;
        return row.TransformToVisual(_canvas).TransformBounds(
            new Rect(0, 0, row.ActualWidth, row.ActualHeight));
    }

    // Row positions carry a fraction so a rectangle touching just a boundary adds no extra row.
    // Only the two endpoints require measured containers; every interior index belongs to the range.
    private MarqueeAnchor? PositionAt(double y, Rect viewport)
    {
        if (_rangePanel is not { FirstVisibleIndex: >= 0 } panel ||
            RangeRowBounds(panel.FirstVisibleIndex) is not { } first ||
            RangeRowBounds(panel.LastVisibleIndex) is not { } last ||
            first.Bottom <= viewport.Top || last.Top >= viewport.Bottom)
            return null;

        y = Math.Clamp(y, viewport.Top, viewport.Bottom);
        if (y <= first.Top) return new(panel.FirstVisibleIndex, 0);
        if (y >= last.Bottom) return new(panel.LastVisibleIndex, 1);

        for (var i = panel.FirstVisibleIndex; i <= panel.LastVisibleIndex; i++)
        {
            if (RangeRowBounds(i) is not { } row) return null;
            if (y <= row.Bottom)
                return new(i, Math.Clamp((y - row.Top) / row.Height, 0, 1));
        }
        return null;
    }

    private void RangeSourceChanged(object? sender, NotifyCollectionChangedEventArgs e)
    {
        if (e.Action != NotifyCollectionChangedAction.Add || e.NewStartingIndex < 0 ||
            e.NewItems is not { Count: > 0 } added)
        {
            Cancel();
            return;
        }

        _rangeAnchor = _rangeAnchor.AfterInsert(e.NewStartingIndex, added.Count);
        _rangeBase = MarqueeRange.AfterInsert(_rangeBase, e.NewStartingIndex, added.Count).ToArray();
        _rangeApplied = null;
    }

    private MarqueeRange[] ReadSelection() =>
        MarqueeRange.Union(_list.SelectedRanges.Select(r => new MarqueeRange(r.FirstIndex, r.LastIndex + 1)));

    private void ApplyRange(MarqueeRange range, bool control)
    {
        var target = control ? MarqueeRange.Union(_rangeBase.Append(range)) :
            range.Length > 0 ? new[] { range } : [];
        var current = ReadSelection();
        foreach (var removed in MarqueeRange.Except(current, target))
            _list.DeselectRange(new ItemIndexRange(removed.Start, (uint)removed.Length));
        foreach (var added in MarqueeRange.Except(target, current))
            _list.SelectRange(new ItemIndexRange(added.Start, (uint)added.Length));
    }

    private void DrawRange(Rect viewport, MarqueeAnchor end)
    {
        var start = _start!.Value;
        // The anchor's container is only needed for drawing while that row is on-screen.
        var anchorY = RangeRowBounds(_rangeAnchor.Row) is { } row
            ? row.Top + _rangeAnchor.Fraction * row.Height
            : _rangeAnchor.Position < end.Position ? viewport.Top : viewport.Bottom;
        var left = Math.Max(viewport.Left, Math.Min(start.X, _cur.X));
        var right = Math.Min(viewport.Right, Math.Max(start.X, _cur.X));
        var clippedAnchor = Math.Clamp(anchorY, viewport.Top, viewport.Bottom);
        var pointerY = Math.Clamp(_cur.Y, viewport.Top, viewport.Bottom);
        Canvas.SetLeft(_rect, left);
        Canvas.SetTop(_rect, Math.Min(clippedAnchor, pointerY));
        // Preserve vertical drags on an exact horizontal pixel, as for row hit-testing.
        _rect.Width = right >= left && left < viewport.Right
            ? Math.Min(Math.Max(1, right - left), viewport.Right - left)
            : 0;
        _rect.Height = Math.Abs(pointerY - clippedAnchor);
    }

    private void UpdateRangeOnRender(object? sender, object e)
    {
        if (_rangeScroll is not { } scroll) return;
        if (!ReferenceEquals(_rangeSource, _list.ItemsSource) ||
            _rangeAnchor.Row >= _list.Items.Count ||
            !ReferenceEquals(_rangeAnchorItem, _list.Items[_rangeAnchor.Row]))
        {
            Cancel();
            return;
        }

        AdvanceRangeScroll(scroll);
        var viewport = RangeViewport();
        var end = viewport.Height > 0 ? PositionAt(_cur.Y, viewport) : null;
        if (end is { } row)
        {
            DrawRange(viewport, row);
            var range = _rect.Width > 0
                ? MarqueeRange.Between(_rangeAnchor.Position, row.Position, _list.Items.Count)
                : default;
            var control = _rangeRelease?.Control ?? CtrlDown();
            if (_rangeApplied != (range, control) || _rangeRelease is not null)
            {
                ApplyRange(range, control);
                _rangeApplied = (range, control);
            }
        }

        if (_rangeRelease?.Observe(scroll.VerticalOffset, end?.Position,
                _rangeScrollTarget is not null || HasPendingRangeWheel) == true)
            Cancel();
    }

    private void ChangeRangeView(ScrollViewer scroll, double offset)
    {
        var target = Math.Clamp(offset, 0, scroll.ScrollableHeight);
        if (Math.Abs(target - scroll.VerticalOffset) < 0.1 || _rangeScrollTarget is not null)
            return;

        _rangeScrollTarget = target;
        _rangeScrollFrames = 0;
        if (!scroll.ChangeView(null, target, null, true))
            _rangeScrollTarget = null;
    }

    private void RangeViewChanged(object? sender, ScrollViewerViewChangedEventArgs e)
    {
        if (sender is not ScrollViewer scroll) return;
        if (_rangeScrollTarget is not null && !_rangeWheel.IsPending)
            _rangeWheelReference = scroll.VerticalOffset;
        ObserveRangeOffset(scroll);
    }

    private void ObserveRangeOffset(ScrollViewer scroll)
    {
        if (_rangeScrollTarget is double target && Math.Abs(target - scroll.VerticalOffset) < 0.5)
            _rangeScrollTarget = null;
        _rangeWheel.Observe(scroll.VerticalOffset);
    }

    private void AdvanceRangeScroll(ScrollViewer scroll)
    {
        ObserveRangeOffset(scroll);
        if (_rangeScrollTarget is not null && ++_rangeScrollFrames >= MarqueeRelease.MaxFrames)
            _rangeScrollTarget = null;
        _queuedRangeWheel += _rangeWheel.AdvanceFrame() ?? 0;
        if (_rangeScrollTarget is null && _queuedRangeWheel != 0)
        {
            var offset = _queuedRangeWheel;
            _queuedRangeWheel = 0;
            ChangeRangeView(scroll, scroll.VerticalOffset + offset);
        }
        _rangeWheelReference = scroll.VerticalOffset;
    }

    private void ScrollRangeWheel(ScrollViewer scroll, int delta, PointerRoutedEventArgs e)
    {
        if (_rangeRelease is not null || delta == 0) return;

        var offset = -delta * 0.8;
        if (!e.Handled)
        {
            e.Handled = true;
            _rangeWheel.Cancel();
            _queuedRangeWheel += offset;
        }
        else if (e.KeyModifiers.HasFlag(Windows.System.VirtualKeyModifiers.Shift))
        {
            // A handled Shift+wheel may have scrolled vertically already. Wait for the
            // native offset before applying the fallback, and pause edge scrolling meanwhile.
            _rangeWheel.Queue(_rangeWheelReference, scroll.VerticalOffset, offset);
            _rangeWheelReference = scroll.VerticalOffset;
        }
    }

    private void ReleaseRange(PointerRoutedEventArgs e)
    {
        if (_rangeRelease is not null) return;
        if (!_active)
        {
            Cancel();
            return;
        }

        var point = e.GetCurrentPoint(_canvas);
        if (point.Properties.IsLeftButtonPressed) return;
        _cur = point.Position;
        _rangeRelease = new MarqueeRelease(CtrlDown());
        _rangeApplied = null;
        _timer?.Stop();
        e.Handled = true;
        ReleaseRangeCapture();
    }

    private void OnCaptureLost(object sender, PointerRoutedEventArgs e)
    {
        if (_rangePointer is not null && e.Pointer.PointerId == _pointerId &&
            ReferenceEquals(e.OriginalSource, _list))
            Cancel();
    }

    private void ReleaseRangeCapture()
    {
        var pointer = _rangePointer;
        _rangePointer = null; // ReleasePointerCapture can raise PointerCaptureLost synchronously.
        if (pointer is not null) _list.ReleasePointerCapture(pointer);
    }

    public void Cancel()
    {
        if (!_useRowRange) return;
        if (_active) CompositionTarget.Rendering -= UpdateRangeOnRender;
        if (_rangeScroll is not null) _rangeScroll.ViewChanged -= RangeViewChanged;
        if (_rangeSource is not null) _rangeSource.CollectionChanged -= RangeSourceChanged;
        _active = false;
        _start = null;
        _timer?.Stop();
        _rect.Visibility = Visibility.Collapsed;
        _rect.Width = 0;
        _rect.Height = 0;
        _rangeRelease = null;
        _rangeSource = null;
        _rangePanel = null;
        _rangeViewport = null;
        _rangeScroll = null;
        _rangeAnchorItem = null;
        _rangeBase = [];
        _rangeScrollTarget = null;
        _rangeApplied = null;
        _rangeWheel.Cancel();
        _queuedRangeWheel = 0;
        ReleaseRangeCapture();
    }
}
