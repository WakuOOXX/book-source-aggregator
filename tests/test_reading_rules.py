import io
import json
from pathlib import Path
from unittest.mock import Mock, patch

from core import reading_rules, review
from server import Server


def test_inner_ad_line_reported_without_deleting_surrounding_lines():
    text = "他打开了书。\n加入书签\n她开始阅读。"
    issues = review.local_scan("书", [("第一章", text)])
    ad = next(issue for issue in issues if issue["kind"] == "watermark")
    assert "加入书签" in ad["text"]
    assert "decision" not in ad


def test_save_ad_through_backend_also_changes_next_local_scan(tmp_path):
    output = io.StringIO()
    instance = Server(out=output, source_dir=Path(tmp_path), state_file=False)
    request = {"cmd": "reading.rules", "scope": "inline", "pattern": r"【推广编号\d+】",
               "sample": "他【推广编号12】打开了书。", "request_id": "test"}
    with patch.object(reading_rules.config, "DATA_DIR", tmp_path):
        instance.handle_line(json.dumps({**request, "action": "preview"}))
        preview = json.loads(output.getvalue().splitlines()[-1])
        assert preview["matches"] == ["【推广编号12】"]
        assert not (tmp_path / "ad_rules.json").exists()
        instance.handle_line(json.dumps({**request, "action": "save"}))
        result = json.loads(output.getvalue().splitlines()[-1])
        assert any(row["pattern"] == request["pattern"] for row in result["ads"])
        issues = review.local_scan("书", [("第一章", "她【推广编号34】继续阅读。")],
                                   skeleton_file="书.txt")
        ad = next(issue for issue in issues if issue["kind"] == "watermark")
        decision = ad["decision"]
        assert decision["versions"][0]["text"] == "【推广编号34】"
        assert decision["text"] == ""


def test_bundled_rules_use_anonymous_sources_and_both_lookup_extractors(tmp_path):
    source = tmp_path / "样例.txt"
    source.write_text("Chapter 1 Intro\n第一段。\nChapter 2 End\n第二段。", encoding="utf-8")
    assert [title for title, _ in review.read_book(source)["chapters"]] == [
        "Chapter 1 Intro", "Chapter 2 End"]
    assert all("name" not in row for rows in reading_rules.reading_rules().values() for row in rows)
    first = Mock()
    first.__enter__ = Mock(return_value=first)
    first.__exit__ = Mock(return_value=False)
    first.iter_content.return_value = [b'<div id="content-panel"><div id="word-header">noise</div>definition</div>']
    second = Mock()
    second.__enter__ = Mock(return_value=second)
    second.__exit__ = Mock(return_value=False)
    second.iter_content.return_value = [b"<html><body><script>noise</script>english</body></html>"]
    with patch.object(reading_rules.requests, "get", side_effect=[first, second]) as fetch:
        results = reading_rules.lookup("A & B")
    assert [row["text"] for row in results] == ["definition", "english"]
    assert all("A%20%26%20B" in call.args[0] for call in fetch.call_args_list)


def test_ai_suggestion_and_manual_preview_do_not_save(tmp_path):
    response = json.dumps({"pattern": r"^请访问[甲乙]站$"})
    with patch.object(reading_rules.config, "DATA_DIR", tmp_path), \
            patch.object(review, "ai_request", return_value=response):
        result = review.suggest_ad_rule("line", "开篇。\n请访问甲站\n正文。", "")
        assert result["matches"] == ["请访问甲站"]
        assert not (tmp_path / "ad_rules.json").exists()


def test_chapter_choice_is_saved_by_book_and_used_for_repair(tmp_path):
    from core import repair

    source = tmp_path / "样例_源A.txt"
    source.write_text("Chapter 1 Intro\n内容一。\nChapter 2 End\n内容二。", encoding="utf-8")
    with patch.object(reading_rules.config, "DATA_DIR", tmp_path):
        reading_rules.save_chapter_choice("样例", 12)
        events = []
        review.review_run([source], "local", events.append, report_dir=tmp_path)
        report_path = next(payload[2] for name, payload in events if name == "ardone")
        report = json.loads(Path(report_path).read_text(encoding="utf-8"))
        assert report["norm"]["chapter_rules"] == {source.name: 12}
        reading_rules.save_chapter_choice("样例", 17)
        assert not review.read_book(source)["chapters"]
        repaired = repair.build_repair_variant([source], [], out_dir=tmp_path / "修复",
                                               norm=report["norm"])
        assert "内容二。" in Path(repaired["book"]).read_text(encoding="utf-8-sig")
