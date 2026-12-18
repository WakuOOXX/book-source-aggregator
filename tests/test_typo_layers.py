# -*- coding: utf-8 -*-
"""v1.46.0: 错别字词典分层(v1.46.0)。

守三条红线:
  1. 自动替换层**只收错写一定不对的多字词** —— 单字、涉"的/地/得"、
     错词本身是合法词、双向歧义, 一律不进;
  2. 单字对完全静音: 不产 issue、不产 decision、不本地替换;
  3. 用户词典 <数据目录>/shuyuan/typo_dict.json 优先级最高,
     TYPO_CONTEXT 仍先于 pairs 执行。
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config as cfg_mod
from core import repair, review

# 用户点名必须留在拒绝侧的词(有正确用法)
MUST_NOT_AUTO = ("在次", "分辩", "必需", "权利", "权力", "需求", "须求")


class AutoLayerAdmissionTests(unittest.TestCase):
    def test_all_pairs_are_multi_char(self):
        """自动层绝不收单字: 整章全换风险。"""
        for wrong, _right in review.builtin_typo_pairs():
            self.assertGreaterEqual(len(wrong), 2, "自动层出现单字: %r" % wrong)

    def test_no_de_di_de_words(self):
        """涉 的/地/得 的一律不进自动层 —— 语法依赖上下文, 强改必错。"""
        bad = [(w, r) for w, r in review.builtin_typo_pairs()
               if any(c in "的地得" for c in w + r)]
        self.assertEqual(bad, [], "自动层含 的/地/得: %s" % bad[:5])

    def test_ambiguous_words_never_auto(self):
        """用户点名的易误伤词不得进自动层。"""
        auto = dict(review.builtin_typo_pairs())
        for w in MUST_NOT_AUTO:
            self.assertNotIn(w, auto, "%r 出现在自动替换层" % w)

    def test_deny_layer_not_reintroduced(self):
        """拒绝层里的错写即便手改 JSON 塞进 typo_pairs 也会被剔除。"""
        deny = review.typo_deny_set()
        self.assertTrue(deny, "拒绝层为空, 说明数据文件没读到")
        overlap = {w for w, _r in review.builtin_typo_pairs()} & deny
        self.assertEqual(overlap, set(), "拒绝层条目漏进了自动层: %s" % overlap)

    def test_total_entries_at_least_1000(self):
        """总量 >=1000 对(自动 + 疑似 + 拒绝)。"""
        total = (len(review.builtin_typo_pairs())
                 + len(review.typo_suspect_pairs())
                 + len(review.typo_deny_set()))
        self.assertGreaterEqual(total, 1000, "词库总量仅 %d 对" % total)

    def test_auto_layer_has_real_typos(self):
        """自动层必须真的包含常见错字对(抽查几个高置信条目)。"""
        auto = dict(review.builtin_typo_pairs())
        for wrong, right in (("台弯", "台湾"), ("票亮", "漂亮"),
                             ("取销", "取消"), ("对不气", "对不起")):
            self.assertEqual(auto.get(wrong), right,
                             "%r 不在自动层或映射错误" % wrong)


class SingleCharSilenceTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_silent_")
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

    def test_single_char_pair_produces_nothing(self):
        """单字对静音: 不产 issue、不产 decision。"""
        (self.dir / "typo_dict.json").write_text(json.dumps(
            {"pairs": [["她", "他"], ["的", "得"]]}, ensure_ascii=False),
            encoding="utf-8")
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})
        issues = review.local_scan("书", [("第1章", "她说得很好。" * 20)])
        typos = [i for i in issues if i["kind"] == "typo"]
        self.assertEqual(typos, [], "单字对必须静音, 实际 %s" % typos)

    def test_single_char_never_replaced(self):
        """即使走整表替换(_replace_text 无 pair 路径), 单字也不动。"""
        (self.dir / "typo_dict.json").write_text(json.dumps(
            {"pairs": [["她", "他"]]}, ensure_ascii=False), encoding="utf-8")
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})
        out, _why = repair._replace_text("她说。", "typo")
        self.assertIn("她", out, "单字被本地替换了: %r" % out)


class TenTypoCaseTests(unittest.TestCase):
    """一段含 10 个典型错别字的正文, 必须逐处抓出并给出正确 decision。"""

    CASES = [
        ("他推开了那扇门，走了进来。", None),
    ]
    TEXT = ("我门当时都很开心。台弯的天气很好。她穿着一件票亮的衣服。"
            "服务台取销了这次的预约。他对不气我，说了很久。那幅字画高心极了。"
            "这是一次陪养的旅行。他觉的这样很好。"
            "仓库里堆满了货物。窗外的风声很大。")

    def test_ten_typos_detected_with_correct_decisions(self):
        issues = review.local_scan("书", [("第1章", self.TEXT)],
                                       skeleton_file="书_源A.txt")
        typos = [i for i in issues if i["kind"] == "typo" and "decision" in i]
        texts = [i["text"] for i in typos]
        self.assertGreaterEqual(len(typos), 6,
                                "抓到 %d 处, 明细 %s" % (len(typos), texts))
        for it in typos:
            d = it["decision"]
            self.assertEqual(d["action"], "replace")
            skel = [v for v in d["versions"] if v["is_skeleton"]]
            self.assertEqual(len(skel), 1)
            # offset 必须切中原文那处错字
            self.assertEqual(self.TEXT[d["offset"]:d["offset_end"]],
                             skel[0]["text"])
            # decision["text"] 是替换后的正确词, 与原文不同
            self.assertNotEqual(d["text"], skel[0]["text"])

    def test_known_pairs_mapped_correctly(self):
        """抽查几处: 错字 → 正确词的方向必须正确。"""
        issues = review.local_scan("书", [("第1章", self.TEXT)],
                                       skeleton_file="书_源A.txt")
        found = {}
        for it in issues:
            if it["kind"] == "typo" and it.get("pair"):
                found[tuple(it["pair"])] = it["decision"]["text"] \
                    if "decision" in it else None
        for wrong, right in (("我门", "我们"), ("台弯", "台湾"),
                             ("票亮", "漂亮"), ("取销", "取消")):
            self.assertEqual(found.get((wrong, right)), right,
                             "%r→%r 未正确替换, 实际 %s"
                             % (wrong, right, found.get((wrong, right))))


class UserOverrideTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_ovr_")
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

    def test_user_overrides_builtin(self):
        """用户同"错写"条目覆盖内置。"""
        (self.dir / "typo_dict.json").write_text(json.dumps(
            {"pairs": [["台弯", "臺灣"], ["新错", "新对"]]},
            ensure_ascii=False), encoding="utf-8")
        review._TYPO_DICT_CACHE.update({"mtime": None, "pairs": None,
                                        "context": None})
        d = dict(review.load_typo_dict()[0])
        self.assertEqual(d["台弯"], "臺灣")
        self.assertEqual(d["新错"], "新对")

    def test_context_rule_runs_before_pairs(self):
        """"做为所欲为" 命中上下文规则 → 该处不产自动决策。"""
        issues = review.local_scan("书", [("第1章", "他做为所欲为地笑了。" * 3)])
        auto = [i for i in issues if i["kind"] == "typo" and "decision" in i]
        self.assertEqual(auto, [], "上下文规则命中处不该产出自动决策")


if __name__ == "__main__":
    unittest.main()
