# -*- coding: utf-8 -*-
"""JS 引擎(legado/jsengine.py + rules.py 接线)单元测试。

mini-racer 未安装时整类自动跳过(HAS_JS=False);安装后覆盖:
简单 eval / 桥函数正确性 / 本地 http.server 网络桥 / searchUrl JS 完整
parse_request 流 / JS 抛错与死循环超时不崩 / 无引擎回归红线。
"""
import base64
import hashlib
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from legado import engine, jsengine, rules


class _Handler(BaseHTTPRequestHandler):
    """本地测试站:/json 返回 JSON(含 body 字段),/search 回显请求参数。"""

    last = {}                                   # (thread 安全靠 GIL + 简单赋值)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def _handle(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        _Handler.last = {"method": method, "path": self.path,
                         "body": self.rfile.read(length).decode("utf-8") if length else "",
                         "ua": self.headers.get("User-Agent", "")}
        if self.path.startswith("/search"):
            body = json.dumps({"ok": True, "kw": self.path}, ensure_ascii=False)
        else:
            body = json.dumps({"data": {"chapter": {"body": "<p>本地正文测试</p>"}}})
        raw = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):
        pass


@unittest.skipUnless(jsengine.HAS_JS, "未安装 mini-racer,跳过 JS 引擎测试")
class TestJsEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.httpd = HTTPServer(("127.0.0.1", 0), _Handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    # ---------------------------------------------------------- 引擎本体 ----
    def test_01_simple_eval(self):
        self.assertEqual(jsengine.run("1+1"), "2")
        self.assertEqual(jsengine.run("'a'+'b'"), "ab")
        self.assertEqual(jsengine.run("JSON.stringify({a:1})"), '{"a":1}')
        # 变量注入(ES2020+:可选链/nullish 在 V8 里可直接用)
        self.assertEqual(jsengine.run("key??'x'", variables={"key": "k"}),
                         "k")

    def test_02_bridge_crypt(self):
        # 已知值对照:md5 32 位小写 hex
        self.assertEqual(jsengine.run('java.md5Encode("abc")'),
                         hashlib.md5(b"abc").hexdigest())
        self.assertEqual(jsengine.run('java.md5Encode16("abc")'),
                         hashlib.md5(b"abc").hexdigest()[8:24])
        # base64 往返(UTF-8)
        self.assertEqual(jsengine.run('java.base64Encode("你好")'),
                         base64.b64encode("你好".encode()).decode())
        self.assertEqual(jsengine.run('java.base64Decode("5L2g5aW9")'), "你好")
        # 变量作为桥函数入参
        self.assertEqual(
            jsengine.run("java.md5Encode(key)", variables={"key": "abc"}),
            hashlib.md5(b"abc").hexdigest())

    def test_03_error_and_timeout_no_crash(self):
        self.assertIsNone(jsengine.run("throw new Error('boom')"))
        self.assertIsNone(jsengine.run("noSuchVar + 1"))
        self.assertIsNone(jsengine.run("java.notAnApi('x')"))     # 未实现 API
        self.assertIsNone(jsengine.run("java.startBrowser()"))    # 明确不支持
        self.assertIsNone(jsengine.run("while(true){}", timeout=1.0))  # 死循环
        # 超时后引擎仍可用(隔离池回收重建)
        self.assertEqual(jsengine.run("40+2"), "42")

    def test_04_ajax_bridge_local_server(self):
        url = self.base + "/json"
        out = jsengine.run("java.ajax(%s)" % json.dumps(url), base_url=self.base)
        data = json.loads(out)
        self.assertEqual(data["data"]["chapter"]["body"], "<p>本地正文测试</p>")
        # java.get / java.post / ajaxAll
        self.assertIn("/search", jsengine.run(
            "java.get(%s)" % json.dumps(self.base + "/search?a=1")))
        out2 = jsengine.run(
            "java.post(%s, 'b=2', '{\"User-Agent\":\"UA-js\"}')"
            % json.dumps(self.base + "/search"))
        self.assertEqual(json.loads(out2)["ok"], True)
        self.assertEqual(_Handler.last["method"], "POST")
        self.assertEqual(_Handler.last["body"], "b=2")
        out3 = jsengine.run(
            "java.ajaxAll([%s, %s]).length" % (json.dumps(url), json.dumps(url)))
        self.assertEqual(out3, "2")

    # ---------------------------------------------------------- 规则接线 ----
    def test_05_rule_embedded_js_then_post_rule(self):
        # 样本口径:$.x<js>java.ajax(result)</js>$..body —— JS 抓回 JSON,
        # 后段规则在 JS 结果上继续提取;<js> 结果不自动抓取。
        root = {"data": {"chapter_link": self.base + "/json"}}
        rule = "$.data.chapter_link<js>java.ajax(result)</js>$..body"
        self.assertEqual(rules.extract_value(root, rule), "<p>本地正文测试</p>")

    def test_05b_rule_atjs_with_result(self):
        # 样本口径:$.value@js:java.base64Decode(result) —— 前段规则结果作 result
        self.assertEqual(
            rules.extract_value({"value": "5L2g5aW9"},
                                "$.value@js:java.base64Decode(result)"),
            "你好")

    def test_06_searchurl_js_parse_request(self):
        # {{key}} 先文本替换、再跑 JS,JS 拼出 'url,'+JSON.stringify(option)
        raw = ('@js:var t = java.md5Encode("{{key}}");'
               '"%s/search?kw={{key}}&sign="+t+","+JSON.stringify({method: "POST",'
               ' body: "kw={{key}}", headers: {"User-Agent": "UA-search"}})'
               % self.base)
        req = rules.parse_request(raw, {"key": "剑来", "page": 1})
        self.assertTrue(req["url"].startswith(self.base + "/search?kw=剑来&sign="))
        self.assertEqual(req["url"].split("sign=")[1],
                         hashlib.md5("剑来".encode()).hexdigest())
        self.assertEqual(req["method"], "POST")
        self.assertEqual(req["body"], "kw=剑来")
        self.assertEqual(req["headers"]["User-Agent"], "UA-search")

    def test_06b_header_js(self):
        h = rules.parse_header('@js:"{\\"User-Agent\\":\\"UA-js\\"}"')
        self.assertEqual(h, {"User-Agent": "UA-js"})
        self.assertEqual(rules.parse_header("@js:garbage!!"), {})   # 失败回退

    def test_06c_expr_fill(self):
        # 其余 {{expr}} 按 JS 求值;{{$.x}} 变量行为不变
        self.assertEqual(rules.js_fill_expressions("{{1+2}}"), "3")
        self.assertEqual(rules.extract_value({"a": "A"}, "{{$.a}}-{{1+1}}"), "A-2")

    # ---------------------------------------------------------- 回归红线 ----
    def test_07_no_engine_regression(self):
        """临时禁用 JS 引擎:旧行为恢复(整源跳过 + 规则层不碰 JS)。"""
        old = jsengine.HAS_JS
        try:
            jsengine.HAS_JS = False
            src = {"searchUrl": "<js>1</js>", "ruleSearch": {"bookList": "x"},
                   "ruleContent": {"content": "<js>1</js>"}}
            self.assertEqual(engine.critical_js(src), "search")     # 恢复整源跳过
            # 规则层:引擎不可用时维持旧路径(JS 段解析不到 → 空,不崩)
            self.assertEqual(
                rules.extract_value({"value": "5L2g5aW9"},
                                    "$.value@js:java.base64Decode(result)"),
                "")
        finally:
            jsengine.HAS_JS = old

    def test_08_thread_isolation(self):
        """多线程并发 eval:结果互不串扰。"""
        errs = []

        def work(i):
            try:
                for _ in range(10):
                    self.assertEqual(jsengine.run("%d*2" % i), str(i * 2))
            except Exception as e:                    # pragma: no cover
                errs.append(e)

        ts = [threading.Thread(target=work, args=(i,)) for i in range(8)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertFalse(errs)


if __name__ == "__main__":
    unittest.main()
