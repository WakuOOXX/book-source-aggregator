# -*- coding: utf-8 -*-
"""S6: 交叉校验重写(全量上报 + N 路打包 + 段落清洗 + offset 原文坐标)。

最重要的一条: **offset 必须能切原始骨架文本**。S6 在"清洗副本"上比对,
S8 在"原始骨架文本"上切片; 坐标系不同, 直接用会整体错位, 产物变乱码。
本文件用"切出来的串归一后必须等于报告的差异文本"来守这条线。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import review
from core.textnorm import norm_equiv


def _book(name, chapters):
    return {"title": "X", "path": name, "chapters": chapters}


def _decs(issues):
    return [i["decision"] for i in issues if "decision" in i]


def _skeleton_text(group, ch_title):
    """取骨架版(该章字数最多)该章原文 —— 测试里自己算, 不复用被测逻辑。"""
    best = max(group, key=lambda b: len(norm_equiv(
        next(t for n, t in b["chapters"] if n == ch_title))))
    return next(t for n, t in best["chapters"] if n == ch_title)


class OffsetMappingTests(unittest.TestCase):
    """offset 三级映射的守卫 —— 切原文必须命中同一处。"""

    def test_offset_slices_raw_skeleton_exactly(self):
        base = "前置内容。" + "正文" * 30 + "他说道然后离开。" + "后置" * 30
        other = "前置内容。" + "正文" * 30 + "他笑道然后离开。" + "后置" * 30
        group = [_book("A.txt", [("第1章 开端", base)]),
                 _book("B.txt", [("第1章 开端", other)])]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertEqual(len(issues), 1, issues)
        d = issues[0]["decision"]
        raw = _skeleton_text(group, "第1章 开端")
        sliced = raw[d["offset"]:d["offset_end"]]
        self.assertEqual(sliced, "说",
                         "offset 必须切中骨架原文的那一个字, 实际切出 %r @%d"
                         % (sliced, d["offset"]))
        self.assertEqual(norm_equiv(sliced), norm_equiv(d["text"]))

    def test_offset_survives_multiline_and_blank_lines(self):
        """多段落 + 连续空行(清洗会压掉一部分)后 offset 仍要切准。"""
        base = ("第一段正文内容。\n\n\n\n"
                "第二段他说道再见。\n\n"
                "第三段正文内容。")
        other = ("第一段正文内容。\n\n\n\n"
                 "第二段他笑道再见。\n\n"
                 "第三段正文内容。")
        group = [_book("A.txt", [("第1章", base)]),
                 _book("B.txt", [("第1章", other)])]
        d = _decs(review.cross_scan(group, ai_enabled=True))[0]
        raw = _skeleton_text(group, "第1章")
        self.assertEqual(raw[d["offset"]:d["offset_end"]], "说")

    def test_offset_survives_fullwidth_chars(self):
        """全角字符在归一里被转换, offset 仍必须指向原文字节位置。"""
        base = "他说ＡＢＣ很好。正文" * 20
        other = "他说ＸＹＺ很好。正文" * 20
        group = [_book("A.txt", [("第1章", base)]),
                 _book("B.txt", [("第1章", other)])]
        issues = review.cross_scan(group, ai_enabled=True)
        decs = _decs(issues)
        self.assertTrue(decs)
        raw = _skeleton_text(group, "第1章")
        for d in decs:
            sliced = raw[d["offset"]:d["offset_end"]]
            self.assertEqual(norm_equiv(sliced), norm_equiv(d["text"]),
                             "全角场景 offset 错位: %r vs %r"
                             % (sliced, d["text"]))

    def test_context_matches_raw_around_offset(self):
        base = "起点" * 20 + "他说道" + "终点" * 20
        other = "起点" * 20 + "他笑道" + "终点" * 20
        group = [_book("A.txt", [("第1章", base)]),
                 _book("B.txt", [("第1章", other)])]
        d = _decs(review.cross_scan(group, ai_enabled=True))[0]
        raw = _skeleton_text(group, "第1章")
        ctx = d["context"]
        # 上下文应是原文的真实邻接片段
        self.assertIn("起", ctx["before"])
        self.assertIn("点", ctx["after"][:5] or ctx["before"])
        self.assertLessEqual(len(ctx["before"]), review._CTX)
        self.assertLessEqual(len(ctx["after"]), review._CTX)


class NwayPackTests(unittest.TestCase):
    def test_three_versions_all_in_options(self):
        group = [_book("A.txt", [("第1章", "甲说。" + "号" * 40)]),
                 _book("B.txt", [("第1章", "甲笑。" + "号" * 40)]),
                 _book("C.txt", [("第1章", "甲哭。" + "号" * 40)])]
        d = _decs(review.cross_scan(group, ai_enabled=True))[0]
        ids = [v["id"] for v in d["versions"]]
        self.assertEqual(ids, ["A", "B", "C"])
        texts = [v["text"] for v in d["versions"]]
        self.assertEqual(len(set(texts)), 3, texts)
        skel = [v["id"] for v in d["versions"] if v["is_skeleton"]]
        self.assertEqual(len(skel), 1)

    def test_version_ids_are_letters_not_indices(self):
        """版本 id 必须是字母, 解析时按字符串反查(不能用数组下标)。"""
        group = [_book("A.txt", [("第1章", "甲说。" + "号" * 40)]),
                 _book("B.txt", [("第1章", "甲笑。" + "号" * 40)]),
                 _book("C.txt", [("第1章", "甲哭。" + "号" * 40)])]
        d = _decs(review.cross_scan(group, ai_enabled=True))[0]
        for v in d["versions"]:
            self.assertRegex(v["id"], r"^[A-Z]\d*$")
            self.assertIsInstance(v["id"], str)

    def test_skeleton_is_longest_chapter(self):
        long_body = "正文内容" * 100
        short_body = "正文内容" * 50
        group = [_book("short.txt", [("第1章", short_body + "短")]),
                 _book("long.txt", [("第1章", long_body + "长")])]
        d = _decs(review.cross_scan(group, ai_enabled=True))[0]
        skel = [v for v in d["versions"] if v["is_skeleton"]][0]
        self.assertEqual(skel["file"], "long.txt")


class ContinuousSpanTests(unittest.TestCase):
    def test_long_contiguous_diff_is_one_spot(self):
        """3000 字的连续整段改写必须聚成 1 处, 而不是几百处。"""
        head, tail = "起始。" + "共" * 200, "结尾。" + "同" * 200
        a = head + "甲" * 3000 + tail
        b = head + "乙" * 3000 + tail
        group = [_book("A.txt", [("第1章", a)]), _book("B.txt", [("第1章", b)])]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertEqual(len(issues), 1, "连续差异应聚为 1 处, 实际 %d" % len(issues))

    def test_one_char_diff_reported(self):
        group = [_book("A.txt", [("第1章", "他说道。" + "正文" * 50)]),
                 _book("B.txt", [("第1章", "他笑道。" + "正文" * 50)])]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["decision"]["text"], "说")

    def test_multi_spots_reported_separately(self):
        a = "一X二X三X四X五"
        b = "一A二A三A四A五"
        group = [_book("A.txt", [("第1章", a)]), _book("B.txt", [("第1章", b)])]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertEqual(len(issues), 4, issues)


class VolumeGateTests(unittest.TestCase):
    def test_stub_version_excluded_not_option(self):
        """全书体量 < 最大版 50% → 进 excluded, 不进 versions 备选。"""
        full = "完整正文内容。" * 500
        stub = "残缺。" * 40
        group = [_book("stub.txt", [("第1章", stub)]),
                 _book("full.txt", [("第1章", full)]),
                 _book("full2.txt", [("第1章", full + "多一个字的差异。")])]
        issues = review.cross_scan(group, ai_enabled=True)
        decs = _decs(issues)
        self.assertTrue(decs)
        d = decs[0]
        option_files = {v["file"] for v in d["versions"]}
        self.assertNotIn("stub.txt", option_files, "残缺版不能进备选")
        self.assertTrue(d["excluded"], d)

    def test_locally_missing_chapter_still_in_options(self):
        """局部缺章(个别段为空)的版本**仍有资格**进备选 —— 只看全书体量。"""
        body = "正文内容。" * 200
        group = [_book("full.txt", [("第1章", body), ("第2章", body)]),
                 _book("partial.txt", [("第1章", body),
                                       ("第2章", body + "差异")])]
        d = _decs(review.cross_scan(group, ai_enabled=True))[0]
        files = {v["file"] for v in d["versions"]}
        self.assertEqual(files, {"full.txt", "partial.txt"})


class ParagraphAlignTests(unittest.TestCase):
    def test_txt_vs_epub_no_phantom_diffs(self):
        """TXT 一行一段 vs EPUB 段间多空行: 清洗后不应产生任何差异。"""
        txt = "第一段内容。\n第二段内容。\n第三段内容。"
        epub_like = "第一段内容。\n\n\n第二段内容。\n\n\n\n第三段内容。"
        group = [_book("A.txt", [("第1章", txt)]),
                 _book("B.epub", [("第1章", epub_like)])]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertEqual(issues, [], "排版差异不该上报: %s" % issues)

    def test_trailing_whitespace_no_diff(self):
        group = [_book("A.txt", [("第1章", "正文内容。  \n  下一段。")]),
                 _book("B.txt", [("第1章", "正文内容。\n下一段。")])]
        self.assertEqual(review.cross_scan(group, ai_enabled=True), [])


class NormalizationEquivalenceTests(unittest.TestCase):
    def test_fullwidth_no_diff(self):
        group = [_book("A.txt", [("第1章", "他说ＡＢＣ很好。" * 20)]),
                 _book("B.txt", [("第1章", "他说ABC很好。" * 20)])]
        self.assertEqual(review.cross_scan(group, ai_enabled=True), [])

    def test_traditional_no_diff(self):
        from core.textnorm import _t2s_char
        if _t2s_char("漢") == "漢":
            self.skipTest("opencc 不可用")
        group = [_book("A.txt", [("第1章", "漢字轉換測試。" * 20)]),
                 _book("B.txt", [("第1章", "汉字转换测试。" * 20)])]
        self.assertEqual(review.cross_scan(group, ai_enabled=True), [])

    def test_equivalence_can_be_disabled(self):
        group = [_book("A.txt", [("第1章", "他说ＡＢＣ很好。" * 20)]),
                 _book("B.txt", [("第1章", "他说ABC很好。" * 20)])]
        issues = review.cross_scan(group, norm_enabled=False, ai_enabled=True)
        # 关掉等价层后全角差异仍被 norm_text 的 NFKC 抹平(排版层), 所以仍无差异
        self.assertEqual(issues, [])


class MissingChapterTests(unittest.TestCase):
    def test_gap_reported(self):
        group = [_book("A.txt", [("第1章", "x" * 300), ("第2章", "y" * 300)]),
                 _book("B.txt", [("第1章", "x" * 300)])]
        gaps = [i for i in review.cross_scan(group, ai_enabled=True) if i["kind"] == "gap"]
        self.assertTrue(gaps)


if __name__ == "__main__":
    unittest.main()
