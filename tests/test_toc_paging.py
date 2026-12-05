# -*- coding: utf-8 -*-
"""目录翻页(fetch_toc)上限与截断行为(v1.44.4)。

原实现 while guard < 8: 目录分页超过 8 页的书, 第 9 页起的章节被**静默**
丢掉 —— 下载出来是一本缺后半截的书, 日志里没有任何提示。现在:
  · 上限提到 TOC_MAX_PAGES(数千章的书目录 20~60 页);
  · 到上限还没走完时报错, 不交半本书;
  · 正常的翻页环仍由 seen_pages 断掉, 不算错。
本地 HTTP 站, 不联网。
"""
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from legado import engine, rules

SOURCE = {
    "bookSourceName": "本地分页站",
    "bookSourceUrl": "http://127.0.0.1:1",
    "ruleToc": {
        "chapterList": "#list li",
        "chapterName": "a@text",
        "chapterUrl": "a@href",
        "nextTocUrl": "#next@href",
    },
}


class _Handler(BaseHTTPRequestHandler):
    """/toc?p=N: 每页 10 章; 最后一页没有"下一页"链接。pages 可配。"""

    pages = 3
    endless = False
    hits = []

    def do_GET(self):
        _Handler.hits.append(self.path)
        q = self.path.split("?", 1)[1] if "?" in self.path else ""
        p = int(q.split("=", 1)[1]) if q.startswith("p=") else 1
        items = "".join(
            '<li><a href="/c/%d/%d">第%d页第%d章</a></li>' % (p, i, p, i)
            for i in range(1, 11))
        more = ""
        if _Handler.endless or p < _Handler.pages:
            more = '<a id="next" href="/toc?p=%d">下一页</a>' % (p + 1)
        body = ("<html><body><ul id='list'>%s</ul>%s</body></html>"
                % (items, more)).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class TestTocPaging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def setUp(self):
        _Handler.hits = []
        _Handler.pages = 3
        _Handler.endless = False
        src = dict(SOURCE, bookSourceUrl=self.base)
        # 书页即目录页, 不做额外解析; 请求仍走真实网络层到本机测试站
        self._p = mock.patch.object(engine, "_resolve_toc_url",
                                    lambda s, u, t=None: u)
        self._p.start()
        self.addCleanup(self._p.stop)
        self.src = src

    def _toc(self, **kw):
        # 书名页本身就是目录页: 直接给站点的 /toc?p=1, 解析出的相对链接
        # 也按这个 URL 拼, 与真实"书页即目录页"的场景一致。
        return engine.fetch_toc(self.src, self.base + "/toc?p=1", **kw)

    def test_twelve_pages_are_all_collected(self):
        """12 页目录 > 原来的 8 页上限: 必须抓全, 不能截掉后半本。"""
        _Handler.pages = 12
        toc = self._toc()
        self.assertEqual(len(toc), 120)
        self.assertEqual(toc[0][0], "第1页第1章")
        self.assertEqual(toc[-1][0], "第12页第10章")

    def test_endless_paging_raises_instead_of_truncating(self):
        """翻页永不结束(分页规则写错/站点回环但 URL 变化): 报错, 不交半本书。"""
        _Handler.endless = True
        with mock.patch.object(engine, "TOC_MAX_PAGES", 5):
            with self.assertRaises(RuntimeError) as cm:
                self._toc()
        self.assertIn("翻页超过 5 页", str(cm.exception))
        self.assertLessEqual(len(_Handler.hits), 6)

    def test_page_loop_is_broken_without_error(self):
        """正常的翻页环(A→B→A)由去重断掉, 抓到两个页面就收尾, 不算失败。"""
        # 手工构造: 第 1 页指第 2 页, 第 2 页又指回第 1 页
        pages = {
            "/toc?p=1": '<ul id="list"><li><a href="/c/1">第1章</a></li></ul>'
                        '<a id="next" href="/toc?p=2">下一页</a>',
            "/toc?p=2": '<ul id="list"><li><a href="/c/2">第2章</a></li></ul>'
                        '<a id="next" href="/toc?p=1">下一页</a>',
        }

        def _fetch(name, url, method="GET", body="", headers=None, timeout=None,
                   **kw):
            path = url[len(self.base):] if url.startswith(self.base) else url
            if path not in pages:
                raise RuntimeError("404 %s" % url)
            return url, pages[path]
        with mock.patch.object(engine, "fetch", _fetch):
            toc = self._toc()
        self.assertEqual([t for t, _ in toc], ["第1章", "第2章"])

    def test_stop_midway_is_not_an_error(self):
        """用户停止: 到当前页为止, 不报翻页超限。"""
        _Handler.pages = 12

        class _Stop:
            def __init__(self):
                self.n = 0

            def is_set(self):
                self.n += 1
                return self.n > 2
        toc = self._toc(stop=_Stop())
        self.assertTrue(toc)
        self.assertLess(len(toc), 120)


if __name__ == "__main__":
    unittest.main()
