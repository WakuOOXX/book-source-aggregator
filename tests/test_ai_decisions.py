# -*- coding: utf-8 -*-
"""S7: AI 逐处裁决协议(四选一 + 极严解析 + 本地安全校验 + 重发 + rejected)。"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import review


def _vs():
    return [{"id": "A", "file": "A.txt", "text": "他说道", "is_skeleton": True},
            {"id": "B", "file": "B.txt", "text": "他笑道"}]


def _item(i="c1-d01"):
    return {"id": i, "ch": "第1章", "scope": "处", "action": "keep",
            "source": "本地", "text": "说", "confidence": None, "note": "",
            "context": {"before": "他", "after": "道"}, "offset": 1,
            "offset_end": 2, "norm_offset": 1,
            "versions": _vs(), "excluded": []}


class ParseTests(unittest.TestCase):
    def test_keep_ok(self):
        got = review.parse_ai_decisions(
            '[{"id":"a","decision":"keep_B","custom_text":"No","confidence":0.9}]',
            ["a"])
        self.assertEqual(got[0]["decision"], "keep_B")
        self.assertEqual(got[0]["confidence"], 0.9)

    def test_keep_with_text_rejected(self):
        """decision 非 No 时 custom_text 必须是 "No"。"""
        self.assertIsNone(review.parse_ai_decisions(
            '[{"id":"a","decision":"keep_B","custom_text":"他笑道"}]', ["a"]))

    def test_no_without_text_rejected(self):
        self.assertIsNone(review.parse_ai_decisions(
            '[{"id":"a","decision":"No"}]', ["a"]))
        self.assertIsNone(review.parse_ai_decisions(
            '[{"id":"a","decision":"No","custom_text":"   "}]', ["a"]))

    def test_no_with_text_ok(self):
        got = review.parse_ai_decisions(
            '[{"id":"a","decision":"No","custom_text":"他低声道"}]', ["a"])
        self.assertEqual(got[0]["custom_text"], "他低声道")

    def test_drop_all_ok(self):
        got = review.parse_ai_decisions(
            '[{"id":"a","decision":"drop_all","custom_text":"No"}]', ["a"])
        self.assertEqual(got[0]["decision"], "drop_all")

    def test_id_mismatch_rejected(self):
        self.assertIsNone(review.parse_ai_decisions(
            '[{"id":"b","decision":"No","custom_text":"x"}]', ["a"]))

    def test_order_mismatch_rejected(self):
        self.assertIsNone(review.parse_ai_decisions(
            '[{"id":"b","decision":"drop_all","custom_text":"No"},'
            '{"id":"a","decision":"drop_all","custom_text":"No"}]', ["a", "b"]))

    def test_count_mismatch_rejected(self):
        self.assertIsNone(review.parse_ai_decisions(
            '[{"id":"a","decision":"drop_all","custom_text":"No"}]',
            ["a", "b"]))

    def test_unknown_decision_rejected(self):
        self.assertIsNone(review.parse_ai_decisions(
            '[{"id":"a","decision":"merge","custom_text":"No"}]', ["a"]))
        # keep_Z 的 Z 不在该条 versions 里 → 拒收(必须传 id_to_versions)
        self.assertIsNone(review.parse_ai_decisions(
            '[{"id":"a","decision":"keep_Z","custom_text":"No"}]', ["a"],
            id_to_versions={"a": ["A", "B"]}))
        # 同一输出, Z 若确实存在则应通过
        self.assertIsNotNone(review.parse_ai_decisions(
            '[{"id":"a","decision":"keep_Z","custom_text":"No"}]', ["a"],
            id_to_versions={"a": ["Z"]}))

    def test_fenced_json_ok(self):
        got = review.parse_ai_decisions(
            '```json\n[{"id":"a","decision":"drop_all","custom_text":"No"}]\n```',
            ["a"])
        self.assertIsNotNone(got)

    def test_garbage_rejected(self):
        self.assertIsNone(review.parse_ai_decisions("我建议保留 A 版", ["a"]))
        self.assertIsNone(review.parse_ai_decisions("", ["a"]))


class ValidateTests(unittest.TestCase):
    def test_empty_rejected(self):
        self.assertFalse(review.validate_decision(
            {"decision": "No", "custom_text": ""}, _vs())[0])
        self.assertFalse(review.validate_decision(
            {"decision": "No", "custom_text": "  \n "}, _vs())[0])

    def test_error_page_rejected(self):
        ok, why = review.validate_decision(
            {"decision": "No", "custom_text": "页面不存在"}, _vs())
        self.assertFalse(ok)
        self.assertIn("错误页", why)

    def test_too_long_rejected(self):
        ok, why = review.validate_decision(
            {"decision": "No", "custom_text": "说" * 100}, _vs())
        self.assertFalse(ok)
        self.assertIn("3 倍", why)

    def test_too_short_rejected(self):
        vs = [{"id": "A", "text": "这是一段很长的原文内容", "is_skeleton": True}]
        ok, why = review.validate_decision(
            {"decision": "No", "custom_text": "短"}, vs)
        self.assertFalse(ok)
        self.assertIn("10%", why)

    def test_json_markdown_rejected(self):
        for bad in ('{"a":1}', "[1,2]", "```json", "# 标题"):
            ok, _ = review.validate_decision(
                {"decision": "No", "custom_text": bad}, _vs())
            self.assertFalse(ok, bad)

    def test_normal_text_ok(self):
        self.assertTrue(review.validate_decision(
            {"decision": "No", "custom_text": "他低声说道"}, _vs())[0])

    def test_keep_not_text_checked(self):
        """keep_x/drop_all 的文本来自原文, 跳过长度校验。"""
        self.assertTrue(review.validate_decision(
            {"decision": "keep_A", "custom_text": "No"}, _vs())[0])


class AiDecideFlowTests(unittest.TestCase):
    CFG = {"url": "https://x", "model": "m", "key": "k"}

    def test_unconfigured_returns_unchanged(self):
        out, rej, fails = review.ai_decide([_item()], {})
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["action"], "keep")
        self.assertEqual((rej, fails), (0, 0))

    def test_keep_b_applied(self):
        replies = ['[{"id":"c1-d01","decision":"keep_B","custom_text":"No",'
                   '"confidence":0.8}]']
        with patch.object(review, "ai_request", side_effect=replies):
            out, rej, fails = review.ai_decide([_item()], self.CFG)
        self.assertEqual(out[0]["action"], "keep")
        self.assertEqual(out[0]["text"], "他笑道")
        self.assertEqual(out[0]["source"], "AI")
        self.assertEqual((rej, fails), (0, 0))

    def test_no_with_good_text_applied(self):
        replies = ['[{"id":"c1-d01","decision":"No","custom_text":"他低声道"}]']
        with patch.object(review, "ai_request", side_effect=replies):
            out, rej, fails = review.ai_decide([_item()], self.CFG)
        self.assertEqual(out[0]["action"], "No")
        self.assertEqual(out[0]["text"], "他低声道")

    def test_drop_all_applied(self):
        replies = ['[{"id":"c1-d01","decision":"drop_all","custom_text":"No"}]']
        with patch.object(review, "ai_request", side_effect=replies):
            out, _, _ = review.ai_decide([_item()], self.CFG)
        self.assertEqual(out[0]["action"], "replace")
        self.assertEqual(out[0]["text"], "")

    def test_retry_once_then_success(self):
        """第一次输出不合规 → 重发一次; 第二次合规即采用。"""
        replies = ["胡说八道",
                   '[{"id":"c1-d01","decision":"keep_A","custom_text":"No"}]']
        with patch.object(review, "ai_request", side_effect=replies) as m:
            out, rej, fails = review.ai_decide([_item()], self.CFG)
        self.assertEqual(m.call_count, 2)
        self.assertEqual((rej, fails), (0, 0))
        self.assertEqual(out[0]["text"], "他说道")

    def test_retry_fails_keeps_skeleton_and_counts_rejected(self):
        """两次都不合规 → 整批记 fail, 保留骨架 + 未采纳 AI, 不抛异常。"""
        with patch.object(review, "ai_request", side_effect=["坏", "still bad"]):
            out, rej, fails = review.ai_decide([_item()], self.CFG)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["action"], "keep")
        self.assertIn("未采纳 AI", out[0]["note"])
        self.assertEqual(fails, 1)

    def test_unsafe_no_text_marked_rejected_but_not_blocking(self):
        """JSON 残留被本地安全校验拦下 → 记 rejected 并降级 manual, 不抛异常。

        v1.46.0: 降级目标是 manual(转人工) 而不是 keep —— keep 会让用户以为
        "AI 看过且认可", 实际是没裁决, 待办被静默吞掉。
        """
        replies = ['[{"id":"c1-d01","decision":"No","custom_text":"{"}]']
        with patch.object(review, "ai_request", side_effect=replies):
            out, rej, fails = review.ai_decide([_item()], self.CFG)
        self.assertEqual(out[0]["action"], "manual")
        self.assertIn("未采纳 AI", out[0]["note"])
        self.assertIn("转人工", out[0]["note"])
        self.assertEqual(rej, 1)      # 单条安全校验不过 → rejected 计账
        self.assertEqual(fails, 0)

    def test_request_exception_keeps_skeleton(self):
        with patch.object(review, "ai_request", side_effect=RuntimeError("boom")):
            out, rej, fails = review.ai_decide([_item()], self.CFG)
        self.assertEqual(out[0]["action"], "keep")
        self.assertEqual(fails, 1)

    def test_multiple_items_one_batch(self):
        items = [_item("a"), _item("b")]
        replies = ['[{"id":"a","decision":"drop_all","custom_text":"No"},'
                   '{"id":"b","decision":"keep_B","custom_text":"No"}]']
        with patch.object(review, "ai_request", side_effect=replies):
            out, _, _ = review.ai_decide(items, self.CFG)
        self.assertEqual([d["action"] for d in out], ["replace", "keep"])
        self.assertEqual(out[1]["text"], "他笑道")


class PromptTests(unittest.TestCase):
    def test_short_diff_gets_small_window(self):
        d = _item()
        d["context"] = {"before": "前" * 50, "after": "后" * 50}
        txt = review._decision_prompt_items([d])
        # <20 归一字符 → 前后各 10 字
        self.assertIn("…" + "前" * 10, txt)
        self.assertIn("后" * 10 + "…", txt)

    def test_long_diff_gets_large_window(self):
        d = _item()
        d["text"] = "长" * 30        # 30 归一字符 ≥ 20
        d["context"] = {"before": "前" * 200, "after": "后" * 200}
        txt = review._decision_prompt_items([d])
        self.assertIn("…" + "前" * 100, txt)
        self.assertIn("后" * 100 + "…", txt)

    def test_versions_and_excluded_listed(self):
        d = _item()
        d["excluded"] = [{"id": "D", "file": "残缺.txt", "reason": "体量不足"}]
        txt = review._decision_prompt_items([d])
        self.assertIn("A (A.txt)", txt)
        self.assertIn("[骨架]", txt)
        self.assertIn("残缺.txt", txt)


if __name__ == "__main__":
    unittest.main()
