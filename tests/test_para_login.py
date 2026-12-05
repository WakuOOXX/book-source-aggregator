# -*- coding: utf-8 -*-
"""并行登录扫(v1.8.1)单元测试。

v1.31 起旧 Tkinter UI 移出仓库,被测逻辑本体在 core.artifacts
(由 core.auth_manager 引用),CDP 层在 cdp_cookie。覆盖:
① _para_idle 分级静默(已配过 Cookie 快档 / 全新站慢档);
② _tab_due 抓取判定窗口(到站+静默满=grab / 未到站超硬时限=timeout / 其余=wait);
③ _para_clamp 「并行标签」取值清洗(收敛 2~20, 非法回退默认);
④ _host_match 到站主机判定(相等/互为子域/无关);
⑤ cdp_cookie.page_activity 的 target_id 参数兼容(None 走 pages[0] 旧路径,
   指定时直接 attach 该标签且不再查标签列表)—— 全程打桩, 不真连浏览器;
⑥ cdp_cookie.tab_urls 标签映射与异常兜底。
"""
import json
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import cdp_cookie
from core.artifacts import _host_match, _para_clamp, _para_idle, _tab_due
from core.config import AUTO_IDLE_FAST, AUTO_IDLE_SECS, AUTO_PARA_TABS


class TestParaHelpers(unittest.TestCase):
    """① ② ③ ④ 纯函数直测。"""

    def test_para_idle_tiers(self):
        self.assertEqual(_para_idle(True), AUTO_IDLE_FAST)
        self.assertEqual(_para_idle(False), AUTO_IDLE_SECS)

    def test_tab_due_grab(self):
        # 已到站 + 静默满(慢档 5s / 快档 1.5s)→ 抓取
        self.assertEqual(_tab_due(True, 5.0, 5.0, 6.0), "grab")
        self.assertEqual(_tab_due(True, 1.5, 1.5, 2.0), "grab")
        self.assertEqual(_tab_due(True, 5.0, 100.0, 0.5), "grab")

    def test_tab_due_timeout(self):
        # 未到站 + 打开超过硬时限 max(10, 3×idle) → 跳过(死站不再干等)
        self.assertEqual(_tab_due(False, 5.0, 0.0, 15.0), "timeout")
        self.assertEqual(_tab_due(False, 1.5, 0.0, 10.0), "timeout")
        self.assertEqual(_tab_due(False, 5.0, 0.0, 14.9), "wait")

    def test_tab_due_wait_protects_login(self):
        # 已到站但用户仍在操作(静默未满)→ 即使超过硬时限也不杀登录中的标签
        self.assertEqual(_tab_due(True, 5.0, 1.0, 30.0), "wait")
        # 未到站 + 未超硬时限 → 继续等
        self.assertEqual(_tab_due(False, 5.0, 3.0, 9.0), "wait")

    def test_para_clamp(self):
        self.assertEqual(_para_clamp("10"), 10)
        self.assertEqual(_para_clamp(7), 7)
        self.assertEqual(_para_clamp(" 4 "), 4)
        self.assertEqual(_para_clamp("1"), 2)
        self.assertEqual(_para_clamp("0"), 2)
        self.assertEqual(_para_clamp("99"), 20)
        self.assertEqual(_para_clamp("abc"), AUTO_PARA_TABS)
        self.assertEqual(_para_clamp(""), AUTO_PARA_TABS)
        self.assertEqual(_para_clamp(None), AUTO_PARA_TABS)

    def test_host_match(self):
        self.assertTrue(_host_match("example.com", "example.com"))
        self.assertTrue(_host_match("www.example.com", "example.com"))
        self.assertTrue(_host_match("example.com", "passport.example.com"))
        self.assertFalse(_host_match("badexample.com", "example.com"))
        self.assertFalse(_host_match("", "example.com"))
        self.assertFalse(_host_match("other.com", "example.com"))


class _FakeWs:
    """CDP websocket 桩:记录 send, 按序回放预置响应。"""

    def __init__(self, responses):
        self.sent = []
        self.responses = list(responses)

    def send(self, s):
        self.sent.append(json.loads(s))

    def recv(self):
        if not self.responses:
            raise RuntimeError("no more stub responses")
        return json.dumps(self.responses.pop(0))   # 真实 ws 收到的是 JSON 文本

    def close(self):
        pass


TS = 1699999999999


class TestPageActivityTargetId(unittest.TestCase):
    """⑤ page_activity(handle, target_id) 参数兼容(纯桩, 不真连浏览器)。"""

    def setUp(self):
        self._old_http = cdp_cookie._http_json
        self._old_ws = sys.modules.get("websocket")
        self.http_calls = []
        self.holder = {}

    def tearDown(self):
        cdp_cookie._http_json = self._old_http
        if self._old_ws is None:
            sys.modules.pop("websocket", None)
        else:
            sys.modules["websocket"] = self._old_ws

    def _install(self, pages, responses):
        """打桩 _http_json 与 websocket.create_connection,返回桩 ws(经 holder)。"""

        def fake_http(port, path):
            self.http_calls.append(path)
            return pages

        cdp_cookie._http_json = fake_http
        mod = types.ModuleType("websocket")

        def fake_create_connection(*a, **kw):
            self.holder["ws"] = _FakeWs(responses)
            return self.holder["ws"]

        mod.create_connection = fake_create_connection
        sys.modules["websocket"] = mod

    def test_none_keeps_legacy_first_page_path(self):
        self._install([{"type": "page", "id": "T1", "url": "http://a"},
                       {"type": "page", "id": "T2", "url": "http://b"}],
                      [{"id": 1, "result": {"sessionId": "S1"}},
                       {"id": 2, "result": {"result": {"value": TS}}}])
        handle = {"port": 9222, "ws_url": "ws://x"}
        self.assertEqual(cdp_cookie.page_activity(handle), TS)
        self.assertEqual(self.http_calls, ["/json/list"])     # 旧路径: 查标签列表
        sent = self.holder["ws"].sent
        self.assertEqual(sent[0]["method"], "Target.attachToTarget")
        self.assertEqual(sent[0]["params"]["targetId"], "T1")  # 取第一个 page
        self.assertEqual(sent[1]["method"], "Runtime.evaluate")

    def test_target_id_attaches_directly(self):
        self._install([{"type": "page", "id": "T1", "url": "http://a"}],
                      [{"id": 1, "result": {"sessionId": "S1"}},
                       {"id": 2, "result": {"result": {"value": TS}}}])
        handle = {"port": 9222, "ws_url": "ws://x"}
        self.assertEqual(cdp_cookie.page_activity(handle, "T2"), TS)
        self.assertEqual(self.http_calls, [])                 # 指定标签: 不查列表
        sent = self.holder["ws"].sent
        self.assertEqual(sent[0]["params"]["targetId"], "T2")

    def test_none_without_pages_returns_zero(self):
        self._install([], [])
        handle = {"port": 9222, "ws_url": "ws://x"}
        self.assertEqual(cdp_cookie.page_activity(handle), 0)
        self.assertNotIn("ws", self.holder)                   # 未建立连接

    def test_attach_failure_returns_zero(self):
        self._install([{"type": "page", "id": "T1", "url": "http://a"}], [])
        handle = {"port": 9222, "ws_url": "ws://x"}
        self.assertEqual(cdp_cookie.page_activity(handle, "T1"), 0)


class TestTabUrls(unittest.TestCase):
    """⑥ tab_urls 标签映射与异常兜底。"""

    def setUp(self):
        self._old_http = cdp_cookie._http_json

    def tearDown(self):
        cdp_cookie._http_json = self._old_http

    def test_map_only_page_targets(self):
        def fake_http(port, path):
            return [{"type": "page", "id": "A", "url": "http://a/"},
                    {"type": "iframe", "id": "B", "url": "http://b/"},
                    {"type": "page", "id": "C"}]              # 无 url 键 → 空串

        cdp_cookie._http_json = fake_http
        self.assertEqual(cdp_cookie.tab_urls({"port": 1}),
                         {"A": "http://a/", "C": ""})

    def test_exception_returns_empty(self):
        def fake_http(port, path):
            raise OSError("boom")

        cdp_cookie._http_json = fake_http
        self.assertEqual(cdp_cookie.tab_urls({"port": 1}), {})


if __name__ == "__main__":
    unittest.main()
