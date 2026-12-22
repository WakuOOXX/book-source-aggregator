# -*- coding: utf-8 -*-
"""S8: 修复执行统一入口 —— 决策表消费 + 修复版产物 + 旁注隔离。

守四条红线:
  1. **原文件一字不动**;
  2. offset 直接切骨架原文, 替换后文本**逐字相等**(防乱码);
  3. 命名规则 4 种情形 + 修复版递归防护;
  4. 旁注永不进正文(TXT / EPUB 各验一遍)。
"""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import repair, review
from legado.export import export_epub, export_txt

FILL = "夜色沉了下来，风从窗缝里钻进来，烛火晃了两晃。"


def _model(title, chapters, author="某人", source="源X"):
    return {"title": title, "author": author, "source": source,
            "total": len(chapters), "ok": len(chapters),
            "chapters": [{"name": n, "text": t} for n, t in chapters]}


def _dn(title, chapters, d, suffix=""):
    return export_txt(_model(title, chapters), str(d), suffix=suffix)


class OffsetExactnessTests(unittest.TestCase):
    """替换后文本必须逐字相等 —— 这是"offset 没错位"的唯一硬证据。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = Path(self._tmp.name)
        self.body = "他说道。" + FILL * 10

    def _one(self, action, text, off=1, end=2, source="AI"):
        p = _dn("书", [("第1章", self.body)], self.d)
        d = {"id": "x", "ch": "第1章", "action": action, "source": source,
             "text": text, "offset": off, "offset_end": end, "note": ""}
        out = repair.build_repair_variant([p], [d],
                                          out_dir=str(self.d / "repaired"))
        return out, review.read_book(out["book"])["chapters"][0][1]

    def test_replace_is_byte_exact(self):
        """offset=1..2 切出的是"说", 替换成"笑" → "他笑道。"(逐字相等)。"""
        _, text = self._one("No", "笑")
        self.assertEqual(text, "他笑道。" + FILL * 10, "替换后必须逐字相等")

    def test_replace_with_multi_char_text(self):
        """替换串可以是多字: "说" → "低声道"。"""
        _, text = self._one("No", "低声道")
        self.assertEqual(text, "他低声道道。" + FILL * 10)

    def test_drop_all_removes_exactly_one_char(self):
        _, text = self._one("replace", "")
        self.assertEqual(text, "他道。" + FILL * 10)

    def test_keep_leaves_text_untouched(self):
        _, text = self._one("keep", "")
        self.assertEqual(text, self.body)

    def test_multiple_spots_do_not_shift(self):
        """同一章多处替换: 从后往前应用, 前面的坐标不受影响。"""
        p = _dn("书", [("第1章", "一A二B三")], self.d)
        decs = [
            {"id": "1", "ch": "第1章", "action": "No", "source": "AI",
             "text": "甲", "offset": 1, "offset_end": 2, "note": ""},
            {"id": "2", "ch": "第1章", "action": "No", "source": "AI",
             "text": "乙", "offset": 3, "offset_end": 4, "note": ""},
        ]
        out = repair.build_repair_variant([p], decs,
                                          out_dir=str(self.d / "repaired"))
        text = review.read_book(out["book"])["chapters"][0][1]
        self.assertEqual(text, "一甲二乙三")     # 逐字相等

    def test_long_replacement_exact(self):
        long_text = "这是一段很长的替换文本内容。" * 3
        _, text = self._one("No", long_text)
        self.assertEqual(text, "他" + long_text + "道。" + FILL * 10)

    def test_drop_all_keeps_surrounding(self):
        """drop_all → 只删掉 offset 区间那一个字。"""
        _, text = self._one("replace", "")
        self.assertEqual(text, "他道。" + FILL * 10)


class OriginalUntouchedTests(unittest.TestCase):
    def test_originals_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p1 = _dn("书", [("第1章", "他说道。" + FILL * 5)], d, "_源A")
            p2 = _dn("书", [("第1章", "他笑道。" + FILL * 5)], d, "_源B")
            before = {p1: Path(p1).read_bytes(), p2: Path(p2).read_bytes()}
            repair.build_repair_variant(
                [p1, p2],
                [{"id": "x", "ch": "第1章", "action": "No", "source": "AI",
                  "text": "他低声道", "offset": 1, "offset_end": 2, "note": ""}],
                out_dir=str(d / "repaired"))
            for p, b in before.items():
                self.assertEqual(Path(p).read_bytes(), b, "原文件不能变")

    def test_output_in_repaired_subdir(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = _dn("书", [("第1章", "正文。" * 20)], d)
            out = repair.build_repair_variant([p], [], out_dir=str(d / "repaired"))
            self.assertEqual(Path(out["book"]).parent.name, "repaired")


class NamingTests(unittest.TestCase):
    def _run(self, names):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            paths = []
            for n in names:
                t = n.rsplit("_", 1)[0].replace(".txt", "")
                paths.append(_dn(t, [("第1章", "正文。" * 20)], d,
                                 suffix="_" + n.rsplit("_", 1)[-1]
                                 if "_" in n else ""))
            out = repair.build_repair_variant(paths, [],
                                              out_dir=str(d / "repaired"))
            return Path(out["book"]).name

    def test_common_prefix(self):
        self.assertEqual(self._run(["剑来_源A.txt", "剑来_源B.txt"]),
                         "剑来_修复版.txt")

    def test_single_file_uses_stem(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = _dn("独本", [("第1章", "正文。" * 20)], d)
            out = repair.build_repair_variant([p], [], out_dir=str(d / "repaired"))
            self.assertEqual(Path(out["book"]).name, "独本_修复版.txt")

    def test_no_common_prefix_falls_back_to_first(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            a = _dn("甲书", [("第1章", "正文。" * 20)], d)
            b = _dn("乙书", [("第1章", "正文。" * 20)], d)
            out = repair.build_repair_variant([a, b], [],
                                              out_dir=str(d / "repaired"))
            self.assertEqual(Path(out["book"]).name, "甲书_修复版.txt")

    def test_duplicate_name_gets_timestamp(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = _dn("书", [("第1章", "正文。" * 20)], d)
            o1 = repair.build_repair_variant([p], [], out_dir=str(d / "r"))
            o2 = repair.build_repair_variant([p], [], out_dir=str(d / "r"))
            self.assertNotEqual(o1["book"], o2["book"])
            self.assertRegex(Path(o2["book"]).stem, r"^书_修复版_\d{8}_\d{4}$")

    def test_input_already_repaired_refused(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = _dn("书", [("第1章", "正文。" * 20)], d, "_修复版")
            with self.assertRaises(ValueError) as ctx:
                repair.build_repair_variant([p], [], out_dir=str(d / "r"))
            self.assertIn("拒绝二次修复", str(ctx.exception))


class FormatChoiceTests(unittest.TestCase):
    def test_txt_wins_tie(self):
        self.assertEqual(repair.pick_output_format(["a.txt", "b.epub"]), "txt")

    def test_more_epub_wins(self):
        self.assertEqual(
            repair.pick_output_format(["a.txt", "b.epub", "c.epub"]), "epub")

    def test_all_txt(self):
        self.assertEqual(repair.pick_output_format(["a.txt"]), "txt")

    def test_epub_output_from_txt_input_group(self):
        """1 TXT + 2 EPUB → 产物是 .epub。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            t = _dn("书", [("第1章", "正文。" * 20)], d, "_源T")
            e1 = export_epub(_model("书", [("第1章", "正文。" * 20)]), str(d),
                             suffix="_源E1")
            e2 = export_epub(_model("书", [("第1章", "正文。" * 20)]), str(d),
                             suffix="_源E2")
            out = repair.build_repair_variant([t, e1, e2], [],
                                              out_dir=str(d / "r"))
            self.assertTrue(out["book"].endswith(".epub"), out["book"])
            self.assertTrue(Path(out["book"]).exists())


class NotesIsolationTests(unittest.TestCase):
    def test_epub_soft_line_break_survives_repair(self):
        chapter = "第1章"
        body = "第一行有 空格。\n第二行。"
        with tempfile.TemporaryDirectory() as td:
            path = export_epub(_model("书", [(chapter, body)]), td)
            self.assertEqual(review.read_book(path)["chapters"], [(chapter, body)])
            result = repair.build_repair_variant([path], [], out_dir=Path(td) / "r")
            with zipfile.ZipFile(result["book"]) as epub:
                xhtml = epub.read("OEBPS/chap0001.xhtml").decode("utf-8")
            self.assertIn("<p>第一行有 空格。<br/>第二行。</p>", xhtml)

    def test_txt_body_has_no_notes(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = _dn("书", [("第1章", "他说道。" + FILL * 5)], d)
            out = repair.build_repair_variant(
                [p], [{"id": "x", "ch": "第1章", "action": "keep",
                       "source": "AI", "text": "", "offset": 1, "offset_end": 2,
                       "note": "未采纳 AI"}],
                out_dir=str(d / "r"))
            body = Path(out["book"]).read_text(encoding="utf-8-sig")
            for marker in ("notes", "未采纳", "决策", "版本", "confidence"):
                self.assertNotIn(marker, body, "旁注不能进正文: %r" % marker)
            notes = json.loads(Path(out["notes"]).read_text(encoding="utf-8"))
            self.assertEqual(notes["version"], 1)
            self.assertEqual(notes["rejected"], 1)

    def test_epub_body_has_no_notes(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            e = export_epub(_model("书", [("第1章", "他说道。" + FILL * 5)]),
                            str(d))
            out = repair.build_repair_variant([e], [], out_dir=str(d / "r"))
            self.assertTrue(out["book"].endswith(".epub"))
            with zipfile.ZipFile(out["book"]) as z:
                blob = "".join(z.read(n).decode("utf-8", "replace")
                               for n in z.namelist() if n.endswith(".xhtml"))
            for marker in ("notes", "未采纳", "confidence"):
                self.assertNotIn(marker, blob)

    def test_notes_has_source_per_row(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = _dn("书", [("第1章", "他说道。" + FILL * 5)], d)
            out = repair.build_repair_variant(
                [p], [{"id": "x", "ch": "第1章", "action": "No",
                       "source": "AI", "text": "他低声道", "offset": 1,
                       "offset_end": 2, "note": "AI 自写"}],
                out_dir=str(d / "r"))
            notes = json.loads(Path(out["notes"]).read_text(encoding="utf-8"))
            self.assertEqual(notes["notes"][0]["source"], "AI")
            self.assertEqual(notes["notes"][0]["action"], "No")


class RefetchTests(unittest.TestCase):
    def test_refetch_fills_missing_chapter(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            a = _dn("书", [("第1章", "甲" * 200), ("第3章", "丙" * 200)], d, "_A")
            b = _dn("书", [("第1章", "甲" * 200), ("第2章", "乙" * 200),
                           ("第3章", "丙" * 200)], d, "_B")
            out = repair.build_repair_variant(
                [a, b], [], refetch=[{"ch": "第2章", "from_file": b}],
                out_dir=str(d / "r"))
            names = [n for n, _t in review.read_book(out["book"])["chapters"]]
            self.assertIn("第2章", names)
            self.assertEqual(names, ["第1章", "第2章", "第3章"])

    def test_refetch_keeps_chapter_order(self):
        """补章按章号插入, 不整表重排(分卷重启章号时重排会交错)。"""
        chs = [("第1章", "a"), ("第3章", "c")]
        repair._insert_chapter_keep_order(chs, "第2章", "x")
        self.assertEqual([n for n, _ in chs], ["第1章", "第2章", "第3章"])

    def test_refetch_unumbered_goes_to_end(self):
        chs = [("第1章", "a")]
        repair._insert_chapter_keep_order(chs, "番外", "x")
        self.assertEqual([n for n, _ in chs], ["第1章", "番外"])


class ConsistencyTests(unittest.TestCase):
    def test_length_collapse_warned(self):
        w = repair._consistency_check("第1章", "很长" * 100, "短")
        self.assertTrue(any("10%" in x for x in w), w)

    def test_length_explosion_warned(self):
        w = repair._consistency_check("第1章", "短", "长" * 100)
        self.assertTrue(any("3 倍" in x for x in w), w)

    def test_duplicate_paragraph_warned(self):
        para = "这是一段足够长的段落内容用来触发重复检测。" * 2
        w = repair._consistency_check("第1章", "", para + "\n\n" + para)
        self.assertTrue(any("重复段落" in x for x in w), w)


if __name__ == "__main__":
    unittest.main()
