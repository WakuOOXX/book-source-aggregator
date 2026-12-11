using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace NovelDownloader.Services;

/// <summary>
/// 修复版旁注查看弹窗 (v1.45.0)。
///
/// AI 裁决依据与被拒原因**只在 .notes.json 里**(报告 issues 没有), 用户要看
/// "AI 选了什么 / 哪几处未采纳", 只能读旁注。沿用 ConfirmDialog 的口径:
/// XamlRoot 优先取主窗口 Content (页面切换中 page 自己的 XamlRoot 可能还是 null)。
/// </summary>
public static class NotesDialog
{
    /// <summary>显示一份旁注 (core.repair._write_notes 的 payload)。</summary>
    public static async Task ShowAsync(string bookName, JsonElement notes, XamlRoot? fallbackRoot = null)
    {
        var root = App.Window?.Content is FrameworkElement fe ? fe.XamlRoot : fallbackRoot;
        if (root is null)
        {
            return;
        }

        var dialog = new ContentDialog
        {
            XamlRoot = root,
            Title = $"修复旁注 · {bookName}",
            Content = BuildBody(notes),
            CloseButtonText = "关闭",
            DefaultButton = ContentDialogButton.Close,
        };

        // v1.45.0 视觉: 圆角 + 亚克力背景 (ContentDialog 入场动画系统自带, 不自写)。
        dialog.CornerRadius = new CornerRadius(8);
        if (Application.Current?.Resources.TryGetValue("DialogAcrylicBrush", out var brush) == true
            && brush is Brush b)
        {
            dialog.Background = b;
        }

        await dialog.ShowAsync();
    }

    private static UIElement BuildBody(JsonElement notes)
    {
        var panel = new StackPanel { Spacing = 10, MinWidth = 420, MaxWidth = 640 };

        panel.Children.Add(BuildSummary(notes));

        var warnings = ReadList(notes, "warnings");
        if (warnings.Count > 0)
        {
            panel.Children.Add(SectionTitle("注意"));
            foreach (var w in warnings.Take(8))
            {
                panel.Children.Add(Line(Text(w), isWarn: true));
            }
        }

        var rows = ReadList(notes, "notes");
        if (rows.Count == 0)
        {
            panel.Children.Add(Line("这一版没有逐处记录。", isWarn: false));
            return panel;
        }

        panel.Children.Add(SectionTitle($"逐处记录 ({rows.Count})"));
        var scroll = new ScrollViewer
        {
            MaxHeight = 320,
            VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
        };
        var list = new StackPanel { Spacing = 4 };
        foreach (var row in rows)
        {
            if (row.ValueKind == JsonValueKind.Object)
            {
                list.Children.Add(BuildRow(row));
            }
        }

        scroll.Content = list;
        panel.Children.Add(scroll);
        return panel;
    }

    private static UIElement BuildSummary(JsonElement notes)
    {
        var grid = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 16 };
        grid.Children.Add(Stat("已应用", Int(notes, "applied")));
        grid.Children.Add(Stat("未采纳", Int(notes, "rejected")));
        grid.Children.Add(Stat("警告", ReadList(notes, "warnings").Count));

        var box = new StackPanel { Spacing = 6 };
        box.Children.Add(grid);

        var sources = ReadList(notes, "source_versions");
        var skeleton = Str(notes, "skeleton_version");
        if (sources.Count > 0 || skeleton.Length > 0)
        {
            box.Children.Add(Line(
                $"来源 {sources.Count} 个版本"
                + (skeleton.Length > 0 ? $" · 骨架 {skeleton}" : ""),
                isWarn: false));
        }

        return box;
    }

    private static UIElement BuildRow(JsonElement row)
    {
        var stack = new StackPanel { Spacing = 2 };

        var ch = Str(row, "ch");
        var action = Str(row, "action");
        var source = Str(row, "source");
        var note = Str(row, "note");

        var head = new TextBlock
        {
            Text = $"{ch} · {source} · {action}",
            FontSize = 12,
            TextWrapping = TextWrapping.Wrap,
            Opacity = 0.75,
        };
        stack.Children.Add(head);

        if (note.Length > 0)
        {
            // 未采纳的裁决要一眼看出 (红色), 其余正常色。
            stack.Children.Add(Line(note, isWarn: note.StartsWith("未采纳", StringComparison.Ordinal)));
        }

        return stack;
    }

    private static UIElement Stat(string label, int value)
    {
        var stack = new StackPanel { Spacing = 2 };
        stack.Children.Add(new TextBlock
        {
            Text = value.ToString(),
            FontSize = 20,
            FontWeight = Microsoft.UI.Text.FontWeights.SemiBold,
        });
        stack.Children.Add(new TextBlock { Text = label, FontSize = 12, Opacity = 0.7 });
        return stack;
    }

    private static UIElement SectionTitle(string text)
        => new TextBlock
        {
            Text = text,
            FontSize = 13,
            FontWeight = Microsoft.UI.Text.FontWeights.SemiBold,
            Margin = new Thickness(0, 6, 0, 0),
        };

    private static UIElement Line(string text, bool isWarn)
    {
        var block = new TextBlock
        {
            Text = text,
            FontSize = 12,
            TextWrapping = TextWrapping.Wrap,
        };

        if (isWarn && Application.Current?.Resources.TryGetValue("DangerBrush", out var brush) == true
            && brush is Brush b)
        {
            block.Foreground = b;
        }

        return block;
    }

    private static string Str(JsonElement obj, string key)
        => obj.ValueKind == JsonValueKind.Object
           && obj.TryGetProperty(key, out var el)
           && el.ValueKind == JsonValueKind.String
            ? (el.GetString() ?? "")
            : "";

    private static int Int(JsonElement obj, string key)
        => obj.ValueKind == JsonValueKind.Object
           && obj.TryGetProperty(key, out var el)
           && el.ValueKind == JsonValueKind.Number
            ? el.GetInt32()
            : 0;

    /// <summary>读数组 (字符串或对象元素都保留, 对象转 JSON 文本)。</summary>
    private static List<JsonElement> ReadList(JsonElement obj, string key)
    {
        var list = new List<JsonElement>();
        if (obj.ValueKind == JsonValueKind.Object
            && obj.TryGetProperty(key, out var el)
            && el.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in el.EnumerateArray())
            {
                list.Add(item.Clone());
            }
        }

        return list;
    }

    /// <summary>数组元素转可读文本 (字符串原样, 对象取其文本表示)。</summary>
    private static string Text(JsonElement el)
        => el.ValueKind == JsonValueKind.String ? (el.GetString() ?? "") : el.ToString();
}
