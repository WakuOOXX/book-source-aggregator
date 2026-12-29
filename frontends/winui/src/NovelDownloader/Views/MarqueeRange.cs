using System;
using System.Collections.Generic;
using System.Linq;

namespace NovelDownloader.Views;

/// <summary>A half-open interval of logical rows, independent of realized containers.</summary>
internal readonly record struct MarqueeRange(int Start, int End)
{
    public int Length => End - Start;

    public static MarqueeRange Between(double anchor, double end, int count)
    {
        var first = Math.Clamp(Math.Min(anchor, end), 0, count);
        var last = Math.Clamp(Math.Max(anchor, end), 0, count);
        return last > first
            ? new((int)Math.Floor(first), (int)Math.Ceiling(last))
            : default;
    }

    public static MarqueeRange[] Union(IEnumerable<MarqueeRange> ranges)
    {
        var merged = new List<MarqueeRange>();
        foreach (var range in ranges.Where(r => r.Length > 0).OrderBy(r => r.Start))
        {
            if (merged.Count > 0 && range.Start <= merged[^1].End)
            {
                var previous = merged[^1];
                merged[^1] = new(previous.Start, Math.Max(previous.End, range.End));
            }
            else
            {
                merged.Add(range);
            }
        }
        return merged.ToArray();
    }

    // Both inputs are sorted, nonoverlapping ranges.
    public static IEnumerable<MarqueeRange> Except(
        IReadOnlyList<MarqueeRange> source, IReadOnlyList<MarqueeRange> excluded)
    {
        var index = 0;
        foreach (var range in source)
        {
            var start = range.Start;
            while (index < excluded.Count && excluded[index].Start < range.End)
            {
                var cut = excluded[index];
                if (cut.End > start)
                {
                    if (cut.Start > start)
                        yield return new(start, cut.Start);
                    start = cut.End;
                }
                if (start >= range.End)
                    break;
                index++;
            }
            if (start < range.End)
                yield return new(start, range.End);
        }
    }

    // An inserted row is never part of the Ctrl selection captured at pointer press.
    public static IEnumerable<MarqueeRange> AfterInsert(
        IEnumerable<MarqueeRange> ranges, int index, int count)
    {
        foreach (var range in ranges)
        {
            if (range.Start < index)
                yield return new(range.Start, Math.Min(index, range.End));
            if (range.End > index)
                yield return new(Math.Max(index, range.Start) + count, range.End + count);
        }
    }
}

internal readonly record struct MarqueeAnchor(int Row, double Fraction)
{
    public double Position => Row + Fraction;

    public MarqueeAnchor AfterInsert(int index, int count) =>
        index <= Row ? new(Row + count, Fraction) : this;
}

/// <summary>Allows the last requested scroll and layout to arrive after mouse release.</summary>
internal sealed class MarqueeRelease(bool control)
{
    public const int MaxFrames = 6;
    public bool Control { get; } = control;
    private (double Offset, double End)? _previous;
    private int _frames;

    public bool Observe(double offset, double? end, bool scrollPending)
    {
        var current = end is double position ? (offset, position) : ((double, double)?)null;
        var settled = !scrollPending && current is not null && current == _previous;
        _previous = scrollPending ? null : current;
        return ++_frames >= MaxFrames || settled;
    }
}

/// <summary>Forwards a handled Shift wheel only if native scrolling did not move vertically.</summary>
internal sealed class MarqueeWheel
{
    private int _frames;
    private double _origin;
    private double _offset;
    public bool IsPending => _frames > 0;

    public void Queue(double lastOffset, double currentOffset, double amount)
    {
        if (!IsPending)
        {
            _origin = lastOffset;
            _offset = 0;
        }
        _offset += amount;
        _frames = 2;
        Observe(currentOffset);
    }

    public void Observe(double actualOffset)
    {
        if (IsPending && (Math.Abs(_offset) < 0.1 ||
            (actualOffset - _origin) * Math.Sign(_offset) > 0.1))
            Cancel();
    }

    public double? AdvanceFrame() =>
        IsPending && --_frames == 0 ? _offset : null;

    public void Cancel() => _frames = 0;
}
