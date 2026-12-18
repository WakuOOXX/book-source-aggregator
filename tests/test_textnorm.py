# -*- coding: utf-8 -*-
"""core.textnorm 单元测试(v1.45.0)。

重点守两条:
  1. 带下标版本与不带下标版本**逐例同口径** —— 一旦漂移, 交叉校验给出的
     上下文会在 repair 里定位失败(v1.44.1 踩过)。
  2. offset 三级映射能反查回原文 —— 决策表写的是原文坐标, 拿它切原始骨架
     文本必须切中同一处, 否则修复产物整段错位。
"""
import sys
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import textnorm as tn


class NormTextTests(unittest.TestCase):
    def test_fullwidth_letters_not_dropped(self):
        """全角字母/数字必须转半角后保留 —— 原实现直接过滤成空串。"""
        self.assertEqual(tn.norm_text("ＡＢＣ"), "ABC")
        self.assertEqual(tn.norm_text("１２３"), "123")
        self.assertEqual(tn.norm_text("他说ＡＢＣ１２３次"), "他说ABC123次")

    def test_extended_b_cjk_kept(self):
        """CJK 扩展 B 区生僻字不能被当成标点丢掉。"""
        self.assertEqual(tn.norm_text("𠀀字"), "𠀀字")

    def test_entities_unescaped(self):
        self.assertEqual(tn.unescape_entities("&#183;"), "·")
        self.assertEqual(tn.unescape_entities("&amp;amp;"), "&")
        self.assertEqual(tn.norm_text("a&#183;b"), "ab")

    def test_punctuation_and_space_removed(self):
        self.assertEqual(tn.norm_text("他，说：“好”。"), "他说好")

    def test_indexed_matches_plain(self):
        """带下标版本必须与不带下标版本同口径(逐例)。"""
        cases = [
            "他沿着楼(本章未完！)梯走了上去。",
            "ＡＢＣ１２３混合，标点！",
            "a&#183;b&amp;amp;c",
            "𠀀生僻字测试",
            "",
            "  空白   \n\n 换行  ",
            "&#183;&#183;&#183;",
        ]
        for s in cases:
            norm, idx = tn.norm_text_indexed(s)
            self.assertEqual(norm, tn.norm_text(s), repr(s))
            self.assertEqual(len(norm), len(idx), repr(s))
            # 每个归一字符都必须真的对应原文里的那个字符
            for pos, raw_i in enumerate(idx):
                self.assertLess(raw_i, len(s), repr(s))
                ch = s[raw_i]
                self.assertEqual(tn.norm_text(ch) or ch, norm[pos],
                                 "%r @%d" % (s, pos))


class AlignNormalizeTests(unittest.TestCase):
    def test_blank_lines_collapsed_to_one(self):
        got = tn.align_normalize("a\n\n\n\n\nb")
        self.assertEqual(got, "a\n\nb")

    def test_single_blank_line_kept(self):
        """单空行是段落结构, 不能压没。"""
        self.assertEqual(tn.align_normalize("a\n\nb"), "a\n\nb")

    def test_line_edges_stripped(self):
        self.assertEqual(tn.align_normalize("  a  \n   b  "), "a\nb")

    def test_inner_whitespace_squeezed(self):
        self.assertEqual(tn.align_normalize("a   b\tc"), "a b c")

    def test_crlf_normalized(self):
        self.assertEqual(tn.align_normalize("a\r\nb"), "a\nb")

    def test_index_map_points_at_raw(self):
        raw = "  第一段  \n\n\n\n  第二段  "
        clean, idx = tn.align_normalize_indexed(raw)
        self.assertEqual(clean, "第一段\n\n第二段")
        self.assertEqual(len(clean), len(idx))
        # 非空白字符必须映射回原文里同一个字符
        for pos, raw_i in enumerate(idx):
            if clean[pos] != "\n":
                self.assertEqual(raw[raw_i], clean[pos], pos)

    def test_txt_and_epub_shapes_align(self):
        """TXT(一行一段)与 EPUB(<p> 已转成段)清洗后应得到同样的对齐结果。"""
        txt = "第一段内容。\n\n第二段内容。\n\n第三段内容。"
        epub_like = "第一段内容。\n\n\n第二段内容。\n\n\n\n第三段内容。"
        self.assertEqual(tn.align_normalize(txt), tn.align_normalize(epub_like))


class NormEquivTests(unittest.TestCase):
    def test_fullwidth_halfwidth_equivalent(self):
        self.assertEqual(tn.norm_equiv("ＡＢＣ１２３"), tn.norm_equiv("ABC123"))

    def test_traditional_simplified_equivalent(self):
        """繁简等价: opencc 不可用时此用例跳过(降级为原样, 不该判失败)。"""
        if tn._t2s_char("漢") == "漢":
            self.skipTest("opencc 不可用, 繁简转换已降级")
        self.assertEqual(tn.norm_equiv("漢字轉換"), tn.norm_equiv("汉字转换"))

    def test_zero_width_removed(self):
        self.assertEqual(tn.norm_equiv("他\u200b好"), tn.norm_equiv("他好"))

    def test_punctuation_and_whitespace_equivalent(self):
        self.assertEqual(tn.norm_equiv("他，说 好。"), tn.norm_equiv("他说好"))

    def test_digits_switch(self):
        off = tn.norm_equiv("第十二章", digits=False)
        on = tn.norm_equiv("第12章", digits=True)
        self.assertEqual(on, tn.norm_equiv("第十二章", digits=True))
        self.assertNotEqual(off, on)

    def test_disabled_keeps_script_distinct(self):
        """关掉等价层后繁简不再等价(但全半角仍等价 —— 那是排版层)。"""
        if tn._t2s_char("漢") == "漢":
            self.skipTest("opencc 不可用")
        off_t = tn.norm_equiv("漢字", enabled=False)
        off_s = tn.norm_equiv("汉字", enabled=False)
        self.assertNotEqual(off_t, off_s)
        self.assertEqual(tn.norm_equiv("ＡＢＣ", enabled=False),
                         tn.norm_equiv("ABC", enabled=False))

    def test_entities_always_unescaped(self):
        """实体还原不受开关控制: 关掉等价层也照样还原。"""
        self.assertEqual(tn.norm_equiv("a&#183;b", enabled=False),
                         tn.norm_equiv("a·b", enabled=False))


class IndexedOffsetTests(unittest.TestCase):
    """offset 三级映射: 归一位置 → 清洗位置 → 原文位置。"""

    def setUp(self):
        self.raw = "  他说道  \n\n\n  然后离开了房间。"
        self.clean, self.clean_to_raw = tn.align_normalize_indexed(self.raw)

    def test_equiv_indexed_three_maps_same_length(self):
        equiv, to_clean, to_raw = tn.norm_equiv_indexed(
            self.clean, raw_of=self.clean_to_raw)
        self.assertEqual(len(equiv), len(to_clean))
        self.assertEqual(len(equiv), len(to_raw))

    def test_offset_slices_raw_exactly(self):
        """关键守卫: 用映射回原文的下标切原文, 得到的串归一后应等于目标串。"""
        equiv, to_clean, to_raw = tn.norm_equiv_indexed(
            self.clean, raw_of=self.clean_to_raw)
        target = "然后离开了房间"
        pos = equiv.find(target)
        self.assertGreaterEqual(pos, 0, equiv)
        start, end = tn.raw_span_of_equiv(pos, pos + len(target), to_raw)
        sliced = self.raw[start:end]
        self.assertEqual(tn.norm_equiv(sliced), tn.norm_equiv(target))

    def test_offset_without_raw_map_is_identity(self):
        equiv, to_clean, to_raw = tn.norm_equiv_indexed("他说道")
        self.assertEqual(to_clean, to_raw)
        self.assertEqual(equiv, "他说道")

    def test_raw_span_empty_on_empty_map(self):
        self.assertEqual(tn.raw_span_of_equiv(0, 3, []), (0, 0))

    def test_full_pipeline_with_fullwidth(self):
        """全角字符进入归一后, offset 仍能切回原文的原始字节位置。"""
        raw = "他说ＡＢＣ很好"
        clean, c2r = tn.align_normalize_indexed(raw)
        equiv, _, to_raw = tn.norm_equiv_indexed(clean, raw_of=c2r)
        pos = equiv.find("ABC")
        self.assertGreaterEqual(pos, 0, equiv)
        start, end = tn.raw_span_of_equiv(pos, pos + 3, to_raw)
        # 原文这里是三个全角字母
        self.assertEqual(raw[start:end], "ＡＢＣ")


class OpenccFallbackTests(unittest.TestCase):
    def test_missing_opencc_degrades_without_raising(self):
        """opencc 缺失时降级为原样返回, 绝不抛异常。"""
        old_obj, old_failed = tn._T2S["obj"], tn._T2S["failed"]
        old_cache = dict(tn._T2S_CACHE)
        try:
            tn._T2S["obj"] = None
            tn._T2S["failed"] = True          # 模拟导入失败后的状态
            tn._T2S_CACHE.clear()
            self.assertEqual(tn._t2s_char("漢"), "漢")
            self.assertEqual(tn.norm_equiv("漢字"), tn.norm_equiv("漢字"))
        finally:
            tn._T2S["obj"], tn._T2S["failed"] = old_obj, old_failed
            tn._T2S_CACHE.clear()
            tn._T2S_CACHE.update(old_cache)

    def test_import_error_degrades(self):
        """ImportError 场景(opencc 未安装): 首次调用不抛, 原样返回。"""
        old_obj, old_failed = tn._T2S["obj"], tn._T2S["failed"]
        old_cache = dict(tn._T2S_CACHE)
        real_import = __builtins__["__import__"] if isinstance(
            __builtins__, dict) else __builtins__.__import__

        def fake_import(name, *a, **kw):
            if name == "opencc":
                raise ImportError("no opencc")
            return real_import(name, *a, **kw)

        try:
            tn._T2S["obj"] = None
            tn._T2S["failed"] = False
            tn._T2S_CACHE.clear()
            with unittest.mock.patch("builtins.__import__",
                                     side_effect=fake_import):
                self.assertEqual(tn._t2s_char("轉"), "轉")
            self.assertTrue(tn._T2S["failed"], "导入失败后应置降级标记")
        finally:
            tn._T2S["obj"], tn._T2S["failed"] = old_obj, old_failed
            tn._T2S_CACHE.clear()
            tn._T2S_CACHE.update(old_cache)


class PinyinStripTests(unittest.TestCase):
    """v1.46.0: 括号注音剔除(只用于比对层, 不影响产物)。"""

    def test_round_and_square_brackets(self):
        self.assertEqual(tn.strip_pinyin("饕餮(tāo tiè)现身"),
                         "饕餮现身")
        self.assertEqual(tn.strip_pinyin("饕餮[tāo tiè]现身"),
                         "饕餮现身")
        self.assertEqual(tn.strip_pinyin("饕餮（tāo tiè）现身"),
                         "饕餮现身")

    def test_normal_parenthesis_kept(self):
        """正常中文括注不能被误删。"""
        for s in ("他说(他笑了)一句", "（第一部）开始", "（注：此处有误）"):
            self.assertEqual(tn.strip_pinyin(s), s, s)

    def test_indexed_map_stays_aligned(self):
        raw = "前文饕餮(tāo tiè)后文"
        text, idx = tn.strip_pinyin_indexed(raw)
        self.assertEqual(text, "前文饕餮后文")
        self.assertEqual(len(text), len(idx))
        for pos, raw_i in enumerate(idx):
            self.assertEqual(raw[raw_i], text[pos], pos)

    def test_no_pinyin_is_identity(self):
        self.assertEqual(tn.strip_pinyin("普通正文。"), "普通正文。")


class WhitespaceEquivalenceTests(unittest.TestCase):
    """v1.46.0 用户红线: 比对时忽略空白符、压缩空行。"""

    def test_tab_and_fullwidth_space_ignored(self):
        self.assertEqual(tn.align_normalize("a\t\tb\u3000\u3000c"),
                         "a b c")

    def test_many_blank_lines_collapsed(self):
        for s in ("a\n\n\n\nb", "a\n \n\t\n\u3000\nb", "a\n\n \n\n\nb"):
            self.assertEqual(tn.align_normalize(s), "a\n\nb", repr(s))

    def test_equiv_drops_all_whitespace(self):
        self.assertEqual(tn.norm_equiv("他 说 \t 好 。"),
                         tn.norm_equiv("他说好。"))


class PackagedDependencyTests(unittest.TestCase):
    """opencc 引入的连带配置: spec / README / bat 三处都要有。"""

    def test_spec_lists_opencc_and_drops_dmp(self):
        spec = (ROOT / "installer" / "backend.spec").read_text(
            encoding="utf-8")
        self.assertIn('"opencc"', spec)
        self.assertNotIn('"diff_match_patch"', spec)
        self.assertNotIn('"core.merge"', spec)

    def test_readme_lists_opencc_not_dmp(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("opencc", readme)
        self.assertNotIn("diff-match-patch", readme)

    def test_build_bat_installs_opencc(self):
        bat = (ROOT / "build-installer.bat").read_text(
            encoding="utf-8", errors="replace")
        self.assertIn("opencc", bat)
        self.assertNotIn("diff-match-patch", bat)

    def test_spec_packages_typo_data(self):
        """v1.46.0: 错别字词典必须打进安装包, 否则词库退化成 4 条兜底。"""
        spec = (ROOT / "installer" / "backend.spec").read_text(
            encoding="utf-8")
        self.assertIn("core", spec)
        self.assertIn("data", spec)
        self.assertIn("typo_datas", spec)
        # 数据目录真的存在且三份文件齐全
        d = ROOT / "core" / "data"
        for name in ("typo_pairs.json", "typo_suspect.json", "typo_deny.json"):
            self.assertTrue((d / name).is_file(), "缺 %s" % name)


if __name__ == "__main__":
    unittest.main()
