# -*- coding: utf-8 -*-
"""throttle(限流器)与 core.review(书籍校验)的单元测试。全 mock 不联网。"""
import json
import sys
import threading
import time
import unittest
from unittest.mock import patch
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from legado import throttle


class FakeResp:
    def __init__(self, status, headers=None):
        self.status_code = status
        self.headers = headers or {}


class TestThrottle(unittest.TestCase):
    def setUp(self):
        throttle.reset()
        # 测试提速: 冷却/平稳时间常数改小由测试直接操纵状态实现
        self.th = throttle._default

    def test_policy_switch_and_invalid(self):
        self.assertTrue(throttle.set_policy("std"))
        self.assertEqual(throttle.policy(), "std")
        self.assertFalse(throttle.set_policy("nope"))
        self.assertEqual(throttle.policy(), "std")
        throttle.set_policy("auto")

    def test_auto_slow_down_after_throttle(self):
        throttle.set_policy("auto")
        u = "http://example.com/b/1"
        self.assertEqual(self.th._host("example.com").interval, 0.0)
        throttle.report_throttled(u, 0)
        st = self.th._host("example.com")
        self.assertEqual(st.interval, 3.5)
        self.assertGreater(st.cooldown_until, time.monotonic())
        # Retry-After 在 auto 档封顶 120s
        left = throttle.report_throttled(u, 99999)
        self.assertLessEqual(left, throttle.COOLDOWN_CAP)

    def test_auto_speed_up_after_calm(self):
        throttle.set_policy("auto")
        u = "http://example.com/b/1"
        throttle.report_throttled(u, 0)
        st = self.th._host("example.com")
        self.assertEqual(st.interval, 3.5)
        # 伪造"平稳已超过 calm 秒"
        st.last_throttle = time.monotonic() - 100
        throttle.report_ok(u)
        self.assertEqual(st.interval, 1.75)

    def test_manual_policy_ignores_calm(self):
        throttle.set_policy("std")
        u = "http://example.com/b/1"
        throttle.report_throttled(u, 0)
        st = self.th._host("example.com")
        self.assertEqual(st.interval, 3.5)
        st.last_throttle = time.monotonic() - 999
        throttle.report_ok(u)
        self.assertEqual(st.interval, 3.5)      # 手动档不回速

    def test_403_needs_prior_success(self):
        u = "http://fresh.example.com/b/1"
        self.assertFalse(throttle.is_throttle_status(403, u))
        throttle.report_ok(u)
        self.assertTrue(throttle.is_throttle_status(403, u))
        self.assertTrue(throttle.is_throttle_status(429, u))
        # 503 不在本接口裁(依赖 Retry-After 头, fetcher._throttle_hit 判)
        self.assertFalse(throttle.is_throttle_status(503, u))

    def test_set_policy_updates_existing_host(self):
        # 切策略即时作用于已有域: 降速中的域切 aggr/gentle 间隔立刻重置
        throttle.set_policy("auto")
        u = "http://example.com/b/1"
        throttle.report_throttled(u, 0)
        st = self.th._host("example.com")
        self.assertEqual(st.interval, 3.5)         # auto 限流后降速到慢速
        throttle.set_policy("aggr")
        self.assertEqual(st.interval, 0.5)         # 已有域跟随新策略
        throttle.set_policy("gentle")
        self.assertEqual(st.interval, 3.5)

    def test_acquire_interrupted_by_stop(self):
        # 冷却等待可被 stop 打断: "停止任务"不必干等分钟级冷却
        throttle.set_policy("auto")
        u = "http://example.com/b/1"
        throttle.report_throttled(u, 99999)        # 冷却 ~120s
        stop = threading.Event()
        stop.set()
        t0 = time.monotonic()
        self.assertFalse(throttle.acquire(u, stop=stop))
        self.assertLess(time.monotonic() - t0, 1.0)
        # 无冷却且未取消时正常获得槽位返回 True
        stop.clear()
        st = self.th._host("example.com")
        st.cooldown_until = 0.0
        st.last_start = 0.0
        self.assertTrue(throttle.acquire(u, stop=stop))

    def test_retry_after_parsing(self):
        self.assertEqual(throttle.parse_retry_after(FakeResp(429, {"Retry-After": "30"})), 30)
        self.assertEqual(throttle.parse_retry_after(FakeResp(429, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})), 0)
        self.assertEqual(throttle.parse_retry_after(FakeResp(429)), 0)

    def test_listener_notified_and_removed(self):
        got = []
        fn = lambda host, info: got.append((host, info))
        throttle.add_listener(fn)
        try:
            throttle.report_throttled("http://example.com/x", 5)
            self.assertEqual(len(got), 1)
            self.assertEqual(got[0][0], "example.com")
            self.assertEqual(got[0][1]["action"], "throttled")
        finally:
            throttle.remove_listener(fn)
        throttle.report_throttled("http://example.com/x", 5)
        self.assertEqual(len(got), 1)

    def test_acquire_serializes_same_host(self):
        throttle.set_policy("std")
        order = []
        lock = threading.Lock()

        def worker(i):
            throttle.acquire("http://s.example.com/x")
            with lock:
                order.append(("start", i, time.monotonic()))

        ts = [threading.Thread(target=worker, args=(i,)) for i in range(3)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(5)
        starts = [x[2] for x in order]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g >= 1.4 for g in gaps), gaps)   # std=1.5s 间隔

    def test_set_domain_override_and_policy_skip(self):
        """v1.43 站点速度表: 单域覆盖生效; 切全局档不碰有覆盖的域。"""
        self.assertTrue(throttle.set_domain("a.example.com", "std", 4))
        self.assertTrue(throttle.set_domain("b.example.com", None, 2))
        self.assertFalse(throttle.set_domain("x", "nope"))   # 未知档拒绝
        self.assertFalse(throttle.set_domain(""))            # 空 host 拒绝
        self.assertEqual(throttle.params_for("a.example.com")["fast"], 1.5)
        self.assertEqual(throttle.params_for("b.example.com")["fast"], 0.0)
        self.assertEqual(throttle.max_concurrent_for("a.example.com"), 4)
        self.assertEqual(throttle.max_concurrent_for("b.example.com"), 2)
        self.assertEqual(throttle.max_concurrent_for("other.example.com"), 0)
        # 已存在的域 set_domain 立即切档
        throttle.acquire("http://a.example.com/z")           # 建域(auto 档起步)
        throttle.set_domain("a.example.com", "aggr")
        st = throttle._default._hosts["a.example.com"]
        self.assertEqual(st.interval, 0.5)
        # 切全局档: 有档覆盖的域保持自己的档; 只覆盖并发的域跟随全局档
        self.assertTrue(throttle.set_policy("aggr"))
        self.assertEqual(throttle.params_for("a.example.com")["fast"], 0.5)
        self.assertEqual(throttle.params_for("b.example.com")["fast"], 0.5)
        self.assertEqual(throttle.max_concurrent_for("b.example.com"), 2)
        self.assertEqual(throttle.params_for("zz.example.com")["fast"], 0.5)
        self.assertEqual(sorted(throttle.domains()), ["a.example.com", "b.example.com"])

    def test_domain_concurrency_gate_and_release(self):
        """v1.43 并发闸: inflight 计满时 acquire 阻塞, report 释放。"""
        throttle.set_domain("c.example.com", None, 1)
        stop = threading.Event()
        self.assertTrue(throttle.acquire("http://c.example.com/1", stop))
        self.assertEqual(throttle._default._hosts["c.example.com"].inflight, 1)
        # 第二个请求进并发闸: 短超时内拿不到槽位
        stop2 = threading.Event()
        got = []
        t = threading.Thread(
            target=lambda: got.append(throttle.acquire(
                "http://c.example.com/2", stop2)))
        t.start()
        t.join(0.8)
        self.assertEqual(got, [])                # 还在闸外排队
        throttle.report_ok("http://c.example.com/1")   # 释放
        t.join(5)
        self.assertEqual(got, [True])
        throttle.report_ok("http://c.example.com/2")

    def test_remove_and_reset_domains_fallback(self):
        throttle.set_domain("d.example.com", "std")
        throttle.remove_domain("d.example.com")
        self.assertEqual(throttle.params_for("d.example.com")["fast"], 0.0)
        self.assertEqual(throttle.domains(), {})
        throttle.set_domain("e.example.com", "aggr")
        throttle.reset_domains()
        self.assertEqual(throttle.domains(), {})



from core import review


class TestSiteSpeed(unittest.TestCase):
    """v1.43 站点速度表: core.sitespeed 持久化 + apply 到限流器。"""

    def setUp(self):
        throttle.reset()
        self._old_dir = None
        import core.config as cfg_mod
        import tempfile
        self._cfg = cfg_mod
        self._tmp = tempfile.mkdtemp(prefix="bdl_sitespeed_")
        self._old_dir = cfg_mod.DATA_DIR
        cfg_mod.DATA_DIR = self._tmp

    def tearDown(self):
        self._cfg.DATA_DIR = self._old_dir
        import shutil
        shutil.rmtree(self._tmp, ignore_errors=True)

    def test_save_load_apply(self):
        from core import sitespeed
        sitespeed.save({"sites": {"s.example.com": {"policy": "std", "workers": 3}},
                        "default": "std"})
        data = sitespeed.load()
        self.assertEqual(data["sites"]["s.example.com"],
                         {"policy": "std", "workers": 3})
        self.assertEqual(data["default"], "std")
        # 损坏文件回空表
        sitespeed.site_speed_path().write_text("not json", encoding="utf-8")
        self.assertEqual(sitespeed.load(), {"sites": {}, "default": "auto"})
        # apply → 限流器单域生效
        data2 = {"sites": {"s.example.com": {"policy": "std", "workers": 3}}}
        sitespeed.apply(throttle._default, data2)
        self.assertEqual(throttle.params_for("s.example.com")["fast"], 1.5)
        self.assertEqual(throttle.max_concurrent_for("s.example.com"), 3)
        # 再次 apply(先清后设)幂等: 移除后回落全局档
        sitespeed.apply(throttle._default, {"sites": {}})
        self.assertEqual(throttle.params_for("s.example.com")["fast"], 0.0)


def _make_epub(path, chapters):
    """chapters: [(title, [para,...])] → 最小 EPUB(OEBPS/chapNNNN.xhtml)。"""
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        for i, (title, paras) in enumerate(chapters, 1):
            body = "".join("<p>%s</p>" % p for p in paras)
            z.writestr("OEBPS/chap%04d.xhtml" % i,
                       '<html><head><title>%s</title></head>'
                       '<body><h2>%s</h2>%s</body></html>' % (title, title, body))


class TestReview(unittest.TestCase):
    def test_cn2int(self):
        self.assertEqual(review.cn2int("12"), 12)
        self.assertEqual(review.cn2int("十二"), 12)
        self.assertEqual(review.cn2int("两百零五"), 205)
        self.assertIsNone(review.cn2int("abc"))

    def test_read_epub_and_local_scan(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "测试书.epub"
            _make_epub(p, [
                ("第1章 开端", ["他从帐号里醒来。"] * 30),
                ("第2章 相遇", ["她说：「其它事以后再说。」"] * 30),
                ("第3章", ["正文"] * 5 + ["请访问 www.spam.com 阅读最新网址"]),
                ("第5章 跳章", ["正文"] * 30),
            ])
            book = review.read_book(p)
            self.assertEqual(book["title"], "测试书")
            self.assertEqual(len(book["chapters"]), 4)
            issues = review.local_scan(book["title"], book["chapters"])
            kinds = {i["kind"] for i in issues}
            self.assertIn("typo", kinds)          # 帐号/其它
            self.assertIn("watermark", kinds)     # www.spam.com
            self.assertIn("gap", kinds)           # 第3→5章断档(缺第4章)
            self.assertTrue(all(i["engine"] == "local" for i in issues))

    def test_txt_chapters(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "书名_源A.txt"
            head = "书名\n作者:x\n共 2 章,成功 2 章\n" + "=" * 40
            body = "\n第1章 起点\n\n" + "正文内容。" * 100 + \
                   "\n\n第2章 终点\n\n" + "结尾内容。" * 100
            p.write_text(head + body, encoding="utf-8-sig")
            book = review.read_book(p)
            self.assertEqual(book["title"], "书名")   # 后缀 _源A 已剥离
            self.assertEqual([t for t, _ in book["chapters"]],
                             ["第1章 起点", "第2章 终点"])

    def test_cross_scan_majority(self):
        """v1.45.0: 不再判对错, 只把差异上报 —— 骨架永远保留, 差异进决策表。"""
        a = [("第1章", "正文" * 100), ("第2章", "正确的内容" * 50)]
        b = [("第1章", "正文" * 100), ("第2章", "错误的内容" * 50)]
        c = [("第1章", "正文" * 100), ("第2章", "正确的内容" * 50)]
        group = [{"title": "X", "path": "A.epub", "chapters": a},
                 {"title": "X", "path": "B.epub", "chapters": b},
                 {"title": "X", "path": "C.epub", "chapters": c}]
        issues = review.cross_scan(group, ai_enabled=True)
        # 第2章的差异必须上报, 且决策表里带上三个版本的文本
        decs = [i["decision"] for i in issues if "decision" in i]
        self.assertTrue(decs, issues)
        texts = {v["id"]: v["text"] for v in decs[0]["versions"]}
        self.assertIn("A", texts)
        self.assertIn("B", texts)
        self.assertEqual(len(texts), 3)

    def test_cross_scan_no_voting_any_more(self):
        """三版全不同: 不再有"多数队/采用基准版"这类判词, 只给决策表。

        v1.46.0: 三版必须"大部分相同、局部不同" —— 整章毫不相干会被章节
        错位拦截判成 manual(相似度 <30%), 那是另一条测试覆盖的行为。
        """
        common = "共同剧情" * 40
        a = [("第1章", common + "甲" * 200)]
        b = [("第1章", common + "乙" * 200)]
        c = [("第1章", common + "丙" * 200)]
        group = [{"title": "X", "path": "A.epub", "chapters": a},
                 {"title": "X", "path": "B.epub", "chapters": b},
                 {"title": "X", "path": "C.epub", "chapters": c}]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertTrue(issues)
        blob = repr(issues)
        self.assertNotIn("采用基准版", blob)
        self.assertNotIn("单源差异", blob)
        self.assertNotIn("多版差异", blob)
        # 每条差异都带决策表, 且三个版本都在候选里(带固定字母 id)
        for it in issues:
            d = it.get("decision")
            self.assertIsNotNone(d, it)
            ids = [v["id"] for v in d["versions"]]
            self.assertEqual(ids[:3], ["A", "B", "C"])

    def test_cross_scan_reports_all_diffs_no_three_cap(self):
        """v1.45.0: 取消每章 3 条上限 —— 5 处差异必须全报。"""
        base = "一二三四五六七八九十"
        other = "X二X四X六X八X十"      # 5 处互不相邻的替换
        group = [{"title": "X", "path": "A.txt", "chapters": [("第1章", base)]},
                 {"title": "X", "path": "B.txt", "chapters": [("第1章", other)]}]
        issues = review.cross_scan(group, ai_enabled=True)
        decs = [i["decision"] for i in issues]
        self.assertGreaterEqual(len(decs), 5, len(decs))

    def test_cross_scan_one_char_diff_reported(self):
        """一个字的差异也要上报(旧版 ≤4 字才算 typo, 但也可能被 3 条上限吃掉)。"""
        group = [{"title": "X", "path": "A.txt",
                  "chapters": [("第1章", "他说道。" + "正文" * 50)]},
                 {"title": "X", "path": "B.txt",
                  "chapters": [("第1章", "他笑道。" + "正文" * 50)]}]
        issues = review.cross_scan(group, ai_enabled=True)
        self.assertEqual(len(issues), 1, issues)
        self.assertEqual(issues[0]["decision"]["text"], "说")

    def test_cross_scan_missing_chapter(self):
        a = [("第1章", "x" * 300), ("第2章", "y" * 300)]
        b = [("第1章", "x" * 300)]
        issues = review.cross_scan([
            {"title": "X", "path": "A.epub", "chapters": a},
            {"title": "X", "path": "B.epub", "chapters": b}])
        gaps = [i for i in issues if i["kind"] == "gap"]
        self.assertTrue(any("第2章" in i["ch"] for i in gaps), issues)

    def test_review_run_local_mode_events(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "书.epub"
            _make_epub(p, [("第1章", ["正文"] * 40)])
            seen = []
            review.review_run([str(p)], "local",
                              lambda ev: seen.append(ev),
                              report_dir=Path(td) / "rep")
            kinds = [k for k, _ in seen]
            self.assertEqual(kinds[-1], "ardone")
            title, n, rp, counts = [p for k, p in seen if k == "ardone"][0]
            self.assertEqual(counts, {"local": n})
            self.assertTrue(Path(rp).exists())

    def test_ai_config_roundtrip_and_guard(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            from core import config as cfg_mod
            old_src = cfg_mod.SOURCE_DIR
            cfg_mod.SOURCE_DIR = Path(td)
            try:
                review.save_ai_config({"provider": "DeepSeek",
                                       "url": "https://api.deepseek.com",
                                       "model": "deepseek-chat", "key": "sk-x"})
                got = review.load_ai_config()
                self.assertEqual(got["model"], "deepseek-chat")
                self.assertEqual(got["key"], "sk-x")
                # 私网默认拒绝, allow_private 放行
                with self.assertRaises(RuntimeError):
                    review._guard_url("http://127.0.0.1:8000/v1/chat/completions",
                                      got)
                ok_cfg = dict(got, allow_private=True)
                self.assertEqual(review._guard_url(
                    "http://127.0.0.1:8000/v1/chat/completions", ok_cfg),
                    "http://127.0.0.1:8000/v1/chat/completions")
                with self.assertRaises(RuntimeError):
                    review._guard_url("file:///etc/passwd", ok_cfg)
            finally:
                cfg_mod.SOURCE_DIR = old_src

    def test_parse_ai_issues(self):
        out = review._parse_ai_issues(
            '废话```json\n[{"ch":"第1章","type":"typo","quote":"做为",'
            '"suggest":"作为"}]```废话')
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["engine"], "ai")
        self.assertEqual(out[0]["kind"], "typo")
        # 模型确认无问题: 合法空数组 → 空列表
        self.assertEqual(review._parse_ai_issues("[]"), [])
        self.assertEqual(review._parse_ai_issues("废话 [] 收尾"), [])
        # 无法解析(无数组 / JSON 破损如被截断) → None, 调用方须当批次失败
        self.assertIsNone(review._parse_ai_issues("没有数组"))
        self.assertIsNone(review._parse_ai_issues(
            '[{"ch":"第1章","type":"typo","quote":"做为","sugg'))


class TestReviewFixesV1441(unittest.TestCase):
    """v1.44.1: 编码探测 / 分卷章号对齐 / 同书异名归组 / 精确替换。"""

    def test_read_gb18030_txt(self):
        """GB18030 的 TXT 必须能读对: 此前 errors="ignore" 会静默丢字节。"""
        import tempfile
        text = "第一章 开始\n" + "这是一段用来验证编码探测的中文正文。" * 20
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "gbk.txt"
            p.write_bytes(text.encode("gb18030"))
            book = review.read_book(str(p))
        self.assertEqual(len(book["chapters"]), 1)
        self.assertIn("验证编码探测", book["chapters"][0][1])

    def test_read_unknown_encoding_raises(self):
        """读不出编码时要报错, 不能返回一份静默残缺的文本。"""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.txt"
            p.write_bytes(b"\x81\x30\xff\xff\xfe\x00\x00binary")
            with self.assertRaises(ValueError):
                review.read_book(str(p))

    def test_movement_headings_are_chapters(self):
        """'第X乐章' 也是章头, 不认它会整卷并进上一章。"""
        self.assertTrue(review.is_chapter_head("第一乐章 唤醒之诗（1）：序奏"))
        self.assertTrue(review.is_chapter_head("第12章 音乐会"))
        self.assertFalse(review.is_chapter_head(
            "第二张：贝多芬《第二十一号钢琴奏鸣曲“黎明》，大调。"))

    def test_chapter_head_with_chinese_comma(self):
        """章名用中文逗号分隔也要认: "第一章，乌兰镇的冬夜"。

        漏掉中文逗号会让整本书读成 0 章 —— 实测《太阳王之证》两个版本
        各有 500 万字正文, 全因章头用"，"分隔而读不出来。
        """
        import tempfile
        self.assertTrue(review.is_chapter_head("第一章，乌兰镇的冬夜"))
        self.assertTrue(review.is_chapter_head("第1章,abc"))
        text = ("《某书》 作者:x\n\n\n"
                "第一章，开篇\n\n    正文一。\n\n"
                "第二章，继续\n\n    正文二。\n")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "comma.txt"
            p.write_bytes(text.encode("utf-8"))
            book = review.read_book(str(p))
        self.assertEqual(len(book["chapters"]), 2, book["chapters"])
        self.assertIn("正文一", book["chapters"][0][1])

    def test_cross_scan_restarted_chapter_numbers(self):
        """分卷重启章号不能把后面几卷误报成缺章。"""
        a = [("第一章 甲", "甲" * 200), ("第二章 乙", "乙" * 200),
             ("第一章 丙", "丙" * 200)]
        b = [("第一章 甲", "甲" * 200), ("第二章 乙", "乙" * 200),
             ("第一章 丙", "丙" * 200)]
        issues = review.cross_scan([
            {"title": "X", "path": "A.txt", "chapters": a},
            {"title": "X", "path": "B.txt", "chapters": b}])
        self.assertFalse([i for i in issues if i["kind"] == "gap"], issues)

    def test_review_list_matches_by_body_and_isolates_bad_files(self):
        items = [{"path": name, "file": name, "mtime": 4 - i}
                 for i, name in enumerate(("书_甲.txt", "927.epub", "书_乙.txt", "坏.epub"))]
        body = "".join(chr(0x4e00 + i) for i in range(4000))
        versions = [{"title": title, "chapters": [("第一章", text)]}
                    for title, text in (("书", body), ("927", body[:1000]), ("书", "不同" * 2000))]
        with patch.object(review, "read_book", side_effect=versions + [ValueError("损坏")]):
            groups = review.group_downloads(items)
        self.assertEqual([g["files"] for g in groups], [items[:2], items[2:3], items[3:]])
        self.assertEqual(groups[2]["error"], "损坏")

    def test_group_books_merges_same_book_different_names(self):
        """同书不同文件名(书名.txt / 数字ID.txt)要归到一组, 否则交叉失效。"""
        body = "这是一段足够长的测试正文用来做同书识别。" * 80
        a = {"title": "旧日音乐家", "path": "旧日音乐家.txt",
             "chapters": [("第一章 甲", body), ("第二章 乙", body)]}
        b = {"title": "283725", "path": "283725.txt",
             "chapters": [("第一章 甲", body), ("第二章 乙", body)]}
        groups = review._group_books([a, b])
        self.assertEqual(len(groups), 1, groups)
        self.assertEqual(len(groups[0][1]), 2)
        self.assertIn("旧日音乐家", groups[0][0])   # 组名优先中文书名

    def test_group_books_keeps_different_books_apart(self):
        """不同的书必须分开 —— 曾因 _same_book 拿 A 的采样段比 A 自己的正文,
        任意两本都判成同书, 校验报告把整批书并成一组。"""
        a = {"title": "甲书", "path": "甲书.txt",
             "chapters": [("第一章 甲", "甲" * 4000)]}
        b = {"title": "乙书", "path": "乙书.txt",
             "chapters": [("第一章 乙", "乙" * 4000)]}
        groups = review._group_books([a, b])
        self.assertEqual(len(groups), 2, groups)

    def test_group_books_merges_short_version_into_full(self):
        """短版本(某站只有开头几十章)要归进完整版那组, 不能因排序落单。"""
        long_body = "".join(chr(0x4e00 + i % 2000) for i in range(40000))
        short_body = long_body[:4000]        # 只覆盖书头
        full = {"title": "X", "path": "full.txt",
                "chapters": [("第一章 甲", long_body)]}
        short = {"title": "X", "path": "short.txt",
                 "chapters": [("第一章 甲", short_body)]}
        for order in ([full, short], [short, full]):
            groups = review._group_books(order)
            self.assertEqual(len(groups), 1, groups)

    def test_replace_typo_only_target_pair(self):
        """勾一个错字只能改这一个词, 不能连带改掉正确用法。"""
        from core import repair
        text = "他做了其它安排。演奏在次强拍进入，次月十号还有演出。范宁没有分辩。"
        out, why = repair._replace_text(text, "typo", ("其它", "其他"))
        self.assertIsNone(why)
        self.assertIn("其他安排", out)
        self.assertIn("在次强拍", out)
        self.assertIn("次月十号", out)
        self.assertIn("没有分辩", out)

    def test_watermark_inline_keeps_body(self):
        """行内垃圾按片段删: '楼(本章未完！)梯' 必须还是 '楼梯'。"""
        from core import repair
        text = "他沿着楼(本章未完！)梯走了上去。\n真正的正文在下面。"
        out, why = repair._replace_text(text, "watermark")
        self.assertIsNone(why)
        self.assertIn("楼梯", out)
        self.assertIn("真正的正文在下面", out)
        self.assertNotIn("本章未完", out)

    def test_watermark_keeps_paragraph_structure(self):
        """清理广告后段落空行必须保留 —— 连续空行压成一个, 单空行不消失。"""
        from core import repair
        text = "第一段正文。\n\n第二段正文。\n\n\n\n第三段正文。"
        out, _ = repair._replace_text(text, "watermark")
        self.assertEqual(out, "第一段正文。\n\n第二段正文。\n\n第三段正文。")


class TestAdRegexSafety(unittest.TestCase):
    """三条毁数据正则的回归守卫(v1.45.0)。

    历史缺陷(均已实测复现):
      · INLINE_JUNK 的 `免费阅读[a-z0-9.\\-]*` 后缀可空 → "他免费阅读了这本书"
        被删成 "他了这本书";
      · AD_PATTERNS 的 `^[『』「』\\s，,：:]*$` 能匹配空串 → 按行过滤时删光所有空行;
      · AD_PATTERNS 的 `^加入书签|方便阅读|快捷键$` 优先级写错 → "方便阅读"
        一支无锚, 含该词的正文整行被删。
    """

    def _clean(self, text):
        from core import repair
        return repair._replace_text(text, "watermark")[0]

    def test_bare_free_reading_kept(self):
        """裸"免费阅读"(无域名)不是广告, 正文必须原样保留。"""
        text = "他免费阅读了这本书，然后睡了。"
        self.assertEqual(self._clean(text), text)

    def test_convenient_reading_in_sentence_kept(self):
        """'方便阅读' 嵌在正文句子里不能被整行删。"""
        text = "他为了读者的方便阅读着想，特意把字放大了。"
        self.assertEqual(self._clean(text), text)

    def test_shortcut_chapter_title_kept(self):
        """章名带"快捷键"不能被当成广告行删掉。"""
        text = "第3章 快捷键"
        self.assertEqual(self._clean(text), text)

    def test_promo_word_in_complete_sentence_kept(self):
        """含推广词但有句末标点的整句是正文。"""
        text = "他说为您提供大神之作并不容易。"
        self.assertEqual(self._clean(text), text)

    def test_blank_lines_preserved(self):
        """单空行是段落结构, 不能被删。"""
        text = "第一段。\n\n第二段。"
        self.assertEqual(self._clean(text), text)

    def test_consecutive_blank_lines_collapse_to_one(self):
        text = "第一段。\n\n\n\n\n第二段。"
        self.assertEqual(self._clean(text), "第一段。\n\n第二段。")

    def test_real_ads_still_removed(self):
        """真广告仍要删干净: 整行推广语、网址行、引号空壳行。"""
        text = ("正常正文第一段。\n\n"
                "最新网址：www.spam.com\n"
                "『』\n"
                "www.spam.com\n"
                "========\n\n"
                "正常正文第二段。")
        out = self._clean(text)
        self.assertIn("正常正文第一段", out)
        self.assertIn("正常正文第二段", out)
        for junk in ("最新网址", "spam.com", "『』", "========"):
            self.assertNotIn(junk, out, out)

    def test_inline_junk_still_removed(self):
        """行内固定串(括号包裹)仍按片段删除。"""
        out = self._clean("他沿着楼(本章未完！)梯走了上去。")
        self.assertEqual(out, "他沿着楼梯走了上去。")

    def test_url_inside_sentence_removed_but_sentence_kept(self):
        """网址本身删掉, 其余正文保留。"""
        out = self._clean("他打开了www.abc.com查看。")
        self.assertIn("他打开了", out)
        self.assertNotIn("abc.com", out)
        self.assertIn("查看", out)

    def test_naked_domain_alone_is_ad(self):
        """整行只有一个裸域名 → 广告行。"""
        self.assertFalse("abc.com" in self._clean("正文。\nabc.com\n正文。"))

    def test_http_url_alone_is_ad(self):
        """整行只有一个 http 网址 → 广告行删掉, 段落空行保留。"""
        out = self._clean("正文。\nhttp://abc.com/x\n正文。")
        self.assertNotIn("abc.com", out)
        self.assertIn("正文。", out)
        self.assertEqual(out.count("正文。"), 2)

    def test_typo_pairs_drop_ambiguous_words(self):
        """'在次/分辩/必需' 有正确用法, 不能留在无条件替换表里。"""
        words = {w for w, _ in review.TYPO_PAIRS}
        for w in ("在次", "分辩", "必需"):
            self.assertNotIn(w, words, review.TYPO_PAIRS)

    def test_duplicate_heading_collapsed(self):
        """章头印两遍(顶格 + 正文首行缩进再抄)不能把一章读成两章。"""
        import tempfile
        text = ("《某书》 作者:某人\n\n\n"
                " 第1章 开头 \n\n    第1章 开头\n\n    正文甲内容。\n\n"
                " 第2章 继续 \n\n    第2章 继续\n\n    正文乙内容。\n")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dup.txt"
            p.write_bytes(text.encode("gb18030"))
            book = review.read_book(str(p))
        self.assertEqual(len(book["chapters"]), 2, book["chapters"])
        self.assertIn("正文甲内容", book["chapters"][0][1])
        self.assertIn("正文乙内容", book["chapters"][1][1])

    def test_volume_gate_rejects_stub_mirrors(self):
        """残缺镜像(票数占优但正文极短)不能当"基准版"判定对错。

        实测《高天之上》两个镜像站同源残缺(每章中位 173 字), 凑成 2 票多数队
        后把 3 个完整版(每章 2673 字)判成"单源差异", 用户点"采用基准版"
        就会用残缺正文覆盖完整正文。
        """
        stub = "短" * 100            # 残缺: 每章 100 字
        full = "长" * 2000           # 完整: 每章 2000 字
        a = [("第1章 甲", stub), ("第2章 乙", stub)]
        b = [("第1章 甲", stub), ("第2章 乙", stub)]   # 与 a 逐字相同(镜像)
        c = [("第1章 甲", full), ("第2章 乙", full)]   # 完整版, 与镜像不同
        issues = review.cross_scan([
            {"title": "X", "path": "stub1.txt", "chapters": a},
            {"title": "X", "path": "stub2.txt", "chapters": b},
            {"title": "X", "path": "full.txt", "chapters": c}])
        judged = [i for i in issues if "采用基准版" in (i.get("fix") or "")]
        self.assertFalse(judged, "残缺镜像不应构成基准: %s" % judged[:2])


if __name__ == "__main__":
    unittest.main()
