# -*- coding: utf-8 -*-
"""fetcher 会话与协议守卫:v1.44 _sessions LRU 封顶(超限淘汰最久未用会话,
活跃会话保留);v1.44.3 书源请求只拦非 http(s) 协议(内网地址有意放开)。"""
import threading
import unittest
from unittest import mock

from legado import fetcher


class _FakeSession:
    """_session() 只用到 headers/trust_env/close 的最小桩。"""

    def __init__(self):
        self.headers = {}
        self.trust_env = False
        self.closed = False

    def close(self):
        self.closed = True


class TestSessionCap(unittest.TestCase):
    def setUp(self):
        self._orig = (fetcher._sessions, fetcher.SESSION_CAP)
        self.made = []
        fetcher._sessions = fetcher.OrderedDict()
        fetcher.SESSION_CAP = 4
        p = mock.patch.object(fetcher, "new_session",
                              side_effect=lambda: (self.made.append(_FakeSession()),
                                                   self.made[-1])[1])
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self._restore)

    def _restore(self):
        fetcher._sessions, fetcher.SESSION_CAP = self._orig

    def test_same_key_reuses_same_session(self):
        tid = threading.get_ident()
        a = fetcher._session("same")
        b = fetcher._session("same")
        self.assertIs(a, b)
        self.assertIn(("same", tid), fetcher._sessions)
        self.assertEqual(len(self.made), 1)

    def test_cap_evicts_least_recently_used(self):
        tid = threading.get_ident()
        first = fetcher._session("first")
        for n in range(20):
            fetcher._session("k%d" % n)
        self.assertLessEqual(len(fetcher._sessions), fetcher.SESSION_CAP)
        self.assertNotIn(("first", tid), fetcher._sessions)
        self.assertTrue(first.closed)

    def test_active_session_survives_eviction(self):
        tid = threading.get_ident()
        keep = fetcher._session("keep")
        fetcher._session("a")
        fetcher._session("b")
        fetcher._session("c")
        fetcher._session("keep")                # 置 MRU, 否则下个新键就挤掉它
        for n in range(6):
            if n % 3 == 2:
                fetcher._session("keep")        # 交错 touch, keep 恒为 MRU
            fetcher._session("k%d" % n)
        self.assertIn(("keep", tid), fetcher._sessions)
        self.assertIs(fetcher._sessions[("keep", tid)], keep)
        self.assertFalse(keep.closed)


class TestSchemeGuard(unittest.TestCase):
    """书源请求只拦非 http(s) 协议(curl_cffi 走 libcurl, 实测认 file://);
    内网/环回地址有意不拦。"""

    def test_non_http_schemes_rejected_before_any_request(self):
        with mock.patch.object(fetcher, "_session") as sess:
            for u in ("file:///C:/Windows/win.ini", "FILE:///x", "ftp://h/a",
                      "smb://h/share/a", "javascript:alert(1)",
                      "data:text/plain,hi", "C:\\x\\y", "/relative/path",
                      "", None):
                with self.subTest(url=u):
                    with self.assertRaises(ValueError):
                        fetcher.fetch("k", u)
                    with self.assertRaises(ValueError):
                        fetcher.request("GET", u)
        sess.assert_not_called()          # 拒绝在建会话/发请求之前

    def test_http_and_loopback_pass_the_guard(self):
        for u in ("http://127.0.0.1:8080/book", "https://192.168.1.10/a",
                  "HTTP://Example.com", "http://[::1]/x"):
            with self.subTest(url=u):
                fetcher._guard_scheme(u)  # 不抛即通过


if __name__ == "__main__":
    unittest.main()
