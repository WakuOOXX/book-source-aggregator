using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;

namespace NovelDownloader.Services;

/// <summary>主题三选: 跟随系统 / 浅色 / 深色。纯逻辑层枚举 (不依赖 WinUI 类型, 可单测)。</summary>
public enum ThemeMode
{
    /// <summary>跟随系统 (ElementTheme.Default)。</summary>
    System = 0,

    /// <summary>浅色 (ElementTheme.Light)。</summary>
    Light = 1,

    /// <summary>深色 (ElementTheme.Dark)。</summary>
    Dark = 2,
}

/// <summary>
/// 本地设置存储: 主题 / 首启引导标记 / 自定义数据目录。
/// 落盘 <c>%LOCALAPPDATA%\NovelDownloader\settings.json</c> (UTF-8, 缩进)。
/// 取舍说明: 不用 Windows.Storage (ApplicationData 在 WindowsPackageType=None 下不可用),
/// 也不引第三方配置库 —— 设置项极少, 一个 JsonSerializer 足够;
/// 文件不存在 / 读损坏时全部回默认值, 绝不因配置问题挡启动。
/// 目录可注入 (directory 参数) —— 单测指向临时目录, 生产默认走 LOCALAPPDATA。
/// </summary>
public sealed class SettingsStore
{
    /// <summary>应用目录名 (LOCALAPPDATA 下)。</summary>
    public const string AppFolderName = "NovelDownloader";

    private readonly string _path;
    private ThemeMode _theme = ThemeMode.System;
    private bool _seenOnboarding;
    private string? _dataDir;

    /// <summary>持久化目录 (测试注入; 生产为 LOCALAPPDATA\NovelDownloader)。</summary>
    public string DirectoryPath { get; }

    public ThemeMode Theme
    {
        get => _theme;
        private set => _theme = value;
    }

    /// <summary>首启引导是否已展示过。</summary>
    public bool SeenOnboarding
    {
        get => _seenOnboarding;
        private set => _seenOnboarding = value;
    }

    /// <summary>用户自定义的 Python 侧数据存储目录; null = 用后端默认。</summary>
    public string? DataDir
    {
        get => _dataDir;
        private set => _dataDir = value;
    }

    public SettingsStore(string? directory = null)
    {
        DirectoryPath = directory ?? Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            AppFolderName);
        _path = Path.Combine(DirectoryPath, "settings.json");
        Load();
    }

    /// <summary>设置主题并立即持久化。</summary>
    public void SetTheme(ThemeMode theme)
    {
        if (_theme == theme)
        {
            return;
        }

        _theme = theme;
        Save();
    }

    /// <summary>标记首启引导已展示并立即持久化。</summary>
    public void MarkOnboardingSeen()
    {
        if (_seenOnboarding)
        {
            return;
        }

        _seenOnboarding = true;
        Save();
    }

    /// <summary>设置数据存储目录并立即持久化 (null/空白 = 恢复后端默认)。</summary>
    public void SetDataDir(string? path)
    {
        var norm = string.IsNullOrWhiteSpace(path) ? null : path.Trim();
        if (_dataDir == norm)
        {
            return;
        }

        _dataDir = norm;
        Save();
    }

    /// <summary>持久化文件的绝对路径 (诊断/展示用)。</summary>
    public string SettingsFilePath => _path;

    // ------------------------------------------------- 选项记忆 (跨启动) --
    //
    // 搜索/书源页的开关与下拉 (键名与旧 sel_state.json 同名, 便于对照)。
    // 放前端自己的 settings.json 而非后端 sel_state.json: 后端那份由 Python
    // 侧读写 (书源清单/校验表), 前端只读不改写, 避免两个进程互踩。
    public const string OptFuzzy = "fuzzy";             // 模糊搜索
    public const string OptRel = "rel";                 // 只看相关结果
    public const string OptDeepOnly = "deep_only";      // 只搜试搜通过源
    public const string OptDeepVerify = "deep_verify";  // 书源页: 校验走深度
    public const string OptDomain = "domain";           // 搜索域
    public const string OptFormat = "fmt";              // 导出格式
    public const string OptMode = "mode";               // 下载模式
    public const string OptSearchWorkers = "search_workers";    // 搜索并发(null=默认)
    public const string OptVerifyWorkers = "verify_workers";    // 校验并发(null=默认)
    public const string OptDownloadWorkers = "download_workers"; // 下载并发(null=默认)
    public const string OptReviewMode = "review_mode";          // 校验页方式(local/deep)
    public const string OptLogLevel = "log_level";              // 日志详细程度(brief/std/detail)
    public const string OptBridgeEnabled = "bridge_enabled";    // AI 联动桥开关记忆(v1.44, 启动自动恢复)
    public const string OptNormEquiv = "norm_equiv";      // 文本归一化等价层(v1.45.0, 默认开)
    public const string OptNormDigits = "norm_digits";    // 数字写法等价(默认关)
    public const string OptZebra = "zebra";               // 列表隔行变色(v1.45.0, 默认开)

    public const string OptSiteSpeedExpanded = "site_speed_expanded";

    private static readonly string[] KnownBoolKeys =
        { OptFuzzy, OptRel, OptDeepOnly, OptDeepVerify, OptBridgeEnabled,
          OptNormEquiv, OptNormDigits, OptZebra, OptSiteSpeedExpanded };
    private static readonly string[] KnownStringKeys =
        { OptDomain, OptFormat, OptMode, OptReviewMode, OptLogLevel, "settings_categories" };
    private static readonly string[] KnownIntKeys =
        { OptSearchWorkers, OptVerifyWorkers, OptDownloadWorkers, "ui_text_size", "ui_accent" };

    private readonly Dictionary<string, object?> _options = new();

    /// <summary>读选项; 未存过/类型不符回 fallback。</summary>
    public T GetOption<T>(string key, T fallback)
    {
        if (_options.TryGetValue(key, out var v) && v is T typed)
        {
            return typed;
        }
        return fallback;
    }

    /// <summary>写选项并立即持久化; 值未变化时不动文件。</summary>
    public void SetOption(string key, object? value)
    {
        if (_options.TryGetValue(key, out var old) && Equals(old, value))
        {
            return;
        }
        _options[key] = value;
        Save();
    }

    // ------------------------------------------------------------ 读写 --

    private void Load()
    {
        try
        {
            if (!File.Exists(_path))
            {
                return;
            }

            using var fs = File.OpenRead(_path);
            using var doc = JsonDocument.Parse(fs);
            var root = doc.RootElement;

            if (root.TryGetProperty("theme", out var themeEl) && themeEl.ValueKind == JsonValueKind.Number)
            {
                _theme = (ThemeMode)themeEl.GetInt32();
            }

            if (root.TryGetProperty("seen_onboarding", out var seenEl) && seenEl.ValueKind == JsonValueKind.True)
            {
                _seenOnboarding = true;
            }

            if (root.TryGetProperty("data_dir", out var dirEl) && dirEl.ValueKind == JsonValueKind.String)
            {
                var s = dirEl.GetString();
                _dataDir = string.IsNullOrWhiteSpace(s) ? null : s!.Trim();
            }

            // 选项记忆: 当前布局在 options 节点下; 旧版 bug 曾把 string/int 键写在根上
            // (那些文件可能连 options 节点都没有), 两种布局都兜底读, 升级不丢值。
            if (root.TryGetProperty("options", out var optsEl) && optsEl.ValueKind == JsonValueKind.Object)
            {
                ReadOptions(optsEl, root);
            }
            else
            {
                ReadOptions(root, root);
            }
        }
        catch
        {
            // 配置损坏/不可读: 全部回默认值, 不挡启动。
            _theme = ThemeMode.System;
            _seenOnboarding = false;
            _dataDir = null;
            _options.Clear();
        }
    }

    private static bool TryReadString(JsonElement obj, string key, out string? value)
    {
        value = null;
        return obj.ValueKind == JsonValueKind.Object
               && obj.TryGetProperty(key, out var el)
               && el.ValueKind == JsonValueKind.String
               && (value = el.GetString()) is not null;
    }

    private static bool TryReadInt(JsonElement obj, string key, out int value)
    {
        value = 0;
        return obj.ValueKind == JsonValueKind.Object
               && obj.TryGetProperty(key, out var el)
               && el.ValueKind == JsonValueKind.Number
               && el.TryGetInt32(out value);
    }

    /// <summary>读取选项记忆: primary 为 options 节点 (或无 options 时的根), legacy 恒为根做兜底。</summary>
    private void ReadOptions(JsonElement primary, JsonElement legacy)
    {
        foreach (var key in KnownBoolKeys)
        {
            if (primary.TryGetProperty(key, out var el) && el.ValueKind is JsonValueKind.True or JsonValueKind.False)
            {
                _options[key] = el.GetBoolean();
            }
        }

        foreach (var key in KnownStringKeys)
        {
            if (TryReadString(primary, key, out var s) || TryReadString(legacy, key, out s))
            {
                _options[key] = s;
            }
        }

        foreach (var key in KnownIntKeys)
        {
            if (TryReadInt(primary, key, out var n) || TryReadInt(legacy, key, out n))
            {
                _options[key] = n;
            }
        }
    }

    private void Save()
    {
        try
        {
            Directory.CreateDirectory(DirectoryPath);
            var json = JsonSerializer.Serialize(new
            {
                theme = (int)_theme,
                seen_onboarding = _seenOnboarding,
                data_dir = _dataDir,
                options = _options,
            }, new JsonSerializerOptions { WriteIndented = true });
            File.WriteAllText(_path, json);
        }
        catch
        {
            // 写失败不致命 (只影响设置记忆), 静默。
        }
    }
}
