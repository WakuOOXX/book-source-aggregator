# -*- coding: utf-8 -*-
"""S10: downloads.* 的 repaired 目录支持(修复版页签)。"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import server
from core import config as cfg_mod
from tests.test_server import make_server, objs, prep_sources, feed


def _mk(d, name, content="x"):
    p = Path(d) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


class RepairedListTests(unittest.TestCase):
    def test_default_list_excludes_repaired_subdir(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            _mk(d, "a.txt")
            _mk(d, "repaired/书_修复版.txt")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.list"})
            ack = [o for o in objs(buf) if o.get("cmd") == "downloads.list"][-1]
            files = [i["file"] for i in ack["items"]]
            self.assertIn("a.txt", files)
            self.assertNotIn("书_修复版.txt", files)

    def test_repaired_list_shows_only_body_files(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            _mk(d, "repaired/书_修复版.txt")
            _mk(d, "repaired/书_修复版.notes.json")   # 旁注不进列表
            _mk(d, "repaired/另一本_修复版.epub")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.list", "repaired": True})
            ack = [o for o in objs(buf) if o.get("cmd") == "downloads.list"][-1]
            self.assertTrue(ack["repaired"])
            files = sorted(i["file"] for i in ack["items"])
            self.assertEqual(files, ["书_修复版.txt", "另一本_修复版.epub"])

    def test_has_notes_flag(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            _mk(d, "repaired/甲_修复版.txt")
            _mk(d, "repaired/甲_修复版.notes.json")
            _mk(d, "repaired/乙_修复版.txt")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.list", "repaired": True})
            ack = [o for o in objs(buf) if o.get("cmd") == "downloads.list"][-1]
            flags = {i["file"]: i["has_notes"] for i in ack["items"]}
            self.assertTrue(flags["甲_修复版.txt"])
            self.assertFalse(flags["乙_修复版.txt"])

    def test_repaired_dir_reports_dir_path(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            _mk(d, "repaired/书_修复版.txt")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.list", "repaired": True})
            ack = [o for o in objs(buf) if o.get("cmd") == "downloads.list"][-1]
            self.assertTrue(ack["dir"].endswith("repaired"), ack["dir"])


class RepairedDeleteTests(unittest.TestCase):
    def test_delete_repaired_removes_body_and_notes(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            body = _mk(d, "repaired/书_修复版.txt")
            notes = _mk(d, "repaired/书_修复版.notes.json")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.delete", "path": str(body),
                           "repaired": True})
            self.assertFalse(body.exists())
            self.assertFalse(notes.exists())

    def test_delete_normal_file_not_touching_notes(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            body = _mk(d, "a.txt")
            side = _mk(d, "a.notes.json")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.delete", "path": str(body)})
            self.assertFalse(body.exists())
            self.assertTrue(side.exists(), "非修复版删除不应连带旁注")

    def test_repaired_delete_cannot_reach_downloads_root(self):
        """repaired=true 不能越界删到 downloads/ 根下的文件。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            victim = _mk(d, "重要.txt")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.delete", "path": str(victim),
                           "repaired": True})
            self.assertTrue(victim.exists(), "越界删除必须被拒绝")


if __name__ == "__main__":
    unittest.main()
