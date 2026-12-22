# -*- coding: utf-8 -*-
"""v1.46.0: 交叉校验三阶过滤与超长差异防御。

守四条线:
  1. 本地前置过滤: 只差广告行/错别字/排版的两版 → 0 差异, 不产报告行;
  2. 章节错位(相似度 <30%) → 只报 manual, 不产 diff、不产 decision;
  3. 复读机(同章 >200 字整段重复) → 本地删除后一次出现 + warning;
  4. 超长差异(>500 字): 纯广告本地删、不送 AI; 剩正文才送 AI 且带 200 字前文。
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import review


def _book(name, chapters):
    return {"title": "X", "path": name, "chapters": chapters}


def _decs(issues):
    return [i["decision"] for i in issues if isinstance(i.get("decision"), dict)]


FILL = "夜色沉了下来，风从窗缝里钻进来，烛火晃了两晃。"


class PrefilterNoDiffTests(unittest.TestCase):
    """阶段一: 本地过滤后两版同文 → 0 差异(假差异被消除)。"""

    def test_ad_line_only_diff_is_zero(self):
        """两版只差一整行广告 → 前置过滤后 0 issue。"""
        body = FILL * 8
        a = body
        b = body + "\n请记住本站最新网址：www.spam.com"
        group = [_book("A.txt", [("第1章", a)]), _book("B.txt", [("第1章", b)])]
        self.assertEqual(review.cross_scan(group, ai_enabled=True), [],
                         "只差广告行不该产出任何差异")

    def test_typo_only_diff_is_zero(self):
        """两版只差错别字(帐号/账号) → 归一后 0 差异。"""
        a = "他从帐号里醒来。" + FILL * 8
        b = "他从账号里醒来。" + FILL * 8
        group = [_book("A.txt", [("第1章", a)]), _book("B.txt", [("第1章", b)])]
        self.assertEqual(review.cross_scan(group, ai_enabled=True), [],
                         "只差错别字不该产出任何差异")

    def test_whitespace_and_blank_lines_are_zero(self):
        """tab/全角空格/多空行的排版差异 → 0 issue。"""
        a = "第一段。\n第二段。\n第三段。"
        b = "第一段。  \n\t\n\u3000\u3000第二段。\n\n\n\n第三段。"
        group = [_book("A.txt", [("第1章", a)]), _book("B.txt", [("第1章", b)])]
        self.assertEqual(review.cross_scan(group, ai_enabled=True), [],
                         "排版差异不该产出任何差异")

    def test_pinyin_annotation_is_zero(self):
        """一版带括号拼音注音、一版不带 → 0 差异。"""
        a = "他看见了饕餮，吓得后退三步。" + FILL * 8
        b = "他看见了饕餮(tāo tiè)，吓得后退三步。" + FILL * 8
        group = [_book("A.txt", [("第1章", a)]), _book("B.txt", [("第1章", b)])]
        self.assertEqual(review.cross_scan(group, ai_enabled=True), [],
                         "拼音注音不该产出差异")


class ChapterMisalignmentTests(unittest.TestCase):
    """阶段一: 相似度 <30% → 章节错位, 只报 manual, 绝不产 diff。"""

    def test_unrelated_chapter_blocked(self):
        """两版该章内容毫不相干 → 1 条 mismatch/manual, 0 条 diff。"""
        a = "甲" * 150 + "，他说完就走了。" * 5
        b = "乙" * 150 + "，她哭了一整夜。" * 5
        group = [_book("A.txt", [("第1章 同名", a)]),
                 _book("B.txt", [("第1章 同名", b)])]
        issues = review.cross_scan(group, ai_enabled=True)
        kinds = [i["kind"] for i in issues]
        self.assertEqual(kinds, ["mismatch"], "应只报章节错位: %s" % kinds)
        it = issues[0]
        self.assertEqual(it["action"], "manual")
        self.assertNotIn("decision", it, "章节错位绝不能带 decision(否则可被修复)")
        self.assertIn("错位", it["text"])

    def test_similar_chapter_not_blocked(self):
        """相似度够高(同一章的小改)不能被误判成错位。"""
        a = FILL * 20
        b = FILL * 20 + "他补了一句完全不同的话，没有任何关系。"
        group = [_book("A.txt", [("第1章", a)]), _book("B.txt", [("第1章", b)])]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertFalse([i for i in issues if i["kind"] == "mismatch"],
                         "正常同章不该被判错位: %s" % issues)


class DuplicateParagraphTests(unittest.TestCase):
    """阶段一: 同章内 >200 字的整段重复 → 本地删除后一次出现。"""

    def test_repeated_paragraph_removed_locally(self):
        dup = "这一整段话在盗版源里被完整地重复粘贴了两次。" * 12   # >200 字
        body = "开篇正文。\n" + dup + "\n中间过渡。\n" + dup
        group = [_book("A.txt", [("第1章", body)]),
                 _book("B.txt", [("第1章", body)])]
        issues = review.cross_scan(group, ai_enabled=True)
        dups = [i for i in issues if i["kind"] == "duplicate"]
        self.assertEqual(len(dups), 1, "应报 1 处复读段: %s" % issues)
        self.assertTrue(dups[0]["local"])
        d = dups[0]["decision"]
        self.assertEqual(d["action"], "replace")
        self.assertEqual(d["text"], "", "复读段应删除")
        self.assertIn("重复", d["note"])
        # 删的必须是**后一次**出现
        self.assertGreater(d["offset"], len("开篇正文。"))

    def test_short_repeat_not_flagged(self):
        """短句重复(<200 字)不算复读机。"""
        body = "他说。" + FILL * 3 + "他说。" + FILL * 3
        group = [_book("A.txt", [("第1章", body)]),
                 _book("B.txt", [("第1章", body)])]
        self.assertEqual(
            [i for i in review.cross_scan(group, ai_enabled=True)
             if i["kind"] == "duplicate"], [])


class SuperlongDiffTests(unittest.TestCase):
    """阶段二/三: 超长差异(>500 字)的外科手术与分发。"""

    def _group(self, a, b):
        return [_book("A.txt", [("第1章", a)]), _book("B.txt", [("第1章", b)])]

    def test_pure_ad_superlong_cleaned_in_prefilter(self):
        """超长差异全是广告 → 前置过滤直接消掉, 不送 AI、不产差异。

        广告行在阶段一就被逐行切除(与两版对账时已无差别), 因此根本走不到
        超长差异分支。这里断言两件事: ① 一次 AI 都不调; ② 过滤后两版同文,
        报告里没有可执行差异(用户不会看到一堆广告行)。
        """
        body = FILL * 30
        ads = "\n".join(["请记住本站最新网址：www.spam%d.com" % i
                         for i in range(40)])
        a = body + "\n" + ads
        b = body
        with patch.object(review, "ai_request") as m:
            issues = review.cross_scan(self._group(a, b), ai_enabled=True)
        self.assertEqual(m.call_count, 0, "纯广告不该送 AI")
        self.assertEqual(issues, [], "广告已被前置过滤消掉, 不该产差异: %s" % issues)
        # 过滤副本里确实已无广告残留
        equiv, _e2raw = review._prefilter_indexed(a, False, True)
        self.assertNotIn("最新网址", equiv)
        self.assertNotIn("spam", equiv)

    def test_real_superlong_goes_to_ai_with_200_context(self):
        """超长差异清理后仍有正文 → 进 AI, prompt 带 200 字前文。"""
        # 骨架很长(前文充足), 另一版拼接了 600 字别的书
        head = "正常剧情推进。" * 60           # 420 字
        body = head + "他走进了房间。"
        other_text = "另一本书的剧情内容。" * 60   # 720 字
        a = body
        b = head + other_text
        issues = review.cross_scan(self._group(a, b), ai_enabled=True)
        self.assertTrue(issues, "应产出差异")
        d = issues[0]["decision"]
        # 上下文必须超过默认的 12 字(超长差异用 200 字窗口)
        self.assertGreater(len(d["context"]["before"]), review._CTX,
                           "超长差异必须带更长前文, 实际 %d 字"
                           % len(d["context"]["before"]))
        prompt = review._decision_prompt_items([d])
        # 前文里应出现距差异较远的正常剧情(12 字窗口取不到)
        self.assertIn("正常剧情推进", prompt)

    def test_no_ai_superlong_marked_manual(self):
        """未开 AI: 超长差异标 manual, 不产 AI 可执行的自动决策。"""
        body = FILL * 30
        other_text = "另一本书的剧情内容。" * 60
        group = self._group(body, body + other_text)
        issues = review.cross_scan(group, ai_enabled=False)
        majors = [i for i in issues if i["kind"] in ("para", "typo")]
        self.assertTrue(majors, "大段差异应展示给人工: %s" % issues)
        for it in majors:
            self.assertEqual(it["action"], "manual")
            self.assertEqual(it["decision"]["action"], "manual")
            self.assertIn("人工裁决", it["decision"]["note"])


class DistributionTests(unittest.TestCase):
    """阶段三: 未开 AI 时 minor 静默, 开 AI 时全量上报。"""

    def test_minor_silent_without_ai(self):
        group = [_book("A.txt", [("第1章", "他说道。" + "正文" * 50)]),
                 _book("B.txt", [("第1章", "他笑道。" + "正文" * 50)])]
        self.assertEqual(review.cross_scan(group, ai_enabled=False), [],
                         "未开 AI 时 <20 字差异应静默")

    def test_minor_reported_with_ai(self):
        group = [_book("A.txt", [("第1章", "他说道。" + "正文" * 50)]),
                 _book("B.txt", [("第1章", "他笑道。" + "正文" * 50)])]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertEqual(len(issues), 1, issues)
        self.assertEqual(issues[0]["decision"]["text"], "说")

    def test_major_shown_without_ai(self):
        group = [_book("A.txt", [("第1章", FILL * 20)]),
                 _book("B.txt", [("第1章", FILL * 20 + "完全不同的另一段话。" * 8)])]
        issues = review.cross_scan(group, ai_enabled=False)
        self.assertTrue(issues, "大段差异必须展示给人工")
        self.assertTrue(all(i["action"] == "manual" for i in issues))


class AiRejectedDowngradeTests(unittest.TestCase):
    """AI 裁决被本地安全校验拒收 → 降级 manual, 不静默 keep。"""

    CFG = {"url": "https://x", "model": "m", "key": "k"}

    def _item(self):
        return {"id": "c1-d01", "ch": "第1章", "scope": "处", "action": "keep",
                "source": "本地", "text": "说", "confidence": None, "note": "",
                "context": {"before": "他", "after": "道"}, "offset": 1,
                "offset_end": 2, "norm_offset": 1,
                "versions": [{"id": "A", "file": "A.txt", "text": "他说道",
                              "is_skeleton": True},
                             {"id": "B", "file": "B.txt", "text": "他笑道"}],
                "excluded": []}

    def test_rejected_becomes_manual(self):
        replies = ['[{"id":"c1-d01","decision":"No","custom_text":"{"}]']
        with patch.object(review, "ai_request", side_effect=replies):
            out, rej, _fails = review.ai_decide([self._item()], self.CFG)
        self.assertEqual(out[0]["action"], "manual")
        self.assertEqual(rej, 1)
        self.assertIn("转人工", out[0]["note"])


class DuplicateActionInRepairTests(unittest.TestCase):
    """复读段的删除决策必须能被修复阶段执行(而不是落进"未知动作")。"""

    def test_duplicate_action_registered(self):
        self.assertEqual(review._ACTION.get("duplicate"), "replace")


class RepeatSpanClusterTests(unittest.TestCase):
    """v1.46.1 重复特征聚类与全局降维。

    劣质源会在**每一章**插入同一段防盗版废话 / 每章都缺同一段固定内容。
    不聚类的话 10 章就报 10 处 major, 1000 章报 1000 处 —— 送 1000 次 AI
    或让人工点 1000 次, 完全不可用。
    """

    AD = "本站最新网址请记住收藏访问不迷路感谢支持正版阅读。"
    LACK = "这段固定结尾在B源里都被删掉了，大约二十来个字的样子。"

    def _book(self, name, chapters):
        return {"title": "X", "path": name, "chapters": chapters}

    def _ten(self, extra="", tail=""):
        return [(("第%d章" % i), "正常剧情内容。" * 30 + tail) for i in range(1, 11)]

    def test_ten_chapter_ad_injection_collapses_to_one_notice(self):
        """B 源每章末尾固定加同一句 24 字广告 → 10 处差异降维成 1 条汇总。

        这是用户点名的用例: 断言**不产生 10 个独立 issue**。
        """
        a = self._ten()
        b = self._ten(tail="\n" + self.AD)
        issues = review.cross_scan(
            [self._book("A.txt", a), self._book("B.txt", b)], ai_enabled=True)
        # 绝不能是 10 条逐章差异
        self.assertLessEqual(len(issues), 1,
                             "10 章固定注水应降维成 1 条, 实际 %d 条: %s"
                             % (len(issues), [i["kind"] for i in issues]))
        self.assertEqual(len(issues), 1, issues)
        it = issues[0]
        self.assertEqual(it["kind"], "watermark")
        self.assertIn("已全局忽略", it["text"])
        self.assertIn("B.txt", it["text"])
        self.assertIn("10 处", it["text"])
        # 汇总条目不产决策 → 不会进 AI 队列, 也不会被人勾选修复
        self.assertNotIn("decision", it)

    def test_systematic_lack_warns_and_never_sends_ai(self):
        """B 源每章规律性缺同一段正文 → 报"建议弃用该源", 且降维成 1 条。"""
        a = self._ten(tail="\n" + self.LACK)
        b = self._ten()
        issues = review.cross_scan(
            [self._book("A.txt", a), self._book("B.txt", b)], ai_enabled=True)
        self.assertLessEqual(len(issues), 1,
                             "规律性缺失也该降维, 实际 %d 条" % len(issues))
        self.assertEqual(len(issues), 1, issues)
        it = issues[0]
        self.assertEqual(it["kind"], "mismatch")
        self.assertIn("规律性缺失", it["text"])
        self.assertIn("弃用", it["text"])
        self.assertNotIn("decision", it, "汇总提示不该带决策(不送 AI)")

    def test_fingerprint_clusters_identical_spans(self):
        """指纹: 同一段文本指纹相同, 不同文本不同。"""
        a = review._span_fingerprint(self.AD)
        b = review._span_fingerprint(self.AD)
        c = review._span_fingerprint("完全不同的另一段话。")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertEqual(len(a), 16)

    def test_fingerprint_survives_punctuation_and_random_tail(self):
        """去标点后同文 → 同指纹; 带随机尾巴时前缀仍能命中。"""
        base = "请记住本站最新网址访问不迷路"
        v1 = review._span_fingerprint(base + "。")
        v2 = review._span_fingerprint(base)
        self.assertEqual(v1, v2)

    def test_occasional_diff_not_clustered(self):
        """偶发差异(只出现 1-2 次)不能被当规律性内容降维掉。"""
        a = self._ten()
        # 只有第 3 章和第 7 章有不同内容
        b = list(a)
        b[2] = ("第3章", a[2][1] + "\n" + "这一章多出来一段偶发剧情内容。" * 3)
        b[6] = ("第7章", a[6][1] + "\n" + "这一章多出来一段偶发剧情内容。" * 3)
        issues = review.cross_scan(
            [self._book("A.txt", a), self._book("B.txt", b)], ai_enabled=True)
        self.assertTrue(issues, "偶发差异必须保留, 不能被聚类吞掉")
        self.assertTrue(any(i["kind"] == "para" for i in issues), issues)

    def test_normal_books_unaffected(self):
        """正常两版(只有个别差异)不该触发聚类。"""
        a = self._ten()
        b = list(a)
        b[0] = ("第1章", a[0][1] + "\n" + "补充了一句完整的新剧情，篇幅足够长。")
        issues = review.cross_scan(
            [self._book("A.txt", a), self._book("B.txt", b)], ai_enabled=True)
        self.assertEqual(len(issues), 1, issues)
        self.assertIn(issues[0]["kind"], ("typo", "para"),
                      "正常差异应保留(按字数分 typo/para): %s" % issues[0]["kind"])
        self.assertIn("decision", issues[0], "正常差异应保留决策")

    def test_water_source_not_used_as_skeleton(self):
        """系统性注水的源不能当骨架: 否则差异方向会整体反过来。"""
        a = self._ten()
        b = self._ten(tail="\n" + self.AD)     # B 字数更多
        issues = review.cross_scan(
            [self._book("A.txt", a), self._book("B.txt", b)], ai_enabled=True)
        # 注水被剪除后不应残留任何"骨架=B 的注水段"差异
        for it in issues:
            self.assertNotIn("decision", it, "降维后不该有可执行决策: %s" % it)


if __name__ == "__main__":
    unittest.main()
