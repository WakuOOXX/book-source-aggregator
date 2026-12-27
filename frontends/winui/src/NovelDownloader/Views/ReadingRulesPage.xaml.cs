using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Navigation;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;

namespace NovelDownloader.Views;

public sealed partial class ReadingRulesPage : Page
{
    private sealed record AdRule(string Id, string Scope, string Pattern)
    {
        public string Display => $"{(Scope == "line" ? "整行" : "行内")}  {Pattern}";
    }

    private sealed record Draft(string? Id, string Scope, string Pattern, string Sample);
    private sealed record ChapterChoice(int Id, string Display);

    private BackendClient? _backend;
    private CancellationTokenSource? _lifetime;
    private string? _requestId;
    private TaskCompletionSource<JsonElement>? _reply;
    private Draft? _preview;
    private bool _ready;
    private ChapterChoice[] _chapters = [];
    private Dictionary<string, int> _bookChoices = new(StringComparer.OrdinalIgnoreCase);
    private int _defaultChapter;

    public ReadingRulesPage()
    {
        InitializeComponent();
        RulesList.DisplayMemberPath = nameof(AdRule.Display);
        ChapterPattern.DisplayMemberPath = nameof(ChapterChoice.Display);
        _ready = true;
    }

    protected override async void OnNavigatedTo(NavigationEventArgs e)
    {
        base.OnNavigatedTo(e);
        _lifetime = new CancellationTokenSource();
        _backend = App.Backend;
        if (_backend is not null) _backend.LineReceived += OnLine;
        RulesBar.SelectedItem = e.Parameter is "reading" ? ReadingTab : AdsTab;
        await RunAsync(async () =>
        {
            var result = await SendAsync("list");
            ApplyRules(result);
            var chapters = result.GetProperty("chapters").EnumerateArray().ToArray();
            ChapterSummary.Text = $"内置 {chapters.Length} 条规则。可设置默认规则，也可按书指定。";
            _chapters = chapters.Select((row, index) =>
                    new ChapterChoice(index + 1, row.GetProperty("pattern").GetString()!))
                .Where(choice => !string.IsNullOrWhiteSpace(choice.Display)).ToArray();
            ApplyChapterSettings(result);
        });
    }

    protected override void OnNavigatedFrom(NavigationEventArgs e)
    {
        if (_backend is not null) _backend.LineReceived -= OnLine;
        _lifetime?.Cancel();
        _lifetime?.Dispose();
        _lifetime = null;
        base.OnNavigatedFrom(e);
    }

    private void Back_Click(object sender, RoutedEventArgs e)
    {
        if (Frame.CanGoBack) Frame.GoBack();
    }

    private void RulesBar_SelectionChanged(SelectorBar sender, SelectorBarSelectionChangedEventArgs e)
    {
        if (AdsPanel is null || ReadingPanel is null) return;
        var ads = sender.SelectedItem == AdsTab;
        AdsPanel.Visibility = ads ? Visibility.Visible : Visibility.Collapsed;
        ReadingPanel.Visibility = ads ? Visibility.Collapsed : Visibility.Visible;
    }

    private void OnLine(string line)
    {
        var request = Volatile.Read(ref _requestId);
        if (request is null || !line.Contains(request, StringComparison.Ordinal)) return;
        try
        {
            using var doc = JsonDocument.Parse(line);
            var root = doc.RootElement;
            if (!root.TryGetProperty("request_id", out var id) || id.GetString() != request)
                return;
            Volatile.Read(ref _reply)?.TrySetResult(root.Clone());
        }
        catch (JsonException) { }
    }

    private async Task<JsonElement> SendAsync(string action, Draft? draft = null, string? term = null,
        string? book = null, int? chapterRule = null)
    {
        if (_backend is not { IsRunning: true } || _lifetime is null)
            throw new InvalidOperationException("后端未运行");
        var requestId = Guid.NewGuid().ToString("N");
        var completion = new TaskCompletionSource<JsonElement>(TaskCreationOptions.RunContinuationsAsynchronously);
        Volatile.Write(ref _reply, completion);
        Volatile.Write(ref _requestId, requestId);
        try
        {
            await _backend.SendAsync(JsonSerializer.Serialize(new
            {
                cmd = "reading.rules", request_id = requestId, action,
                id = draft?.Id, scope = draft?.Scope, pattern = draft?.Pattern,
                sample = draft?.Sample, term, book, chapter_rule = chapterRule
            }));
            var result = await completion.Task.WaitAsync(TimeSpan.FromSeconds(80), _lifetime.Token);
            if (result.TryGetProperty("error", out var error))
                throw new InvalidOperationException(error.GetString());
            return result;
        }
        finally
        {
            Volatile.Write(ref _requestId, null);
            Volatile.Write(ref _reply, null);
        }
    }

    private async Task RunAsync(Func<Task> action)
    {
        if (_requestId is not null) return;
        Feedback.IsOpen = false;
        SetBusy(true);
        try { await action(); }
        catch (OperationCanceledException) { }
        catch (Exception ex)
        {
            Feedback.Severity = InfoBarSeverity.Error;
            Feedback.Message = ex is TimeoutException ? "后端响应超时" : ex.Message;
            Feedback.IsOpen = true;
        }
        finally { SetBusy(false); }
    }

    private void SetBusy(bool busy)
    {
        PreviewButton.IsEnabled = SuggestButton.IsEnabled = LookupButton.IsEnabled = ChapterSave.IsEnabled = !busy;
        SaveButton.IsEnabled = !busy && _preview is not null;
    }

    private Draft CurrentDraft() => new((RulesList.SelectedItem as AdRule)?.Id,
        Scope.SelectedIndex == 0 ? "line" : "inline", Pattern.Text, Sample.Text);

    private void EditorChanged(object sender, RoutedEventArgs e)
    {
        if (!_ready) return;
        _preview = null;
        SaveButton.IsEnabled = false;
        Matches.Text = "";
    }

    private void Rules_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (!_ready || RulesList.SelectedItem is not AdRule rule) return;
        Scope.SelectedIndex = rule.Scope == "line" ? 0 : 1;
        Pattern.Text = rule.Pattern;
        EditorChanged(sender, e);
    }

    private void New_Click(object sender, RoutedEventArgs e)
    {
        RulesList.SelectedItem = null;
        Pattern.Text = "";
        EditorChanged(sender, e);
        Pattern.Focus(FocusState.Programmatic);
    }

    private void ApplyRules(JsonElement result)
    {
        RulesList.ItemsSource = result.GetProperty("ads").EnumerateArray().Select(row =>
            new AdRule(row.GetProperty("id").GetString()!, row.GetProperty("scope").GetString()!,
                row.GetProperty("pattern").GetString()!)).ToArray();
    }

    private void ShowPreview(JsonElement result, Draft draft)
    {
        var count = result.GetProperty("count").GetInt32();
        var matches = result.GetProperty("matches").EnumerateArray().Select(item => item.GetString());
        Matches.Text = count == 0 ? "样例没有可清理的匹配" :
            $"命中 {count} 处\n\n{string.Join("\n", matches)}";
        _preview = count > 0 ? draft : null;
    }

    private async void Preview_Click(object sender, RoutedEventArgs e) => await UiGuard.Run("预览广告规则", () => RunAsync(async () =>
    {
        var draft = CurrentDraft();
        var result = await SendAsync("preview", draft);
        if (CurrentDraft() == draft) ShowPreview(result, draft);
    }));

    private async void Suggest_Click(object sender, RoutedEventArgs e) => await UiGuard.Run("AI 建议广告规则", () => RunAsync(async () =>
    {
        var draft = CurrentDraft();
        var result = await SendAsync("suggest", draft);
        if (CurrentDraft() != draft) return;
        Pattern.Text = result.GetProperty("pattern").GetString() ?? "";
        ShowPreview(result, CurrentDraft());
    }));

    private async void Save_Click(object sender, RoutedEventArgs e) => await UiGuard.Run("保存广告规则", () => RunAsync(async () =>
    {
        var draft = CurrentDraft();
        if (_preview != draft) return;
        var result = await SendAsync("save", draft);
        ApplyRules(result);
        _preview = null;
        Matches.Text = "已保存，下次校验时生效";
    }));

    private async void Lookup_Click(object sender, RoutedEventArgs e) => await UiGuard.Run("查词", () => RunAsync(async () =>
    {
        Definitions.Text = "正在查询…";
        try
        {
            var result = await SendAsync("lookup", term: Term.Text);
            Definitions.Text = string.Join("\n\n", result.GetProperty("definitions").EnumerateArray()
                .Select(row => $"{row.GetProperty("host").GetString()}\n{row.GetProperty("text").GetString()}"));
        }
        catch
        {
            Definitions.Text = "";
            throw;
        }
    }));

    private void ApplyChapterSettings(JsonElement result)
    {
        var settings = result.GetProperty("chapter_settings");
        _defaultChapter = settings.GetProperty("default").GetInt32();
        _bookChoices = settings.GetProperty("books").EnumerateObject()
            .ToDictionary(item => item.Name, item => item.Value.GetInt32(), StringComparer.OrdinalIgnoreCase);
        ChapterBook_Changed(this, null!);
    }

    private void ChapterBook_Changed(object sender, TextChangedEventArgs e)
    {
        if (!_ready) return;
        var book = ChapterBook.Text.Trim();
        var choices = new List<ChapterChoice>();
        if (book.Length > 0) choices.Add(new ChapterChoice(-1, "跟随默认设置"));
        choices.Add(new ChapterChoice(0, "自动识别"));
        choices.AddRange(_chapters);
        ChapterPattern.ItemsSource = choices;
        var selected = book.Length == 0 ? _defaultChapter : _bookChoices.GetValueOrDefault(book, -1);
        ChapterPattern.SelectedItem = choices.FirstOrDefault(choice => choice.Id == selected);
    }

    private async void ChapterSave_Click(object sender, RoutedEventArgs e) => await UiGuard.Run("保存分章设置", () => RunAsync(async () =>
    {
        if (ChapterPattern.SelectedItem is not ChapterChoice choice) return;
        var result = await SendAsync("chapter", book: ChapterBook.Text.Trim(), chapterRule: choice.Id);
        ApplyChapterSettings(result);
        Feedback.Severity = InfoBarSeverity.Success;
        Feedback.Message = "分章设置已保存";
        Feedback.IsOpen = true;
    }));
}
