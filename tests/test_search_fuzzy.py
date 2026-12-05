# -*- coding: utf-8 -*-
"""模糊搜索单元测试(v1.34):变体生成、规范化相关性判定、enough 兜底触发。

不联网:engine._search_task / _searchable 打桩,口径与 search_sources
内部调用一致(_search_task 返回 (hits, err),err 空 = 存活)。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from legado import engine
from core import search as core_search


def _src(name):
    return {"bookSourceName": name, "bookSourceUrl": "http://%s" % name,
            "searchUrl": "http://%s/search?key={{key}}" % name,
            "ruleSearch": {"bookList": "x"}, "enabled": True}


def _hit(name, src="源A"):
    return {"name": name, "author": "天蚕土豆", "kind": "玄幻",
            "book_url": "http://x/b/%s" % name, "source": {"bookSourceName": src}}


class FakeSearch:
    """按关键词返回预设结果并记录请求词序。plan = {key: ([书名,...], err)}。"""

    def __init__(self, plan):
        self.plan = plan
        self.asked = []

    def __call__(self, s, k, timeout=None):
        self.asked.append(k)
        out, err = self.plan.get(k, ([], ""))    # 未计划的关键词 = 存活 0 命中
        return [dict(_hit(n)) for n in out], err


class TestNormKey(unittest.TestCase):
    def test_fullwidth_space_punct(self):
        self.assertEqual(engine.norm_key("斗破 苍穹！"), "斗破苍穹")
        self.assertEqual(engine.norm_key("《斗破苍穹》"), "斗破苍穹")
        self.assertEqual(engine.norm_key("ＤＯＵＬＵＯ"), "douluo")


class TestMakeKeyVariants(unittest.TestCase):
    def test_dense_form_first(self):
        # 内部空格:密排变体排第一
        vs = engine.make_key_variants("斗破 苍穹")
        self.assertEqual(vs[0], "斗破苍穹")

    def test_book_title_marks(self):
        self.assertIn("斗破苍穹", engine.make_key_variants("《斗破苍穹》"))

    def test_all_segments(self):
        # "作者 书名"两种粘贴序:两段都进变体
        vs = engine.make_key_variants("天蚕土豆 斗破苍穹")
        self.assertIn("天蚕土豆", vs)
        self.assertIn("斗破苍穹", vs)

    def test_tail_strip_kept(self):
        self.assertIn("斗破苍", engine.make_key_variants("斗破苍穹"))

    def test_already_dense_key(self):
        # 原词已密排:不重复收录原词,仅去尾字
        self.assertEqual(engine.make_key_variants("斗破苍穹"), ["斗破苍"])

    def test_short_key_no_variant(self):
        self.assertEqual(engine.make_key_variants("剑来"), [])

    def test_invariants(self):
        for key in ("斗破 苍穹", "天蚕土豆 斗破苍穹", "《诡秘之主》精校"):
            vs = engine.make_key_variants(key)
            self.assertNotIn(key, vs)
            self.assertTrue(all(len(v) >= 2 for v in vs))
            self.assertEqual(len(vs), len(set(vs)))


class TestRelevantNormalization(unittest.TestCase):
    def test_field_space_and_punct(self):
        # 字段带空格/全角标点仍判相关(规范化后子串匹配)
        self.assertTrue(core_search.relevant(_hit("斗破 苍穹！"), "斗破苍穹"))
        self.assertTrue(core_search.relevant(_hit("《斗破苍穹》"), "斗破苍穹"))

    def test_irrelevant_still_rejected(self):
        self.assertFalse(core_search.relevant(_hit("热门无关书"), "斗破苍穹"))

    def test_domain_filters_unchanged(self):
        h = _hit("热门无关书")
        h["kind"] = "斗破苍穹同人"
        self.assertTrue(core_search.relevant(h, "斗破苍穹", "分类"))
        self.assertFalse(core_search.relevant(h, "斗破苍穹", "作者"))


class TestEnoughTrigger(unittest.TestCase):
    def setUp(self):
        self.orig_task, self.orig_ok = engine._search_task, engine._searchable
        engine._searchable = lambda s: True

    def tearDown(self):
        engine._search_task, engine._searchable = self.orig_task, self.orig_ok

    def _run(self, fake, key, **kw):
        engine._search_task = fake
        return engine.search_sources([_src("源A")], key, workers=2, **kw), fake

    def test_retry_when_no_relevant_hit(self):
        # 直搜只回热门充数书 + keep 判不相关 → 变体重试命中
        fake = FakeSearch({"斗破苍穹": (["热门无关书"], ""),
                           "斗破苍": (["斗破苍穹"], "")})
        hits, _ = self._run(fake, "斗破苍穹", fuzzy=True,
                            enough=lambda h: core_search.relevant(h, "斗破苍穹"))
        self.assertIn("斗破苍", fake.asked)               # 变体轮已发起
        names = {h["name"] for h in hits}
        self.assertIn("斗破苍穹", names)
        self.assertIn("热门无关书", names)                 # 变体命中累加不覆盖

    def test_no_retry_when_relevant_hit(self):
        fake = FakeSearch({"斗破苍穹": (["斗破苍穹"], "")})
        hits, _ = self._run(fake, "斗破苍穹", fuzzy=True,
                            enough=lambda h: core_search.relevant(h, "斗破苍穹"))
        self.assertEqual(fake.asked, ["斗破苍穹"])         # 直搜已可接受,不重试
        self.assertEqual(len(hits), 1)

    def test_no_retry_without_enough_on_hits(self):
        # enough=None(「只看相关结果」关):有命中即不重试(旧口径)
        fake = FakeSearch({"斗破苍穹": (["热门无关书"], "")})
        self._run(fake, "斗破苍穹", fuzzy=True)
        self.assertEqual(fake.asked, ["斗破苍穹"])

    def test_no_retry_when_fuzzy_off(self):
        fake = FakeSearch({"斗破苍穹": (["热门无关书"], "")})
        self._run(fake, "斗破苍穹", fuzzy=False,
                  enough=lambda h: core_search.relevant(h, "斗破苍穹"))
        self.assertEqual(fake.asked, ["斗破苍穹"])

    def test_zero_hit_retry_still_works(self):
        # 旧主路径不回归:直搜全空 → 变体重试(足够谓词缺省)
        fake = FakeSearch({"斗破苍穹": ([], ""), "斗破苍": (["斗破苍穹"], "")})
        hits, _ = self._run(fake, "斗破苍穹", fuzzy=True)
        self.assertIn("斗破苍", fake.asked)
        self.assertEqual([h["name"] for h in hits], ["斗破苍穹"])


if __name__ == "__main__":
    unittest.main()
