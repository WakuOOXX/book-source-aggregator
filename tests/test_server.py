# -*- coding: utf-8 -*-
"""server.py 测试:JSONL 命令解析 / 事件序列化(15 种 kind)/ busy & stop 语义 /
merge→batch 映射 / sources 与 auth 命令族语义 / config.get 字段 / 零 tkinter。

全 mock 不联网:search_run / verify_run / download_run / cdp_cookie 一律 patch。
重点固化 emit 契约的 arity:core 工作线程调 emit((kind, payload)) —— 单个二元组。
"""
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server
from core.artifacts import collect_groups, filter_by_group, split_groups

# 15 种 kind 的最小 payload(与 tests/test_event_contract.py 的契约表同口径)。
BOOK = {"title": "斗破苍穹", "ok": 9, "total": 10,
        "chapters": [{"idx": 0, "text": "正文" * 1000}]}   # 含大字段,验证投影
HIT = {"name": "斗破苍穹", "author": "天蚕土豆", "kind": "玄幻",
       "last_chapter": "第1章", "book_url": "http://x/b/1",
       "source": {"bookSourceName": "源A", "bookSourceUrl": "http://x"}}
FAIL = (3, "斗破苍穹", "源A", "目录为空(书源被封或需登录)")
MIN_PAYLOADS = {
    "log": "你好",
    "sprog": "3/10 源 · 源A ×2",
    "hit": dict(HIT),
    "sres": (1, True, []),
    "vfile": (1, 2, "bookSource.json"),
    "vprog": (1, 2, "bookSource.json", 25, 100, 20, 5),
    "vfile_done": ("bookSource.json", "/tmp/bookSource.json", 90, 10, 12.0),
    "vdeep": (1, 2, "bookSource.json", "试搜", 25, 90),
    "vdone": (2, 180, 20, 60.0, False),
    "dlprog": (3, 10, "第3章"),
    "dlbook": (0, 1, "斗破苍穹", "源A", "探测目录…"),
    "dlone": (dict(BOOK), "/out/斗破苍穹.epub", 0, 1),
    "dldone": ("single", "epub", [(dict(BOOK), "/out/x.epub")], []),
    "dlcancel": ([], [FAIL]),
    "dlerr": "下载线程异常,已终止: boom",
}


def make_server(td=None, state_file=False):
    """建 Server + 输出缓冲;state_file=False 跳过读真实 sel_state.json。"""
    buf = io.StringIO()
    srv = server.Server(out=buf, source_dir=td, state_file=state_file)
    return srv, buf


def objs(buf):
    return [json.loads(l) for l in buf.getvalue().splitlines() if l.strip()]


def feed(srv, obj):
    srv.handle_line(json.dumps(obj, ensure_ascii=False))


def prep_sources(td, n=1, name="a.json", name2=None):
    """写一个最小合法书源文件(带 bookSourceUrl, v1.44.2 起 sources.add 会验格式)。"""
    srcs = [{"bookSourceName": "s%d" % i, "bookSourceUrl": "http://u%d" % i}
            for i in range(n)]
    body = json.dumps(srcs, ensure_ascii=False)
    (Path(td) / name).write_text(body, encoding="utf-8")
    if name2:
        (Path(td) / name2).write_text(body, encoding="utf-8")


# ---------------------------------------------------------------- 协议 ------
class TestProtocol(unittest.TestCase):
    def test_unknown_command_error(self):
        srv, buf = make_server()
        feed(srv, {"cmd": "nope"})
        o = objs(buf)[0]
        self.assertEqual(o["type"], "error")
        self.assertIn("未知命令", o["message"])
        self.assertEqual(o["cmd"], "nope")

    def test_malformed_json_error(self):
        srv, buf = make_server()
        srv.handle_line("{not json")
        o = objs(buf)[0]
        self.assertEqual(o["type"], "error")
        self.assertIn("JSON 解析失败", o["message"])

    def test_non_object_command_error(self):
        srv, buf = make_server()
        srv.handle_line("[1,2,3]")
        self.assertEqual(objs(buf)[0]["type"], "error")

    def test_init_hello_payload(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td, n=2)
            srv, buf = make_server(td)
            with patch.object(server, "_merge_sources",
                              return_value=[{"bookSourceName": "x"}]), \
                 patch.object(server, "load_auth_state",
                              return_value={"http://u": {"cookie": "k=v"}}):
                feed(srv, {"cmd": "init"})
            o = objs(buf)[0]
            self.assertEqual(o["type"], "hello")
            self.assertEqual(o["version"], server.VERSION)
            self.assertIsInstance(o["js"], bool)
            self.assertEqual(o["sources"], 1)
            self.assertEqual(o["files"], 1)
            self.assertEqual(o["auth"], 1)
            self.assertIn("source_dir", o)

    def test_init_hello_groups(self):
        with tempfile.TemporaryDirectory() as td:
            srv, buf = make_server(td)
            merged = [{"bookSourceName": "a", "bookSourceGroup": "玄幻, 网络"},
                      {"bookSourceName": "b", "bookSourceGroup": "都市\n玄幻"}]
            with patch.object(server, "_merge_sources", return_value=merged), \
                 patch.object(server, "load_auth_state", return_value={}):
                feed(srv, {"cmd": "init"})
            o = objs(buf)[0]
            self.assertEqual(o["groups"], sorted(["网络", "都市", "玄幻"]))

    def test_config_get_fields(self):
        srv, buf = make_server()
        feed(srv, {"cmd": "config.get"})
        o = objs(buf)[0]
        self.assertEqual(o["type"], "ack")
        self.assertEqual(o["cmd"], "config.get")
        for k in ("search_workers", "verify_workers", "download_workers",
                  "deep_keyword", "auto_para_tabs", "source_dir",
                  "default_out", "state_file", "version", "js"):
            self.assertIn(k, o)
        self.assertEqual(o["search_workers"], 400)
        self.assertEqual(o["verify_workers"], 384)
        self.assertEqual(o["download_workers"], 10)


# ------------------------------------------------------------ 事件序列化 ----
class TestEventSerialization(unittest.TestCase):
    def test_emit_single_tuple_writes_event(self):
        """emit((kind, payload)) 单元组 → {"type":"event","kind":...,"payload":...}。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)

            def fake_search(srcs, key, *, emit, stop, fuzzy=True,
                            workers=None, keep=None, progress_cb=None, pause=None):
                emit(("log", "你好"))
                emit(("sres", (1, fuzzy)))

            with patch.object(server, "_merge_sources",
                              return_value=[{"bookSourceUrl": "http://u"}]), \
                 patch.object(server, "search_run", side_effect=fake_search):
                feed(srv, {"cmd": "search", "keyword": "剑来"})
                srv.join()
            evs = [o for o in objs(buf) if o.get("type") == "event"]
            kinds = [e["kind"] for e in evs]
            self.assertEqual(kinds, ["log", "sres"])
            self.assertEqual(evs[0]["payload"], "你好")
            self.assertEqual(evs[1]["payload"], [1, True])   # 元组 → JSON 数组

    def test_all_15_kinds_serialize(self):
        """15 种 kind 逐个 emit:每行合法 JSON,type/kind/payload 结构一致。"""
        srv, buf = make_server()
        for kind, payload in MIN_PAYLOADS.items():
            srv.emit((kind, payload))
        rows = objs(buf)
        self.assertEqual(len(rows), 15)
        for row in rows:
            self.assertEqual(row["type"], "event")
            self.assertIn(row["kind"], MIN_PAYLOADS)
        by = {r["kind"]: r["payload"] for r in rows}
        self.assertEqual(by["sres"], [1, True, []])
        self.assertEqual(by["vprog"], [1, 2, "bookSource.json", 25, 100, 20, 5])
        self.assertEqual(by["dlprog"], [3, 10, "第3章"])
        self.assertEqual(by["dlerr"], "下载线程异常,已终止: boom")
        self.assertEqual(len(by), 15)

    def test_arity_trap_two_args_yields_error(self):
        """core 若误用 emit(kind, payload) 两参调用 → 上报协议 error 而非静默。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)

            def bad_search(srcs, key, *, emit, stop, fuzzy=True,
                           workers=None, keep=None, progress_cb=None, pause=None):
                emit("log", "两参误用")          # 真 bug:不是单元组

            with patch.object(server, "search_run", side_effect=bad_search):
                feed(srv, {"cmd": "search", "keyword": "剑来"})
                srv.join()
            fails = [o for o in objs(buf) if o.get("type") == "event"
                     and o.get("kind") == "log" and "[失败]" in o.get("payload", "")]
            self.assertTrue(fails, "emit 误用应显性报错而非静默")
            with srv._task_lock:
                statuses = {t["id"]: t["status"] for t in
                            map(srv._task_payload, srv._tasks.values())}
            self.assertIn("fail", statuses.values())

    def test_emit_arity_guard_direct(self):
        srv, buf = make_server()
        srv.emit(("log", "a", "b"))              # 三元组,解包失败
        o = objs(buf)[0]
        self.assertEqual(o["type"], "error")
        self.assertIn("emit 契约错误", o["message"])

    def test_dlone_dldone_drop_chapters(self):
        """book 的 chapters(全书正文)不进 JSONL;其余字段名不变。"""
        srv, buf = make_server()
        srv.emit(("dlone", (dict(BOOK), "/out/x.epub", 0, 1)))
        srv.emit(("dldone", ("single", "epub", [(dict(BOOK), "/out/x.epub")], [])))
        rows = objs(buf)
        b1 = rows[0]["payload"][0]
        self.assertNotIn("chapters", b1)
        self.assertEqual(b1["title"], "斗破苍穹")
        self.assertEqual(b1["ok"], 9)
        b2 = rows[1]["payload"][2][0][0]
        self.assertNotIn("chapters", b2)


# --------------------------------------------------------- busy / stop ------
class TestBusyAndStop(unittest.TestCase):
    def _blocking_search(self, started):
        def fake(srcs, key, *, emit, stop, fuzzy=True, workers=None, keep=None,
                 progress_cb=None, pause=None):
            started.set()
            while not stop.is_set():
                time.sleep(0.01)
            emit(("sres", (0, fuzzy)))
        return fake

    def test_busy_rejects_second_heavy(self):
        """busy 单槽语义(v1.43 仅剩 auth.fetch): 第二个重操作被拒。

        search/verify 已迁任务注册表(多会话并发), 不再受 busy 拒绝。
        """
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            ev1 = threading.Event()
            srv._start_heavy("auth.fetch", lambda stop: ev1.wait(3))
            srv.handle_line(json.dumps({"cmd": "auth.fetch", "url": "http://x"}))
            srv.join()
            rows = objs(buf)
            busy = [o for o in rows if o.get("type") == "busy"]
            self.assertTrue(busy, rows)
            self.assertEqual(busy[0]["cmd"], "auth.fetch")

    def test_paused_search_holds_replies_until_resume_or_stop(self):
        """在途请求暂停后返回；继续补发，直接停止则丢弃缓存。"""
        for resume in (True, False):
            with self.subTest(resume=resume), tempfile.TemporaryDirectory() as td:
                prep_sources(td)
                srv, buf = make_server(td)
                started, release, replied = (threading.Event() for _ in range(3))

                def request(src, key):
                    started.set()
                    release.wait(3)
                    replied.set()
                    return [dict(HIT)], ""

                with patch.object(server.engine, "_searchable", return_value=True), \
                     patch.object(server.engine, "_search_task", side_effect=request):
                    feed(srv, {"cmd": "search", "keyword": "斗破", "fuzzy": False,
                               "rel": False})
                    self.assertTrue(started.wait(2))
                    tid = next(o["id"] for o in objs(buf) if o.get("cmd") == "task")
                    feed(srv, {"cmd": "task.pause", "id": tid})
                    release.set()
                    self.assertTrue(replied.wait(2))
                    self.assertFalse(srv.join(0.15))
                    self.assertFalse(any(o.get("kind") in ("hit", "sprog", "sres")
                                         for o in objs(buf)))
                    feed(srv, {"cmd": "task.pause", "id": tid, "value": False}
                         if resume else {"cmd": "task.stop", "id": tid})
                    self.assertTrue(srv.join(2))
                    rows = objs(buf)
                    self.assertEqual(sum(o.get("kind") == "hit" for o in rows), int(resume))
                    result, = [o for o in rows if o.get("kind") == "sres"]
                    self.assertEqual(result["stopped"], not resume)
                    if not resume:
                        self.assertEqual(result["payload"][2:], [[], True])
                        self.assertEqual(srv._tasks[tid]["done"], 0)

    def test_search_stop_does_not_wait_for_inflight_source(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            started, release = threading.Event(), threading.Event()

            def request(src, key):
                started.set()
                release.wait(5)
                return [dict(HIT)], ""

            with patch.object(server.engine, "_searchable", return_value=True), \
                 patch.object(server.engine, "_search_task", side_effect=request):
                try:
                    feed(srv, {"cmd": "search", "keyword": "斗破"})
                    self.assertTrue(started.wait(2))
                    tid = next(o["id"] for o in objs(buf) if o.get("cmd") == "task")
                    feed(srv, {"cmd": "task.stop", "id": tid})
                    self.assertTrue(srv.join(1))
                    self.assertEqual(srv._tasks[tid]["status"], "cancel")
                    self.assertFalse(any(o.get("kind") == "hit" for o in objs(buf)))
                finally:
                    release.set()

    def test_search_tasks_run_concurrent_and_stop(self):
        """v1.43 多会话: 两个 search 任务并发受理, task.stop 可停其中一个。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            started = threading.Event()
            with patch.object(server, "search_run",
                              side_effect=self._blocking_search(started)):
                feed(srv, {"cmd": "search", "keyword": "剑来"})
                feed(srv, {"cmd": "search", "keyword": "诡秘之主"})
                self.assertTrue(started.wait(2))
                tasks = [o for o in objs(buf)
                         if o.get("cmd") == "task" and o.get("kind") == "search"]
                self.assertEqual(len(tasks), 2, tasks)
                for t in tasks:
                    feed(srv, {"cmd": "task.stop", "id": t["id"]})
                self.assertTrue(srv.join(3))
            rows = objs(buf)
            stop_ack = [o for o in rows
                        if o.get("type") == "ack" and o.get("cmd") == "task.stop"]
            self.assertTrue(stop_ack and stop_ack[0]["stopping"])
            results = [o for o in rows if o.get("kind") == "sres"]
            self.assertEqual({o["task_id"] for o in results if o["stopped"]},
                             {t["id"] for t in tasks})
            with srv._task_lock:
                statuses = {t["id"]: t["status"] for t in
                            map(srv._task_payload, srv._tasks.values())}
            self.assertEqual(statuses[tasks[0]["id"]], "cancel")
            feed(srv, {"cmd": "tasks.list"})
            self.assertEqual({t["keyword"] for t in objs(buf)[-1]["items"]},
                             {"剑来", "诡秘之主"})

    def test_stop_interrupts_and_acks(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            started = threading.Event()
            with patch.object(server, "search_run",
                              side_effect=self._blocking_search(started)):
                feed(srv, {"cmd": "search", "keyword": "剑来"})
                self.assertTrue(started.wait(2))
                # v1.43: 停搜索 = task.stop(旧 cmd=stop 只停 auth.fetch 单槽)
                tasks = [o for o in objs(buf)
                         if o.get("cmd") == "task" and o.get("kind") == "search"]
                feed(srv, {"cmd": "task.stop", "id": tasks[0]["id"]})
                self.assertTrue(srv.join(3))
            rows = objs(buf)
            stop_ack = [o for o in rows
                        if o.get("type") == "ack" and o.get("cmd") == "task.stop"]
            self.assertTrue(stop_ack and stop_ack[0]["stopping"])
            self.assertTrue(any(o.get("kind") == "sres" for o in rows))


# ------------------------------------------------------ 命令语义/映射 -------
class TestCommandSemantics(unittest.TestCase):
    def test_merge_mode_maps_to_batch(self):
        """download mode='merge'(前端口径)→ core download_run mode='batch'。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            out = Path(td) / "out"
            srv, buf = make_server(td)
            seen = {}
            with patch.object(server, "download_run",
                              side_effect=lambda hits, o, mode, fmt, *,
                              emit, stop, workers=None, gate=None, **kw: seen.update(mode=mode, fmt=fmt,
                                                      out=o, n=len(hits))):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "mode": "merge", "fmt": "txt", "out": str(out)})
                srv.join()
            self.assertEqual(seen["mode"], "batch")
            self.assertEqual(seen["fmt"], "txt")
            self.assertEqual(seen["n"], 1)
            self.assertTrue(out.exists())

    def test_download_single_default(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            seen = {}
            with patch.object(server, "download_run",
                              side_effect=lambda hits, o, mode, fmt, *,
                              emit, stop, workers=None, gate=None, **kw: seen.update(mode=mode)):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o")})
                srv.join()
            self.assertEqual(seen["mode"], "single")

    def test_download_missing_hits_error(self):
        srv, buf = make_server()
        feed(srv, {"cmd": "download"})
        self.assertEqual(objs(buf)[0]["type"], "error")

    def test_search_missing_keyword_error(self):
        srv, buf = make_server()
        feed(srv, {"cmd": "search"})
        o = objs(buf)[0]
        self.assertEqual(o["type"], "error")
        self.assertIn("keyword", o["message"])

    def test_search_deep_only_filters_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td, n=2)
            srv, buf = make_server(td)
            cap = {}

            def fake_search(srcs, key, *, emit, stop, fuzzy=True,
                            workers=None, keep=None, progress_cb=None, pause=None):
                cap["srcs"] = srcs
                emit(("sres", (len(srcs), fuzzy)))

            def fake_deep(s):
                return False if s.get("bookSourceUrl") == "http://u0" else None

            with patch.object(server, "search_run", side_effect=fake_search), \
                 patch.object(server.engine, "deep_search_ok",
                              side_effect=fake_deep):
                feed(srv, {"cmd": "search", "keyword": "剑来", "deep_only": True})
                srv.join()
            self.assertEqual([s["bookSourceUrl"] for s in cap["srcs"]],
                             ["http://u1"])

    def test_search_group_filters_sources(self):
        """group ≠ 全部时只把该分组下的源交给 search_run,并发一条说明 log。"""
        with tempfile.TemporaryDirectory() as td:
            srcs = [{"bookSourceName": "s0", "bookSourceUrl": "http://u0",
                     "bookSourceGroup": "玄幻,连载"},
                    {"bookSourceName": "s1", "bookSourceUrl": "http://u1",
                     "bookSourceGroup": "都市"}]
            (Path(td) / "a.json").write_text(json.dumps(srcs, ensure_ascii=False),
                                             encoding="utf-8")
            srv, buf = make_server(td)
            cap = {}

            def fake_search(srcs_, key, *, emit, stop, fuzzy=True,
                            workers=None, keep=None, progress_cb=None, pause=None):
                cap["srcs"] = srcs_
                emit(("sres", (len(srcs_), fuzzy)))

            with patch.object(server, "search_run", side_effect=fake_search):
                feed(srv, {"cmd": "search", "keyword": "剑来", "group": "玄幻"})
                srv.join()
            self.assertEqual([s["bookSourceUrl"] for s in cap["srcs"]],
                             ["http://u0"])
            self.assertTrue(any("分组「玄幻」" in (o.get("payload") or "")
                                for o in objs(buf) if o["type"] == "event"
                                and o.get("kind") == "log"))

    # -------- sources 清单 --------
    def test_sources_add_copies_and_skips_artifact(self):
        with tempfile.TemporaryDirectory() as td, \
             tempfile.TemporaryDirectory() as ext:
            ext_p = Path(ext)
            # v1.44.2: sources.add 会校验格式, 空数组/非书源会被拒收,
            # 所以这里用一条最小合法书源(带 bookSourceUrl)。
            legit = ('[{"bookSourceName":"t","bookSourceUrl":'
                     '"https://example.com"}]')
            (ext_p / "new.json").write_text(legit, encoding="utf-8")
            (ext_p / "old.good.json").write_text("[]", encoding="utf-8")
            srv, buf = make_server(td)
            feed(srv, {"cmd": "sources.add",
                       "paths": [str(ext_p / "new.json"),
                                 str(ext_p / "old.good.json")]})
            o = objs(buf)[0]
            self.assertEqual(o["type"], "ack")
            self.assertIn("new.json", o["added"])
            self.assertIn("new.json", o["copied"])       # 不在 shuyuan/ → 复制进去
            self.assertIn("old.good.json", o["skipped"])  # 校验产物不入清单
            self.assertTrue((Path(td) / "new.json").exists())

    def test_sources_add_rejects_rss(self):
        """v1.44.2: RSS 订阅源(无 bookSourceUrl)应被拒收, 不混进书源列表。"""
        with tempfile.TemporaryDirectory() as td, \
             tempfile.TemporaryDirectory() as ext:
            ext_p = Path(ext)
            rss = ('[{"sourceName":"立方","sourceUrl":"https://qq.com#立方",'
                   '"ruleArticles":"$.x","sortUrl":"工具::https://qq.com"}]')
            (ext_p / "rss.json").write_text(rss, encoding="utf-8")
            srv, buf = make_server(td)
            feed(srv, {"cmd": "sources.add", "paths": [str(ext_p / "rss.json")]})
            o = objs(buf)[0]
            self.assertEqual(o["type"], "ack")
            self.assertEqual(o["added"], [])
            self.assertEqual(len(o["rejected"]), 1)
            self.assertIn("订阅源", o["rejected"][0]["reason"])

    def test_sources_remove_only_list(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td, name="a.json")
            srv, buf = make_server(td)
            feed(srv, {"cmd": "sources.remove", "file": "a.json"})
            o = objs(buf)[0]
            self.assertEqual(o["type"], "ack")
            self.assertEqual(o["removed"], "a.json")
            # v1.44.2: 移出后持久化(否则重启复活), note 文案随之变更
            self.assertIn("持久化", o["note"])
            self.assertTrue((Path(td) / "a.json").exists())   # 磁盘文件保留

    def test_sources_remove_not_in_list(self):
        """v1.44.2: 不在清单里的文件点移除, 不能再假成功。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td, name="a.json", name2="b.json")
            srv, buf = make_server(td)
            # 先移出 a.json, 再对 a.json 点一次移除 → 应回 removed=None
            feed(srv, {"cmd": "sources.remove", "file": "a.json"})
            feed(srv, {"cmd": "sources.remove", "file": "a.json"})
            o = objs(buf)[1]
            self.assertEqual(o["type"], "ack")
            self.assertIsNone(o["removed"])
            self.assertIn("本来就不在清单内", o["note"])

    def test_sources_restore(self):
        """v1.44.2: 恢复已移出 → 清单回到目录全集。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td, name="a.json", name2="b.json")
            srv, buf = make_server(td)
            feed(srv, {"cmd": "sources.remove", "file": "a.json"})
            feed(srv, {"cmd": "sources.restore"})
            o = objs(buf)[1]
            self.assertEqual(o["type"], "ack")
            self.assertEqual(o["restored"], 2)
            self.assertIn("a.json", o["checked"])

    def test_sources_list_shape(self):
        with tempfile.TemporaryDirectory() as td:
            srcs = [{"bookSourceName": "s0", "bookSourceUrl": "http://u0",
                     "bookSourceGroup": "玄幻"}]
            (Path(td) / "a.json").write_text(json.dumps(srcs, ensure_ascii=False),
                                             encoding="utf-8")
            srv, buf = make_server(td)
            feed(srv, {"cmd": "sources.list"})
            o = objs(buf)[0]
            self.assertEqual(o["cmd"], "sources.list")
            self.assertEqual(o["files"][0]["name"], "a.json")
            self.assertIn("checked", o)
            self.assertEqual(o["groups"], ["玄幻"])

    def test_sources_list_summary_and_stale_merge(self):
        """v1.38: sources.list 附带校验产物摘要; 源文件变更后信任记录失配 →
        清单标 stale, 合并工作源回退全量表 (陈旧 good 表不再冒充有效表)。"""
        with tempfile.TemporaryDirectory() as td:
            srcs = [{"bookSourceName": "s0", "bookSourceUrl": "http://u0"}]
            (Path(td) / "a.json").write_text(json.dumps(srcs, ensure_ascii=False),
                                             encoding="utf-8")
            good = [{"bookSourceName": "s0", "bookSourceUrl": "http://u0",
                     "respondTime": 100}]
            (Path(td) / "a.good.json").write_text(json.dumps(good, ensure_ascii=False),
                                                  encoding="utf-8")
            err = {"_meta": {"total": 10, "failed": 9,
                             "reason_summary": {"connect": 5, "http_403": 4}},
                   "failures": []}
            (Path(td) / "a.error.json").write_text(json.dumps(err, ensure_ascii=False),
                                                   encoding="utf-8")
            state = Path(td) / "sel_state.json"
            server.core_mem.save_state(
                state, {"verify_dones": {"a.json": {"origin": "0:0"}}})
            srv, buf = make_server(td, state_file=str(state))
            feed(srv, {"cmd": "sources.list"})
            o = objs(buf)[0]
            summ = o["files"][0]["summary"]
            self.assertEqual(summ["good"], 1)
            self.assertEqual(summ["failed"], 9)
            self.assertEqual(summ["reasons"]["connect"], 5)
            self.assertTrue(summ["stale"])
            # 指纹失配 → 合并回退全量表
            merged = server._merge_sources(Path(td), state_file=str(state))
            self.assertFalse(merged[0].get("_from_good"))
            # 指纹一致 → 采用有效表
            rec = server.core_mem.load_state(state)
            rec["verify_dones"]["a.json"] = {
                "origin": server.file_fingerprint(Path(td) / "a.json")}
            server.core_mem.save_state(state, rec)
            merged2 = server._merge_sources(Path(td), state_file=str(state))
            self.assertTrue(merged2[0].get("_from_good"))


# ------------------------------------------------------------ 分组纯函数 ----
class TestGroupFunctions(unittest.TestCase):
    def test_split_groups(self):
        self.assertEqual(split_groups({"bookSourceGroup": "玄幻, 连载,,\n都市"}),
                         ["玄幻", "连载", "都市"])
        self.assertEqual(split_groups({}), [])
        self.assertEqual(split_groups({"bookSourceGroup": None}), [])

    def test_collect_groups_dedup_sorted(self):
        srcs = [{"bookSourceGroup": "b,a"}, {"bookSourceGroup": "a"}, {}]
        self.assertEqual(collect_groups(srcs), ["a", "b"])

    def test_filter_by_group(self):
        srcs = [{"bookSourceName": "s0", "bookSourceGroup": "玄幻,连载"},
                {"bookSourceName": "s1", "bookSourceGroup": "都市"}]
        self.assertEqual(filter_by_group(srcs, "全部"), srcs)
        self.assertEqual(filter_by_group(srcs, ""), srcs)
        self.assertEqual(filter_by_group(srcs, None), srcs)
        self.assertEqual([s["bookSourceName"] for s in
                          filter_by_group(srcs, "连载")], ["s0"])
        self.assertEqual(filter_by_group(srcs, "不存在的组"), [])


# ------------------------------------------------------------ auth ----------
class TestAuthCommands(unittest.TestCase):
    def test_empty_urls_never_expand_to_all_sources(self):
        srv, buf = make_server()
        with patch.object(server, "_merge_sources") as merge, \
             patch.object(server.core_auth, "AuthManager") as manager:
            feed(srv, {"cmd": "auth.batch.start", "urls": []})
            merge.assert_not_called()
            manager.assert_not_called()
            self.assertEqual(objs(buf)[-1]["hosts"], 0)

    def test_auth_list_entries(self):
        srv, buf = make_server()
        with patch.object(server, "load_auth_state",
                          return_value={"http://u": {"cookie": "k=v",
                                                     "header": {"A": "1"}}}):
            feed(srv, {"cmd": "auth.list"})
        o = objs(buf)[0]
        self.assertEqual(o["cmd"], "auth.list")
        self.assertEqual(o["count"], 1)
        self.assertEqual(o["entries"][0]["url"], "http://u")
        self.assertEqual(o["entries"][0]["cookie"], "k=v")
        self.assertEqual(o["entries"][0]["header"], {"A": "1"})

    def test_auth_save_applies_and_persists(self):
        srv, buf = make_server()
        persisted = {}
        with patch.object(server, "load_auth_state", return_value={}), \
             patch.object(server.core_auth, "persist",
                          side_effect=lambda a: persisted.update(a)):
            feed(srv, {"cmd": "auth.save", "urls": ["http://u"],
                       "cookie": "k=v", "header": {"Referer": "http://u"}})
        o = objs(buf)[0]
        self.assertEqual(o["cmd"], "auth.save")
        self.assertEqual(o["count"], 1)
        self.assertEqual(persisted["http://u"]["cookie"], "k=v")
        self.assertEqual(persisted["http://u"]["header"], {"Referer": "http://u"})

    def test_auth_save_bad_header_error(self):
        srv, buf = make_server()
        with patch.object(server, "load_auth_state", return_value={}):
            feed(srv, {"cmd": "auth.save", "urls": ["http://u"],
                       "header": "not-a-dict"})
        self.assertEqual(objs(buf)[0]["type"], "error")

    def test_auth_fetch_requires_url(self):
        srv, buf = make_server()
        with patch.object(server, "cdp_cookie", object()):
            feed(srv, {"cmd": "auth.fetch"})
        o = objs(buf)[0]
        self.assertEqual(o["type"], "error")
        self.assertIn("auth.fetch", o["cmd"])

    def test_batch_start_failure_releases_state(self):
        """启动失败也要收尾: 批量状态机释放、任务结束、下一轮能再启动。

        此前失败只发 error 不发 auto_done, _auth_mgr 永不清空 —— 之后每次
        批量抓取都被「已有批量抓取在进行」拒绝(v1.44.4 修复)。
        """
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "a.json").write_text(json.dumps(
                [{"bookSourceName": "s", "bookSourceUrl": "https://a.com"}],
                ensure_ascii=False), encoding="utf-8")
            srv, buf = make_server(td)
            with patch.object(server, "load_auth_state", return_value={}), \
                 patch.object(server.core_auth.cdp_cookie, "launch_for_auth",
                              side_effect=RuntimeError("浏览器起不来")):
                feed(srv, {"cmd": "auth.batch.start"})
                tid = srv._auth_task
                self.assertIsNotNone(tid)
                srv._tasks[tid]["_thread"].join(5)   # 等收尾任务结束
            out = objs(buf)
            auto = [o for o in out if o.get("kind") == "auto_done"]
            self.assertEqual(len(auto), 1, out)
            self.assertEqual(auto[0]["payload"]["error"], "浏览器起不来")
            self.assertTrue(auto[0]["payload"]["stopped"])
            self.assertIsNone(srv._auth_mgr)
            self.assertEqual(srv._tasks[tid]["status"], "done")
            # 收尾后再启动不再被"已有批量抓取在进行"挡住
            with patch.object(server, "load_auth_state", return_value={}), \
                 patch.object(server.core_auth.cdp_cookie, "launch_for_auth",
                              side_effect=RuntimeError("again")):
                feed(srv, {"cmd": "auth.batch.start"})
                srv._tasks[srv._auth_task]["_thread"].join(5)
            errs = [o for o in objs(buf)
                    if "已有批量抓取" in str(o.get("message"))]
            self.assertFalse(errs, errs)


# ------------------------------------------------------- 数据目录/清理 ----
from core import config as _cfg

_CFG_PATH_ATTRS = ("DATA_DIR", "SOURCE_DIR", "DEFAULT_SOURCE", "DEFAULT_OUT",
                   "STATE_FILE", "AUTH_PROFILE_DIR")


def _snapshot_cfg():
    return {k: getattr(_cfg, k) for k in _CFG_PATH_ATTRS}


def _restore_cfg(snap):
    for k, v in snap.items():
        setattr(_cfg, k, v)


class TestDataDirAndCleanup(unittest.TestCase):
    def setUp(self):
        self.snap = _snapshot_cfg()

    def tearDown(self):
        _restore_cfg(self.snap)

    def _point_cfg_at(self, data_dir):
        _cfg.set_data_dir(data_dir)

    def test_config_get_and_hello_expose_data_dir(self):
        srv, buf = make_server()
        feed(srv, {"cmd": "config.get"})
        o = objs(buf)[0]
        for k in ("data_dir", "auth_profile_dir", "default_source"):
            self.assertIn(k, o)

    def test_data_getdir(self):
        srv, buf = make_server()
        feed(srv, {"cmd": "data.getdir"})
        o = objs(buf)[0]
        self.assertEqual(o["cmd"], "data.getdir")
        self.assertIn("data_dir", o)

    def test_data_setdir_migrates_and_cleans_old(self):
        with tempfile.TemporaryDirectory() as old, \
                tempfile.TemporaryDirectory() as new:
            old, new = Path(old), Path(new)
            (old / "shuyuan").mkdir()
            (old / "shuyuan" / "a.json").write_text("[]", encoding="utf-8")
            (old / "downloads").mkdir()
            (old / "downloads" / "x.epub").write_text("book", encoding="utf-8")
            (old / "auth_profile").mkdir()
            (old / "auth_profile" / "prefs").write_text("{}", encoding="utf-8")
            (old / "sel_state.json").write_text("{}", encoding="utf-8")
            self._point_cfg_at(old)
            srv, buf = make_server(old / "shuyuan",
                                   state_file=old / "sel_state.json")
            feed(srv, {"cmd": "data.setdir", "path": str(new)})
            o = objs(buf)[-1]
            self.assertEqual(o["type"], "ack", buf.getvalue())
            self.assertEqual(o["cmd"], "data.setdir")
            self.assertEqual(sorted(o["moved"]),
                             ["auth_profile", "downloads", "sel_state.json",
                              "shuyuan"])
            self.assertEqual(str(_cfg.DATA_DIR), str(new.resolve()))
            self.assertTrue((new / "shuyuan" / "a.json").exists())
            self.assertTrue((new / "downloads" / "x.epub").exists())
            for gone in ("shuyuan", "downloads", "auth_profile",
                         "sel_state.json"):
                self.assertFalse((old / gone).exists(), gone)
            self.assertEqual(str(srv.source_dir), str(_cfg.SOURCE_DIR))

    def test_data_setdir_keeps_existing_target_items(self):
        with tempfile.TemporaryDirectory() as old, \
                tempfile.TemporaryDirectory() as new:
            old, new = Path(old), Path(new)
            (old / "shuyuan").mkdir()
            (old / "shuyuan" / "a.json").write_text("[]", encoding="utf-8")
            (new / "shuyuan").mkdir()
            (new / "shuyuan" / "keep.json").write_text("[]", encoding="utf-8")
            self._point_cfg_at(old)
            srv, buf = make_server(old / "shuyuan", state_file=False)
            feed(srv, {"cmd": "data.setdir", "path": str(new)})
            o = objs(buf)[-1]
            self.assertIn("shuyuan", o["kept_old"])
            self.assertNotIn("shuyuan", o["moved"])
            self.assertTrue((old / "shuyuan" / "a.json").exists())
            self.assertTrue((new / "shuyuan" / "keep.json").exists())

    def test_data_setdir_same_dir_unchanged(self):
        with tempfile.TemporaryDirectory() as old:
            self._point_cfg_at(Path(old))
            srv, buf = make_server(state_file=False)
            feed(srv, {"cmd": "data.setdir", "path": str(Path(old).resolve())})
            o = objs(buf)[-1]
            self.assertTrue(o.get("unchanged"))

    def test_data_setdir_busy_rejected(self):
        srv, buf = make_server()
        srv.busy = True
        feed(srv, {"cmd": "data.setdir", "path": "C:/whatever"})
        self.assertEqual(objs(buf)[0]["type"], "busy")

    def test_cache_clear_removes_artifacts_keeps_user_data(self):
        with tempfile.TemporaryDirectory() as td:
            sd = Path(td)
            (sd / "bookSource.json").write_text("[]", encoding="utf-8")
            (sd / "bookSource.good.json").write_text("[]", encoding="utf-8")
            (sd / "bookSource.deep.json").write_text("[]", encoding="utf-8")
            (sd / "auth_state.json").write_text("{}", encoding="utf-8")
            state = sd / "sel_state.json"
            state.write_text(json.dumps({"verify_dones": {"a": 1},
                                         "sources": ["bookSource.json"],
                                         "selected": [[1, 2]]}),
                             encoding="utf-8")
            self._point_cfg_at(sd)
            srv, buf = make_server(sd, state_file=state)
            srv.checked_files = ["bookSource.json"]
            feed(srv, {"cmd": "cache.clear"})
            o = objs(buf)[-1]
            self.assertEqual(o["cmd"], "cache.clear")
            self.assertEqual(sorted(o["deleted"]),
                             ["bookSource.deep.json", "bookSource.good.json"])
            self.assertTrue((sd / "bookSource.json").exists())
            self.assertTrue((sd / "auth_state.json").exists())
            mem = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(mem["verify_dones"], {})
            self.assertEqual(mem["selected"], [])
            self.assertEqual(mem["sources"], ["bookSource.json"])  # 清单保留
            self.assertEqual(srv.checked_files, ["bookSource.json"])

    def test_data_clear_wipes_credentials_and_sources(self):
        with tempfile.TemporaryDirectory() as td, \
                tempfile.TemporaryDirectory() as prof:
            sd = Path(td)
            (sd / "bookSource.json").write_text("[]", encoding="utf-8")
            (sd / "imported.json").write_text("[]", encoding="utf-8")
            (sd / "imported.good.json").write_text("[]", encoding="utf-8")
            (sd / "auth_state.json").write_text('{"http://u":{}}',
                                                encoding="utf-8")
            state = sd / "sel_state.json"
            state.write_text("{}", encoding="utf-8")
            out = sd / "downloads"
            out.mkdir()
            (out / "x.epub").write_text("b", encoding="utf-8")
            self._point_cfg_at(sd)
            _cfg.AUTH_PROFILE_DIR = Path(prof)
            (Path(prof) / "prefs").write_text("{}", encoding="utf-8")
            with tempfile.TemporaryDirectory() as ctd:
                with patch.dict(os.environ,
                                {"BOOKDL_COOKIE_DB": str(Path(ctd) / "cookies.db")}):
                    srv, buf = make_server(sd, state_file=state)
                    feed(srv, {"cmd": "data.clear"})
                o = objs(buf)[-1]
                self.assertEqual(o["cmd"], "data.clear")
                for gone in ("bookSource.json", "imported.json",
                             "imported.good.json", "auth_state.json"):
                    self.assertFalse((sd / gone).exists(), gone)
                self.assertFalse(state.exists())
                self.assertFalse((Path(prof) / "prefs").exists())
                self.assertTrue((out / "x.epub").exists())   # 下载不动
                self.assertIsNone(srv.checked_files)

    def test_downloads_list_sort_and_boundary_delete(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "downloads"
            out.mkdir()
            a = out / "a.epub"
            b = out / "b.txt"
            skip = out / "notes.md"
            a.write_text("1", encoding="utf-8")
            b.write_text("22", encoding="utf-8")
            skip.write_text("x", encoding="utf-8")
            os.utime(a, (100, 100))
            os.utime(b, (200, 200))
            with patch.object(_cfg, "DEFAULT_OUT", out):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.list"})
                o = objs(buf)[-1]
                self.assertEqual([i["file"] for i in o["items"]],
                                 ["b.txt", "a.epub"])       # mtime 新→旧
                self.assertEqual(o["items"][1]["ext"], "epub")
                # 目录外路径拒绝
                outside = Path(td) / "secret.txt"
                outside.write_text("s", encoding="utf-8")
                feed(srv, {"cmd": "downloads.delete", "path": str(outside)})
                self.assertEqual(objs(buf)[-1]["type"], "error")
                self.assertTrue(outside.exists())
                # 目录内允许
                feed(srv, {"cmd": "downloads.delete", "path": str(b)})
                ack = objs(buf)[-1]
                self.assertTrue(ack.get("deleted"))
                self.assertFalse(b.exists())


# ------------------------------------------------------------- 导出格式 ------
class TestFmtWhitelist(unittest.TestCase):
    """v1.45.0: 删除 auto 格式, 只认 txt/epub, 非法值落 txt 并留日志。"""

    BOOK = {"title": "书", "source": "源A"}

    def test_txt_is_default(self):
        from core.download import export_one
        with tempfile.TemporaryDirectory() as td, \
                patch("core.download.export") as ex:
            ex.safe_name.side_effect = lambda s: s
            ex.export_txt.return_value = str(Path(td) / "书.txt")
            r = export_one(dict(self.BOOK), td, None, batch=False)
            self.assertEqual(r, ex.export_txt.return_value)
            ex.export_epub.assert_not_called()

    def test_legacy_auto_falls_to_txt(self):
        """旧前端还会发 "auto": 现在按 txt 处理, 不再尝试 EPUB。"""
        from core.download import export_one
        with tempfile.TemporaryDirectory() as td, \
                patch("core.download.export") as ex:
            ex.safe_name.side_effect = lambda s: s
            ex.export_txt.return_value = str(Path(td) / "书.txt")
            r = export_one(dict(self.BOOK), td, "auto", batch=False)
            self.assertEqual(r, ex.export_txt.return_value)
            ex.export_epub.assert_not_called()

    def test_epub_still_supported(self):
        from core.download import export_one
        with tempfile.TemporaryDirectory() as td, \
                patch("core.download.export") as ex:
            ex.safe_name.side_effect = lambda s: s
            ex.export_epub.return_value = str(Path(td) / "书.epub")
            r = export_one(dict(self.BOOK), td, "epub", batch=False)
            self.assertEqual(r, ex.export_epub.return_value)
            ex.export_txt.assert_not_called()

    def test_explicit_epub_error_not_swallowed(self):
        from core.download import export_one
        with tempfile.TemporaryDirectory() as td, \
                patch("core.download.export") as ex:
            ex.safe_name.side_effect = lambda s: s
            ex.export_epub.side_effect = RuntimeError("boom")
            with self.assertRaises(RuntimeError):
                export_one(dict(self.BOOK), td, "epub", batch=False)

    def test_download_cmd_fmt_whitelist(self):
        """非法格式与缺省都落 txt, 且非法值会留一条 [注意] 日志。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            seen = {}
            with patch.object(server, "download_run",
                              side_effect=lambda hits, o, mode, fmt, *,
                              emit, stop, workers=None, gate=None, **kw:
                              seen.update(fmt=fmt)):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "fmt": "exe", "out": str(Path(td) / "o")})
                srv.join()
            self.assertEqual(seen["fmt"], "txt")
            logs = [o for o in objs(buf) if o.get("kind") == "log"]
            self.assertTrue(any("[注意]" in str(o.get("payload")) for o in logs),
                            logs)
            with patch.object(server, "download_run",
                              side_effect=lambda hits, o, mode, fmt, *,
                              emit, stop, workers=None, gate=None, **kw:
                              seen.update(fmt=fmt)):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o")})
                srv.join()
            self.assertEqual(seen["fmt"], "txt")        # 缺省 txt


# ------------------------------------------------- 任务注册表(v1.42) --------
class TestTaskRegistry(unittest.TestCase):
    def test_download_creates_task_and_completes(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            out = Path(td) / "out"
            srv, buf = make_server(td)
            with patch.object(server, "download_run",
                              side_effect=lambda hits, o, mode, fmt, *,
                              emit, stop, workers=None, gate=None, **kw:
                              emit(("dlprog", (5, 10, "x")))):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(out)})
                self.assertTrue(srv.join(5))
            rows = objs(buf)
            ack = [o for o in rows if o.get("type") == "ack"
                   and o.get("cmd") == "task"][0]
            self.assertEqual(ack["kind"], "download")
            # dlprog 事件带 task_id 且数值回写任务表
            ev = [o for o in rows if o.get("type") == "event"
                  and o.get("kind") == "dlprog"][0]
            self.assertEqual(ev.get("task_id"), ack["id"])
            feed(srv, {"cmd": "tasks.list"})
            listing = [o for o in objs(buf) if o.get("cmd") == "tasks.list"][0]
            t = listing["items"][0]
            self.assertEqual(t["status"], "done")
            self.assertEqual((t["done"], t["total"]), (5, 10))

    def test_two_downloads_run_in_parallel(self):
        """两个下载同时受理(不再互斥 busy), 都能跑完。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            gate = threading.Event()

            def slow(hits, o, mode, fmt, *, emit, stop, workers=None, gate=None, **kw):
                gate.wait(3)
            with patch.object(server, "download_run", side_effect=slow):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o1")})
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o2")})
            rows = objs(buf)
            acks = [o for o in rows if o.get("type") == "ack"
                    and o.get("cmd") == "task"]
            self.assertEqual(len(acks), 2)          # 两个都被受理
            busy = [o for o in rows if o.get("type") == "busy"]
            self.assertEqual(busy, [])              # 没有 busy 拒绝
            gate.set()
            self.assertTrue(srv.join(5))

    def test_task_stop_and_remove(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            stop_flag = threading.Event()

            def forever(hits, o, mode, fmt, *, emit, stop, workers=None, gate=None, **kw):
                stop.wait(5)
                stop_flag.set()
            with patch.object(server, "download_run", side_effect=forever):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o")})
                tid = [o for o in objs(buf) if o.get("cmd") == "task"][0]["id"]
                feed(srv, {"cmd": "task.stop", "id": tid})
                self.assertTrue(stop_flag.wait(3))
                self.assertTrue(srv.join(5))
                feed(srv, {"cmd": "task.remove", "id": tid})
                ack = [o for o in objs(buf)
                       if o.get("cmd") == "task.remove"][0]
                self.assertTrue(ack["removed"])

    def test_review_rejects_outside_paths(self):
        srv, buf = make_server()
        feed(srv, {"cmd": "review", "paths": ["C:/Windows/notepad.exe"],
                   "mode": "local"})
        self.assertEqual(objs(buf)[0]["type"], "error")

    def test_ai_config_validation(self):
        # ai_config 落盘在 _config.SOURCE_DIR —— 必须指到临时目录,
        # 否则测试会把假密钥写进真实 shuyuan/ai_config.json。
        with tempfile.TemporaryDirectory() as td:
            old_src = server._config.SOURCE_DIR
            server._config.SOURCE_DIR = Path(td)
            try:
                srv, buf = make_server(td)
                feed(srv, {"cmd": "ai.config", "save": True, "url": "x"})
                self.assertEqual(objs(buf)[0]["type"], "error")
                feed(srv, {"cmd": "ai.config", "save": True,
                           "url": "https://api.deepseek.com",
                           "model": "deepseek-chat", "key": "sk-t",
                           "provider": "DeepSeek"})
                ack = [o for o in objs(buf) if o.get("saved")][0]
                self.assertEqual(ack["cmd"], "ai.config")
                # 空 key 保存(只改 url/model)不丢已存密钥 ——
                # 前端密钥框"留空则不修改"的契约
                feed(srv, {"cmd": "ai.config", "save": True,
                           "url": "https://api.deepseek.com",
                           "model": "deepseek-chat-v2"})
                from core.review import load_ai_config
                got = load_ai_config()
                self.assertEqual(got.get("key"), "sk-t")
                self.assertEqual(got.get("model"), "deepseek-chat-v2")
            finally:
                server._config.SOURCE_DIR = old_src

    def test_failed_book_keeps_chapter_progress_in_process_history(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)

            def fail(hits, out, mode, fmt, *, emit, **kwargs):
                emit(("dlprog", (2, 9, "第2章")))
                emit(("dldone", (mode, fmt, [], [(0, "书", "源", "书源超时")])))

            with patch.object(server, "download_run", side_effect=fail):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o")})
                self.assertTrue(srv.join(5))
            feed(srv, {"cmd": "tasks.list"})
            rows = objs(buf)
            task, = next(row["items"] for row in rows if row.get("cmd") == "tasks.list")
            self.assertEqual((task["status"], task["done"], task["total"]),
                             ("fail", 2, 9))
            self.assertTrue(any(row.get("kind") == "dlerr" and
                                row.get("task_id") == task["id"] for row in rows))
            feed(srv, {"cmd": "task.remove", "id": task["id"]})
            self.assertTrue(objs(buf)[-1]["removed"])

    def test_download_task_fail_on_error(self):
        """download_run 异常 → 任务标 fail(不能假装 done)。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)

            def boom(hits, o, mode, fmt, *, emit, stop, workers=None,
                     gate=None, **kw):
                emit(("dlerr", "下载线程异常,已终止: 测试爆炸"))
                raise RuntimeError("测试爆炸")
            with patch.object(server, "download_run", side_effect=boom):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o")})
                self.assertTrue(srv.join(5))
            feed(srv, {"cmd": "tasks.list"})
            t = [o for o in objs(buf) if o.get("cmd") == "tasks.list"][
                0]["items"][0]
            self.assertEqual(t["status"], "fail")
            self.assertIn("测试爆炸", t["note"])

    def test_task_pause_queued_stays_paused(self):
        """排队中被暂停的任务: 获得槽位后保持 pause 态(不覆盖成 run)。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            hold = threading.Event()

            def slow(hits, o, mode, fmt, *, emit, stop, workers=None,
                     gate=None, **kw):
                hold.wait(5)
            with patch.object(server, "download_run", side_effect=slow):
                for i in range(server.MAX_DL_BATCHES + 1):
                    feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                               "out": str(Path(td) / ("o%d" % i))})
                tid = [o for o in objs(buf)
                       if o.get("cmd") == "task"][-1]["id"]
                feed(srv, {"cmd": "task.pause", "id": tid, "value": True})
                hold.set()                                # 释放槽位
                batch = srv._batches[srv._tasks[tid]["batch_id"]]
                self.assertTrue(batch.admitted.wait(2))
                self.assertEqual(srv._tasks[tid]["status"], "pause")
                self.assertFalse(srv._tasks[tid].get("started"))
                feed(srv, {"cmd": "task.pause", "id": tid, "value": False})
                self.assertTrue(srv.join(5))
            feed(srv, {"cmd": "tasks.list"})
            rows = {t["id"]: t for t in
                    [o for o in objs(buf) if o.get("cmd") == "tasks.list"][
                        0]["items"]}
            self.assertEqual(rows[tid]["status"], "done")

    def test_task_pause_after_finish_not_stuck(self):
        """已完结的任务收到 pause 不被覆盖成"已暂停"(防 TOCTOU 卡显示)。"""
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            with patch.object(server, "download_run",
                              side_effect=lambda hits, o, mode, fmt, *,
                              emit, stop, workers=None, gate=None, **kw: None):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o")})
                self.assertTrue(srv.join(5))
                tid = [o for o in objs(buf)
                       if o.get("cmd") == "task"][0]["id"]
            feed(srv, {"cmd": "task.pause", "id": tid, "value": True})
            feed(srv, {"cmd": "tasks.list"})
            t = [o for o in objs(buf) if o.get("cmd") == "tasks.list"][
                0]["items"][0]
            self.assertEqual(t["status"], "done")

    def test_policy_set(self):
        srv, buf = make_server()
        feed(srv, {"cmd": "policy.set", "policy": "aggr"})
        ack = [o for o in objs(buf) if o.get("cmd") == "policy.set"][0]
        self.assertEqual(ack["policy"], "aggr")
        feed(srv, {"cmd": "policy.set", "policy": "nope"})
        self.assertEqual(objs(buf)[-1]["type"], "error")
        feed(srv, {"cmd": "policy.set", "policy": "auto"})

    def test_guard_idle_rejects_while_task_running(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            hold = threading.Event()

            # download_run 的关键字参数 gate 是"暂停门闸函数", 与 Event 同名会
            # 遮蔽 —— 这里改用 hold, 否则 gate.wait() 直接 AttributeError,
            # 任务瞬间 fail, 轻量命令的拒绝就测不到了(旧写法靠竞态偶然通过)。
            def slow(hits, o, mode, fmt, *, emit, stop, workers=None,
                     gate=None, **kw):
                hold.wait(3)
            with patch.object(server, "download_run", side_effect=slow):
                feed(srv, {"cmd": "download", "hits": [dict(HIT)],
                           "out": str(Path(td) / "o")})
                # 等任务真正进 run 态再发轻量命令(queued 阶段不算"运行中")
                for _ in range(200):
                    if any(t["status"] == "run" for t in srv._tasks.values()):
                        break
                    time.sleep(0.02)
                feed(srv, {"cmd": "downloads.delete", "path": "whatever"})
                busy = [o for o in objs(buf) if o.get("type") == "busy"]
                self.assertTrue(busy, "下载任务运行中应拒绝轻量命令")
                hold.set()
                self.assertTrue(srv.join(5))


# ------------------------------------------------------- AI 联动桥白名单 ------
class TestBridgeStart(unittest.TestCase):
    """v1.44.4: 全新数据目录里打开联动开关要能起来(先建目录再写发现文件)。"""

    def test_start_creates_missing_data_dir(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "brand-new" / "nested"
            self.assertFalse(target.exists())
            snap = _snapshot_cfg()
            try:
                _cfg.DATA_DIR = target
                srv, buf = make_server(td)
                info = srv.bridge_start()
                self.assertTrue(info["port"] > 0)
                disc = json.loads((target / "bridge.json").read_text(encoding="utf-8"))
                self.assertEqual(disc["port"], info["port"])
                self.assertFalse((target / "bridge.tmp").exists())
                srv.bridge_stop()
                self.assertFalse((target / "bridge.json").exists())
            finally:
                _restore_cfg(snap)


class TestBridgeAllowlist(unittest.TestCase):
    """v1.44.3: 桥只放行搜索/校验/下载/任务控制/只读查询; 凭据、数据目录、
    清理、AI 配置、成品打开删除一律拒绝, 且被拒命令不得被执行。"""

    EXPECTED = frozenset((
        "init", "config.get", "tasks.list",
        "search", "verify", "download", "review", "reports.get",
        "sources.list", "downloads.list",
        "site.list", "site.set", "site.remove",
        "task.stop", "task.pause", "task.remove", "tasks.clear",
        "policy.set", "bridge.status", "stop",
    ))

    def test_allowlist_is_exactly_the_policy(self):
        # 白名单是显式决策: 增删条目必须同时改这里, 防止新命令被顺手放开。
        self.assertEqual(server.Server._BRIDGE_ALLOW, self.EXPECTED)

    def test_rejected_commands_are_not_executed(self):
        with tempfile.TemporaryDirectory() as td:
            srv, buf = make_server(td)
            for cmd in ("auth.list", "auth.save", "auth.fetch", "auth.batch.start",
                        "ai.config", "data.getdir", "data.setdir", "data.clear",
                        "cache.clear", "downloads.open", "downloads.delete",
                        "sources.add", "sources.remove", "repair.apply",
                        "bridge.start", "bridge.stop", "nope", ""):
                rep = srv.bridge_dispatch({"cmd": cmd})
                self.assertEqual(len(rep), 1, cmd)
                self.assertEqual(rep[0]["type"], "error", cmd)
                self.assertEqual(rep[0]["cmd"], cmd)
                self.assertIn("联动桥不允许该命令", rep[0]["message"])
        # 拒绝发生在分发之前: stdout 上只有拒绝日志事件, 没有任何命令 reply
        # (ack/error/hello 都不出现), 凭据命令也没被调用。
        out = objs(buf)
        self.assertTrue(out, "每次拒绝都应留一条日志")
        self.assertEqual({o.get("type") for o in out}, {"event"})
        self.assertEqual({o.get("kind") for o in out}, {"log"})
        self.assertTrue(all("已拒绝" in o["payload"] for o in out))
        self.assertIsNone(getattr(srv._bridge_local, "reply", None))

    def test_readonly_queries_pass_through(self):
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            rep = srv.bridge_dispatch({"cmd": "config.get"})
            self.assertEqual([r["cmd"] for r in rep], ["config.get"])
            self.assertEqual(rep[0]["type"], "ack")
            rep = srv.bridge_dispatch({"cmd": "bridge.status"})
            self.assertEqual([r["type"] for r in rep], ["ack"])
            self.assertFalse(rep[-1]["enabled"])
        # reply 只进收集器不串 stdout; "调用"日志事件相反 —— 必须广播到 stdout
        # (前端联动页"最近调用"/日志页读这里), 不混进返回给 AI 的 replies
        # (v1.44.3 之前事件也被收集器吞掉, "最近调用"恒空)。
        self.assertEqual([(o["type"], o.get("scope"), o["payload"])
                          for o in objs(buf)],
                         [("event", "bridge", "[AI 联动] 调用 config.get"),
                          ("event", "bridge", "[AI 联动] 调用 bridge.status")])
        self.assertEqual(len(srv.bridge_events(-1)["events"]), 2,
                         "事件同时进环形缓冲供桥轮询")

    def test_handler_events_are_broadcast_not_collected(self):
        with tempfile.TemporaryDirectory() as td:
            srv, buf = make_server(td)
            rep = srv.bridge_dispatch({"cmd": "verify"})    # 空目录: 同步收尾
        # 返回给 AI 的只有 reply(此处没有); 命令在本线程同步发出的事件照常广播。
        self.assertEqual(rep, [])
        out = objs(buf)
        self.assertEqual([(o["type"], o.get("kind")) for o in out],
                         [("event", "log"), ("event", "log"), ("event", "vdone")])
        self.assertIn("没有可校验的书源文件", out[1]["payload"])
        self.assertEqual(out[2]["payload"], [0, 0, 0, 0.0, False])

    def test_stdin_path_is_not_restricted(self):
        with tempfile.TemporaryDirectory() as td:
            srv, buf = make_server(td)
            feed(srv, {"cmd": "auth.list"})
        ack = [o for o in objs(buf) if o.get("cmd") == "auth.list"]
        self.assertEqual(len(ack), 1, "白名单只管桥, 前端 stdin 通道不受影响")
        self.assertEqual(ack[0]["type"], "ack")


# ------------------------------------------------------- 零 tkinter ---------
class TestNoTkinter(unittest.TestCase):
    def test_source_has_no_tkinter_import(self):
        import re
        src = Path(server.__file__).read_text(encoding="utf-8")
        self.assertFalse(re.search(r"^\s*(import|from)\s+tkinter", src,
                                   re.MULTILINE))

    def test_imports_with_tkinter_blocked(self):
        """隔离进程屏蔽 tkinter 后仍能 import server(与 core 守卫同款)。"""
        import subprocess
        proj = str(Path(__file__).resolve().parent.parent)
        code = (
            "import sys; sys.path.insert(0, %r);"
            "sys.modules['tkinter'] = None\n"
            "try:\n import tkinter\n"
            "except ImportError:\n pass\n"
            "else:\n raise AssertionError('tkinter 未被屏蔽')\n"
            "import server\nprint('server-without-tkinter: OK')\n"
        ) % proj
        r = subprocess.run([sys.executable, "-c", code],
                           capture_output=True, text=True, cwd=proj)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("server-without-tkinter: OK", r.stdout)


if __name__ == "__main__":
    unittest.main()
