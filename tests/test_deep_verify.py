# -*- coding: utf-8 -*-
"""深度校验(试搜 + 分类探测)单元测试。

覆盖:
① engine.search_one 三判定(ok / no_result / error)+ no_search;
② engine.explore_first_page 分类探测(ok / none / no_result / error);
③ deep.json 结构与 _meta 计数(core.artifacts.deep_classify / write_deep_table);
④ 「只搜试搜通过源」过滤逻辑(engine.set_deep / engine.deep_search_ok);
⑤ 深度阶段中途停止 → partial deep.json(_meta.interrupted=true,App 级)。
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core.artifacts as art
from legado import engine

SEARCH_HTML = """<html><body>
<div class="item"><a class="bookname" href="/book/1">斗破苍穹</a><span class="author">天蚕土豆</span></div>
<div class="item"><a class="bookname" href="/book/2">斗罗大陆</a><span class="author">唐家三少</span></div>
</body></html>"""

EMPTY_HTML = "<html><body><p>没有找到相关书籍</p></body></html>"

EXPLORE_HTML = """<html><body>
<ul class="cats"><li><a href="/c/1">玄幻</a></li><li><a href="/c/2">都市</a></li></ul>
</body></html>"""


class _Handler(BaseHTTPRequestHandler):
    """本地测试站:搜索页/空结果页/分类页/500/慢响应。"""

    delay = 0.0                                 # 全站延迟(慢响应用,线程安全靠 GIL)

    def do_GET(self):
        if self.path.startswith("/search") and _Handler.delay:
            time.sleep(_Handler.delay)      # 只拖慢试搜(活性探测走首页,须毫秒级)
        if self.path.startswith("/dead"):
            self.send_response(500)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path.startswith("/search"):
            body = SEARCH_HTML
        elif self.path.startswith("/explore_none"):
            body = EMPTY_HTML
        elif self.path.startswith("/explore"):
            body = EXPLORE_HTML
        else:
            body = "<html><body>site home</body></html>"   # 站点首页(活性探测)
        raw = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):
        pass


def _src(name="测试源", search="/search?q={{key}}", explore="/explore",
         rule_search=None, rule_explore=None, **kw):
    s = {"bookSourceName": name, "bookSourceUrl": _Handler.base,
         "searchUrl": _Handler.base + search if search else "",
         "ruleSearch": rule_search if rule_search is not None else {
             "bookList": "class.item",
             "name": "class.bookname@text",
             "author": "class.author@text",
             "bookUrl": "class.bookname@href",
         },
         "enabled": True}
    if explore is not None:
        s["exploreUrl"] = _Handler.base + explore
    if rule_explore is not None:
        s["ruleExplore"] = rule_explore
    s.update(kw)
    return s


def _src_explore(name="分类源"):
    return _src(name, rule_explore={"bookList": "class.cats@tag.li",
                                    "name": "tag.a@text"})


class TestSearchOne(unittest.TestCase):
    """① 试搜三判定 + no_search。"""

    def test_ok(self):
        hits, err = engine.search_one(_src("源OK"), "我的")
        self.assertEqual(err, "")
        self.assertGreaterEqual(len(hits), 1)
        self.assertEqual(hits[0]["name"], "斗破苍穹")
        self.assertEqual(hits[0]["book_url"].endswith("/book/1"), True)

    def test_no_result(self):
        s = _src("源空", search="/none?q={{key}}")
        hits, err = engine.search_one(s, "我的")
        self.assertEqual(err, "")          # 网络存活,但书列表空 → 空转
        self.assertEqual(hits, [])

    def test_error_http(self):
        s = _src("源死", search="/dead?q={{key}}")
        hits, err = engine.search_one(s, "我的")
        self.assertEqual(hits, [])
        self.assertEqual(err, "http_500")

    def test_no_search(self):
        for s in (_src("无searchUrl", search=""),
                  _src("无bookList", rule_search={"name": "text"})):
            hits, err = engine.search_one(s, "我的")
            self.assertEqual((hits, err), ([], "no_search"))


class TestExploreFirstPage(unittest.TestCase):
    """② 分类探测 ok / none / no_result / error。"""

    def test_ok(self):
        items, err = engine.explore_first_page(_src_explore())
        self.assertEqual(err, "")
        self.assertGreaterEqual(items, 1)

    def test_none(self):
        # 无 exploreUrl / ruleExplore 无 bookList → 无分类能力,不判死
        for s in (_src("无分类", explore=None),
                  _src("规则缺", rule_explore={"name": "text"})):
            items, err = engine.explore_first_page(s)
            self.assertEqual((items, err), (0, "none"))

    def test_no_result(self):
        s = _src("分类空", explore="/explore_none",
                 rule_explore={"bookList": "class.cats@tag.li"})
        items, err = engine.explore_first_page(s)
        self.assertEqual((items, err), (0, ""))

    def test_error(self):
        s = _src("分类死", explore="/dead",
                 rule_explore={"bookList": "class.cats@tag.li"})
        items, err = engine.explore_first_page(s)
        self.assertEqual(err, "http_500")

    def test_first_entry_of_multi(self):
        """多入口 exploreUrl(JSON 数组)只测第一个入口。"""
        s = _src_explore()
        s["exploreUrl"] = json.dumps([
            {"title": "分类", "url": _Handler.base + "/explore"},
            {"title": "榜单", "url": _Handler.base + "/dead"}], ensure_ascii=False)
        items, err = engine.explore_first_page(s)
        self.assertEqual(err, "")          # 第二个入口(死链)不被请求
        self.assertGreaterEqual(items, 1)


class TestDeepClassifyAndTable(unittest.TestCase):
    """③ 判定/等级映射 + deep.json 结构与 _meta 计数。"""

    def test_level_mapping(self):
        f = art.deep_classify
        # 未跑抽正文档(content=None)时试搜 ok 一律"可搜"; 等级由正文档决定
        self.assertEqual(f("", 3, "", 5), ("ok", "ok", "untested", "可搜"))
        self.assertEqual(f("", 3, "none", 0), ("ok", "none", "untested", "可搜"))
        self.assertEqual(f("", 3, "http_500", 0), ("ok", "error", "untested", "可搜"))
        self.assertEqual(f("", 0, "none", 0), ("no_result", "none", "untested", "搜索空转"))
        self.assertEqual(f("timeout", 0, None, 0), ("error", "untested", "untested", "试搜失败"))
        self.assertEqual(f("no_search", 0, "none", 0), ("no_search", "none", "untested", "无法试搜"))
        # 抽正文档(v1.38): 抓到正文=正文可用; 目录空/正文空判死; 网络失败不判死
        self.assertEqual(f("", 3, "", 5, content=("", True, 500)),
                         ("ok", "ok", "ok", "正文可用"))
        self.assertEqual(f("", 3, None, 0, content=("toc_empty", False, 300)),
                         ("ok", "untested", "error", "目录失效"))
        self.assertEqual(f("", 3, None, 0, content=("content_empty", False, 300)),
                         ("ok", "untested", "error", "正文失效"))
        self.assertEqual(f("", 3, None, 0, content=("connect", False, 300)),
                         ("ok", "untested", "error", "可搜"))

    def test_write_deep_table(self):
        tmp = Path(tempfile.mkdtemp(prefix="deep_t_"))
        try:
            origin = tmp / "bookSource.json"
            origin.write_text("[]", encoding="utf-8")
            rows = [
                {"name": "甲", "url": "http://a", "level": "正文可用",
                 "search": {"verdict": "ok", "hits": 3, "ms": 120, "reason": None},
                 "explore": {"verdict": "ok", "items": 5, "ms": 80, "reason": None},
                 "content": {"verdict": "ok", "ms": 400, "reason": None}},
                {"name": "乙", "url": "http://b", "level": "搜索空转",
                 "search": {"verdict": "no_result", "hits": 0, "ms": 90, "reason": None},
                 "explore": {"verdict": "none", "items": 0, "ms": None, "reason": "none"}},
                {"name": "丙", "url": "http://c", "level": "试搜失败",
                 "search": {"verdict": "error", "hits": 0, "ms": 4000, "reason": "timeout"},
                 "explore": {"verdict": "untested", "items": 0, "ms": None,
                             "reason": "untested"}},
                {"name": "丁", "url": "http://d", "level": "无法试搜",
                 "search": {"verdict": "no_search", "hits": 0, "ms": 0, "reason": "no_search"},
                 "explore": {"verdict": "none", "items": 0, "ms": None, "reason": "none"}},
            ]
            counts = art.write_deep_table(origin, "bookSource.json", rows, "我的",
                                             interrupted=True)
            self.assertEqual(counts, {"alive": 4, "search_ok": 1,
                                      "search_no_result": 1, "search_error": 1,
                                      "no_search": 1, "explore_ok": 1,
                                      "explore_no_result": 0, "explore_error": 0,
                                      "content_ok": 1, "content_fail": 0})
            out = tmp / "bookSource.deep.json"
            self.assertTrue(out.exists())
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["_meta"]["keyword"], "我的")
            self.assertEqual(data["_meta"]["source_file"], "bookSource.json")
            self.assertTrue(data["_meta"]["interrupted"])
            self.assertEqual(data["_meta"]["alive"], 4)
            self.assertEqual(data["_meta"]["search_ok"], 1)
            self.assertEqual(data["_meta"]["no_search"], 1)
            self.assertEqual(len(data["results"]), 4)
            self.assertEqual(data["results"][0]["level"], "正文可用")
            # 原始表 / good / error 不受影响
            self.assertFalse((tmp / "bookSource.good.json").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_deep_json_is_verify_artifact(self):
        self.assertTrue(art.is_verify_artifact("bookSource.deep.json"))
        self.assertFalse(art.is_verify_artifact("bookSource.json"))
        p = art.deep_table_path(Path("/x/shuyuan.json"))
        self.assertEqual(p.name, "shuyuan.deep.json")


class TestDeepFilter(unittest.TestCase):
    """④ 「只搜试搜通过源」过滤逻辑(engine 层直测)。"""

    def tearDown(self):
        engine.set_deep({})

    def _s(self, name, url):
        return {"bookSourceName": name, "bookSourceUrl": url}

    def test_verdicts(self):
        engine.set_deep({("甲", "http://a"): "ok",
                         ("乙", "http://b"): "no_result",
                         ("丙", "http://c"): "error",
                         ("丁", "http://d"): "no_search"})
        self.assertIs(engine.deep_search_ok(self._s("甲", "http://a")), True)
        self.assertIs(engine.deep_search_ok(self._s("乙", "http://b")), False)
        self.assertIs(engine.deep_search_ok(self._s("丙", "http://c")), False)
        self.assertIs(engine.deep_search_ok(self._s("丁", "http://d")), None)

    def test_untested_passes_through(self):
        engine.set_deep({("甲", "http://a"): "ok"})
        self.assertIsNone(engine.deep_search_ok(self._s("未知", "http://x")))

    def test_set_deep_empty(self):
        engine.set_deep({("甲", "http://a"): "ok"})
        engine.set_deep(None)
        self.assertIsNone(engine.deep_search_ok(self._s("甲", "http://a")))


class TestStopPartial(unittest.TestCase):
    """⑤ 深度阶段中途停止:已测源结果照常写入 partial deep.json。"""

    @classmethod
    def setUpClass(cls):
        cls._old_delay = _Handler.delay
        _Handler.delay = 2.5                    # 试搜请求挂 2.5s,给停止留窗口

    @classmethod
    def tearDownClass(cls):
        _Handler.delay = cls._old_delay

    def test_partial_deep_json(self):
        """中断也写 partial deep.json —— 直接调 core.verify.verify_run
        (逻辑/UI 剥离后不经 App,顺带证明 core 对 UI 零依赖)。

        v1.33 起收割改 wait 轮询:stop 置位即 cancel 排队任务、只收已完成
        结果,不等在飞请求(停止立即生效)。因此小并发 + 1s 停止的窗口里
        2.5s 的试搜一个都测不完 → results 为空但 interrupted=true、
        good/error 表照常,即"停止立即生效"的新契约。
        """
        from core import verify as core_verify
        from core import config as core_config
        from legado import engine
        tmp = Path(tempfile.mkdtemp(prefix="deep_stop_"))
        old_dir = core_config.SOURCE_DIR
        core_config.SOURCE_DIR = tmp
        try:
            srcs = [_src("源%d" % i, search="/search?q={{key}}&i=%d" % i)
                    for i in range(6)]
            (tmp / "bookSource.json").write_text(
                json.dumps(srcs, ensure_ascii=False), encoding="utf-8")
            stop = threading.Event()
            # 1.0s 后触发停止:活性(毫秒级)已完成,试搜全部在飞 → 立即中止
            t = threading.Timer(1.0, stop.set)
            t.start()
            core_verify.verify_run(
                [("bookSource.json", tmp / "bookSource.json")],
                emit=lambda ev: None, stop=stop, deep=True,
                workers=2,                      # 小并发:让队列里有未启动任务
                reload_files=["bookSource.json"])
            t.join()
            dp = tmp / "bookSource.deep.json"
            self.assertTrue(dp.exists(), "中断也应写出 partial deep.json")
            data = json.loads(dp.read_text(encoding="utf-8"))
            self.assertTrue(data["_meta"]["interrupted"])
            self.assertLess(len(data["results"]), 6)
            for r in data["results"]:
                self.assertIn("search", r)
            # 活性校验在中止前已完成 → good/error 表照常(深度不改变其语义)
            self.assertTrue((tmp / "bookSource.good.json").exists())
        finally:
            core_config.SOURCE_DIR = old_dir
            engine.set_deep({})                 # 清掉深度阶段灌入引擎的判定表
            shutil.rmtree(tmp, ignore_errors=True)


class TestGoodPruneAndTrust(unittest.TestCase):
    """v1.38: 深度试搜参与 good 表口径(prune)+ 文件指纹信任。"""

    def test_file_fingerprint_changes_with_content(self):
        tmp = Path(tempfile.mkdtemp(prefix="fp_t_"))
        try:
            p = tmp / "a.json"
            p.write_text("[]", encoding="utf-8")
            fp1 = art.file_fingerprint(p)
            self.assertTrue(fp1)
            self.assertEqual(fp1, art.file_fingerprint(p))
            # mtime+size 变化 → 指纹变化; 缺失文件 → 空串
            os.utime(p, (time.time() + 5, time.time() + 5))
            p.write_text('[{"bookSourceName":"甲"}]', encoding="utf-8")
            os.utime(p, (time.time() + 9, time.time() + 9))
            self.assertNotEqual(fp1, art.file_fingerprint(p))
            self.assertEqual(art.file_fingerprint(tmp / "missing.json"), "")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_prune_good_by_deep(self):
        good = [{"bookSourceName": "甲", "bookSourceUrl": "http://a"},
                {"bookSourceName": "乙", "bookSourceUrl": "http://b"},
                {"bookSourceName": "丙", "bookSourceUrl": "http://c"}]
        verdicts = {"http://a": "error", "http://b": "ok",
                    "http://c": "no_result"}
        tested = {"http://a", "http://b", "http://c", "http://x"}
        kept, removed = art.prune_good_by_deep(good, verdicts, tested)
        # 只剔"已测且试搜失败"; ok/no_result 保留
        self.assertEqual([g["bookSourceName"] for g in kept], ["乙", "丙"])
        self.assertEqual(removed, {"http://a"})

    def test_prune_keeps_untested(self):
        good = [{"bookSourceName": "甲", "bookSourceUrl": "http://a"}]
        kept, removed = art.prune_good_by_deep(good, {"http://a": "error"}, set())
        self.assertEqual(len(kept), 1)
        self.assertEqual(removed, set())


def setUpModule():
    httpd = HTTPServer(("127.0.0.1", 0), _Handler)
    _Handler.base = "http://127.0.0.1:%d" % httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    TestStopPartial.httpd = httpd                 # 防止被 GC 关闭


if __name__ == "__main__":
    unittest.main()
