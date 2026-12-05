# -*- coding: utf-8 -*-
"""core.merge 单元测试(v1.44.2): 编码清洗 / 差异 / 底本 / 合并 / 争议 / AI 开关。"""
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import merge


def write(path, text, enc="utf-8"):
    Path(path).write_bytes(text.encode(enc))


class EncodeCleanTests(unittest.TestCase):
    def test_detect_and_decode_gb18030(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "a.txt"
            write(p, "第一章 开始\n\n这是一段中文正文，用来测试编码探测。\n", "gb18030")
            t = merge.load_clean(p)
        self.assertIn("中文正文", t)
        self.assertIn("第一章", t)

    def test_decode_never_throws(self):
        """任意字节都不能抛异常(errors='replace' 兜底)。"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.txt"
            p.write_bytes(b"\x81\x30\xff\xfe\x00binary garbage")
            t = merge.load_clean(p)      # 不抛即通过
        self.assertIsInstance(t, str)

    def test_normalize_fullwidth_and_ellipsis(self):
        got = merge.normalize_text("１２３ ＡＢＣ ．．． 测试")
        self.assertIn("123", got)
        self.assertIn("ABC", got)
        self.assertIn("……", got)

    def test_normalize_collapses_blank_lines(self):
        got = merge.normalize_text("a\n\n\n\n\nb")
        self.assertEqual(got, "a\n\nb")


class DiffTests(unittest.TestCase):
    def test_diff_segments_structure(self):
        d = merge.diff_segments("今天很好", "今天不错")
        ops = {x["op"] for x in d}
        self.assertIn("equal", ops)
        self.assertTrue({"insert", "delete"} & ops)

    def test_diff_identical_returns_single_equal(self):
        d = merge.diff_segments("同样的话", "同样的话")
        self.assertEqual(len(d), 1)
        self.assertEqual(d[0]["op"], "equal")

    def test_paragraph_similarity(self):
        self.assertGreater(merge.paragraph_similarity("他走了很远的路", "他走了很远的路。"), 0.8)
        self.assertLess(merge.paragraph_similarity("完全无关的内容", "另一句毫不相干"), 0.5)


class ParseTests(unittest.TestCase):
    def test_parse_chapters_and_dedup_heading(self):
        text = ("第1章 开头\n\n这是第1章开头\n\n第1章 开头\n\n这是第1章开头\n\n"
                "第2章 继续\n\n这是第2章")
        ch = merge.parse_chapters(text)
        self.assertEqual(len(ch), 2, ch)
        self.assertIn("这是第2章", ch[1][1])

    def test_parse_chinese_comma_heading(self):
        """章头用中文逗号分隔也要认(此前导致整本 0 章)。"""
        ch = merge.parse_chapters("第一章，开篇\n\n正文一\n\n第二章，继续\n\n正文二")
        self.assertEqual(len(ch), 2, ch)

    def test_parse_heading_without_space(self):
        """章号后不带空格("第1章伊恩")也要认。

        实测《高天之上》一个版本 1096 个这种章头全被漏判, 正文被并进上一章。
        """
        ch = merge.parse_chapters("第1章伊恩\n\n正文一\n\n第2章灵能\n\n正文二")
        self.assertEqual(len(ch), 2, ch)
        self.assertIn("正文一", ch[0][1])

    def test_parse_strips_duplicated_heading_in_body(self):
        """正文首行重复的章头要剥掉, 否则成书里会出现成倍的伪章头。"""
        text = ("第1章 伊恩\n\n第1章伊恩\n\n真正的正文。\n\n"
                "第2章 灵能\n\n第2章灵能\n\n第二章正文。")
        ch = merge.parse_chapters(text)
        self.assertEqual(len(ch), 2, ch)
        self.assertTrue(ch[0][1].startswith("真正的正文"), ch[0][1][:40])
        self.assertNotIn("第1章", ch[0][1])

    def test_same_title_different_number_kept(self):
        """相邻两章同名但章号不同 → 是两个真章节, 不能当重复删掉。

        实测《高天之上》第10章和第11章都叫"窥探", 早期只比标题导致
        第 11 章整章丢失、正文被并进第 10 章。
        """
        text = ("第10章 窥探\n\n第十章正文。\n\n"
                "第11章 窥探\n\n第十一章正文。\n\n"
                "第12章 善意\n\n第十二章正文。")
        ch = merge.parse_chapters(text)
        self.assertEqual(len(ch), 3, [t for t, _ in ch])
        self.assertIn("第十一章正文", ch[1][1])
        self.assertIn("第十二章正文", ch[2][1])


class PickBaseTests(unittest.TestCase):
    def test_pick_most_chapters_then_chars(self):
        vs = [
            {"name": "small", "chapters": [("第1章", "短")], "chars": 10},
            {"name": "many", "chapters": [("第1章", "a"), ("第2章", "b")], "chars": 20},
            {"name": "long", "chapters": [("第1章", "长" * 100)], "chars": 100},
        ]
        base, others = merge.pick_base(vs)
        self.assertEqual(base["name"], "many")       # 章数优先
        self.assertEqual(len(others), 2)


class MergeGroupTests(unittest.TestCase):
    def _mk(self, td, name, chapters):
        p = Path(td) / name
        body = "\n\n".join("%s\n\n%s" % (t, b) for t, b in chapters)
        write(p, body + "\n")
        return str(p)

    def test_fill_missing_chapter(self):
        """底本某章是空的, 要用其它版本补齐。

        构造: 两版都 2 章。底本第 1 章极长(保证它因总字数高成为底本),
        第 2 章完全空; 另一版第 2 章有正文 → 合并后第 2 章必须有内容。
        """
        with tempfile.TemporaryDirectory() as td:
            base = self._mk(td, "A__base.txt",
                            [("第1章 甲", "甲" * 300), ("第2章 乙", "")])
            alt = self._mk(td, "A__alt.txt",
                           [("第1章 甲", "甲" * 300), ("第2章 乙", "乙" * 100)])
            merged, stats, _ = merge.merge_group([base, alt])
        self.assertEqual(len(merged), 2)
        bodies = {t: b for t, b, _g in merged}
        self.assertIn("乙", bodies["第2章 乙"], "空章没被补齐: %r" % bodies)

    def test_replace_stub_chapter(self):
        """底本该章远短于其它版本 → 整章替换。"""
        with tempfile.TemporaryDirectory() as td:
            base = self._mk(td, "A__base.txt",
                            [("第1章 甲", "甲" * 10), ("第2章 乙", "乙" * 500)])
            alt = self._mk(td, "A__alt.txt",
                           [("第1章 甲", "甲" * 500), ("第2章 乙", "乙" * 500)])
            merged, stats, _ = merge.merge_group([base, alt])
        # 底本按"章数相同取字数最多"选, 这里 alt 更大 → 底本是 alt,
        # 所以反过来验证: 合并结果里"甲"章必须是长版本
        body_1 = dict((t, b) for t, b, _g in merged)["第1章 甲"]
        self.assertGreaterEqual(len(merge.norm_text(body_1)), 500)

    def test_stats_reported(self):
        with tempfile.TemporaryDirectory() as td:
            a = self._mk(td, "A__1.txt", [("第1章 甲", "甲" * 50)])
            b = self._mk(td, "A__2.txt", [("第1章 甲", "甲" * 50)])
            merged, stats, _ = merge.merge_group([a, b])
        self.assertEqual(stats["versions"], 2)
        self.assertEqual(stats["total_chapters"], 1)
        self.assertGreater(stats["total_chars"], 0)


class InsertExtrasTests(unittest.TestCase):
    """补章只插进底本章序, 不许把整本按章号重排(v1.44.4)。"""

    def test_volume_restarted_numbers_keep_order(self):
        """底本是分卷重启章号(1-3 册 + 1-3 册): 补入中间的章不能打散整本。

        此前 _insert_extras 按章号 sort 整表, 两册会交错成 1,1,2,2,3,3。
        """
        merged = [("第1章 甲", "a", "base"), ("第2章 乙", "b", "base"),
                  ("第3章 丙", "c", "base"), ("第1章 丁", "d", "base"),
                  ("第2章 戊", "e", "base")]
        extra = [(2, "第2章 补", "x", "他源")]
        out = merge._insert_extras(merged, extra)
        # 补章插在"第一个章号更大的底本章"(第3章 丙)之前, 两册次序不动
        self.assertEqual([t for t, _b, _g in out],
                         ["第1章 甲", "第2章 乙", "第2章 补", "第3章 丙",
                          "第1章 丁", "第2章 戊"])

    def test_multiple_extras_keep_relative_order(self):
        merged = [("第1章 甲", "a", "base"), ("第5章 戊", "e", "base")]
        extra = [(4, "第4章 丁", "d", "他源"), (2, "第2章 乙", "b", "他源"),
                 (3, "第3章 丙", "c", "他源")]
        out = merge._insert_extras(merged, extra)
        self.assertEqual([t for t, _b, _g in out],
                         ["第1章 甲", "第2章 乙", "第3章 丙", "第4章 丁", "第5章 戊"])

    def test_unumbered_extras_go_to_the_end(self):
        merged = [("第1章 甲", "a", "base")]
        out = merge._insert_extras(merged, [(0, "番外", "x", "他源")])
        self.assertEqual([t for t, _b, _g in out], ["第1章 甲", "番外"])


class CancelTests(unittest.TestCase):
    """取消合并不能写出半本成品(v1.44.4)。"""

    def test_cancelled_merge_writes_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for tag in ("1", "2"):
                (d / ("C__%s.txt" % tag)).write_text(
                    "\n\n".join("第%d章 %s\n\n%s" % (i, c, c * 60)
                                for i, c in ((1, "甲"), (2, "乙"), (3, "丙"))),
                    encoding="utf-8")
            stop = threading.Event()
            stop.set()                      # 一开始就取消
            evs = []
            merge.merge_run([str(d / "C__1.txt"), str(d / "C__2.txt")],
                            lambda e: evs.append(e), ai=False,
                            out_dir=str(d / "out"), stop=stop)
            errs = [p for k, p in evs if k == "arerr"]
            self.assertIn("合并已取消, 未写出成品", errs)
            self.assertFalse(list((d / "out").rglob("*校对版*")), 
                             "取消后不该产出成品")
            self.assertFalse([p for k, p in evs if k == "ardone"])


class SuspiciousTests(unittest.TestCase):
    def test_typo_blocks_detected(self):
        merged = [("第1章", "这段文字里有其它写法。", "base")]
        blocks = merge.collect_suspicious(merged, [])
        kinds = {b["kind"] for b in blocks}
        self.assertIn("typo", kinds)

    def test_stitch_blocks_detected(self):
        merged = [("第1章", "从别处补来的内容。", "filled")]
        blocks = merge.collect_suspicious(merged, [])
        self.assertTrue(any(b["kind"] == "stitch" for b in blocks))


class AiGateTests(unittest.TestCase):
    def test_ai_refine_skips_when_unconfigured(self):
        """AI 未配置时不发请求, 直接返回空结果。"""
        blocks = [{"chapter": "第1章", "kind": "typo", "text": "x",
                   "note": "", "context": ""}]
        fixed, fails = merge.ai_refine(blocks, {})
        self.assertEqual(fixed, {})
        self.assertEqual(fails, 0)

    def test_merge_run_without_ai_writes_files(self):
        """AI 关闭时也能产出合并书 + HTML 报告 + 日志。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for i, tag in enumerate(("1", "2")):
                (d / ("B__%s.txt" % tag)).write_text(
                    "第1章 甲\n\n%s\n\n第2章 乙\n\n内容%s" % ("甲" * 80, tag),
                    encoding="utf-8")
            evs = []
            merge.merge_run([str(d / "B__1.txt"), str(d / "B__2.txt")],
                            lambda e: evs.append(e), ai=False,
                            out_dir=str(d / "out"))
            done = [p for k, p in evs if k == "ardone"]
            self.assertTrue(done, evs)
            title, n, book_path, _stats = done[0]
            self.assertTrue(Path(book_path).exists())
            self.assertIn("校对版", book_path)
            self.assertTrue((d / "out" / "reports" / "B.merge.html").exists()
                            or list((d / "out").glob("reports/*.merge.html")))


if __name__ == "__main__":
    unittest.main()
