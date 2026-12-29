# -*- coding: utf-8 -*-
"""v1.45.0 下载并发改造: 每本一个任务 + 四层闸。

守三条红线:
  1. 选 N 本 → 恰好 N 个任务且共享同一 batch_id;
  2. dldone/dlcancel 由批次协调器**只发一次**(子任务不许各发一次);
  3. 每域并行本数闸在异常/取消路径上也要释放名额(否则永久泄漏)。
"""
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import server
from core import download as core_download
from tests.test_server import (HIT, feed, make_server, objs, prep_sources)


def _hit(name, url="http://a.com/b/1"):
    h = json.loads(json.dumps(HIT))
    h["name"] = name
    h["book_url"] = url
    return h


class BatchSpawnTests(unittest.TestCase):
    """选 N 本 → N 个任务, 共享 batch_id, 终态事件只发一次。"""

    def _run(self, n, hits=None):
        hits = hits or [_hit("书%d" % i) for i in range(n)]
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            results = []

            def fake(hits, o, mode, fmt, *, emit, stop, workers=None, gate=None,
                     book_index=None, book_count=None, on_result=None):
                # server 每本调一次 download_run([h], ...): 第一个参数是列表
                h = hits[0]
                if on_result:
                    on_result(True, {"title": h["name"]},
                              "/x/%s.txt" % h["name"], h["name"], "源A", "")

            with patch.object(server, "download_run", side_effect=fake):
                feed(srv, {"cmd": "download", "hits": hits, "mode": "merge",
                           "out": str(Path(td) / "o")})
                self.assertTrue(srv.join(10))
            return objs(buf)

    def test_single_retries_in_order_until_first_success(self):
        hits = [_hit("同书", "http://a.com/b/%d" % i) for i in range(3)]
        with tempfile.TemporaryDirectory() as td:
            srv, buf = make_server(td)
            with patch.object(core_download, "try_one", side_effect=[
                    RuntimeError("目录为空"), ({"title": "同书"}, "book.txt")]) as attempt:
                feed(srv, {"cmd": "download", "hits": hits, "mode": "single",
                           "out": td})
                self.assertTrue(srv.join(5))
            self.assertEqual([call.args[0] for call in attempt.call_args_list], hits[:2])
            rows = objs(buf)
            self.assertEqual(len([r for r in rows if r.get("cmd") == "task"]), 1)
            done = [r["payload"] for r in rows if r.get("kind") == "dldone"]
            self.assertEqual(len(done), 1)
            self.assertEqual(len(done[0][2]), 1)
            self.assertEqual(done[0][3], [[0, "同书", "源A", "目录为空"]])

    def test_same_name_and_source_different_urls(self):
        rows = self._run(2, [_hit("同书", "http://a.com/b/%d" % i) for i in range(2)])
        done = [row["payload"] for row in rows if row.get("kind") == "dldone"]
        self.assertEqual(len(done[0][2]), 2)

    def test_two_batches_and_fifo_handoff(self):
        with tempfile.TemporaryDirectory() as td:
            srv, buf = make_server(td)
            started = [threading.Event() for _ in range(3)]

            def hold(hits, *args, stop, **kwargs):
                started[int(hits[0]["name"])].set()
                stop.wait(5)

            with patch.object(server, "download_run", side_effect=hold):
                for i in range(3):
                    feed(srv, {"cmd": "download", "hits": [_hit(str(i))],
                               "request_id": i, "out": td})
                self.assertTrue(started[0].wait(2))
                self.assertTrue(started[1].wait(2))
                self.assertFalse(started[2].is_set())
                rows = [o for o in objs(buf) if o.get("cmd") == "download"]
                ids = [r["batch_id"] for r in rows]
                self.assertEqual([r["request_id"] for r in rows], [0, 1, 2])
                tid = next(o["id"] for o in objs(buf) if o.get("cmd") == "task")
                feed(srv, {"cmd": "task.pause", "id": tid, "stopped": True})
                feed(srv, {"cmd": "task.pause", "batch_id": ids[0], "value": True})
                feed(srv, {"cmd": "task.pause", "batch_id": ids[0], "value": False})
                self.assertTrue(srv._tasks[tid]["pause"].is_set())
                self.assertEqual(srv._tasks[tid]["note"], "已停止")
                feed(srv, {"cmd": "task.pause", "id": tid, "value": False})
                self.assertFalse(srv._tasks[tid]["pause"].is_set())
                feed(srv, {"cmd": "task.stop", "batch_id": ids[0]})
                self.assertTrue(started[2].wait(2))
                self.assertIn(ids[1], srv._batches)
                for bid in ids[1:]:
                    feed(srv, {"cmd": "task.stop", "batch_id": bid})
                self.assertTrue(srv.join(5))
                self.assertFalse(srv._batches)

    def test_cancel_queued_batch_finishes_once(self):
        with tempfile.TemporaryDirectory() as td:
            srv, buf = make_server(td)
            srv._dl_sem = threading.Semaphore(0)
            with patch.object(server, "download_run") as run:
                feed(srv, {"cmd": "download", "hits": [_hit("甲"), _hit("乙")],
                           "mode": "merge", "out": td})
                batch_id = next(r["batch_id"] for r in objs(buf) if r.get("cmd") == "task")
                feed(srv, {"cmd": "task.stop", "batch_id": batch_id})
                self.assertTrue(srv.join(5))
                run.assert_not_called()
            events = [r["kind"] for r in objs(buf) if r.get("kind") in ("dlcancel", "dldone")]
            self.assertEqual(events, ["dlcancel"])

    def test_three_books_three_tasks_same_batch(self):
        rows = self._run(3)
        tasks = [o for o in rows if o.get("cmd") == "task"]
        self.assertEqual(len(tasks), 3)
        batch_ids = {t.get("batch_id") for t in tasks}
        self.assertEqual(len(batch_ids), 1, batch_ids)
        self.assertIsNotNone(batch_ids.pop())

    def test_one_book_one_task(self):
        rows = self._run(1)
        tasks = [o for o in rows if o.get("cmd") == "task"]
        self.assertEqual(len(tasks), 1)

    def test_dldone_emitted_exactly_once(self):
        rows = self._run(3)
        done = [o for o in rows if o.get("kind") == "dldone"]
        self.assertEqual(len(done), 1, "整批终态必须且只能发一次: %s" %
                         [o.get("kind") for o in rows])
        ok_list = done[0]["payload"][2]
        self.assertEqual(len(ok_list), 3)

    def test_batch_id_on_dldone(self):
        rows = self._run(2)
        done = [o for o in rows if o.get("kind") == "dldone"][0]
        self.assertIsNotNone(done.get("batch_id"))

    def test_dlcancel_emitted_once_on_batch_stop(self):
        """整批取消: 终态是 dlcancel, 且只发一次。"""
        hits = [_hit("书%d" % i) for i in range(3)]
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            hold = threading.Event()

            def fake(hits, o, mode, fmt, *, emit, stop, workers=None, gate=None,
                     book_index=None, book_count=None, on_result=None):
                h = hits[0]
                hold.wait(5)
                if on_result:
                    on_result(False, None, None, h["name"], "源A", "已取消")

            with patch.object(server, "download_run", side_effect=fake):
                feed(srv, {"cmd": "download", "hits": hits, "mode": "merge",
                           "out": str(Path(td) / "o")})
                batch_id = [o for o in objs(buf) if o.get("cmd") == "task"
                            ][0]["batch_id"]
                feed(srv, {"cmd": "task.stop", "batch_id": batch_id})
                hold.set()
                self.assertTrue(srv.join(10))
            rows = objs(buf)
            cancel = [o for o in rows if o.get("kind") == "dlcancel"]
            done = [o for o in rows if o.get("kind") == "dldone"]
            self.assertEqual(len(cancel), 1, "取消终态只发一次")
            self.assertEqual(len(done), 0, "取消时不该再发 dldone")

    def test_single_stop_only_stops_that_book(self):
        """单本 task.stop 只停该本, 其余继续; 整批仍能正常收尾。"""
        hits = [_hit("书%d" % i) for i in range(2)]
        with tempfile.TemporaryDirectory() as td:
            prep_sources(td)
            srv, buf = make_server(td)
            gate_a = threading.Event()
            gate_b = threading.Event()
            started = []

            def fake(hits, o, mode, fmt, *, emit, stop, workers=None, gate=None,
                     book_index=None, book_count=None, on_result=None):
                h = hits[0]
                started.append(h["name"])
                ev = gate_a if h["name"] == "书0" else gate_b
                while not ev.is_set() and not stop.is_set():
                    time.sleep(0.02)
                if stop.is_set():
                    if on_result:
                        on_result(False, None, None, h["name"], "源A", "已取消")
                    return
                if on_result:
                    on_result(True, {"title": h["name"]},
                              "/x/%s.txt" % h["name"], h["name"], "源A", "")

            with patch.object(server, "download_run", side_effect=fake):
                feed(srv, {"cmd": "download", "hits": hits, "mode": "merge",
                           "out": str(Path(td) / "o")})
                for _ in range(200):
                    if len(started) == 2:
                        break
                    time.sleep(0.02)
                tasks = [o for o in objs(buf) if o.get("cmd") == "task"]
                # 停"书0" 对应的任务(按标题找)
                t0 = [t for t in tasks if "书0" in t["title"]][0]
                feed(srv, {"cmd": "task.stop", "id": t0["id"]})
                gate_a.set()
                gate_b.set()
                self.assertTrue(srv.join(10))
            rows = objs(buf)
            done = [o for o in rows if o.get("kind") == "dldone"]
            self.assertEqual(len(done), 1)
            ok_list = done[0]["payload"][2]
            fail_list = done[0]["payload"][3]
            self.assertEqual(len(ok_list), 1, ok_list)
            self.assertEqual(len(fail_list), 1, fail_list)


class BookHostGateTests(unittest.TestCase):
    """每域并行本数闸的单测(不联网)。"""

    def test_limit_blocks_third_book_same_host(self):
        g = core_download.BookHostGate(2)
        self.assertTrue(g.acquire("a.com"))
        self.assertTrue(g.acquire("a.com"))
        self.assertEqual(g.inflight("a.com"), 2)
        blocked = threading.Event()

        def third():
            if not g.acquire("a.com"):
                blocked.set()
                return
            blocked.set()          # 意外拿到也算失败

        th = threading.Thread(target=third, daemon=True)
        th.start()
        time.sleep(0.3)
        self.assertFalse(blocked.is_set(), "第 3 本应交阻塞")
        g.release("a.com")
        th.join(2)
        self.assertTrue(blocked.is_set())
        g.release("a.com")

    def test_different_hosts_independent(self):
        g = core_download.BookHostGate(1)
        self.assertTrue(g.acquire("a.com"))
        self.assertTrue(g.acquire("b.com"))     # 不同域不受影响
        g.release("a.com")
        g.release("b.com")

    def test_zero_limit_means_unlimited(self):
        g = core_download.BookHostGate(0)
        for _ in range(10):
            self.assertTrue(g.acquire("a.com"))
        g.release("a.com")

    def test_stop_interrupts_wait(self):
        g = core_download.BookHostGate(1)
        self.assertTrue(g.acquire("a.com"))
        stop = threading.Event()
        stop.set()
        self.assertFalse(g.acquire("a.com", stop=stop))
        g.release("a.com")

    def test_release_on_exception_does_not_leak(self):
        """try_one 抛异常时名额必须释放 —— 否则该域永久卡死。"""
        g = core_download.BookHostGate(1)
        orig = core_download.default_gate
        try:
            core_download._DEFAULT_GATE = g
            hit = {"name": "x", "book_url": "http://a.com/b/1",
                   "source": {"bookSourceName": "源A"}}
            with patch("core.download._try_one_locked",
                       side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError):
                    core_download.try_one(hit, lambda *a: None, ".", "txt",
                                          False, emit=lambda *a: None,
                                          stop=threading.Event())
            self.assertEqual(g.inflight("a.com"), 0, "异常路径必须释放名额")
        finally:
            core_download._DEFAULT_GATE = None
            core_download.default_gate()

    def test_release_on_cancel_does_not_leak(self):
        g = core_download.BookHostGate(1)
        try:
            core_download._DEFAULT_GATE = g
            hit = {"name": "x", "book_url": "http://a.com/b/1",
                   "source": {"bookSourceName": "源A"}}
            stop = threading.Event()
            with patch("core.download._try_one_locked",
                       side_effect=RuntimeError("已取消")):
                with self.assertRaises(RuntimeError):
                    core_download.try_one(hit, lambda *a: None, ".", "txt",
                                          False, emit=lambda *a: None,
                                          stop=stop)
            self.assertEqual(g.inflight("a.com"), 0)
        finally:
            core_download._DEFAULT_GATE = None
            core_download.default_gate()


class MaxDlTasksTests(unittest.TestCase):
    def test_task_slot_raised_to_four(self):
        self.assertEqual(server.MAX_DL_TASKS, 4)

    def test_per_domain_books_default_two(self):
        from core import config
        self.assertEqual(config.PER_DOMAIN_BOOKS, 2)


if __name__ == "__main__":
    unittest.main()
