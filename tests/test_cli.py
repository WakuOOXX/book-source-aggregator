# -*- coding: utf-8 -*-
"""cli.py 测试:参数解析 / reporter 输出格式 / verify 空目录与 dry 场景。

不联网:verify 用空书源目录与被 patch 的 core.verify.verify_run(经 emit 回调
回放假事件);search/download 只测参数解析与参数透传,网络层一律 mock。
"""
import io
import contextlib
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

PROJ = Path(__file__).resolve().parent.parent

import cli


def run_main(argv):
    """跑 cli.main,抓 stdout,返回 (exit_code, 输出全文)。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli.main(argv)
    return code, buf.getvalue()


class TestArgParsing(unittest.TestCase):
    def test_verify_defaults(self):
        a = cli.build_parser().parse_args(["verify"])
        self.assertFalse(a.deep)
        self.assertEqual(a.files, [])
        self.assertEqual(a.workers, 384)          # core.config VERIFY_WORKERS 口径

    def test_verify_deep_and_files(self):
        a = cli.build_parser().parse_args(
            ["verify", "--deep", "--files", "a.json", "b.json"])
        self.assertTrue(a.deep)
        self.assertEqual(a.files, ["a.json", "b.json"])

    def test_search_defaults_and_domain(self):
        a = cli.build_parser().parse_args(["search", "剑来"])
        self.assertEqual(a.keyword, "剑来")
        self.assertTrue(a.fuzzy)
        self.assertEqual(a.domain, "自动")
        self.assertTrue(a.rel)
        self.assertEqual(a.workers, 400)          # core.config SEARCH_WORKERS 口径
        a2 = cli.build_parser().parse_args(
            ["search", "剑来", "--no-fuzzy", "--domain", "书名", "--no-rel"])
        self.assertFalse(a2.fuzzy)
        self.assertEqual(a2.domain, "书名")
        self.assertFalse(a2.rel)

    def test_download_defaults_and_mode_merge(self):
        a = cli.build_parser().parse_args(["download", "剑来", "--all"])
        self.assertEqual(a.fmt, "txt")          # v1.45.0: 缺省 TXT(auto 已删)
        self.assertEqual(a.mode, "single")
        self.assertTrue(a.all)
        a2 = cli.build_parser().parse_args(
            ["download", "剑来", "--fmt", "epub", "--mode", "merge"])
        self.assertEqual(a2.fmt, "epub")
        self.assertEqual(a2.mode, "merge")

    def test_workers_override(self):
        a = cli.build_parser().parse_args(["verify", "--workers", "64"])
        self.assertEqual(a.workers, 64)
        search = cli.build_parser().parse_args(["search", "剑来", "--workers", "384"])
        self.assertEqual(search.workers, 384)


class TestDiscoverFiles(unittest.TestCase):
    def test_discover_excludes_artifacts_and_auth(self):
        """原始表清单:剔除 *.good/error/deep.json 与 auth_state.json。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for name in ("bookSource.json", "x.good.json", "x.error.json",
                         "x.deep.json", "auth_state.json", "y.txt"):
                (d / name).write_text("[]", encoding="utf-8")
            got = [p.name for p in cli._discover_files(d)]
            self.assertEqual(got, ["bookSource.json"])

    def test_discover_missing_dir(self):
        self.assertEqual(cli._discover_files(Path("Z:/no/such/dir")), [])


class TestVerifyFlows(unittest.TestCase):
    def test_verify_empty_dir_graceful(self):
        """空书源目录:优雅提示,不调 verify_run,退出码 0。"""
        with tempfile.TemporaryDirectory() as td:
            with patch.object(cli, "verify_run") as vr:
                code, out = run_main(["verify", "--dir", td])
            self.assertEqual(code, 0)
            self.assertIn("没有可校验的书源文件", out)
            vr.assert_not_called()

    def test_verify_dry_missing_files_only(self):
        """--files 全部缺失:逐个警告后优雅退出。"""
        with tempfile.TemporaryDirectory() as td:
            code, out = run_main(
                ["verify", "--dir", td, "--files", "nope.json"])
            self.assertEqual(code, 0)
            self.assertIn("没有可校验的书源文件", out)
            self.assertIn("nope.json", out)

    def test_verify_run_called_with_files(self):
        """--files 存在的文件:verify_run 收到 (文件名, 绝对路径) 清单。"""
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "a.json").write_text("[]", encoding="utf-8")
            seen = {}

            def fake_verify(files, *, emit, stop, deep, workers):
                seen["files"] = files
                emit(("vdone", (len(files), 0, 0, 0.0, False)))

            with patch.object(cli, "verify_run", side_effect=fake_verify):
                code, out = run_main(["verify", "--dir", td, "--deep"])
            self.assertEqual(code, 0)
            self.assertEqual(seen["files"], [("a.json", Path(td) / "a.json")])
            self.assertIn("深度校验 1 个书源文件", out)
            self.assertIn("校验完成:1 个文件", out)

    def test_verify_init_injects_auth_and_deep(self):
        """启动注入:登录头/深度判定表从 --dir 目录读取并灌引擎。"""
        import json
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "a.json").write_text("[]", encoding="utf-8")
            (d / "a.deep.json").write_text(json.dumps(
                {"results": [{"name": "s1", "url": "http://u",
                              "search": {"verdict": "ok"}}]}), encoding="utf-8")
            (d / "auth_state.json").write_text(json.dumps(
                {"http://u": {"cookie": "k=v", "header": {}}}), encoding="utf-8")
            with patch.object(cli, "verify_run") as vr, \
                 patch.object(cli.engine, "set_auth") as sa, \
                 patch.object(cli.engine, "set_deep") as sd:
                code, out = run_main(["verify", "--dir", td])
            self.assertEqual(code, 0)
            sa.assert_called_once_with({"http://u": {"cookie": "k=v",
                                                     "header": {}}})
            table = sd.call_args[0][0]
            self.assertEqual(table.get(("s1", "http://u")), "ok")
            self.assertIn("已注入登录头 1 条 · 深度判定 1 条", out)


class TestReporterFormat(unittest.TestCase):
    def test_report_verify_events(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            for ev in [("vfile", (1, 1, "a.json")),
                       ("vprog", (1, 1, "a.json", 25, 100, 20, 5)),
                       ("vfile_done", ("a.json", "x/a.json", 90, 10, 12.0)),
                       ("log", "你好"),
                       ("vdone", (1, 90, 10, 12.0, False))]:
                cli.report(ev)
        out = buf.getvalue()
        self.assertIn("文件 1/1: a.json", out)
        self.assertIn("探测 25/100 · 有效 20 · 失效 5", out)
        self.assertIn("a.json:有效 90 · 失效 10", out)
        self.assertIn("你好", out)
        self.assertIn("校验完成:1 个文件 · 有效 90 · 失效 10", out)
        self.assertNotIn("已中止", out)

    def test_report_search_and_download_events(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.report(("sres", (3, True)))
            cli.report(("dlbook", (0, 2, "斗破", "源A", "探测目录…")))
            cli.report(("dlone", ({"title": "斗破", "ok": 9, "total": 10},
                                  "out/斗破.epub", 1, 2)))
            cli.report(("dldone", ("single", "epub", [("b", "p")],
                                   [(3, "书", "源B", "目录为空")])))
            cli.report(("dlcancel", ([], [])))
        out = buf.getvalue()
        self.assertIn("搜索结束:命中 3 本", out)
        self.assertIn("(1/2)《斗破》", out)
        self.assertIn("9/10 章 → out/斗破.epub", out)
        self.assertIn("下载完成:成功 1 · 失败 1", out)
        self.assertIn("目录为空", out)
        self.assertIn("已取消", out)


class TestSearchDownloadWiring(unittest.TestCase):
    def _prep_sources(self, td):
        (Path(td) / "a.json").write_text(
            '[{"bookSourceName":"s","bookSourceUrl":"http://u"}]',
            encoding="utf-8")

    def test_search_passes_flags_to_core(self):
        with tempfile.TemporaryDirectory() as td:
            self._prep_sources(td)
            seen = {}

            def fake_search(srcs, key, *, emit, stop, fuzzy, workers, keep):
                seen.update(fuzzy=fuzzy, keep=keep, key=key)
                emit(("sres", (0, fuzzy)))
                return []

            with patch.object(cli, "search_run", side_effect=fake_search):
                code, out = run_main(
                    ["search", "剑来", "--no-fuzzy", "--domain", "作者",
                     "--dir", td])
            self.assertEqual(code, 0)
            self.assertEqual(seen["key"], "剑来")
            self.assertFalse(seen["fuzzy"])
            self.assertTrue(callable(seen["keep"]))    # 相关性过滤谓词已注入

    def test_download_mode_merge_maps_to_batch(self):
        """--mode merge → core.download.download_run 的 mode='batch'(core 内部口径)。"""
        hit = {"name": "斗破", "author": "天蚕土豆", "kind": "玄幻",
               "last_chapter": "第1章", "book_url": "http://x/b/1",
               "source": {"bookSourceName": "源A", "bookSourceUrl": "http://x"}}
        with tempfile.TemporaryDirectory() as td:
            self._prep_sources(td)
            seen = {}
            with patch.object(cli, "search_run", return_value=[hit]), \
                 patch.object(cli, "download_run",
                              side_effect=lambda hits, out, mode, fmt, *,
                              emit, stop: seen.update(mode=mode, out=out,
                                                      fmt=fmt, n=len(hits))), \
                 patch.object(cli, "_pick_hits",
                              side_effect=AssertionError("不应交互选择")):
                code, out = run_main(
                    ["download", "剑来", "--all", "--mode", "merge",
                     "--fmt", "txt", "--out", str(Path(td) / "out"),
                     "--dir", td])
            self.assertEqual(code, 0)
            self.assertEqual(seen["mode"], "batch")
            self.assertEqual(seen["fmt"], "txt")
            self.assertEqual(seen["n"], 1)

    def test_download_no_hits_exit_zero(self):
        with tempfile.TemporaryDirectory() as td:
            self._prep_sources(td)
            with patch.object(cli, "search_run", return_value=[]):
                code, out = run_main(["download", "剑来", "--dir", td])
            self.assertEqual(code, 0)
            self.assertIn("没有命中结果", out)


class TestHelpers(unittest.TestCase):
    def test_print_hits_blocked_mark(self):
        hits = [{"name": "甲", "author": "a", "kind": "玄幻",
                 "last_chapter": "第1章",
                 "source": {"bookSourceName": "源A", "bookSourceUrl": "http://a"}}]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            with patch.object(cli.engine, "deep_search_ok", return_value=False):
                cli.print_hits(hits)
        out = buf.getvalue()
        self.assertIn("[BLOCKED]", out)
        self.assertIn("源A", out)

    def test_print_hits_empty(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.print_hits([])
        self.assertIn("没有命中结果", buf.getvalue())

    def test_run_with_cancel_ctrl_c(self):
        """KeyboardInterrupt → 置 stop Event 并等线程收尾。"""
        stop_in_worker = {}

        def fn(stop):
            stop_in_worker["ev"] = stop
            while not stop.is_set():
                threading.Event().wait(0.01)
        import time
        t_result = {}
        t = threading.Thread(
            target=lambda: t_result.update(stop=cli.run_with_cancel(fn)))
        t.start()
        time.sleep(0.15)
        # 主线程等不到真实键盘中断,直接模拟:置 stop 后 run_with_cancel 应返回
        stop_in_worker["ev"].set()
        t.join(2)
        self.assertTrue(t_result["stop"].is_set())


if __name__ == "__main__":
    unittest.main()
