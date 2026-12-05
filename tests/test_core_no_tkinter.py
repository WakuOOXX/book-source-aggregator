# -*- coding: utf-8 -*-
"""core 包零 tkinter 守卫测试(逻辑/UI 剥离的回归防线)。

在子进程里把 tkinter 屏蔽(sys.modules["tkinter"] = None,再 import 会抛
ImportError)后导入 core 及全部子模块,并调用至少一个纯函数 —— 保证
core 对 UI 零依赖,可在无显示/无 tkinter 环境复用(如 Android 端移植)。
"""
import subprocess
import sys
import unittest
from pathlib import Path

PROJ = str(Path(__file__).resolve().parent.parent)

CHECK = r'''
import sys
sys.path.insert(0, %(proj)r)
sys.modules["tkinter"] = None        # 屏蔽:import tkinter → ImportError
try:
    import tkinter
except ImportError:
    pass
else:
    raise AssertionError("tkinter 未被成功屏蔽")

import core
import core.config
import core.artifacts
import core.verify
import core.search
import core.download
import core.mem
import core.auth_manager

# 纯函数可用性抽查(判定 + 清洗 + 路径 + 相关词 + 登录头)
from pathlib import Path as _P
assert core.artifacts.deep_classify("", 1, "", 1) == ("ok", "ok", "untested", "可搜")
assert core.artifacts._para_clamp("99") == 20
assert core.artifacts.good_table_path(_P("/x/a.json")).name == "a.good.json"
assert core.artifacts.deep_table_path(_P("/x/a.json")).name == "a.deep.json"
assert core.search.rel_terms("剑来") == ["剑来"]
assert core.auth_manager.parse_header('{"A": "1"}') == {"A": "1"}
assert core.auth_manager.filter_sources(
    [{"bookSourceName": "s", "bookSourceUrl": "http://u"}], {}, "") \
    == [("s", "http://u")]
assert core.config.SEARCH_WORKERS > 0
print("core-without-tkinter: OK")
''' % {"proj": PROJ}


class TestCoreNoTkinter(unittest.TestCase):
    def test_core_imports_with_tkinter_blocked(self):
        r = subprocess.run([sys.executable, "-c", CHECK],
                           capture_output=True, text=True, cwd=PROJ)
        self.assertEqual(r.returncode, 0,
                         "屏蔽 tkinter 后 core 导入/调用失败:\n%s\n%s"
                         % (r.stdout, r.stderr))
        self.assertIn("core-without-tkinter: OK", r.stdout)


if __name__ == "__main__":
    unittest.main()
