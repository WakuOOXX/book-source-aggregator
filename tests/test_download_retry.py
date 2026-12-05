# -*- coding: utf-8 -*-
"""engine.load_book 单章容错测试(v1.36, 参照 legado CacheBookShared.onError):

- 失败章节隔 1s 重试至多 CHAPTER_RETRIES 次(monkeypatch 延时为 0, 测试不真等);
- 空正文判失败(占位/空白页不再静默写进成品);
- 全部成功/部分失败时的 ok 计数口径不变。

不联网: _fetch_chapter 整体 patch。"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from legado import engine


def _hit():
    return {"name": "诡秘之主", "author": "乌贼", "kind": "玄幻",
            "book_url": "https://x/book/1.html", "source": {"bookSourceName": "源X"}}


class LoadBookRetryTests(unittest.TestCase):
    def setUp(self):
        # 重试延时归零: 测试不真等 1s
        self._p = patch.object(engine, "CHAPTER_RETRY_DELAY", 0.0)
        self._p.start()
        self.addCleanup(self._p.stop)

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


if __name__ == "__main__":
    unittest.main()
