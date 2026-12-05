# -*- coding: utf-8 -*-
"""事件契约测试:固化 core → 前端(WinUI C# / CLI)的隐式 tuple 契约。

v1.31 起旧 Tkinter UI 移出仓库归档,事件消费端换成了 C#
(BackendEventParser + EventRouter,由 dotnet 侧专项用例把守)。Python 这边
由本测试守住契约的另一半:
① server.py + core/{search,verify,download}.py 里 emit(("kind", ...)) 的
   kind 字面量全集必须恰好等于契约表 20 种 —— 新增/改名/删除事件都要同步
   改本契约表和 C# 解析器,否则这里先红;
② payload 投影语义:除 dlone/dldone 剔除书籍正文(chapters)外一律原样透传,
   元组经 JSON 序列化落为数组;
③ core 层零 .q.put(只 emit);hit 去重与相关性过滤在 core.search.search_run。
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import server
from core import search as core_search

# 契约事件的发射方(扫描范围)。auth_manager 的 captured/launched 等属于
# 登录头会话内部事件, server 翻译后走 log/ack, 不在 UI 契约里。
EMITTER_FILES = ("server.py", "core/search.py", "core/verify.py",
                 "core/download.py", "core/review.py")

# ---------------------------------------------------------------- payloads --
HIT = {"name": "斗破苍穹", "author": "天蚕土豆", "kind": "玄幻",
       "last_chapter": "第1章", "book_url": "http://x/b/1",
       "source": {"bookSourceName": "源A", "bookSourceUrl": "http://x"}}
BOOK = {"title": "斗破苍穹", "ok": 9, "total": 10,
        "chapters": [{"idx": 0, "text": "正文" * 500}]}     # 含大字段,验证投影剔除
FAIL = (3, "斗破苍穹", "源A", "目录为空(书源被封或需登录)")

# 20 种事件的最小 payload(kind 与 payload 结构 = 契约,不得改名/改结构)。
MIN_PAYLOADS = {
    "log": "你好",
    "sprog": "3/10 源 · 源A ×2",
    "hit": dict(HIT),
    "sres": (1, True, [["http://x/b/1", "源A"]]),
    "vfile": (1, 2, "bookSource.json"),
    "vprog": (1, 2, "bookSource.json", 25, 100, 20, 5),
    "vfile_done": ("bookSource.json", "/tmp/bookSource.json", 90, 10, 12.0),
    "vdeep": (1, 2, "bookSource.json", "试搜", 25, 90),
    "vdone": (2, 180, 20, 60.0, False),
    "dlprog": (3, 10, "第3章"),
    "dlbook": (0, 1, "斗破苍穹", "源A", "探测目录(超时 6s,失败自动换源)…"),
    "dlone": (dict(BOOK), "/out/斗破苍穹.epub", 0, 1),
    "dldone": ("single", "epub", [(dict(BOOK), "/out/斗破苍穹.epub")], []),
    "dlcancel": ([], [FAIL]),
    "dlerr": "下载线程异常,已终止: boom",
    # v1.42: 限流冷却(进程页状态) + 校验审查四事件
    "dlcool": (0, 1, "www.example.com", 30, 1),
    "arprog": ("斗破苍穹", 1, 10, "本地规则"),
    "arhit": ("斗破苍穹", {"engine": "local", "kind": "typo", "ch": "第1章",
                           "text": "「做为」应为「作为」", "fix": None}),
    "ardone": ("斗破苍穹", 3, "/out/reports/x.review.json", {"local": 3}),
    "arerr": "校验失败: boom",
}


class TestEventContract(unittest.TestCase):
    # ① 发射方 kind 全集恰好 20 种,与契约表一致。
    def test_emitters_define_exactly_the_20_kinds(self):
        found = set()
        for rel in EMITTER_FILES:
            src = (ROOT / rel).read_text(encoding="utf-8")
            found |= set(re.findall(r'emit\(\(\s*f?"(\w+)"', src))
        self.assertEqual(found, set(MIN_PAYLOADS), "发射的事件 kind 与契约表不一致")
        self.assertEqual(len(MIN_PAYLOADS), 20)

    # ② 投影语义:dlone/dldone 动正文, hit 补 blocked 标记, 其余逐字透传(同一对象)。
    def test_projection_only_touches_dlone_dldone(self):
        for kind, payload in MIN_PAYLOADS.items():
            with self.subTest(kind=kind):
                out = server._project_payload(kind, payload)
                if kind in ("dlone", "dldone"):
                    continue
                if kind == "hit":
                    # hit 补 blocked(判定表为空时恒 False), 其余字段逐字保留。
                    self.assertIsNot(out, payload)
                    self.assertEqual(out, {**payload, "blocked": False})
                    continue
                self.assertIs(out, payload)

    def test_dlone_projection_drops_body_keeps_shape(self):
        out = server._project_payload("dlone", MIN_PAYLOADS["dlone"])
        self.assertEqual(len(out), 4)
        self.assertNotIn("chapters", out[0])          # 正文已剔
        self.assertEqual(out[1], "/out/斗破苍穹.epub")
        self.assertEqual(out[2:], (0, 1))

    def test_dldone_projection_is_structured_quadruple(self):
        """dldone = (mode, fmt, ok_list, fail_list);ok 项 (book, path),
        fail 项 (hits 下标, 书名, 源名, 原因)。前端只渲染不再归因。"""
        payload = ("single", "epub", [(dict(BOOK), "/out/斗破苍穹.epub")], [FAIL])
        mode, fmt, ok_list, fail_list = server._project_payload("dldone", payload)
        self.assertEqual((mode, fmt), ("single", "epub"))
        book, path = ok_list[0]
        self.assertNotIn("chapters", book)
        self.assertEqual(book["title"], "斗破苍穹")
        self.assertIsInstance(path, str)
        self.assertEqual(fail_list, [FAIL])           # 失败项原样
        self.assertEqual(len(FAIL), 4)

    def test_payloads_survive_json_roundtrip_as_arrays(self):
        """元组 payload 落 JSON 为数组 —— C# 端按数组下标解构,顺序即契约。"""
        str_kinds = {"log", "sprog", "dlerr", "arerr"}
        dict_kinds = {"hit"}
        for kind, payload in MIN_PAYLOADS.items():
            with self.subTest(kind=kind):
                line = json.dumps({"type": "event", "kind": kind,
                                   "payload": server._project_payload(kind, payload)},
                                  ensure_ascii=False)
                got = json.loads(line)["payload"]
                if kind in str_kinds:
                    self.assertIsInstance(got, str)
                elif kind in dict_kinds:
                    self.assertIsInstance(got, dict)      # hit 是对象, 键名即契约
                    # hit 经投影补 blocked(试搜未通过标记), 其余键与源一致。
                    self.assertEqual(set(got), set(payload) | {"blocked"})
                else:
                    self.assertIsInstance(got, list)
                    self.assertEqual(len(got), len(payload))


class TestAuthBatchContract(unittest.TestCase):
    """登录头批量三段式 (v1.35):AuthManager 事件经 server 转发的覆盖契约。"""

    PASSTHROUGH = {"pprog", "lprog", "login_stage", "auto_done", "log"}

    def test_auth_manager_kinds_fully_covered_by_server(self):
        from core import auth_manager
        self.assertEqual(
            auth_manager.EMIT_KINDS,
            self.PASSTHROUGH | {"stat", "launched", "captured", "error",
                                "batch_opening", "batch_done"})
        # 直通白名单与转发实现一致;非直通的必须能被 _auth_batch_emit 转译成 log。
        self.assertEqual(
            set(server.Server._AUTH_BATCH_PASSTHROUGH), self.PASSTHROUGH)
        translated = auth_manager.EMIT_KINDS - self.PASSTHROUGH
        src = (ROOT / "server.py").read_text(encoding="utf-8")
        for kind in translated:
            self.assertIn('"%s":' % kind,
                          src.split("_auth_batch_emit")[1].split("def ")[0],
                          "%s 缺少转译分支" % kind)

    def test_clamp_workers(self):
        self.assertIsNone(server._clamp_workers(None))
        self.assertIsNone(server._clamp_workers("abc"))
        self.assertEqual(server._clamp_workers(0), 2)
        self.assertEqual(server._clamp_workers(99999), 512)
        self.assertEqual(server._clamp_workers(64), 64)


class TestBridgeEventLock(unittest.TestCase):
    """AI 联动桥事件缓冲:发布与轮询不得互相死锁。

    _ev_cond 以 _ev_lock 为底锁, 持 condition 期间再进 _ev_lock 会自锁;
    一旦锁死, 全局 event 发布全堵(任务线程连日志都发不出), 表现为
    tasks.list 有响应但任务永久停在原进度。
    """

    def _server(self):
        import io
        srv = server.Server(out=io.StringIO(), state_file=False)
        self.addCleanup(srv.out.close)
        return srv

    def test_events_poll_after_publish_does_not_deadlock(self):
        import threading
        import time
        srv = self._server()
        got = []

        def poll():
            got.append(srv.bridge_events(0, wait=1.0))

        t = threading.Thread(target=poll, daemon=True)
        t.start()
        time.sleep(0.2)
        srv.emit_log("回归:发布不应被轮询阻塞")   # 旧实现会永久阻塞在这里
        t.join(timeout=5)
        self.assertFalse(t.is_alive(), "bridge_events 死锁")
        self.assertTrue(got and got[0]["events"])

    def test_events_poll_before_publish_waits_then_returns(self):
        srv = self._server()
        res = srv.bridge_events(srv._ev_seq, wait=0.1)
        self.assertEqual(res["events"], [])


class TestCoreContract(unittest.TestCase):
    """core 层契约:零 .q.put;hit 去重与相关性过滤在 core,不在 UI。"""

    def test_core_modules_never_touch_ui_queue(self):
        import core
        import core.artifacts
        import core.auth_manager
        import core.config
        import core.download
        import core.mem
        import core.search
        import core.verify
        for mod in (core, core.artifacts, core.auth_manager, core.config,
                    core.download, core.mem, core.search, core.verify):
            self.assertFalse(hasattr(mod, "tkinter"), mod.__name__)
            self.assertNotIn("q.put", Path(mod.__file__).read_text(encoding="utf-8"),
                             "%s 不得直接操作 UI 队列" % mod.__name__)

    def test_search_run_dedupes_and_filters_before_emit(self):
        """重复命中只发一次;keep=False 的无关结果不上屏 —— 旧 UI hit 分支
        的语义整体上移至 search_run。"""
        dup = dict(HIT)
        irrelevant = dict(HIT, book_url="http://x/b/2", name="热门无关书")
        hits = [dict(HIT), irrelevant, dup]      # 重复 + 无关混入

        import legado.engine as engine
        orig = engine.search_sources

        def fake_search(*a, **k):
            for h in hits:
                k["on_hit"](h)
            return list(hits)

        engine.search_sources = fake_search
        try:
            seen = []
            core_search.search_run(
                [], "斗破", emit=lambda ev: seen.append(ev), stop=None,
                fuzzy=True, workers=1,
                keep=lambda h: core_search.relevant(h, "斗破", "自动"))
        finally:
            engine.search_sources = orig
        kinds = [k for k, _ in seen]
        self.assertEqual(kinds, ["hit", "sres"])          # 无关结果未上屏
        hit_payloads = [p for k, p in seen if k == "hit"]
        self.assertEqual(len(hit_payloads), 1)            # 重复命中只发一次
        self.assertEqual(hit_payloads[0]["book_url"], HIT["book_url"])
        self.assertEqual(seen[-1][0], "sres")
        self.assertEqual(seen[-1][1][:2], (3, True))      # sres 计数=引擎全量
        # v1.39: 第 3 元素 = 已上屏命中(keep 过滤后 1 条)的相关度排序键序列
        sres_order = seen[-1][1][2]
        self.assertEqual(len(sres_order), 1)
        self.assertEqual(sres_order[0], [HIT["book_url"], "源A"])


if __name__ == "__main__":
    unittest.main()
