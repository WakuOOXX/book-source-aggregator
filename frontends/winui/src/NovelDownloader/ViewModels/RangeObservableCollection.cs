using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Collections.Specialized;
using System.ComponentModel;

namespace NovelDownloader.ViewModels;

/// <summary>
/// 支持批量增删的可观察集合 (v1.45.0 防卡顿基建)。
///
/// 背景: 384 并发搜索时 hit/sprog 每秒数百条, 日志页同样有洪峰。逐条
/// <see cref="ObservableCollection{T}.Add"/> 每次都发一条 CollectionChanged,
/// UI 线程被逐条布局占满 → 界面假死。这里把一批变更压成**一次**通知。
///
/// ★ 通知形状 (R3 硬约束): 整批上屏用**单条 Add 携带多个 NewItems** ——
///   ListView 会按 NewStartingIndex 一次性生成容器, 既省掉逐条通知开销,
///   又**不会 Reset** (Reset 会清空 ListView 的选中项与滚动位置, 用户
///   勾选到一半的下载列表会被清掉)。全表重建另有 ResetRange 显式调用。
///
/// 纯逻辑, 不引用任何 WinUI 类型 → 可脱离 UI 线程单测。
/// </summary>
public sealed class RangeObservableCollection<T> : ObservableCollection<T>
{
    /// <summary>批量追加: 一次 Add 通知携带全部新项 (不清空选中)。</summary>
    public void AddRange(IEnumerable<T> items)
    {
        if (items is null)
        {
            return;
        }

        var added = new List<T>(items);
        if (added.Count == 0)
        {
            return;     // 空批不发通知 (免得 UI 白跑一趟布局)
        }

        CheckReentrancy();
        var start = Items.Count;
        foreach (var item in added)
        {
            Items.Add(item);        // 绕过逐条通知: 直接动底层集合
        }

        RaiseCountAndIndexer();
        OnCollectionChanged(new NotifyCollectionChangedEventArgs(
            NotifyCollectionChangedAction.Add, added, start));
    }

    /// <summary>
    /// 批量移除区间 [index, index+count): 一次 Remove 通知。
    /// 日志/命中按容量裁剪时用 (裁掉最旧的一段, 不能逐条 RemoveAt)。
    /// </summary>
    public void RemoveRange(int index, int count)
    {
        if (count <= 0 || index < 0 || index + count > Items.Count)
        {
            return;
        }

        CheckReentrancy();
        var removed = new List<T>(count);
        for (var i = 0; i < count; i++)
        {
            removed.Add(Items[index + i]);
        }

        for (var i = 0; i < count; i++)
        {
            Items.RemoveAt(index);
        }

        RaiseCountAndIndexer();
        OnCollectionChanged(new NotifyCollectionChangedEventArgs(
            NotifyCollectionChangedAction.Remove, removed, index));
    }

    /// <summary>
    /// 整表替换: 清空后一次性装入新内容, 发 Reset。
    /// 仅用于**本来就该重建**的场景 (sres 相关度重排 / 筛选切换 / tasks.list 整表刷新)。
    /// 绝不可用于流式上屏 —— Reset 会丢掉 ListView 的选中与滚动位置。
    /// </summary>
    public void ResetRange(IEnumerable<T> items)
    {
        CheckReentrancy();
        Items.Clear();
        if (items is not null)
        {
            foreach (var item in items)
            {
                Items.Add(item);
            }
        }

        RaiseCountAndIndexer();
        OnCollectionChanged(new NotifyCollectionChangedEventArgs(
            NotifyCollectionChangedAction.Reset));
    }

    private void RaiseCountAndIndexer()
    {
        OnPropertyChanged(new PropertyChangedEventArgs(nameof(Count)));
        OnPropertyChanged(new PropertyChangedEventArgs("Item[]"));
    }
}
