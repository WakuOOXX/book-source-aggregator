# -*- coding: utf-8 -*-
"""v1.45.0: 本地规则决策表(offset 可用) + 修复版守卫。

修复功能此前**完全空转**: 交叉校验把 offset 放在 issue["decision"] 子对象里,
前端 DTO 不解析该字段, build_repair_variant 拿不到 offset 就逐条 warning 跳过,
产出的"修复版" = 骨架原样复制。本文件守三条红线:

  1. 本地规则(错字/行内水印)也产出带 offset 的 decision, 修复版含真实修改;
  2. 切片守卫严格比对 versions[is_skeleton].text —— **不能用 decision["text"]**
     (它会被 AI 裁决覆盖成替换后的文本, 拿它比会把已裁决项全部误拒);
  3. ch_occ 区分同名章: 只按章名定位会恒落到第一个同名章上。
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import repair, review
from legado.export import export_txt

FILL = "夜色沉了下来，风从窗缝里钻进来，烛火晃了两晃。"


def _model(title, chapters, author="某人", source="源X"):
    return {"title": title, "author": author, "source": source,
            "total": len(chapters), "ok": len(chapters),
            "chapters": [{"name": n, "text": t} for n, t in chapters]}


def _dn(title, chapters, d, suffix=""):
    return export_txt(_model(title, chapters), str(d), suffix=suffix)


class LocalDecisionTests(unittest.TestCase):
    """本地规则产出的 decision 必须带 offset, 且能真正改到修复版里。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_local_")
        self.addCleanup(self._tmp.cleanup)
        self.d = Path(self._tmp.name)

    def _scan(self, chapters, name="书", skel="书_源A.txt"):
        return review.local_scan(name, chapters, skeleton_file=skel)

    def test_typo_emits_one_decision_per_occurrence(self):
        body = "他做了其它安排。别的其它事情也来了。"
        issues = self._scan([("第1章", body)])
        typos = [i for i in issues if i["kind"] == "typo" and "decision" in i]
        self.assertEqual(len(typos), 2, typos)
        for it in typos:
            d = it["decision"]
            self.assertEqual(body[d["offset"]:d["offset_end"]], "其它")
            self.assertEqual(d["text"], "其他")          # 替换后的文本
            self.assertEqual(d["action"], "replace")

    def test_decision_versions_carry_original_slice(self):
        """原文切片只在 versions[is_skeleton].text —— 守卫只认它。"""
        body = "他做了其它安排。"
        it = next(i for i in self._scan([("第1章", body)])
                  if i["kind"] == "typo" and "decision" in i)
        d = it["decision"]
        skel = [v for v in d["versions"] if v["is_skeleton"]]
        self.assertEqual(len(skel), 1)
        self.assertEqual(skel[0]["text"], "其它")
        self.assertEqual(skel[0]["file"], "书_源A.txt")

    def test_single_char_pair_reports_only_no_decision(self):
        """单字对只报不改: 整章全换风险, 不给 decision。

        内置 TYPO_PAIRS 全是多字词, 这里注入一对单字才测得到。
        """
        import re as _re
        with patch.object(review, "load_typo_dict",
                          return_value=([("她", "他")],
                                        [(_re.compile("她(?=说)"), None)])):
            issues = review.local_scan("书", [("第1章", "她说。" * 30)])
        typos = [i for i in issues if i["kind"] == "typo"]
        self.assertTrue(typos, issues)
        self.assertTrue(all("decision" not in i for i in typos), typos)

    def test_context_rule_spot_gets_no_decision(self):
        """"做为所欲为" 命中上下文规则 → 该处不自动替换, 只报。"""
        issues = review.local_scan("书", [("第1章", "他做为所欲为地笑了起来。" * 3)])
        auto = [i for i in issues
                if i["kind"] == "typo" and "decision" in i]
        self.assertEqual(auto, [], "上下文规则命中处不该产出自动决策")

    def test_local_decisions_are_not_sent_to_ai(self):
        """本地决策量太大且无歧义, 不进 AI 裁决(否则打爆额度)。"""
        issues = self._scan([("第1章", "其它" * 50)])
        targets = [it for it in issues
                   if isinstance(it.get("decision"), dict)
                   and not it.get("local")]
        self.assertEqual(targets, [], "本地决策不应进入 AI 裁决队列")

    def test_repair_variant_applies_local_decisions(self):
        """端到端: 报告里的本地 decision → 修复版含真实修改。"""
        body = "他做了其它安排。" + FILL * 5
        p = _dn("书", [("第1章", body)], self.d, "_源A")
        issues = self._scan([("第1章", body)])
        decs = [i["decision"] for i in issues if "decision" in i]
        self.assertTrue(decs)
        out = repair.build_repair_variant([p], decs,
                                          out_dir=str(self.d / "repaired"))
        self.assertEqual(out["applied"], len(decs), out["warnings"])
        fixed = review.read_book(out["book"])["chapters"][0][1]
        self.assertIn("其他安排", fixed)
        self.assertNotIn("其它", fixed)
        # 原文件一字不动
        self.assertEqual(review.read_book(p)["chapters"][0][1], body)


class SliceGuardTests(unittest.TestCase):
    """切片守卫: 只认 versions[is_skeleton].text, 绝不用 decision["text"]。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_guard_")
        self.addCleanup(self._tmp.cleanup)
        self.d = Path(self._tmp.name)
        self.body = "他说道。" + FILL * 5

    def _dec(self, off, end, expect, new, ch="第1章", occ=None):
        d = {"id": "x", "ch": ch, "action": "replace", "source": "本地",
             "text": new, "offset": off, "offset_end": end, "note": "",
             "versions": [{"id": "A", "file": "书.txt", "text": expect,
                           "is_skeleton": True}]}
        if occ is not None:
            d["ch_occ"] = occ
        return d

    def test_mismatch_is_rejected_not_silently_applied(self):
        """offset 指向的字与决策表记录不符 → 拒绝该条, 不盲切。"""
        p = _dn("书", [("第1章", self.body)], self.d)
        out = repair.build_repair_variant(
            [p], [self._dec(1, 2, "笑", "笑")],       # 记录的是"笑", 实际是"说"
            out_dir=str(self.d / "repaired"))
        self.assertEqual(out["applied"], 0)
        self.assertTrue(any("切片与决策表原文不符" in w for w in out["warnings"]),
                        out["warnings"])
        self.assertEqual(review.read_book(out["book"])["chapters"][0][1],
                         self.body, "被拒条目不该改动正文")

    def test_match_is_applied(self):
        p = _dn("书", [("第1章", self.body)], self.d)
        out = repair.build_repair_variant(
            [p], [self._dec(1, 2, "说", "笑")],
            out_dir=str(self.d / "repaired"))
        self.assertEqual(out["applied"], 1, out["warnings"])
        self.assertIn("他笑道。", review.read_book(out["book"])["chapters"][0][1])

    def test_guard_ignores_ai_overwritten_text(self):
        """decision["text"] 被 AI 覆盖成新文本时, 守卫仍按原文判定 → 不误拒。

        这是审计修正的核心: 拿 decision["text"] 比对会把所有已裁决项拒掉。
        """
        p = _dn("书", [("第1章", self.body)], self.d)
        d = self._dec(1, 2, "说", "笑")
        d["source"] = "AI"
        d["note"] = "AI 自写"
        out = repair.build_repair_variant([p], [d],
                                          out_dir=str(self.d / "repaired"))
        self.assertEqual(out["applied"], 1, out["warnings"])
        self.assertEqual(review.read_book(out["book"])["chapters"][0][1],
                         "他笑道。" + FILL * 5)


class SameNameChapterTests(unittest.TestCase):
    """ch_occ 区分同名章: 只按章名定位会恒落到第一个同名章上。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_occ_")
        self.addCleanup(self._tmp.cleanup)
        self.d = Path(self._tmp.name)
        self.a = "甲" * 60
        self.b = "乙" * 60

    def test_second_occurrence_is_targeted(self):
        """同名章必须靠 ch_occ 区分: 只按章名定位会落到第一个同名章上。

        read_book 会把**相邻**同名章合并(同章重复章头), 非相邻才保留两个。
        """
        p = _dn("书", [("第1章", self.a), ("第2章", "丙" * 60),
                       ("第1章", self.b)], self.d)
        chs = review.read_book(p)["chapters"]
        self.assertEqual([n for n, _ in chs], ["第1章", "第2章", "第1章"])
        d = {"id": "x", "ch": "第1章", "ch_occ": 1, "action": "replace",
             "source": "本地", "text": "丙", "offset": 0, "offset_end": 1,
             "note": "",
             "versions": [{"id": "A", "file": Path(p).name, "text": "乙",
                           "is_skeleton": True}]}
        out = repair.build_repair_variant([p], [d],
                                          out_dir=str(self.d / "repaired"))
        self.assertEqual(out["applied"], 1, out["warnings"])
        fixed = review.read_book(out["book"])["chapters"]
        self.assertEqual(fixed[0][1], self.a, "第一个同名章不该被改")
        self.assertTrue(fixed[2][1].startswith("丙"), fixed[2][1][:10])

    def test_cross_scan_decision_carries_ch_occ(self):
        """cross_scan 产出的 decision 必须带 ch_occ(跨文件定位靠它)。

        正文要够长: 交叉校验有全书体量闸(TEXT_RATIO), 过短的版本会被排除。
        v1.46.0: 未开 AI 时微小差异(<20 字)静默, 所以这里用大段差异触发决策。
        """
        good = "他推开门走了进去。她笑了笑，没有说话。" + FILL * 12
        bad = good.replace(
            "她笑了笑，没有说话。",
            "他站在原地很久没有动，脑子里反复想着刚才那句话，最后长叹一声。", 1)
        p1 = _dn("书", [("第一章 起", good)], self.d, "_源A")
        p2 = _dn("书", [("第一章 起", bad)], self.d, "_源B")
        hits = []
        # ai=True 只为打开"minor 也上报"分支(未配置 AI 时不会真发请求)。
        with patch.object(review, "load_ai_config", return_value={}):
            review.review_run([p1, p2], "cross",
                              lambda ev: hits.append(ev)
                              if ev[0] == "arhit" else None,
                              report_dir=self.d / "rep", ai=True)
        decs = [it["decision"] for _, (_, it) in hits
                if isinstance(it.get("decision"), dict)]
        self.assertTrue(decs, "两版存在语义差异, 应产出交叉决策")
        for d in decs:
            self.assertIn("ch_occ", d, "cross 决策缺 ch_occ")
            self.assertIsInstance(d["ch_occ"], int)


class RefetchGuardTests(unittest.TestCase):
    """补章: 不覆盖更完整的骨架章; 被覆盖章的决策必须跳过(offset 已失效)。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_refetch_")
        self.addCleanup(self._tmp.cleanup)
        self.d = Path(self._tmp.name)

    def test_does_not_overwrite_longer_skeleton_chapter(self):
        skel = _dn("书", [("第1章", "长" * 200)], self.d, "_源A")
        src = _dn("书", [("第1章", "短" * 20)], self.d, "_源B")
        out = repair.build_repair_variant(
            [skel, src], [],
            refetch=[{"ch": "第1章", "from_file": src}],
            out_dir=str(self.d / "repaired"))
        self.assertTrue(any("不比来源短" in w for w in out["warnings"]),
                        out["warnings"])
        self.assertIn("长" * 200, review.read_book(out["book"])["chapters"][0][1])

    def test_overwritten_chapter_skips_its_decisions(self):
        """补章整章替换后, 该章的 offset 全部失效 → 必须跳过。

        全局骨架取**全书**最长者, 所以要造"骨架全书更长、但该章更短"的组合,
        才会真的触发覆盖。
        """
        skel = _dn("书", [("第1章", "短" * 5), ("第2章", "长" * 400)],
                   self.d, "_源A")
        src = _dn("书", [("第1章", "长" * 300), ("第2章", "短" * 5)],
                  self.d, "_源B")
        d = {"id": "x", "ch": "第1章", "action": "replace", "source": "本地",
             "text": "X", "offset": 0, "offset_end": 1, "note": "",
             "versions": [{"id": "A", "file": Path(skel).name, "text": "短",
                           "is_skeleton": True}]}
        out = repair.build_repair_variant(
            [skel, src], [d],
            refetch=[{"ch": "第1章", "from_file": src}],
            out_dir=str(self.d / "repaired"))
        self.assertTrue(any("跳过" in w and "offset 已失效" in w
                            for w in out["warnings"]), out["warnings"])
        self.assertEqual(out["applied"], 1, "只算补章那一次")
        self.assertIn("长" * 300,
                      review.read_book(out["book"])["chapters"][0][1])


if __name__ == "__main__":
    unittest.main()
