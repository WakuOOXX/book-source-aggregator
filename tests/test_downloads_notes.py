# -*- coding: utf-8 -*-
"""v1.45.0: downloads.notes —— 读取修复版的同名旁注(.notes.json)。

AI 裁决依据与被拒原因**只存在于旁注里**(报告 issues 里没有), 前端要展示
"AI 选了什么 / 哪几处未采纳", 必须能把它读出来。门禁与 downloads.open/delete
同口径: 只放行 downloads/repaired 下。
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config as cfg_mod
from tests.test_server import make_server, objs, feed

NOTES = {
    "version": 1, "book": "书", "generated": "2026-12-11T10:00:00",
    "source_versions": ["书_源A.txt", "书_源B.txt"],
    "skeleton_version": "书_源A.txt", "format": "txt",
    "norm": {"enabled": True, "digits": False},
    "applied": 2, "rejected": 1, "warnings": [],
    "notes": [{"ch": "第1章", "id": "l0-t1", "action": "replace",
               "source": "本地", "note": "错字替换"},
              {"ch": "第2章", "id": "c0-d01", "action": "keep",
               "source": "AI", "note": "未采纳 AI(长度超过原文 3 倍)"}],
}


def _mk(d, rel, content="x"):
    p = Path(d) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


class DownloadsNotesTests(unittest.TestCase):
    def test_reads_sidecar_notes(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            body = _mk(d, "repaired/书_修复版.txt", "正文")
            _mk(d, "repaired/书_修复版.notes.json", json.dumps(NOTES))
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.notes", "path": str(body)})
            ack = [o for o in objs(buf) if o.get("cmd") == "downloads.notes"]
            self.assertEqual(len(ack), 1, objs(buf))
            self.assertEqual(ack[0]["notes"]["applied"], 2)
            self.assertEqual(ack[0]["notes"]["rejected"], 1)
            self.assertEqual(len(ack[0]["notes"]["notes"]), 2)

    def test_original_download_is_refused(self):
        """原文件不在 repaired/ 下 → 拒绝(旁注只对修复版有意义)。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            body = _mk(d, "书.txt", "正文")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.notes", "path": str(body)})
            errs = [o for o in objs(buf) if o.get("type") == "error"]
            self.assertEqual(len(errs), 1, objs(buf))
            self.assertEqual(errs[0]["cmd"], "downloads.notes")

    def test_path_outside_downloads_refused(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            outside = _mk(Path(td).parent, "outside_notes_%s.txt" % d.name)
            try:
                with patch.object(cfg_mod, "DEFAULT_OUT", d):
                    srv, buf = make_server(state_file=False)
                    feed(srv, {"cmd": "downloads.notes", "path": str(outside)})
                errs = [o for o in objs(buf) if o.get("type") == "error"]
                self.assertEqual(len(errs), 1, objs(buf))
            finally:
                outside.unlink(missing_ok=True)

    def test_missing_notes_file_errors(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            body = _mk(d, "repaired/书_修复版.txt", "正文")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.notes", "path": str(body)})
            errs = [o for o in objs(buf) if o.get("type") == "error"]
            self.assertEqual(len(errs), 1, objs(buf))
            self.assertIn("没有旁注", errs[0]["message"])

    def test_broken_json_errors_not_crash(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            body = _mk(d, "repaired/书_修复版.txt", "正文")
            _mk(d, "repaired/书_修复版.notes.json", "{ not json")
            with patch.object(cfg_mod, "DEFAULT_OUT", d):
                srv, buf = make_server(state_file=False)
                feed(srv, {"cmd": "downloads.notes", "path": str(body)})
            errs = [o for o in objs(buf) if o.get("type") == "error"]
            self.assertEqual(len(errs), 1, objs(buf))
            self.assertIn("旁注读取失败", errs[0]["message"])

    def test_not_in_bridge_allowlist(self):
        """旁注是本地文件读, 不进桥白名单(与 downloads.open/delete 同口径)。"""
        import server
        self.assertNotIn("downloads.notes", server.Server._BRIDGE_ALLOW)


if __name__ == "__main__":
    unittest.main()
