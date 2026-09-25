using System;
using System.IO;
using NovelDownloader.Services;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Tests;

/// <summary>
/// 本地设置存储单测: 主题 / 首启引导标记的默认值、跨实例持久化。
/// 目录注入临时路径, 不触碰真实 %LOCALAPPDATA%。
/// </summary>
public class SettingsStoreTests
{
    private static string TempDir()
    {
        var dir = Path.Combine(Path.GetTempPath(), "novel-settings-test-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        return dir;
    }

    [Fact]
    public void MissingFile_DefaultsToSystemThemeAndNotSeen()
    {
        var dir = TempDir();
        var store = new SettingsStore(dir);

        Assert.Equal(ThemeMode.System, store.Theme);
        Assert.False(store.SeenOnboarding);
        Assert.False(File.Exists(store.SettingsFilePath));
    }

    [Fact]
    public void SetTheme_PersistsAcrossInstances()
    {
        var dir = TempDir();

        var store1 = new SettingsStore(dir);
        store1.SetTheme(ThemeMode.Dark);

        var store2 = new SettingsStore(dir);
        Assert.Equal(ThemeMode.Dark, store2.Theme);

        // 落盘文件存在且可反序列化。
        Assert.True(File.Exists(store1.SettingsFilePath));
    }

    [Fact]
    public void MarkOnboardingSeen_PersistsAcrossInstances()
    {
        var dir = TempDir();

        var store1 = new SettingsStore(dir);
        store1.MarkOnboardingSeen();

        var store2 = new SettingsStore(dir);
        Assert.True(store2.SeenOnboarding);
    }

    [Fact]
    public void ThemeAndOnboarding_ShareOneFile()
    {
        var dir = TempDir();

        var store1 = new SettingsStore(dir);
        store1.SetTheme(ThemeMode.Light);
        store1.MarkOnboardingSeen();

        var store2 = new SettingsStore(dir);
        Assert.Equal(ThemeMode.Light, store2.Theme);
        Assert.True(store2.SeenOnboarding);
    }

    [Fact]
    public void CorruptedFile_FallsBackToDefaultsWithoutThrowing()
    {
        var dir = TempDir();
        File.WriteAllText(Path.Combine(dir, "settings.json"), "{ not valid json !!!");

        var store = new SettingsStore(dir);

        Assert.Equal(ThemeMode.System, store.Theme);
        Assert.False(store.SeenOnboarding);
    }

    [Fact]
    public void SetOption_PersistsAcrossInstances()
    {
        var dir = TempDir();

        var store1 = new SettingsStore(dir);
        store1.SetOption(SettingsStore.OptFuzzy, false);
        store1.SetOption(SettingsStore.OptDeepOnly, true);
        store1.SetOption(SettingsStore.OptDomain, "书名");

        var store2 = new SettingsStore(dir);
        Assert.False(store2.GetOption(SettingsStore.OptFuzzy, true));
        Assert.True(store2.GetOption(SettingsStore.OptDeepOnly, false));
        Assert.Equal("书名", store2.GetOption(SettingsStore.OptDomain, "自动"));
        Assert.Equal(ThemeMode.System, store2.Theme);   // 原有键不受影响
    }

    [Fact]
    public void SetOption_SameValue_DoesNotRewriteFile()
    {
        var dir = TempDir();
        var store = new SettingsStore(dir);
        store.SetOption(SettingsStore.OptFuzzy, true);   // 默认即 true, 首次写盘

        var before = File.GetLastWriteTimeUtc(store.SettingsFilePath);
        store.SetOption(SettingsStore.OptFuzzy, true);   // 值未变化, 不应重写

        Assert.Equal(before, File.GetLastWriteTimeUtc(store.SettingsFilePath));
    }

    [Fact]
    public void MainViewModel_RestoresAndPersistsOptions()
    {
        var dir = TempDir();

        var seed = new SettingsStore(dir);
        seed.SetOption(SettingsStore.OptFuzzy, false);
        seed.SetOption(SettingsStore.OptMode, "全部下载");

        var vm = new MainViewModel(new SettingsStore(dir));
        Assert.False(vm.Fuzzy);
        Assert.True(vm.RelatedOnly);                     // 未存过的键回默认
        Assert.Equal("全部下载", vm.DownloadMode);

        vm.DeepOnly = true;
        vm.RelatedOnly = false;

        var check = new SettingsStore(dir);
        Assert.True(check.GetOption(SettingsStore.OptDeepOnly, false));
        Assert.False(check.GetOption(SettingsStore.OptRel, true));
    }

    [Fact]
    public void SourcesViewModel_RestoresAndPersistsDeepVerify()
    {
        var dir = TempDir();

        var seed = new SettingsStore(dir);
        seed.SetOption(SettingsStore.OptDeepVerify, true);

        var vm = new SourcesViewModel(new SettingsStore(dir));
        Assert.True(vm.DeepVerifyChecked);

        vm.DeepVerifyChecked = false;

        var check = new SettingsStore(dir);
        Assert.False(check.GetOption(SettingsStore.OptDeepVerify, true));
    }
}
