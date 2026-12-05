using System;
using System.Collections.Specialized;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Views;

/// <summary>
/// 页面二: 书源管理 (M3)。数据全部绑定 App.SourcesVM (共享实例 —— 切页不中断校验)。
/// sources.list 上屏文件清单; 校验/深度校验按钮发 verify 命令, 进度经
/// EventRouter → SourcesViewModel.ApplyEvent 实时回流 (vfile/vprog/vdeep/vdone)。
/// </summary>
public sealed partial class SourcesPage : Page
{
    public SourcesViewModel ViewModel { get; }

    public SourcesPage()
    {
        ViewModel = App.SourcesVM ?? new SourcesViewModel();
        DataContext = ViewModel;
        InitializeComponent();
    }

    private BackendClient? Backend => App.Backend;

    protected override void OnNavigatedTo(Microsoft.UI.Xaml.Navigation.NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);
        _ = RefreshSourcesListAsync("进入书源页");
    }

    // ------------------------------------------------------- 校验入口 --

    private async void VerifyButton_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("校验书源", () => VerifyButton_ClickAsync(sender, e));

    private async Task VerifyButton_ClickAsync(object sender, RoutedEventArgs e)
    {
        if (ViewModel.IsVerifying)
        {
            await StopVerifyAsync();
        }
        else
        {
            await StartVerifyAsync(deep: ViewModel.DeepVerifyChecked);
        }
    }

    private async System.Threading.Tasks.Task StartVerifyAsync(bool deep)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AppendLog("[失败] 后端未运行, 无法校验。");
            return;
        }

        if (ViewModel.SourceFiles.Count == 0)
        {
            ViewModel.AppendLog("[失败] 书源清单还没加载好, 无法校验。");
            return;
        }

        ViewModel.BeginVerify(deep);

        // 校验范围 = 清单内文件 (对齐"移出清单后不再参与校验"的承诺);
        // 清单为空/未定 → null = 整目录(兼容旧行为)。
        var files = ViewModel.CheckedFileNames;
        await backend.VerifyAsync(deep: deep,
            files: files.Count > 0 ? files : null,
            workers: ViewModel.VerifyWorkers);

        // 后续 vfile/vprog/vfile_done/vdeep/vdone 由 EventRouter 驱动 VM 上屏。
    }

    private async System.Threading.Tasks.Task StopVerifyAsync()
    {
        var backend = Backend;
        if (backend is null)
        {
            return;
        }

        // 先立即给按钮反馈 (变「停止中…」并锁定), 再发后端; vdone 到达后复位。
        ViewModel.RequestStop();
        ViewModel.AppendLog("[操作] 已请求停止校验…");
        await backend.StopAsync();
    }

    // ------------------------------------------------------- 清除校验结果 --

    private async void ClearVerify_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("清除校验结果", () => ClearVerify_ClickAsync(sender, e));

    private async Task ClearVerify_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AppendLog("[失败] 后端未运行, 无法清除。");
            return;
        }

        if (!await ConfirmDialog.ShowAsync(
                "清除校验结果",
                "删除校验产生的数据(有效表/失效表/深度判定), 搜索恢复使用你提供的原始书源文件。\n" +
                "不影响书源文件本身、登录头和已下载的书; 想恢复统计需重新校验。",
                "清除",
                XamlRoot))
        {
            return;
        }

        ViewModel.AppendLog("[操作] 已清除校验结果, 书源恢复为原始全量文件。");
        await backend.CacheClearAsync();
        await RefreshSourcesListAsync("清除校验结果后");
    }

    // ------------------------------------------------------- 清单操作 --

    /// <summary>恢复已移出: 把目录下被隐藏的书源重新纳入清单(v1.44.2)。</summary>
    private async void RestoreSources_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("恢复已移出书源", () => RestoreSources_ClickAsync(sender, e));

    private async Task RestoreSources_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AppendLog("[失败] 后端未运行, 无法恢复清单。");
            return;
        }

        await backend.SourcesRestoreAsync();
        await RefreshSourcesListAsync("恢复已移出后");
    }

    private async void RemoveFile_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("移出书源文件", () => RemoveFile_ClickAsync(sender, e));

    private async Task RemoveFile_ClickAsync(object sender, RoutedEventArgs e)
    {
        if (sender is FrameworkElement { DataContext: SourceFileItem item })
        {
            var backend = Backend;
            if (backend is null || !backend.IsRunning)
            {
                ViewModel.AppendLog("[失败] 后端未运行, 无法移出清单。");
                return;
            }

            if (!await ConfirmDialog.ShowAsync(
                    "移出清单",
                    $"把「{item.Name}」从书源勾选清单里移出, 它不再参与校验和搜索。\n" +
                    "磁盘上的书源文件不会删除, 想用回来点「添加书源文件」重新选它。",
                    "移出清单",
                    XamlRoot))
            {
                return;
            }

            ViewModel.AppendLog($"[操作] 移出清单: {item.Name}");
            await backend.SourcesRemoveAsync(item.Name);
            await RefreshSourcesListAsync("移出清单后");
        }
    }

    private async void AddSources_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("加入书源文件", () => AddSources_ClickAsync(sender, e));

    private async Task AddSources_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AppendLog("[失败] 后端未运行, 无法添加书源文件。");
            return;
        }

        var paths = await PickSourceFilesAsync();
        if (paths.Count == 0)
        {
            return;
        }

        ViewModel.AppendLog($"[操作] 添加书源文件: {string.Join(" · ", paths)}");
        await backend.SourcesAddAsync(paths);
        await RefreshSourcesListAsync("添加后");
    }

    /// <summary>文件选择器 (多选 .json)。非打包应用需先 InitializeWithWindow 绑定窗口句柄。</summary>
    private async System.Threading.Tasks.Task<IReadOnlyList<string>> PickSourceFilesAsync()
    {
        var result = new System.Collections.Generic.List<string>();
        try
        {
            var picker = new Windows.Storage.Pickers.FileOpenPicker();
            picker.FileTypeFilter.Add(".json");
            if (App.Window is not null)
            {
                var hwnd = WinRT.Interop.WindowNative.GetWindowHandle(App.Window);
                WinRT.Interop.InitializeWithWindow.Initialize(picker, hwnd);
            }

            var files = await picker.PickMultipleFilesAsync();
            if (files is not null)
            {
                foreach (var f in files)
                {
                    result.Add(f.Path);
                }
            }
        }
        catch (Exception ex)
        {
            ViewModel.AppendLog($"[失败] 文件选择器不可用: {ex.Message}");
        }

        return result;
    }

    /// <summary>重新拉取 sources.list (进入页面 / 移出 / 添加后)。</summary>
    private async System.Threading.Tasks.Task RefreshSourcesListAsync(string why)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AppendLog($"[失败] 后端未运行, 无法刷新书源清单 ({why})。");
            return;
        }

        await backend.SourcesListAsync();
    }
}
