# -*- coding: utf-8 -*-
"""v1.45.0 端到端: 前端口径的 repair.apply 必须真的产出修改 (不再空转)。

复现的是此前"修复版 = 骨架原样复制"的根因: 前端把决策表丢在 DTO 之外,
后端拿不到 offset 就逐条 warning 跳过。这里用**前端实际会发的 fixes 形状**
(带 id/ch/ch_occ/offset/offset_end/versions) 走一遍 server._cmd_repair_apply,
断言产物里有真实修改。
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import server
from core import config as cfg_mod
from core import review
from tests.test_server import make_server, objs

FILL = "夜色沉了下来，风从窗缝里钻进来，烛火晃了两晃。"


def _model(title, chapters, author="某人", source="源X"):
    return {"title": title, "author": author, "source": source,
            "total": len(chapters), "ok": len(chapters),
            "chapters": [{"name": n, "text": t} for n, t in chapters]}


class RepairNoLongerVacuous(unittest.TestCase):
    def setUp(self):
        from legado.export import export_txt
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_e2e_")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.body = "他做了其它安排。其它事情也来了。" + FILL * 5
        self.path = export_txt(
            _model("书", [("第1章", self.body)]), str(self.dir), suffix="_源A")

    def _decisions(self):
        """跑真实 review_run 取本地决策 (与前端修复页看到的是同一份报告)。"""
        hits = []
        review.review_run([self.path], "local",
                          lambda ev: hits.append(ev) if ev[0] == "arhit" else None,
                          report_dir=self.dir / "reports")
        return [it["decision"] for _, (_, it) in hits
                if isinstance(it.get("decision"), dict)]

    def test_local_decisions_produce_real_changes(self):
        decs = self._decisions()
        self.assertTrue(decs, "本地规则应产出带 offset 的决策")

        buf = __import__("io").StringIO()
        with patch.object(cfg_mod, "DEFAULT_OUT", self.dir):
            srv = server.Server(out=buf, source_dir=self.dir, state_file=False)
            # 前端口径: paths[] + fixes[] (决策表原样) + refetch[] + norm
            srv._cmd_repair_apply({
                "paths": [self.path],
                "fixes": decs,
                "refetch": [],
                "norm": {"enabled": True, "digits": False},
            })
            srv._tasks[srv._task_seq]["_thread"].join(10)
        out = [json.loads(l) for l in buf.getvalue().splitlines() if l.strip()]

        produced = list((self.dir / "repaired").glob("*.txt"))
        self.assertTrue(produced, f"应产出修复版; ack/error: {out}")
        fixed = review.read_book(str(produced[0]))["chapters"][0][1]
        self.assertIn("其他安排", fixed, "修复版必须含真实修改")
        self.assertNotIn("其它", fixed)

        # 旁注必须落盘 (前端要靠它展示 AI 裁决依据)
        notes = list((self.dir / "repaired").glob("*.notes.json"))
        self.assertTrue(notes, "应产出同名 .notes.json")
        payload = json.loads(notes[0].read_text(encoding="utf-8"))
        self.assertGreater(payload["applied"], 0)
        self.assertEqual(payload["applied"], len(decs))
        self.assertTrue(payload["notes"], "逐处记录应非空")

    def test_original_file_untouched(self):
        before = Path(self.path).read_bytes()
        decs = self._decisions()
        with patch.object(cfg_mod, "DEFAULT_OUT", self.dir):
            srv = server.Server(out=__import__("io").StringIO(),
                                source_dir=self.dir, state_file=False)
            srv._cmd_repair_apply({"paths": [self.path], "fixes": decs,
                                   "refetch": []})
            srv._tasks[srv._task_seq]["_thread"].join(10)
        self.assertEqual(Path(self.path).read_bytes(), before, "原文件必须一字不动")

    def test_frontend_shaped_fixes_without_offset_still_skipped(self):
        """回归: 只发旧口径 (无 offset) 时后端仍应逐条拒绝, 不能盲改。"""
        buf = __import__("io").StringIO()
        with patch.object(cfg_mod, "DEFAULT_OUT", self.dir):
            srv = server.Server(out=buf, source_dir=self.dir, state_file=False)
            srv._cmd_repair_apply({
                "paths": [self.path],
                "fixes": [{"kind": "typo", "ch": "第1章", "action": "replace"}],
                "refetch": [],
            })
            srv._tasks[srv._task_seq]["_thread"].join(10)
        produced = list((self.dir / "repaired").glob("*.txt"))
        if produced:
            fixed = review.read_book(str(produced[0]))["chapters"][0][1]
            self.assertEqual(fixed, self.body, "无 offset 的条目不该改动正文")


if __name__ == "__main__":
    unittest.main()
