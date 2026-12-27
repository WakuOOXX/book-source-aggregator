using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Navigation;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;

namespace NovelDownloader.Views;

/// <summary>
/// 校验页 (v1.42): 选方式 → (deep 时) 配 AI → 勾选已下载的书 → 开始校验。
/// 命令发送在本页 (BackendClient), 数据回填全走 EventRouter → ReviewViewModel。
/// ardone 到达 (ReportReady) 或进程页「返回校验」进入时, 用 reports.get 拉报告渲染。
/// </summary>
public sealed partial class ReviewPage : Page
{
    public ReviewViewModel ViewModel { get; }

    public ReviewPage()
    {
        ViewModel = App.ReviewVM ?? new ReviewViewModel();
        DataContext = ViewModel;
        InitializeComponent();

        // ComboBox 选项在代码后置灌入。必须同时给 DisplayMemberPath/SelectedValuePath:
        // 只灌 OptionItem 记录的话, 下拉框会把记录本身打印成
        // "OptionItem { Value = local, Label = 本地规则 }", 且 SelectedValue 拿到的是
        // 对象而不是 "local" —— 切换校验方式从来没生效过(v1.44.4)。
        ModeCombo.DisplayMemberPath = "Label";
        ModeCombo.SelectedValuePath = "Value";
        ModeCombo.ItemsSource = ReviewViewModel.Modes;
        ModeCombo.SelectedValue = ViewModel.Mode;
        ProviderCombo.ItemsSource = ReviewViewModel.Providers.ToList();
        // 初始选中触发一次预设 (地址/模型随之填默认值); 之后 ai.config 回填经
        // PropertyChanged 同步, 不再走预设。
        ProviderCombo.SelectedItem = ViewModel.Provider;

        ViewModel.PropertyChanged += OnViewModelPropertyChanged;
        ViewModel.ReportReady += OnReportReady;
    }

    private bool _suppressProviderSync;

    private BackendClient? Backend => App.Backend;

    protected override void OnNavigatedTo(NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);

        // 已下载书目 + AI 配置回填 (各取一次; 两个 ack 分别路由到本页 VM)。
        _ = SendListAsync();
        _ = SendAiConfigGetAsync();

        // 从进程页「返回校验」/上轮 ardone 留下的报告: 进入即拉取。
        if (ViewModel.TakePendingReportName() is { } name)
        {
            OpenReport(name);
        }

        ApplyReportRowLayout();
    }

    protected override void OnNavigatedFrom(NavigationEventArgs e)
    {
        base.OnNavigatedFrom(e);
        ViewModel.PropertyChanged -= OnViewModelPropertyChanged;
        ViewModel.ReportReady -= OnReportReady;
    }

    // ------------------------------------------------------------ 校验方式 --

    private void ModeCombo_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (ModeCombo.SelectedValue is string mode)
        {
            ViewModel.Mode = mode;
        }
    }

    // ------------------------------------------------------------- AI 服务 --

    private void ProviderCombo_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_suppressProviderSync)
        {
            return;     // 程序化同步 (ai.config 回填) 不重放预设, 免得盖掉回填的地址/模型
        }

        ViewModel.ApplyProviderPreset(ProviderCombo.SelectedItem as string);
    }

    private void EditAi_Click(object sender, RoutedEventArgs e)
    {
        ViewModel.BeginAiEdit();
        // 回填现值到输入框 (密钥框永远清空, 占位提示「留空则不修改」)。
        UrlBox.Text = ViewModel.Url;
        ModelBox.Text = ViewModel.Model;
        KeyBox.Password = "";
    }

    private async void TestAi_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("测试 AI 连接", () => TestAi_ClickAsync(sender, e));

    private async Task TestAi_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AiStatus = "[失败] 后端未运行, 无法测试。";
            return;
        }

        ViewModel.Url = UrlBox.Text.Trim();
        ViewModel.Model = ModelBox.Text.Trim();
        ViewModel.AiStatus = "正在测试连接…";
        await backend.AiConfigTestAsync(
            ViewModel.Provider, ViewModel.Url, ViewModel.Model, KeyBox.Password,
            ViewModel.AllowPrivate);
        // 结果经 ai.config ack (tested=true) 回流 → VM.AiStatus。
    }

    private async void SaveAi_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("保存 AI 配置", () => SaveAi_ClickAsync(sender, e));

    private async Task SaveAi_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.AiStatus = "[失败] 后端未运行, 无法保存。";
            return;
        }

        ViewModel.Url = UrlBox.Text.Trim();
        ViewModel.Model = ModelBox.Text.Trim();
        if (ViewModel.Url.Length == 0 || ViewModel.Model.Length == 0)
        {
            ViewModel.AiStatus = "[失败] 保存需要 API 地址与模型。";
            return;
        }

        ViewModel.KeyInput = KeyBox.Password;
        ViewModel.AiStatus = "正在保存…";
        await backend.AiConfigSaveAsync(
            ViewModel.Provider, ViewModel.Url, ViewModel.Model, KeyBox.Password,
            ViewModel.AllowPrivate);
        // ack (saved=true) → VM 折叠整卡为摘要。密钥留空 = 保留已存密钥(后端口径)。
    }

    // ------------------------------------------------------------ 校验对象 --

    private async Task SendListAsync()
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.Status = "后端未运行, 无法读取下载目录。";
            return;
        }

        await backend.DownloadsListAsync();
    }

    private async Task SendAiConfigGetAsync()
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            return;
        }

        await backend.AiConfigGetAsync();
    }

    private async void Start_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("开始校验", () => Start_ClickAsync(sender, e));

    private async Task Start_ClickAsync(object sender, RoutedEventArgs e)
    {
        var paths = ViewModel.SelectedPaths();
        if (paths.Count == 0)
        {
            ViewModel.Status = "先勾选要校验的书。";
            return;
        }

        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.Status = "[失败] 后端未运行, 无法校验。";
            return;
        }

        // v1.44.4: AI 审校开关要传给后端 —— 此前只传 mode, 「AI 审校定夺」
        // 勾了也不生效(后端 ai 恒为 False), 并且这个开关在 XAML 里没有任何
        // 绑定, 从界面根本无法启用。
        await backend.ReviewStartAsync(paths, ViewModel.Mode, ViewModel.AiJudge,
            ViewModel.NormEquiv, ViewModel.NormDigits);
        // 受理 ack (cmd="task") → 进程页入行; 这里直接跳过去看进度。
        ViewModel.Status = "校验任务已创建";
        (App.Window as MainWindow)?.NavigateToTag("processes");
    }

    // -------------------------------------------------------------- 报告 --

    /// <summary>用报告文件名拉取并渲染 (reports/ 下的 &lt;书名&gt;.review.json)。</summary>
    public async void OpenReport(string reportName)
        => await UiGuard.Run("打开校验报告", () => OpenReportAsync(reportName));

    public async Task OpenReportAsync(string reportName)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.Status = "[失败] 后端未运行, 无法读取报告。";
            return;
        }

        ViewModel.Status = $"正在读取报告 {reportName} …";
        await backend.ReportsGetAsync(reportName);
        // ack → VM.ApplyReport (分组渲染)。
    }

    /// <summary>校验进行中 ardone 到达: 立即拉报告 (页面在位才收得到)。</summary>
    private void OnReportReady(string reportName) => OpenReport(reportName);

    /// <summary>HasReport 变化: 报告卡展开时书卡让出 1* 空间 (行高在代码后置调);
    /// ai.config 回填: 服务商下拉与地址/模型输入框随 VM 同步。</summary>
    private void OnViewModelPropertyChanged(object? sender, PropertyChangedEventArgs e)
    {
        switch (e.PropertyName)
        {
            case nameof(ReviewViewModel.HasReport):
                ApplyReportRowLayout();
                break;

            case nameof(ReviewViewModel.Provider):
                _suppressProviderSync = true;
                ProviderCombo.SelectedItem = ViewModel.Provider;
                _suppressProviderSync = false;
                break;

            case nameof(ReviewViewModel.Url):
                UrlBox.Text = ViewModel.Url;
                break;

            case nameof(ReviewViewModel.Model):
                ModelBox.Text = ViewModel.Model;
                break;
        }
    }

    // --------------------------------------------------- 分类型修复 (v1.43) --

    /// <summary>组内全选 (manual 项 IsEnabled=False 不受影响)。</summary>
    private void GroupSelectAll_Click(object sender, RoutedEventArgs e)
    {
        if ((sender as FrameworkElement)?.DataContext is not ReportGroup group)
        {
            return;
        }

        foreach (var row in group.Issues.Where(r => r.CanRepair && !r.IsDone))
        {
            row.Selected = true;
        }
    }

    /// <summary>
    /// v1.46.0 人工裁决: 把一行 manual 差异按用户选的版本改写为 keep/replace。
    ///
    /// ComboBox 的选项文本是"<版本id> · <文件名>", 这里取出前面的 id 交给
    /// ViewModel; 选定后该行不再需要人工裁决, 用户可以勾选并应用修复。
    /// </summary>
    private void ManualDecide_Click(object sender, RoutedEventArgs e)
    {
        if ((sender as FrameworkElement)?.DataContext is not ReportIssueRow row)
        {
            return;
        }
        // 找到同一行里的下拉框(按钮与它是兄弟节点)
        var panel = (sender as FrameworkElement)?.Parent as Panel;
        var pick = panel?.Children.OfType<ComboBox>().FirstOrDefault();
        var text = pick?.SelectedItem as string;
        var versionId = text?.Split('·')[0].Trim();
        if (string.IsNullOrEmpty(versionId))
        {
            ViewModel.Status = "请先在下拉框里选择一个版本";
            return;
        }
        row.ApplyManualDecision(versionId);
        ViewModel.Status = "已按人工裁决设置该处(勾选后点「修复」生成修复版)";
    }

    /// <summary>应用修复: 勾选项发 repair.apply (后端替换/补章后重新导出覆盖)。</summary>
    private async void ApplyRepair_Click(object sender, RoutedEventArgs e)
        => await UiGuard.Run("应用修复", () => ApplyRepair_ClickAsync(sender, e));

    private async Task ApplyRepair_ClickAsync(object sender, RoutedEventArgs e)
    {
        var backend = Backend;
        if (backend is null || !backend.IsRunning)
        {
            ViewModel.Status = "[失败] 后端未运行, 无法应用修复。";
            return;
        }

        // v1.45.0: fixes 必须是**决策表条目**(带 offset/offset_end/versions)。
        // 此前只发 kind/ch/action/pair/ctx, 后端拿不到 offset 就逐条 warning 跳过,
        // 产出的"修复版"= 骨架原样复制 —— 修复功能实际上从未生效。
        var fixes = ViewModel.BuildFixes();
        var (refetch, unmapped) = ViewModel.BuildRefetch();
        if (fixes.Count == 0 && refetch.Count == 0)
        {
            ViewModel.Status = unmapped > 0
                ? $"勾选的 {unmapped} 项补章找不到来源版本路径, 请重新校验一次。"
                : "请先勾选要修复的问题 (人工定夺项不自动修改)。";
            return;
        }

        var paths = ViewModel.ReportPaths;
        if (paths.Count == 0)
        {
            ViewModel.Status = "[失败] 该报告是旧格式(没有版本路径), 请重新校验一次。";
            return;
        }

        // 归一化口径优先用报告里记录的那份 —— offset 是按它算出来的,
        // 校验与修复口径不一致就是错位事故 (core.review 明文要求复用)。
        // 提交期间置灰按钮 + 行内 ProgressRing: repair.apply 是任务制的, 后端
        // 受理即返回, 产物要等任务跑完 —— 没反馈的话大报告提交时像没点上。
        RepairButton.IsEnabled = false;
        RepairRing.IsActive = true;
        RepairRing.Visibility = Visibility.Visible;
        try
        {
            await backend.RepairApplyAsync(paths, fixes, refetch,
                ViewModel.RepairNormPayload());
        }
        finally
        {
            RepairButton.IsEnabled = true;
            RepairRing.IsActive = false;
            RepairRing.Visibility = Visibility.Collapsed;
        }

        ViewModel.Status = $"已提交 {fixes.Count} 项修复 + {refetch.Count} 项补章"
                           + $"({paths.Count} 个版本), 修复版将生成在 downloads/repaired/, "
                           + "结果见后台任务页与日志页。";
    }

    private void ApplyReportRowLayout()
    {
        var has = ViewModel.HasReport;
        BooksRow.Height = new GridLength(has ? 1 : 2, GridUnitType.Star);
        ReportRow.Height = new GridLength(has ? 1 : 0, GridUnitType.Star);
    }
}
