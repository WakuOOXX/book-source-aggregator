using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Xml.Linq;

namespace NovelDownloader.Tests;

/// <summary>
/// 设计令牌守卫 (Themes/Colors.xaml)。
///
/// 这两条断言防的是同一类回归: 令牌表里出现「只在某个主题下成立」的写法。
///   - Light 与 Default 两套必须逐键等值 —— Default 是 RequestedTheme=Default 时实际生效的那套,
///     两边漂移就意味着「跟随系统」的用户看到的颜色和手动选浅色的用户不一样。
///   - 画刷段只准引用 ThemeColor, 不准写死 ARGB —— 写死的画刷不随主题重建,
///     深色主题下就会出现黑字压黑底 (BlockedToForegroundConverter 曾犯过同样的错)。
/// </summary>
public class DesignTokenGuardTests
{
    private static readonly XNamespace P = XNamespace.Get("http://schemas.microsoft.com/winfx/2006/xaml/presentation");
    private static readonly XNamespace X = XNamespace.Get("http://schemas.microsoft.com/winfx/2006/xaml");

    private static readonly Lazy<XDocument> ColorsDoc = new(() => XDocument.Load(LocateColorsXaml()));

    [Fact]
    public void ColorsXaml_LightAndDefaultDictionaries_HaveSameKeysAndValues()
    {
        var themes = ThemeDictionaries();
        var light = EntryMap(themes["Light"]);
        var def = EntryMap(themes["Default"]);

        var missing = light.Keys.Where(k => !def.ContainsKey(k)).OrderBy(k => k, StringComparer.Ordinal).ToList();
        var extra = def.Keys.Where(k => !light.ContainsKey(k)).OrderBy(k => k, StringComparer.Ordinal).ToList();
        var drifted = light.Keys
            .Where(k => def.ContainsKey(k) && def[k] != light[k])
            .OrderBy(k => k, StringComparer.Ordinal)
            .Select(k => $"{k}: Light={light[k]} / Default={def[k]}")
            .ToList();

        Assert.True(missing.Count == 0, $"Default 缺键: {string.Join(", ", missing)}");
        Assert.True(extra.Count == 0, $"Default 多出的键: {string.Join(", ", extra)}");
        Assert.True(drifted.Count == 0, $"Light 与 Default 取值不一致:\n{string.Join("\n", drifted)}");
    }

    [Fact]
    public void ColorsXaml_Brushes_ReferenceThemeColorsInsteadOfLiteralArgb()
    {
        var offenders = ColorsDoc.Value.Root!
            .Elements(P + "SolidColorBrush")
            .Where(b => !(((string?)b.Attribute("Color")) ?? "").Contains("ThemeResource", StringComparison.Ordinal))
            .Select(b => $"{(string?)b.Attribute(X + "Key")} = {(string?)b.Attribute("Color")}")
            .ToList();

        Assert.True(offenders.Count == 0,
            $"画刷必须 Color={{ThemeResource XxxColor}}, 不许写死色值: {string.Join(", ", offenders)}");
    }

    [Fact]
    public void ColorsXaml_DefaultDictionary_MatchesLightAsText()
    {
        // 结构守卫的兜底: 两套字典整体签名一致 (键序也一致), 改动时一眼能看出漏了哪一边。
        var themes = ThemeDictionaries();
        Assert.Equal(Signature(themes["Light"]), Signature(themes["Default"]));
    }

    // ------------------------------------------------- v1.45.0 视觉守卫 --

    [Theory]
    [InlineData("Run")]
    [InlineData("Done")]
    [InlineData("Fail")]
    [InlineData("Pause")]
    [InlineData("Idle")]
    public void ColorsXaml_PillTokens_ExistInAllThreeDictionaries(string state)
    {
        // 药丸靠"底色 + 前景"成对区分状态; 缺任何一套主题都会让某个主题下
        // 药丸回落成灰块 (转换器有兜底, 但视觉语义就丢了)。
        var themes = ThemeDictionaries();
        foreach (var theme in new[] { "Light", "Dark", "Default" })
        {
            var map = EntryMap(themes[theme]);
            Assert.True(map.ContainsKey($"Color:Pill{state}BgColor"), $"{theme} 缺 Pill{state}BgColor");
            Assert.True(map.ContainsKey($"Color:Pill{state}FgColor"), $"{theme} 缺 Pill{state}FgColor");
        }
    }

    [Fact]
    public void ColorsXaml_DialogAcrylic_ExistsInAllThreeDictionaries()
    {
        var themes = ThemeDictionaries();
        foreach (var theme in new[] { "Light", "Dark", "Default" })
        {
            Assert.True(EntryMap(themes[theme]).ContainsKey("AcrylicBrush:DialogAcrylicBrush"),
                $"{theme} 缺 DialogAcrylicBrush");
        }
    }

    [Fact]
    public void MainWindowXaml_NavPaneAndTitleBarUseAcrylicNotOpaque()
    {
        // v1.45.0: 导航窗格/标题栏原用不透明 ChromeBackgroundBrush, 把窗口的
        // Mica 材质挡掉了。这条守卫防有人为了"性能"把它改回纯色。
        var xaml = File.ReadAllText(LocateXaml("MainWindow.xaml"));

        Assert.Contains("PaneAcrylicBrush", xaml, StringComparison.Ordinal);
        Assert.DoesNotContain("Background=\"{ThemeResource ChromeBackgroundBrush}\"",
            xaml, StringComparison.Ordinal);
    }

    private static string LocateXaml(string fileName)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir is not null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "src", "NovelDownloader", fileName);
            if (File.Exists(candidate))
            {
                return candidate;
            }
        }

        throw new FileNotFoundException($"未能从 {AppContext.BaseDirectory} 向上找到 src/NovelDownloader/{fileName}");
    }

    private static Dictionary<string, XElement> ThemeDictionaries()
    {
        var block = ColorsDoc.Value.Root!.Element(P + "ResourceDictionary.ThemeDictionaries")
                  ?? throw new InvalidDataException("Colors.xaml 里没有 ThemeDictionaries 段");

        return block.Elements(P + "ResourceDictionary")
            .ToDictionary(e => (string?)e.Attribute(X + "Key") ?? "", e => e);
    }

    /// <summary>元素签名: 每个条目的「类型 + 键 + 属性 + 文本」拼成的可比字符串。</summary>
    private static string Signature(XElement dictionary)
        => string.Join("|", EntryMap(dictionary).Select(kv => $"{kv.Key}={kv.Value}"));

    private static SortedDictionary<string, string> EntryMap(XElement dictionary)
    {
        var map = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var entry in dictionary.Elements())
        {
            var key = (string?)entry.Attribute(X + "Key") ?? "";
            var attrs = string.Join(",", entry.Attributes()
                .Where(a => a.Name != X + "Key")
                .Select(a => $"{a.Name.LocalName}={a.Value.Trim()}")
                .OrderBy(v => v, StringComparer.Ordinal));
            map[$"{entry.Name.LocalName}:{key}"] = $"{attrs};{entry.Value.Trim()}";
        }

        return map;
    }

    private static string LocateColorsXaml()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir is not null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "src", "NovelDownloader", "Themes", "Colors.xaml");
            if (File.Exists(candidate))
            {
                return candidate;
            }
        }

        throw new FileNotFoundException($"未能从 {AppContext.BaseDirectory} 向上找到 src/NovelDownloader/Themes/Colors.xaml");
    }
}
