# -*- coding: utf-8 -*-
"""v1.44 规则引擎新增能力: 源内变量 @put/@get 与 CSS 选择器子集(@css: 前缀)。

用例形态取自真实书源语料采样(2026-11-28, 267 个 @get/@put 源 + 115 个 @css 源)。
"""
import threading
import unittest

from legado import rules

_HTML = """
<html><body>
<div id="sitebox"><dl><dt><a href="/b1">书一</a></dt><dd>intro1</dd></dl></div>
<div class="author">作者甲</div><p><span>span1</span><span>span2</span></p>
<ul class="book_list"><li><a href="/c1">第一章</a></li><li><a href="/c2">第二章</a></li></ul>
<div class="read-txt"><img src="/i1.png"/><p>p1</p><p>p2</p></div>
<p class="phonetic">注音</p>
<div data-id="42" title="属性"><b>bold</b></div>
<p property="book_name">属性书名</p>
<meta property="book_name" content="meta书名"/>
</body></html>
"""


def _dom():
    return rules.parse_dom(_HTML)


def _fresh_scope():
    """独立伪源作用域, 用完即清(不污染其它用例)。"""
    sid = ("单测源", "https://unit.test/")
    rules.set_page_context(src_id=sid)
    rules._VARS.pop(sid, None)
    return sid


class TestPutGet(unittest.TestCase):
    def setUp(self):
        self.sid = _fresh_scope()
        self.addCleanup(rules._VARS.pop, self.sid, None)

    def test_put_evaluates_then_stores(self):
        out = rules.extract_value(_dom(), "tag.p.0@text@put:{h:tag.a.0@href}")
        self.assertEqual(out, "span1span2")     # p0 内含两个 span
        self.assertEqual(rules._VARS[self.sid]["h"], "/b1")

    def test_get_returns_stored_value(self):
        rules._VARS.setdefault(self.sid, {})["u"] = "/toc/1"
        self.assertEqual(rules.extract_value(_dom(), "@get:{u}"), "/toc/1")

    def test_put_jsonpath_with_or_fallback(self):
        root = {"missing": None, "novelid": "123"}
        rules.extract_value(root, "@put:{id:$.missing||$.novelid}x")
        self.assertEqual(rules._VARS[self.sid]["id"], "123")

    def test_put_quoted_css_value(self):
        # 语料真实形态: @put:{n:"[property$=book_name]@content",...} —— meta 的
        # content 属性(Legado @content 对 meta 是取属性, 取正文文本用 @text)
        rules.extract_value(_dom(),
                            'tag.p.0@text@put:{n:"meta[property$=book_name]@content"}')
        self.assertEqual(rules._VARS[self.sid]["n"], "meta书名")

    def test_put_multi_entries(self):
        rules.extract_value(_dom(),
                            "tag.p.0@text@put:{a:tag.a.0@href,b:tag.a.1@text}")
        self.assertEqual(rules._VARS[self.sid]["a"], "/b1")
        self.assertEqual(rules._VARS[self.sid]["b"], "第一章")   # 第二个 a

    def test_get_not_replaced_inside_js_block(self):
        rules._VARS.setdefault(self.sid, {})["h"] = "/v"
        out = rules._fill_gets("<js>@get:{h}</js>tail:@get:{h}")
        self.assertIn("<js>@get:{h}</js>", out)     # 脚本内原样
        self.assertIn("tail:/v", out)               # 脚本外已回填

    def test_get_standalone_returns_value_verbatim(self):
        # 回填值以 / 开头(目录 URL): 整条取值规则直接返回值, 不再二次解析
        rules._VARS.setdefault(self.sid, {})["u"] = "/book/123/toc"
        self.assertEqual(rules.extract_value(_dom(), "@get:{u}"), "/book/123/toc")

    def test_no_scope_degrades_to_empty(self):
        box = {}

        def run():
            box["get"] = rules.extract_value(_dom(), "@get:{h}")
            rules.extract_value(_dom(), "tag.p.0@text@put:{k:tag.a.0@href}")

        t = threading.Thread(target=run)
        t.start()
        t.join()
        self.assertEqual(box["get"], "")

    def test_scope_shared_across_threads(self):
        sid = _fresh_scope()
        self.addCleanup(rules._VARS.pop, sid, None)

        def putter():
            rules.set_page_context(src_id=sid)
            rules.extract_value(_dom(), "tag.p.0@text@put:{x:tag.a.0@href}")

        t1 = threading.Thread(target=putter)
        t1.start()
        t1.join()

        box = {}

        def getter():
            rules.set_page_context(src_id=sid)
            box["v"] = rules.extract_value(_dom(), "@get:{x}")

        t2 = threading.Thread(target=getter)
        t2.start()
        t2.join()
        self.assertEqual(box["v"], "/b1")


class TestCss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = _dom()

    def test_child_combinator(self):
        self.assertEqual(rules.extract_value(self.root, "#sitebox>dl dt>a@href"), "/b1")

    def test_css_prefix_child(self):
        self.assertEqual(rules.extract_value(self.root, "@css:#sitebox>dl@html") != "", True)
        nodes = rules.extract_list(self.root, "@css:#sitebox>dl")
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0].name, "dl")

    def test_sibling_combinator(self):
        # 语料形态: @css:.author+p span@text
        self.assertEqual(rules.extract_value(self.root, "@css:.author+p span@text"),
                         "span1span2")

    def test_comma_union(self):
        # 语料形态: @css:.read-txt img,.read-txt p@html
        out = rules.extract_value(self.root, "@css:.read-txt img,.read-txt p@html")
        self.assertIn("p1", out)
        self.assertIn("p2", out)

    def test_attr_operators(self):
        self.assertEqual(rules.extract_value(self.root, "p[property$=book_name]@text"),
                         "属性书名")
        self.assertEqual(rules.extract_value(self.root, "div[data-id=42]@title"), "属性")
        self.assertEqual(rules.extract_value(self.root, "div[title*=性]@data-id"), "42")
        self.assertIn("/c", rules.extract_value(self.root, "[class~=book_list] li a@href"))

    def test_not_pseudo(self):
        self.assertEqual(
            rules.extract_value(self.root, "ul.book_list li a:not([href$=2])@text"),
            "第一章")

    def test_contains_and_matches(self):
        self.assertEqual(rules.extract_value(self.root, "li:contains(第二章)@text"), "第二章")
        self.assertEqual(rules.extract_value(self.root, "p:matches(注音)@text"), "注音")

    def test_eq_nth_child(self):
        self.assertEqual(rules.extract_value(self.root, "ul li:eq(1)@text"), "第二章")
        self.assertEqual(rules.extract_value(self.root, ".read-txt p:nth-child(2)@text"), "p1")
        self.assertEqual(rules.extract_value(self.root, "ul li:first@text"), "第一章")

    def test_legacy_multiclass_prefix(self):
        # 语料形态: tag.div.bg-light-secondary... —— 旧版整串当 tag 名归空, 现按类交集
        out = rules.extract_value(self.root, "tag.div.read-txt@html")
        self.assertIn("p1", out)

    def test_space_descendant_with_tagclass(self):
        # 语料形态: ul.book_list li a —— 旧版 tag.class 被当裸 tag(命中全部 ul)
        self.assertIn("/c", rules.extract_value(self.root, "ul.book_list li a@href"))

    def test_unsupported_pseudo_stays_empty(self):
        # :has 未支持 → 判不匹配(与旧版"归空"同效, 不会从对变错)
        self.assertEqual(rules.extract_value(self.root, "@css:div:has(p)@text"), "")

    def test_plain_legacy_chain_untouched(self):
        # 无 CSS 特征的旧规则不受影响
        self.assertEqual(rules.extract_value(self.root, "class.phonetic@text"), "注音")
        self.assertEqual(rules.extract_value(self.root, "tag.a.0@href"), "/b1")


if __name__ == "__main__":
    unittest.main()
