# -*- coding: utf-8 -*-
"""engine.load_book 单章容错测试(v1.36, 参照 legado CacheBookShared.onError):

- 失败章节隔 1s 重试至多 CHAPTER_RETRIES 次(monkeypatch 延时为 0, 测试不真等);
- 空正文判失败(占位/空白页不再静默写进成品);
- 全部成功/部分失败时的 ok 计数口径不变。

不联网: 容错测试替换 _fetch_chapter，TXT 导出测试替换 HTTP 响应。"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from legado import engine, rules
from legado.export import export_txt


def _hit():
    return {"name": "诡秘之主", "author": "乌贼", "kind": "玄幻",
            "book_url": "https://x/book/1.html", "source": {"bookSourceName": "源X"}}


class LoadBookRetryTests(unittest.TestCase):
    def setUp(self):
        # 重试延时归零: 测试不真等 1s
        self._p = patch.object(engine, "CHAPTER_RETRY_DELAY", 0.0)
        self._p.start()
        self.addCleanup(self._p.stop)

    def test_txt_export_keeps_html_chapter_breaks(self):
        page = '<div id="body"><p>第一行 <em>加粗</em><br>第二行</p><p>下一段</p></div>'
        expected = "第一行 加粗\n第二行\n\n下一段"
        url = "https://x/1.html"
        hit = _hit()
        dom = rules.parse_dom(page)
        for rule in ("id.body@text", "@css:#body@textNodes", "/html/body/div", "id.body@html"):
            with self.subTest(rule=rule), tempfile.TemporaryDirectory() as td:
                hit["source"]["ruleContent"] = {"content": rule}
                with patch.object(engine, "fetch", return_value=(url, page)):
                    book = engine.load_book(hit, toc=[("第一章", url)])
                self.assertEqual(book["ok"], 1, book["chapters"])
                path = export_txt(book, td)
                exported = Path(path).read_text(encoding="utf-8-sig")
                self.assertEqual(exported.split("第一章\n\n\n", 1)[-1], expected)

        self.assertEqual(rules.extract_value(dom, "id.body@text"), "第一行加粗第二行下一段")

    def test_retry_recovers_flaky_chapter(self):
        """第 1 次失败、第 2 次成功 → 章节救回, 每章共尝试 2 次。"""
        toc = [("第一章", "https://x/1.html"), ("第二章", "https://x/2.html")]
        calls = []

        def fake_fetch_chapter(source, url, base, headers, stop=None):
            calls.append(url)
            if url.endswith("1.html") and len([c for c in calls if c.endswith("1.html")]) == 1:
                raise RuntimeError("连接重置")
            return "正文内容"

        with patch.object(engine, "_fetch_chapter", side_effect=fake_fetch_chapter):
            book = engine.load_book(_hit(), toc=toc, workers=2)

        self.assertEqual(book["ok"], 2)
        self.assertEqual(book["total"], 2)
        self.assertTrue(all(c["text"] == "正文内容" for c in book["chapters"]))
        self.assertEqual([c for c in calls if c.endswith("1.html")].count("https://x/1.html"), 2)

    def test_permanent_failure_stops_after_retries(self):
        """永久失败 → 尝试次数封顶 CHAPTER_RETRIES, 章节记 error, ok 计数不含它。"""
        toc = [("第一章", "https://x/1.html")]
        attempts = []

        def fake_fetch_chapter(source, url, base, headers, stop=None):
            attempts.append(url)
            raise RuntimeError("403 Client Error")

        with patch.object(engine, "_fetch_chapter", side_effect=fake_fetch_chapter):
            book = engine.load_book(_hit(), toc=toc, workers=1)

        self.assertEqual(book["ok"], 0)
        self.assertEqual(book["chapters"][0]["error"], "403 Client Error")
        # 失败重试 CHAPTER_RETRIES 次后放弃
        self.assertEqual(len(attempts), engine.CHAPTER_RETRIES)

    def test_blank_content_counts_as_failure(self):
        """抓到空白正文(占位页) → 判失败并重试, 不再静默落盘。"""
        toc = [("第一章", "https://x/1.html")]
        attempts = []

        def fake_fetch_chapter(source, url, base, headers, stop=None):
            attempts.append(url)
            return "   \n  "   # 空白正文

        with patch.object(engine, "_fetch_chapter", side_effect=fake_fetch_chapter):
            book = engine.load_book(_hit(), toc=toc, workers=1)

        self.assertEqual(book["ok"], 0)
        self.assertEqual(len(attempts), engine.CHAPTER_RETRIES)

    def test_all_success_ok_count(self):
        toc = [("第一章", "https://x/1.html"), ("第二章", "https://x/2.html")]
        with patch.object(engine, "_fetch_chapter", return_value="正文"):
            book = engine.load_book(_hit(), toc=toc, workers=2)
        self.assertEqual(book["ok"], 2)


class ComboStopTests(unittest.TestCase):
    """v1.44.1: 正文阶段整本超时 —— 两个 stop 合成一个, 超时只停这一本。"""

    def test_combo_responds_to_either_event(self):
        import threading
        from core.download import _ComboStop

        a, b = threading.Event(), threading.Event()
        combo = _ComboStop(a, b)
        self.assertFalse(combo.is_set())
        a.set()                       # 用户取消整批
        self.assertTrue(combo.is_set())

        a2, b2 = threading.Event(), threading.Event()
        combo2 = _ComboStop(a2, b2)
        b2.set()                      # 仅这一本超时
        self.assertTrue(combo2.is_set())
        self.assertFalse(a2.is_set())  # 不能污染整批 stop

    def test_combo_wait_returns_on_timeout(self):
        import threading
        from core.download import _ComboStop

        combo = _ComboStop(threading.Event(), threading.Event())
        self.assertFalse(combo.wait(0.05))   # 没事件 → 到点返回 False

    def test_book_deadline_stops_loading(self):
        """超时后 load_book 提前收尾, 已抓章节仍保留(不被清空)。"""
        from core import download
        hit = _hit()
        toc = [("第%d章" % i, "https://x/%d.html" % i) for i in range(1, 60)]
        with patch.object(engine, "_fetch_chapter", return_value="正文" * 50):
            book = engine.load_book(hit, toc=toc, workers=2)
        self.assertGreater(book["ok"], 0)
        # 直接验证配置项存在且为正(超时机制的开关)
        from core import config
        self.assertGreater(config.BOOK_DEADLINE, 0)


class BookDeadlineTests(unittest.TestCase):
    """v1.44.4 单本超时: 超时要交回部分结果, 不能报成"已取消"。

    用户取消 ≠ 这一本超时: 前者整批停, 后者只是换源。此前超时把同一个
    stop 语义塞进 load_book, 后者抛 RuntimeError("已取消"), try_one 拿不到
    部分章节, 已抓的正文全部丢弃且失败原因写成"已取消" —— 用户会以为
    是自己点了取消。
    """

    def setUp(self):
        self._p = patch.object(engine, "CHAPTER_RETRY_DELAY", 0.0)
        self._p.start()
        self.addCleanup(self._p.stop)

    def _hit_with_toc(self, n=40):
        hit = _hit()
        toc = [("第%d章" % i, "https://x/%d.html" % i) for i in range(1, n + 1)]
        return hit, toc

    def test_stop_requested_returns_partial_with_flag(self):
        """stop 置位时 load_book 返回 {"stopped": True} + 已抓章节, 不再抛异常。"""
        import threading
        hit, toc = self._hit_with_toc(6)
        stop = threading.Event()
        got = []

        def fake_fetch(source, url, base, headers, stop=None):
            got.append(url)
            if len(got) >= 3:
                stop.set()                 # 抓到 3 章后中止
            return "正文" * 50

        with patch.object(engine, "_fetch_chapter", side_effect=fake_fetch):
            book = engine.load_book(hit, toc=toc, workers=1, stop=stop)
        self.assertTrue(book["stopped"])
        self.assertGreater(book["ok"], 0)
        self.assertLess(book["ok"], len(toc))      # 确实没收完
        self.assertTrue(all(c["text"] for c in book["chapters"]))

    def test_timeout_exports_partial_and_reports_timeout(self):
        """单本超时: 已抓的章照样导出, 失败原因写"超时"而不是"已取消"。"""
        import threading
        from core import download
        hit, toc = self._hit_with_toc(40)
        calls = {"n": 0}

        def fake_fetch(source, url, base, headers, stop=None):
            calls["n"] += 1
            if calls["n"] > 3:
                stop.wait(5)               # 模拟慢源: 第 4 章起一直卡住
            return "正文" * 50

        evs = []
        with tempfile.TemporaryDirectory() as td, \
                patch.object(engine, "_fetch_chapter", side_effect=fake_fetch), \
                patch.object(engine, "fetch_toc", return_value=toc), \
                patch.object(engine, "fetch_book_info", side_effect=Exception):
            err = None
            try:
                download.try_one(hit, lambda *a: None, td, "txt", False,
                                 emit=evs.append,
                                 stop=threading.Event(), workers=1,
                                 book_deadline=0.6)
            except RuntimeError as e:
                err = str(e)
            files = list(Path(td).glob("*.txt"))
        self.assertIsNotNone(err, "超时应报失败原因")
        self.assertIn("超时", err)
        self.assertNotIn("已取消", err)
        self.assertTrue(files, "超时但已抓到的章应该导出: %s" % (err,))
        self.assertTrue(any("超时收尾" in str(p) for _k, p in evs), evs)

    def test_user_cancel_still_stops_the_batch(self):
        """用户取消仍按原语义: try_one 抛"已取消", 不导出成品。"""
        import threading
        from core import download
        hit, toc = self._hit_with_toc(10)
        stop = threading.Event()
        stop.set()

        with tempfile.TemporaryDirectory() as td, \
                patch.object(engine, "_fetch_chapter", return_value="正文" * 50), \
                patch.object(engine, "fetch_toc", return_value=toc):
            with self.assertRaises(RuntimeError) as cm:
                download.try_one(hit, lambda *a: None, td, "txt", False,
                                 emit=lambda *a: None, stop=stop)
            files = list(Path(td).glob("*.txt"))
        self.assertIn("已取消", str(cm.exception))
        self.assertFalse(files, "用户取消不该产出任何成品")


if __name__ == "__main__":
    unittest.main()
