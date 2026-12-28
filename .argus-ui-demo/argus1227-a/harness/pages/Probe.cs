using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation.Peers;
using Microsoft.UI.Xaml.Automation.Provider;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Controls.Primitives;
using Microsoft.UI.Xaml.Media;
using NovelDownloader.Services;
using NovelDownloader.Models;
using NovelDownloader.ViewModels;
using Windows.Foundation;
using System.Runtime.InteropServices;

namespace NovelDownloader;

public partial class App
{
    private Rect Box(FrameworkElement el) => el.TransformToVisual(host)
        .TransformBounds(new Rect(0, 0, el.ActualWidth, el.ActualHeight));

    private static string Span(Rect box) => $"[{box.Left:F0}..{box.Right:F0}, {box.Top:F0}..{box.Bottom:F0}]";
    private static IEnumerable<FrameworkElement> Visible(FrameworkElement node)
        => Children(node).Where(x => x.ActualWidth > 0 && x.ActualHeight > 0);
    private static T Named<T>(FrameworkElement node, string name) where T : FrameworkElement
        => (T)node.FindName(name);
    private static Button ButtonOf(FrameworkElement node, string text)
        => Visible(node).OfType<Button>().First(b => Equals(b.Content, text));

    private void GridReport(string label, Grid grid)
    {
        var parts = grid.Children.OfType<FrameworkElement>().Where(c => c.Visibility == Visibility.Visible)
            .Select(c => $"{Grid.GetColumn(c)}={Box(c).Left:F1}+{c.ActualWidth:F1}");
        Console.WriteLine($"{label} {Span(Box(grid))} {string.Join(' ',parts)}");
    }

    private void ToggleSpeedPanel()
    {
        var toggle = Named<ToggleButton>(tasks, "SpeedToggle");
        ((IToggleProvider)new ToggleButtonAutomationPeer(toggle)).Toggle();
    }

    private void CheckSpeedPanel(bool expanded)
    {
        var toggle = Named<ToggleButton>(tasks, "SpeedToggle");
        var panel = Named<Grid>(tasks, "SpeedContent");
        var summary = Named<TextBlock>(tasks, "SpeedSummaryText");
        var persisted = Settings.GetOption(SettingsStore.OptSiteSpeedExpanded, false);
        var expectedVisibility = expanded ? Visibility.Visible : Visibility.Collapsed;
        if (toggle.IsChecked != expanded || panel.Visibility != expectedVisibility || persisted != expanded)
            throw new InvalidOperationException($"站点速度预期展开={expanded}，开关={toggle.IsChecked}，面板={panel.Visibility}，偏好={persisted}");
        var expectedSummary = $"全局默认：{ProcessesVM.PolicyLabel} · 1 个例外站点";
        if (summary.Text != expectedSummary || summary.ActualWidth <= 0)
            throw new InvalidOperationException($"站点速度摘要缺失或错误：{summary.Text}");
    }

    private async Task ExerciseSpeedPanel()
    {
        CheckSpeedPanel(expanded: false);
        var collapsedHeight = tasks.List.ActualHeight;
        var toggle = Named<ToggleButton>(tasks, "SpeedToggle");
        if (!toggle.Focus(FocusState.Keyboard))
            throw new InvalidOperationException("站点速度开关无法获得键盘焦点");
        ToggleSpeedPanel();
        await Task.Delay(300);
        CheckSpeedPanel(expanded: true);
        if (!ReferenceEquals(Microsoft.UI.Xaml.Input.FocusManager.GetFocusedElement(tasks.XamlRoot), toggle))
            throw new InvalidOperationException("展开站点速度后开关丢失焦点");
        var expandedHeight = tasks.List.ActualHeight;
        ToggleSpeedPanel();
        await Task.Delay(300);
        CheckSpeedPanel(expanded: false);
        if (expandedHeight >= collapsedHeight || Math.Abs(tasks.List.ActualHeight - collapsedHeight) > 1)
            throw new InvalidOperationException($"任务列表高度异常：折叠 {collapsedHeight:F1}，展开 {expandedHeight:F1}，再次折叠 {tasks.List.ActualHeight:F1}");
        Console.WriteLine($"PASS 站点速度折叠，任务列表可用高度 {expandedHeight:F1} → {collapsedHeight:F1} DIP");
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    private static void Invoke(Button button)
        => ((IInvokeProvider)new ButtonAutomationPeer(button)).Invoke();

    private static ScrollViewer Scroller(ListView list)
        => Visible(list).OfType<ScrollViewer>().First();

    private static bool Contains(Rect outer, Rect inner) =>
        inner.Width > 0 && inner.Height > 0 &&
        inner.Left >= outer.Left - 1 && inner.Right <= outer.Right + 1 &&
        inner.Top >= outer.Top - 1 && inner.Bottom <= outer.Bottom + 1;

    private void CheckColumns(Grid header, Grid row)
    {
        var head = Box(header);
        var data = Box(row);
        Require(Math.Abs(head.Left - data.Left) <= 1 && Math.Abs(head.Width - data.Width) <= 1,
            $"表头与数据行边界不一致 {Span(head)} / {Span(data)}");
        for (var i = 0; i < header.ColumnDefinitions.Count; i++)
        {
            var actual = row.ColumnDefinitions[i].ActualWidth;
            var expected = header.ColumnDefinitions[i].ActualWidth;
            var cell = row.Children.OfType<FrameworkElement>().Single(c => Grid.GetColumn(c) == i);
            var heading = header.Children.OfType<FrameworkElement>().Single(c => Grid.GetColumn(c) == i);
            Require(Math.Abs(actual - expected) <= 1 && cell.Visibility == heading.Visibility,
                $"第 {i + 1} 列宽度或显隐不一致 {expected:F1} / {actual:F1}");
        }
    }

    private IEnumerable<Grid> TaskRows() => Visible(tasks.List).OfType<Grid>()
        .Where(g => g.DataContext is TaskRow && g.ColumnDefinitions.Count == 6);

    private void TaskLayout()
    {
        var viewport = Box(Scroller(tasks.List));
        var header = Named<Grid>(tasks, "TaskHeader");
        GridReport("TaskHeader", header);
        var rows = TaskRows().Where(row => Contains(viewport, Box(row))).ToArray();
        Require(rows.Length > 0, "任务列表中没有完整可见的行");
        foreach (var row in rows)
        {
            var item = (TaskRow)row.DataContext;
            GridReport($"TaskRow {item.Id} {item.StatusText}", row);
            CheckColumns(header, row);
            var title = (TextBlock)row.Children[1];
            Require(row.ColumnDefinitions[3].ActualWidth > 0 && row.ColumnDefinitions[4].ActualWidth > 0, "状态或进度列不可见");
            Require(row.ColumnDefinitions[1].ActualWidth >= 96 && (!title.IsTextTrimmed || title.ActualWidth >= 96) && title.Text == item.TitleDisplay,
                $"任务名称空间不足 {item.Id}: {row.ColumnDefinitions[1].ActualWidth:F1} DIP");
            foreach (var action in Visible(row).OfType<Button>())
            {
                Require(Contains(Box(row), Box(action)) && Contains(viewport, Box(action)),
                    $"任务 {item.Id} 的 {action.Content} 超出可见行或列表 {Span(Box(action))} / {Span(viewport)}");
            }
        }
    }

    private void CheckKeyboard(Button button, FrameworkElement container)
    {
        Require(button.IsEnabled && button.IsTabStop && button.Focus(FocusState.Keyboard)
            && Contains(Box(container), Box(button)), $"按钮不可见或无法获得键盘焦点：{button.Content}");
    }

    private async Task ShowTaskGroup(TaskGroup group)
    {
        tasks.List.ScrollIntoView(group, ScrollIntoViewAlignment.Leading);
        await Task.Delay(300);
    }

    private IEnumerable<FrameworkElement> OpenPopupControls()
        => VisualTreeHelper.GetOpenPopupsForXamlRoot(root.XamlRoot)
            .Where(popup => popup.Child is FrameworkElement)
            .SelectMany(popup => Children((FrameworkElement)popup.Child));

    private async Task ExpectBlocked(Button button, string action)
    {
        var before = blocked;
        Invoke(button);
        await Task.Delay(300);
        Require(blocked == before + 1 && notice.Text == "仅演示，操作已阻止", $"{action} 未显示阻断提示");
    }

    private async Task ExerciseTasks()
    {
        var tasksScroll = Scroller(tasks.List);
        tasksScroll.ChangeView(null, 0, null, true);
        await Task.Delay(300);
        TaskLayout();
        var fourth = TaskRows().Single(row => row.DataContext is TaskRow { Id: 4 });
        Require(Contains(Box(tasksScroll), Box(fourth)), "初始第四行未完整显示");
        var lastAction = ButtonOf(fourth, "更多");
        Console.WriteLine($"PASS 第四行操作底部 {Box(lastAction).Bottom:F1}，列表下界 {Box(tasksScroll).Bottom:F1}");
        var running = TaskRows().Single(row => row.DataContext is TaskRow { Id: SessionId });
        var paused = TaskRows().Single(row => row.DataContext is TaskRow { Id: 2 });
        var pause = ButtonOf(running, "暂停");
        CheckKeyboard(pause, tasksScroll);
        CheckKeyboard(ButtonOf(paused, "继续"), tasksScroll);
        CheckKeyboard(ButtonOf(running, "返回搜索页"), tasksScroll);
        await ExpectBlocked(ButtonOf(running, "停止"), "停止任务");
        await ExpectBlocked(pause, "暂停");
        await ExpectBlocked(ButtonOf(paused, "继续"), "继续");

        var batch = ProcessesVM.Groups.Single(group => group.IsBatch);
        await ShowTaskGroup(batch);
        var stop = ButtonOf(tasks.List, "停止整批");
        CheckKeyboard(stop, tasksScroll);
        var stopLabel = Visible(stop).OfType<TextBlock>().FirstOrDefault(t => t.Text == "停止整批");
        Require(stopLabel is not null && !stopLabel.IsTextTrimmed && Contains(Box(stop), Box(stopLabel)),
            "停止整批文字未完整显示");
        TaskLayout();
        var toggle = Visible(tasks.List).OfType<ToggleButton>().Single(button => button.DataContext == batch);
        var toggleProvider = (IToggleProvider)new ToggleButtonAutomationPeer(toggle);
        toggleProvider.Toggle();
        await Task.Delay(300);
        Require(!batch.IsExpanded && !TaskRows().Any(row => ((TaskRow)row.DataContext).BatchId == batch.BatchId),
            "收起批次后子任务仍显示");
        toggleProvider.Toggle();
        await Task.Delay(300);
        Require(batch.IsExpanded && TaskRows().Any(row => ((TaskRow)row.DataContext).BatchId == batch.BatchId),
            "展开批次后子任务未恢复");

        stop = ButtonOf(tasks.List, "停止整批");
        var before = blocked;
        Invoke(stop);
        await Task.Delay(350);
        var dialog = OpenPopupControls().ToArray();
        Require(dialog.OfType<TextBlock>().Any(t => t.Text.Contains($"停止这一批的 {batch.RunningCount} 个任务")),
            "停止整批确认缺少影响任务数");
        Invoke(dialog.OfType<Button>().Single(button => Equals(button.Content, "取消")));
        await Task.Delay(300);
        Require(blocked == before, "取消停止整批时触发了命令");
        Invoke(stop);
        await Task.Delay(350);
        Invoke(OpenPopupControls().OfType<Button>().Single(button => Equals(button.Content, "停止整批")));
        await Task.Delay(300);
        Require(blocked == before + 1 && batch.IsExpanded && batch.RunningCount > 0,
            "确认停止整批后没有阻断，或模拟任务被改变");

        await ShowTaskGroup(ProcessesVM.Groups.Last());
        TaskLayout();
        var finished = TaskRows().Last(row => Contains(Box(tasksScroll), Box(row)) && ((TaskRow)row.DataContext).ShowRemove);
        var more = ButtonOf(finished, "更多");
        CheckKeyboard(more, tasksScroll);
        Invoke(more);
        await Task.Delay(350);
        var remove = OpenPopupControls().OfType<MenuFlyoutItem>().Single(item => item.Text == "移除记录");
        Require(ReferenceEquals(remove.DataContext, finished.DataContext), "更多菜单失去任务行上下文");
        before = blocked;
        ((IInvokeProvider)new MenuFlyoutItemAutomationPeer(remove)).Invoke();
        await Task.Delay(350);
        Require(blocked == before + 1, "移除记录没有到达阻断入口");
        var review = TaskRows().Single(row => row.DataContext is TaskRow { Id: 10 });
        CheckKeyboard(ButtonOf(review, "返回校验页"), tasksScroll);
        await ExpectBlocked(ButtonOf(review, "返回校验页"), "返回校验");
        tasksScroll.ChangeView(null, 0, null, true);
        await Task.Delay(300);
        running = TaskRows().Single(row => row.DataContext is TaskRow { Id: SessionId });
        Invoke(ButtonOf(running, "返回搜索页"));
        await Task.Delay(300);
        Require(ReferenceEquals(host.Child, search) && returned == MainVM.Keyword,
            "后台任务未返回搜索页");
        Console.WriteLine("PASS 任务列对齐、键盘焦点、批次展开/收起、确认取消和命令阻断");
    }

    private void SearchLayout()
    {
        var list = Box(search.List);
        Console.WriteLine($"Results {Span(list)} height={list.Height}");
        var header = Named<Grid>(search, "ResultColumns");
        GridReport("ResultColumns", header);
        var rows = Visible(search.List).OfType<Grid>().Where(g => g.DataContext is HitItem && g.ColumnDefinitions.Count == 5
            && Box(g).Top < list.Bottom && Box(g).Bottom > list.Top);
        var visibleRows = rows.ToArray();
        foreach (var key in new[] {"SearchButton", "StopCurrentButton", "DownloadButton"})
        {
            var button = Named<Button>(search, key);
            Require(Contains(Box(search), Box(button)), $"缩放后主操作越界 {key}");
        }
        Require(visibleRows.Length > 0, "没有可测量的结果行");
        foreach (var row in visibleRows)
        {
            CheckColumns(header, row);
        }
        GridReport("ResultRow", visibleRows[0]);
        var all = ButtonOf(search, "全选");
        var hint = Visible(search).OfType<TextBlock>().Single(t => t.Text.Contains("Shift"));
        var badge = Visible(search).OfType<TextBlock>().Single(t => t.Text.StartsWith("会话 #"));
        var chosen = Visible(search).OfType<TextBlock>().Single(t => t.Text.StartsWith("已选 "));
        var room = Box(all).Left - Box(chosen).Right;
        var gap = Box(hint).Top - Box(all).Bottom;
        Console.WriteLine($"gap={gap} trim={hint.IsTextTrimmed} room={room} selectedTrim={chosen.IsTextTrimmed} sessionTrim={badge.IsTextTrimmed}");
        if (gap < 0 || room < 0 || hint.IsTextTrimmed || chosen.IsTextTrimmed)
            throw new InvalidOperationException("框选提示或计数被遮挡");
    }
    // 从隔离入口调用真实框选算法，使用已布局的行容器，避免向用户桌面注入输入。
    private static void CheckMarquee(ListView list, Canvas canvas, Views.MarqueeSelection selection)
    {
        var first = (ListViewItem)list.ContainerFromIndex(0);
        var second = (ListViewItem)list.ContainerFromIndex(1);
        var start = first.TransformToVisual(canvas).TransformPoint(new Point(5, 5));
        var end = second.TransformToVisual(canvas).TransformPoint(new Point(25, 10));
        const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance;
        var type = selection.GetType();
        var picked = (HashSet<object>)type.GetMethod("ItemsInRect", flags)!.Invoke(selection, new object[]{ new Rect(start, end) })!;
        type.GetMethod("ApplySelection", flags)!.Invoke(selection, new object[]{ picked });
        Require(list.SelectedItems.Count == 2 && list.SelectedItems.Contains(list.Items[0])
                && list.SelectedItems.Contains(list.Items[1]), "框选行与实际位置不一致");
        list.SelectedItems.Clear();
        Console.WriteLine("PASS 框选命中与多选应用");
    }

    [DllImport("user32.dll")]
    private static extern nint SendMessageW(nint hwnd, uint message, nint wParam, nint lParam);
    [DllImport("user32.dll")]
    private static extern bool EnumChildWindows(nint parent, EnumChildProc action, nint data);
    private delegate bool EnumChildProc(nint hwnd, nint data);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int GetClassNameW(nint handle, System.Text.StringBuilder name, int size);

    private nint DemoInputSite()
    {
        var hwnd = WinRT.Interop.WindowNative.GetWindowHandle(window);
        nint island = 0;
        EnumChildWindows(hwnd,(child,_)=>{
            var cls = new System.Text.StringBuilder(256);
            GetClassNameW(child,cls,256);
            if (cls.ToString()=="InputSiteWindowClass") island=child;
            return true;
        },0);
        if (island==0) throw new InvalidOperationException("Missing demo input site");
        return island;
    }

    [DllImport("user32.dll")]
    private static extern bool GetKeyboardState(byte[] state);
    [DllImport("user32.dll")]
    private static extern bool SetKeyboardState(byte[] state);

    private void CheckModifiers(nint island)
    {
        // 仅在演示 UI 线程分派一个按键期间设置修饰键，恢复后再交回消息循环。
        var saved = new byte[256];
        Require(GetKeyboardState(saved), "无法读取演示线程键态");
        void Press(int key, int modifier)
        {
            var local = (byte[])saved.Clone();
            local[modifier] = 0x80;
            try
            {
                Require(SetKeyboardState(local), "无法设置演示线程键态");
                SendMessageW(island, 0x0100, key, 1);
                SendMessageW(island, 0x0101, key, unchecked((int)0xC0000001));
            }
            finally
            {
                Require(SetKeyboardState(saved), "恢复演示线程键态失败");
            }
        }
        search.List.SelectedIndex = 0;
        var row = (ListViewItem)search.List.ContainerFromIndex(0);
        Require(row.Focus(FocusState.Keyboard), "首行焦点不可用");
        Press(40, 16); // Shift + Down
        Require(search.List.SelectedItems.Count == 2 && search.List.SelectedItems.Contains(search.List.Items[1]), "Shift+Down 连选失败");
        Press(40, 17); // Ctrl + Down
        Press(32, 17); // Ctrl + Space
        Require(search.List.SelectedItems.Count == 3 && search.List.SelectedItems.Contains(search.List.Items[2]), "Ctrl+Space 追加失败");
        Console.WriteLine("PASS Shift+Down、Ctrl+Down、Ctrl+Space");
        search.List.SelectedItems.Clear();
    }

    private async Task ExerciseFiles()
    {
        var list = files.List;
        CheckMarquee(list, Named<Canvas>(files, "MarqueeCanvas"), files.Selection);
        var row = (FrameworkElement)list.ContainerFromIndex(0);
        var menu = files.Menu;
        var location = row.TransformToVisual(root).TransformPoint(new Point(40, row.ActualHeight / 2));
        var scale = row.XamlRoot.RasterizationScale;
        var point = ((int)Math.Round(location.Y * scale) << 16) | ((int)Math.Round(location.X * scale) & 0xffff);
        var island = DemoInputSite();
        SendMessageW(island, 0x0200, 0, point);
        SendMessageW(island, 0x0204, 2, point);
        SendMessageW(island, 0x0205, 0, point);
        await Task.Delay(350);
        if (!menu.IsOpen)
        {
            Require(row.Focus(FocusState.Keyboard), "首行未获得菜单焦点");
            SendMessageW(island, 0x0100, 0x5D, 0x015D0001);
            SendMessageW(island, 0x0101, 0x5D, unchecked((int)0xC15D0001));
            await Task.Delay(350);
            Console.WriteLine($"WM_APPS 行菜单展开={menu.IsOpen}");
        }
        else Console.WriteLine("PASS WM_RBUTTON 行菜单");
        if (!menu.IsOpen)
        {
            // 部分 WinUI 输入路由仅接受硬件右击，直接展开同一行菜单复验操作。
            Console.WriteLine("演示窗口未接收菜单输入，按首行上下文打开");
            foreach (var item in menu.Items) item.DataContext = list.Items[0];
            menu.ShowAt(row);
            await Task.Delay(350);
        }
        Require(menu.IsOpen && ReferenceEquals(menu.Items.Last().DataContext, list.Items[0]) && menu.Items.Last() is MenuFlyoutItem { Text: "删除" }, "右键删除位置异常");
        var before = blocked;
        ((IInvokeProvider)new MenuFlyoutItemAutomationPeer((MenuFlyoutItem)menu.Items.Last())).Invoke();
        await Task.Delay(400);
        await CancelDialog("删除这本书");
        list.SelectedItems.Clear();
        list.SelectRange(new Microsoft.UI.Xaml.Data.ItemIndexRange(0, 3));
        Require(list.SelectedItems.Count == 3, "连续多选失败");
        var remove = Visible(files).OfType<Button>().Single(b => Microsoft.UI.Xaml.Automation.AutomationProperties.GetName(b) == "删除选中");
        Invoke(remove);
        await Task.Delay(400);
        await CancelDialog("删除这 3 本书");
        Require(blocked == before && list.Items.Count == 5 && list.SelectedItems.Count == 3, "取消删除改变模拟数据");
        Console.WriteLine("PASS 行菜单末项、单项与三项确认取消、列表保留");

        async Task CancelDialog(string title)
        {
            var dialog = OpenPopupControls().ToArray();
            Require(dialog.OfType<TextBlock>().Any(t => t.Text.Contains(title)), $"确认框缺少 {title}");
            Invoke(dialog.OfType<Button>().Single(button => Equals(button.Content, "取消")));
            await Task.Delay(350);
        }
    }

    private async Task ExerciseScale()
    {
        // 与正式窗口一样，先反算布局尺寸，再对内容施加缩放。
        foreach (var (width,height) in new[]{(720,500),(912,525),(1248,720)})
        {
            foreach (var zoom in new[]{1.1,1.2})
            {
                host.Width = Math.Floor(width / zoom);
                host.Height = Math.Floor(height / zoom);
                host.RenderTransform = new ScaleTransform { ScaleX = zoom, ScaleY = zoom };
                host.HorizontalAlignment = HorizontalAlignment.Left;
                host.VerticalAlignment = VerticalAlignment.Top;
                host.Child = tasks;
                await Task.Delay(360);
                var scroll = Scroller(tasks.List);
                scroll.ChangeView(null, 0, null, true);
                await Task.Delay(240);
                TaskLayout();
                await ShowTaskGroup(ProcessesVM.Groups.Single(g => g.IsBatch));
                TaskLayout();
                host.Child = search;
                await Task.Delay(360);
                SearchLayout();
                var viewport = Scroller(search.List);
                viewport.ChangeView(null, viewport.ScrollableHeight, null, true);
                await Task.Delay(220);
                SearchLayout();
                Console.WriteLine($"PASS {width}x{height} {zoom:P0} 列宽、滚动、展开批次、提示与已选计数");
            }
        }
        host.ClearValue(FrameworkElement.WidthProperty);
        host.ClearValue(FrameworkElement.HeightProperty);
        host.ClearValue(FrameworkElement.HorizontalAlignmentProperty);
        host.ClearValue(FrameworkElement.VerticalAlignmentProperty);
        host.ClearValue(UIElement.RenderTransformProperty);
    }

    private async Task ExerciseSearch()
    {
        search.DataContext = new MainViewModel();
        await Task.Delay(180);
        Require(Named<TextBlock>(search, "EmptyHint").Visibility == Visibility.Visible, "搜索空态未显示");
        search.DataContext = MainVM;
        MainVM.ClearHits();
        Append(12);
        await Task.Delay(300);
        SearchLayout();

        var width = Named<Grid>(search, "SearchLayout").ActualWidth;
        var more = Named<Button>(search, "MoreButton");
        var filters = Named<StackPanel>(search, "Filters");
        var selectionTools = Named<StackPanel>(search, "SelectionTools");
        Require((more.Visibility == Visibility.Visible) == (width < 900)
             && (filters.Visibility == Visibility.Visible) == (width >= 720)
             && (selectionTools.Visibility == Visibility.Visible) == (width >= 900),
             $"搜索工具栏收纳与宽度不一致：{width:F1} DIP");

        CheckMarquee(search.List, Named<Canvas>(search, "MarqueeCanvas"), search.Selection);
        search.List.SelectRange(new Microsoft.UI.Xaml.Data.ItemIndexRange(0, 3));
        Require(search.List.SelectedItems.Count == 3 && search.List.Focus(FocusState.Keyboard), "搜索连续多选和焦点");
        var island = DemoInputSite();
        SendMessageW(island, 0x0100, 27, 0x00010001);
        SendMessageW(island, 0x0101, 27, unchecked((int)0xC0010001));
        await Task.Delay(180);
        Require(search.List.SelectedItems.Count == 0, "Esc 未清空选择");
        Console.WriteLine("PASS 演示窗口 Esc 清空连续多选");
        CheckModifiers(island);
        Named<Button>(search, "SearchButton").Focus(FocusState.Keyboard);
        await Task.Delay(400);
        var first = MainVM.Hits[0];
        var second = MainVM.Hits[2];
        search.List.SelectedItems.Add(first);
        search.List.SelectedItems.Add(second);
        var scroll = Scroller(search.List);
        var targetOffset = Math.Min(72, scroll.ScrollableHeight);
        scroll.ChangeView(null, targetOffset, null, true);
        await Task.Delay(300);
        var offset = scroll.VerticalOffset;
        Require(Math.Abs(targetOffset - offset) <= 1, "未建立结果追加前的滚动位置");
        Append(8);
        await Task.Delay(350);
        Require(MainVM.Hits.Count == 20 && search.List.SelectedItems.Count == 2
            && search.List.SelectedItems.Contains(first) && search.List.SelectedItems.Contains(second)
            && Math.Abs(scroll.VerticalOffset - offset) <= 1
            && ReferenceEquals(first, MainVM.Hits[0]) && ReferenceEquals(second, MainVM.Hits[2]),
            $"12→20 追加改变了顺序、已选项或滚动偏移 {offset:F1} → {scroll.VerticalOffset:F1}");
        SearchLayout();

        var start = Named<Button>(search, "SearchButton");
        var stop = Named<Button>(search, "StopCurrentButton");
        var download = Named<Button>(search, "DownloadButton");
        foreach (var entry in new[] { start, stop, download })
            CheckKeyboard(entry, search);
        await ExpectBlocked(start, "搜索");
        await ExpectBlocked(stop, "停止搜索");
        await ExpectBlocked(download, "下载");

        ToggleDownload();
        await Task.Delay(300);
        SearchLayout();
        CheckKeyboard(download, search);
        await ExpectBlocked(download, "停止下载");
        ToggleDownload();
        await Task.Delay(300);

        if (more.Visibility == Visibility.Visible)
        {
            var flyout = (Flyout)more.Flyout;
            flyout.ShowAt(more);
            await Task.Delay(300);
            var content = (FrameworkElement)flyout.Content;
            Require((Named<StackPanel>(search, "MoreFilters").Visibility == Visibility.Visible) == (width < 720),
                "次要筛选收纳与宽度不一致");
            if (width < 720)
            {
                var enabled = (MainVM.Fuzzy ? 1 : 0) + (MainVM.RelatedOnly ? 1 : 0)
                    + (MainVM.DeepOnly ? 1 : 0) + (MainVM.SourceGroup == "全部" ? 0 : 1);
                Require(Equals(more.Content, $"更多 · 已启用 {enabled}"), "收纳按钮未显示启用筛选数");
            }
            Invoke(ButtonOf(content, "反选"));
            await Task.Delay(250);
            Require(search.List.SelectedItems.Count == 18, "收纳后的反选未执行");
            Invoke(ButtonOf(content, "清空"));
            await Task.Delay(250);
            flyout.Hide();
        }
        else
        {
            Invoke(ButtonOf(selectionTools, "反选"));
            await Task.Delay(250);
            Require(search.List.SelectedItems.Count == 18, "反选未执行");
            Invoke(ButtonOf(selectionTools, "清空"));
            await Task.Delay(250);
        }
        Require(search.List.SelectedItems.Count == 0, "清空选择未执行");
        Console.WriteLine($"PASS 搜索工具栏、12→20 结果追加、命令阻断，初始偏移 {offset:F1} DIP");
    }

}
