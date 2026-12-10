# -*- coding: utf-8 -*-
"""S11/S12: 变体停用表 + 错别字词典两层(内置 + 用户覆盖 + 上下文优先)。"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config as cfg_mod
from core import repair, review
from legado import engine


class VariantStopwordTests(unittest.TestCase):
    def test_modifier_words_not_variants(self):
        """精校/全本 这类修饰词不进变体(否则会误判无关书为相关)。"""
        for key, bad in (("《诡秘之主》精校", "精校"),
                         ("斗破苍穹 全本", "全本"),
                         ("剑来 完结", "完结")):
            vs = engine.make_key_variants(key)
            self.assertNotIn(bad, vs, vs)

    def test_two_char_title_kept(self):
        """2 字书名不能被停用表吃掉(它本身是有效检索词)。"""
        vs = engine.make_key_variants("剑来 作者")
        self.assertIn("剑来", vs)

    def test_rel_terms_keeps_original_when_no_variants(self):
        from core import search
        self.assertEqual(search.rel_terms("剑来"), ["剑来"])

    def test_variants_still_useful_for_real_keywords(self):
        vs = engine.make_key_variants("斗破苍穹 天蚕土豆")
        self.assertIn("斗破苍穹", vs)
        self.assertIn("天蚕土豆", vs)


class TypoDictTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self._old = cfg_mod.SOURCE_DIR
        cfg_mod.SOURCE_DIR = self.dir
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})

    def tearDown(self):
        cfg_mod.SOURCE_DIR = self._old
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})

    def test_builtin_pairs_without_user_file(self):
        pairs, ctx = review.load_typo_dict()
        words = {w for w, _r in pairs}
        self.assertIn("其它", words)
        self.assertTrue(ctx)

    def test_user_pairs_override_builtin(self):
        (self.dir / "typo_dict.json").write_text(json.dumps({
            "pairs": [["其它", "其它正确写法"], ["新错", "新对"]]},
            ensure_ascii=False), encoding="utf-8")
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})
        pairs, _ctx = review.load_typo_dict()
        d = dict(pairs)
        self.assertEqual(d["其它"], "其它正确写法")     # 用户优先
        self.assertEqual(d["新错"], "新对")             # 新条目生效

    def test_corrupt_user_file_falls_back(self):
        (self.dir / "typo_dict.json").write_text("{ not json", encoding="utf-8")
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})
        pairs, _ctx = review.load_typo_dict()           # 不抛
        self.assertIn("其它", {w for w, _r in pairs})

    def test_bad_regex_in_user_context_skipped(self):
        (self.dir / "typo_dict.json").write_text(json.dumps({
            "context": [["[unclosed", "x"]]}, ensure_ascii=False),
            encoding="utf-8")
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})
        _pairs, ctx = review.load_typo_dict()           # 不抛
        self.assertTrue(ctx)

    def test_context_rule_reported_by_local_scan(self):
        issues = review.local_scan("书", [("第1章", "他做为所欲为地笑了起来。" * 5)])
        # 上下文规则单独报一条, 且不产 pair(只报不改)
        ctx_issues = [i for i in issues
                      if i["kind"] == "typo" and "上下文" in i["text"]]
        self.assertTrue(ctx_issues, issues)
        self.assertIsNone(ctx_issues[0].get("pair"))

    def test_zuowei_not_blindly_replaced(self):
        """'做为所欲为' 不能被 pairs 无条件改成 '作为所欲为'。"""
        out, why = repair._replace_text("他做为所欲为。", "typo")
        self.assertIn("做为所欲为", out, "上下文未命中不该整表替换")
        self.assertIsNotNone(why)

    def test_safe_pairs_still_replaced(self):
        out, why = repair._replace_text("其它事情。", "typo")
        self.assertIn("其他事情", out)
        self.assertIsNone(why)

    def test_single_char_pairs_report_only(self):
        """单字对只报不改: local_scan 的 fix 应为 None(不产生自动替换)且带提示。"""
        (self.dir / "typo_dict.json").write_text(json.dumps({
            "pairs": [["她", "他"]]}, ensure_ascii=False), encoding="utf-8")
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})
        issues = review.local_scan("书", [("第1章", "她说。" * 30)])
        typos = [i for i in issues if i["kind"] == "typo"
                 and i.get("pair") == ["她", "他"]]
        self.assertTrue(typos, issues)
        self.assertIsNone(typos[0]["fix"])
        self.assertIn("单字", typos[0]["text"])


if __name__ == "__main__":
    unittest.main()
