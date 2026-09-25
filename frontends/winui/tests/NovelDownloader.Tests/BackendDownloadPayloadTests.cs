using System.Linq;
using System.Text.Json;
using NovelDownloader.Models;
using NovelDownloader.Services.Backend;

namespace NovelDownloader.Tests;

/// <summary>
/// 下载 payload 组装回归 (v1.36): v1.35 前 source 只回传 bookSourceName、
/// 规则字段全丢, 后端 fetch_toc 对每本书必抛 "缺少 ruleToc.chapterList"
/// (搜索命中 18 本全部秒失败的根因)。固化 "完整书源对象原样透传" 契约。
/// </summary>
public class BackendDownloadPayloadTests
{
    private const string FullSourceJson = """
        {"bookSourceName":"源X","bookSourceUrl":"https://x/","ruleToc":{"chapterList":"class.chapter"},"ruleContent":{"content":"id.content"}}
        """;

    private static HitItem Hit(JsonElement source) => new()
    {
        Name = "诡秘之主",
        Author = "乌贼",
        Kind = "玄幻",
        BookUrl = "https://x/book/1.html",
        LastChapter = "第10章",
        SourceName = "源X",
        Source = source,
    };

    [Fact]
    public void BuildDownloadHits_PassesFullSourceThrough()
    {
        var src = JsonSerializer.Deserialize<JsonElement>(FullSourceJson);

        var payload = BackendClient.BuildDownloadHits(new[] { Hit(src) });

        var h = Assert.Single(payload);
        Assert.Equal("诡秘之主", h["name"]);
        Assert.Equal("https://x/book/1.html", h["book_url"]);
        var s = Assert.IsType<JsonElement>(h["source"]);
        Assert.Equal("https://x/", s.GetProperty("bookSourceUrl").GetString());
        Assert.Equal("class.chapter", s.GetProperty("ruleToc").GetProperty("chapterList").GetString());
        Assert.Equal("id.content", s.GetProperty("ruleContent").GetProperty("content").GetString());
    }

    [Fact]
    public void BuildDownloadHits_FallsBackToNameOnlyWhenSourceMissing()
    {
        var payload = BackendClient.BuildDownloadHits(new[] { Hit(default) });

        var s = Assert.IsType<Dictionary<string, string>>(Assert.Single(payload)["source"]);
        Assert.Equal("源X", s["bookSourceName"]);
    }
}
