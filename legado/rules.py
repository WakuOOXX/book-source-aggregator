# -*- coding: utf-8 -*-
"""
Legado(开源阅读)规则引擎 —— 纯规则书源语法子集实现。

支持:
* 变量替换 {{key}}/{{page}};  "URL,\n{json}" 请求配置(method/body/headers)
* 选择器: class.x / id.x / tag.x / text.x / #x / .x / 简化 XPath / 简化 JSONPath
  以 @ 串联: id.content@html / class.x@a / text.章节目录@href / tag.a.1@text
* 叶子:@text @textNodes @ownText @html @href @src @value 及其余按属性
* 取值:##正则##替换##... 链式替换;|| 备选;&& 拼接(字符串级)
* 集合规则返回节点,单值规则返回字符串(自动取第一/拼接)
* JS(v1.7.0):<js>…</js> 内嵌与 @js: 前缀、其余 {{expr}} —— 仅当 JS 引擎
  (legado/jsengine.py,可选依赖 mini-racer)可用时执行;未注入/不可用时
  行为与旧版完全一致(调用方预先跳过含脚本的书源)。
"""
import re
import json
import threading
from bs4 import BeautifulSoup, Tag, NavigableString

ATTRS = {"text", "textnodes", "owntext", "html", "all", "href", "src",
         "value", "alt", "title", "content", "data-src", "data-original",
         "datetime", "data-id"}
_TAGLIKE = re.compile(r"^[a-zA-Z][\w\-]*$")


class RuleError(Exception):
    pass


# ============================================================ URL / 请求 ====
def subst(raw: str, ctx: dict) -> str:
    """替换 {{key}}/{{page}} 等;未知变量原样保留。"""
    def rep(m):
        k = m.group(1)
        if k in ("key", "searchKey", "searchkey"):
            return str(ctx.get("key", ""))
        return str(ctx.get(k, m.group(0)))
    return re.sub(r"\{\{\s*([\w.]+?)\s*\}\}", rep, raw)


def _opt_int(v, default=0):
    try:
        return int(str(v).strip())
    except Exception:
        return default


def _request_js(r: str) -> str:
    """searchUrl/请求 URL 内的 JS(<js>/@js:):{{key}}/{{page}} 已由 subst
    替换完毕;注入 key/page/searchKey/baseUrl 跑 JS,返回产出文本(通常是
    'url,'+JSON.stringify(option))再交给现有解析。失败保留原文(容错)。"""
    if "@js:" in r:
        pre, script = r.split("@js:", 1)
        out = _js_run(script, result=pre.strip())
        return (out or "").strip() if out else r.strip()
    m = _JS_BLOCK.search(r)
    if m:
        pre, script, post = r[:m.start()], m.group(1), r[m.end():]
        out = _js_run(script, result=pre.strip())
        if out is None:
            return r.strip()
        return (pre + out + post).strip()
    return r


def parse_request(raw: str, ctx: dict) -> dict:
    """→ dict(url, method, body, headers, retry, charset, useWebView)。
    支持 'url,{json}' 与纯 URL(GET);retry/charset/useWebView 为 URL option
    (参照 Legado: {"retry":3} 非 2xx/连接异常重试, {"charset":"gbk"} 显式解码)。
    JS 引擎可用时:<js>/@js: 先经 JS 求值,其余 {{expr}} 按 JS 表达式展开。"""
    r = subst(raw, ctx).strip()
    if r.startswith("data:") or r.startswith("javascript:"):
        raise RuleError("不支持的 URL 类型: %s" % r[:40])
    if _has_js(r):
        if _js() is not None:
            r = _request_js(r)
    elif "{{" in r:
        r = js_fill_expressions(r).strip()
    m = re.match(r"^(.*?),\s*(\{.*\})\s*$", r, re.S)
    if not m:
        return {"url": r, "method": "GET", "body": "", "headers": None,
                "retry": 0, "charset": "", "useWebView": False}
    url, cfgtext = m.group(1).strip(), m.group(2)
    try:
        cfg = json.loads(cfgtext)
    except Exception:
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    return {
        "url": url,
        "method": str(cfg.get("method", "GET")).upper(),
        "body": cfg.get("body", ""),
        "headers": cfg.get("headers") or None,
        "retry": _opt_int(cfg.get("retry")),
        "charset": str(cfg.get("charset") or ""),
        "useWebView": bool(cfg.get("useWebView")),
    }


def _has_js(rule: str) -> bool:
    return "<js>" in rule or "@js:" in rule


def parse_header(raw) -> dict:
    """书源 header 字段(JSON 字符串)。@js/<js> 生成:JS 引擎可用时求值并
    解析为 dict,失败回退 {};无引擎一律 {}(旧行为)。"""
    if not raw:
        return {}
    raw = str(raw).strip()
    if raw.startswith("@js") or "<js>" in raw:
        if _js() is None:
            return {}
        if raw.startswith("@js"):
            script = raw.split(":", 1)[1] if ":" in raw[3:] else raw[3:]
        else:
            m = _JS_BLOCK.search(raw)
            script = m.group(1) if m else ""
        try:
            h = json.loads(_js_run(script) or "")
            return h if isinstance(h, dict) else {}
        except Exception:
            return {}
    try:
        h = json.loads(raw)
        return h if isinstance(h, dict) else {}
    except Exception:
        return {}


# ======================================================== 通用文本处理 =======
def norm_text(s) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _split_outside(rule: str, seps):
    """按顶层分隔子串切分(支持多字符,忽略 [] 与引号)。返回段列表。"""
    parts, cur, depth, q = [], "", 0, None
    i = 0
    while i < len(rule):
        ch = rule[i]
        if q:
            cur += ch
            if ch == q:
                q = None
            i += 1
            continue
        if ch in "\"'":
            q = ch
            cur += ch
            i += 1
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if depth == 0:
            hit = None
            for s in seps:
                if rule.startswith(s, i):
                    hit = s
                    break
            if hit:
                parts.append(cur)
                cur = ""
                i += len(hit)
                continue
        cur += ch
        i += 1
    parts.append(cur)
    return parts


def _first_hash_hash(rule: str) -> int:
    """返回括号外第一个 '##' 的位置,无则 -1。"""
    depth = 0
    q = None
    i = 0
    while i < len(rule) - 1:
        ch = rule[i]
        if q:
            if ch == q:
                q = None
            i += 1
            continue
        if ch in "\"'":
            q = ch
            i += 1
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if depth == 0 and rule[i] == "#" and rule[i + 1] == "#":
            return i
        i += 1
    return -1


def apply_replaces(text: str, tail: str) -> str:
    """'##regex##repl##regex2##repl2' 链式;单段视为删除。"""
    if not tail:
        return text
    parts = [p for p in tail[2:].split("##")]
    pairs = []
    i = 0
    while i < len(parts):
        if i + 1 < len(parts):
            pairs.append((parts[i], parts[i + 1]))
            i += 2
        else:
            pairs.append((parts[i], ""))
            i += 1
    out = text
    for pat, rep in pairs:
        if pat == "":
            continue
        try:
            rep2 = rep.replace("\\n", "\n").replace("\\r", "\r")
            out = re.sub(pat, rep2, out)
        except re.error:
            continue
    return out


# ============================================================ HTML 工具 =====
_PARSER = "lxml"


def set_parser(name):
    global _PARSER
    _PARSER = name


def parse_dom(html: str):
    try:
        return BeautifulSoup(html or "", _PARSER)
    except Exception:
        return BeautifulSoup(html or "", "html.parser")


def _find_text_node(node, text: str):
    want = norm_text(text)
    if not want:
        return None
    best = None
    for leaf in node.find_all(string=True):
        t = norm_text(str(leaf))
        if not t:
            continue
        if t == want:
            return leaf.parent
        if want in t and best is None:
            best = leaf.parent
    return best


def _leaf(el, name):
    name = name.lower()
    if name == "text" or name == "textnodes":
        # 无分隔拼接:避免站点对命中词加 <mark>/<font> 高亮造成 "斗破苍 穹" 式空格
        return "".join(el.stripped_strings)
    if name == "owntext":
        return (el.string or "").strip()
    if name == "html":
        return "".join(str(c) for c in el.children)
    if name == "all":
        return str(el)
    return el.get(name, "") or ""


def _node_text(nodes, leaf, preserve_breaks):
    tags = [node for node in nodes if isinstance(node, Tag)]
    if preserve_breaks and (leaf or "text").lower() in ("text", "textnodes"):
        return fragment_to_text("".join(str(tag) for tag in tags))
    return "".join(_leaf(tag, leaf or "text") for tag in tags)


# ======================================================== XPath 简化子集 ====
def _convert_xpath(xp: str):
    """'//tag[@a='v'][2]/@attr' / '//meta[@property="x"]/@content' 等常见形态。
    逐 '/' 拆(引号/括号内不拆),转内部步骤。"""
    segs, buf, depth, q = [], "", 0, None
    for ch in xp:
        if q:
            buf += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
            buf += ch
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "/" and depth == 0:
            segs.append(buf)
            buf = ""
        else:
            buf += ch
    if buf or not segs:
        segs.append(buf)
    chain = []
    for raw in segs:
        s = raw
        if s.startswith("//"):
            s = s[2:]
        elif s.startswith("/"):
            s = s[1:]
        if not s:
            continue
        if s.startswith("@"):
            chain.append(("attr", s[1:]))
            continue
        if s == "text()":
            chain.append(("attr", "text"))
            continue
        m = re.match(r"^([A-Za-z*][\w\-]*)?(.*)$", s)
        tag = m.group(1) or "*"
        bracket = m.group(2) or ""
        preds = []
        idx = None
        for pm in re.finditer(r"\[@([\w\-]+)\s*(==|=|!=|~=)\s*['\"]([^'\"]*)['\"]\]", bracket):
            preds.append((pm.group(1), pm.group(2), pm.group(3)))
        pm = re.search(r"\[(\d+)\]", bracket)
        if pm:
            idx = int(pm.group(1)) - 1
        chain.append(("xptag", tag, preds, idx))
    return chain


# ====================================================== JSONPath 简化子集 ===
def _jp_member(o, key):
    if isinstance(o, dict):
        return [o[key]] if key in o else []
    if isinstance(o, list):
        out = []
        for x in o:
            if isinstance(x, dict) and key in x:
                out.append(x[key])
        return out
    return []


def jsonpath_find(obj, expr: str):
    """$.a.b、$..name、[n]、[*]、['k']、[?(@.k=='v')]。返回命中值列表。"""
    out = []
    stack = [(obj, expr.lstrip("$"))]
    while stack:
        cur, rest = stack.pop()
        if rest == "":
            if not isinstance(cur, (dict, list)):
                out.append(cur)
            else:
                out.append(cur)
            continue
        # 过滤器 [?(@.k==...)] / [?(@.k)] 
        fm = re.match(r"^\[\?\s*@\.([\w]+)\s*(==|!=)\s*['\"]([^'\"]*)['\"]\s*\]", rest)
        if fm:
            k, op, v = fm.group(1), fm.group(2), fm.group(3)
            items = cur if isinstance(cur, list) else [cur]
            tail = rest[fm.end():]
            for it in items:
                val = it.get(k) if isinstance(it, dict) else None
                ok = (str(val) == v) if op == "==" else (str(val) != v)
                if ok:
                    stack.append((it, tail))
            continue
        fe = re.match(r"^\[\?\s*@\.([\w]+)\s*\]", rest)
        if fe:
            k = fe.group(1)
            items = cur if isinstance(cur, list) else [cur]
            tail = rest[fe.end():]
            for it in items:
                if isinstance(it, dict) and it.get(k):
                    stack.append((it, tail))
            continue
        if rest.startswith(".."):
            m = re.match(r"^\.\.([\w$\-]+)", rest)
            if not m:
                # $..* 
                def walk(o):
                    if isinstance(o, dict):
                        for v in o.values():
                            out.append(v)
                            walk(v)
                    elif isinstance(o, list):
                        for v in o:
                            out.append(v)
                            walk(v)
                walk(cur)
                continue
            k, tail = m.group(1), rest[m.end():]
            def rec(o):
                for h in _jp_member(o, k):
                    out.append(h)
                if isinstance(o, dict):
                    for v in o.values():
                        rec(v)
                elif isinstance(o, list):
                    for v in o:
                        rec(v)
            rec(cur)
            if tail:
                nxt = list(out)
                out.clear()
                for o in nxt:
                    stack.append((o, tail))
            continue
        m = re.match(r"^\.([\w$\-]+)|^\[(\d+)\]|^\[\*\]|^\[['\"]([^'\"]+)['\"]\]|^\['([^']+)'\]|^\[\"([^\"]+)\"\]", rest)
        if not m:
            # 未识别的 key 段
            key = rest.strip(". '\"[]")
            hits = _jp_member(cur, key)
            out.extend(hits)
            continue
        tail = rest[m.end():]
        if m.group(1):
            hits = _jp_member(cur, m.group(1))
        elif m.group(2):
            idx = int(m.group(2))
            hits = [cur[idx]] if isinstance(cur, list) and -len(cur) <= idx < len(cur) else []
        elif m.group(3):
            hits = cur if isinstance(cur, list) else []
        else:
            key = m.group(4) or m.group(5) or m.group(6)
            hits = _jp_member(cur, key)
        for h in hits:
            stack.append((h, tail)) if tail else out.append(h)
    return out


# ========================================================== 选择器步骤执行 ==
def _apply_step(nodes, step):
    res = []
    kind = step["kind"]
    if kind == "tag":
        for nd in nodes:
            if not isinstance(nd, Tag):
                continue
            name = step["name"].lower()
            for el in nd.find_all(name if name != "*" else True):
                if name == "*" or (el.name or "").lower() == name:
                    res.append(el)
    elif kind == "class":
        for nd in nodes:
            if not isinstance(nd, Tag):
                continue
            for el in nd.find_all(True):
                if step["name"] in (el.get("class") or []):
                    res.append(el)
    elif kind == "id":
        for nd in nodes:
            if not isinstance(nd, Tag):
                continue
            for el in nd.find_all(True):
                if el.get("id") == step["name"]:
                    res.append(el)
    elif kind == "textnode":
        for nd in nodes:
            if not isinstance(nd, Tag):
                continue
            el = _find_text_node(nd, step["name"])
            if el is not None:
                res.append(el)
    elif kind == "xptag":
        for nd in nodes:
            if not isinstance(nd, Tag):
                continue
            name = step["name"].lower()
            for el in nd.find_all(name if name != "*" else True):
                if name != "*" and (el.name or "").lower() != name:
                    continue
                ok = True
                for attr, op, val in step["preds"]:
                    got = el.get(attr, "")
                    if isinstance(got, list):
                        got = " ".join(got)
                    got = str(got)
                    if op in ("=", "==") and got != val:
                        ok = False
                        break
                    if op == "!=" and got == val:
                        ok = False
                        break
                    if op == "~=" and val not in got.split():
                        ok = False
                        break
                if ok:
                    res.append(el)
    return res


def _parse_token(tk: str):
    """'class.x'/'id.x'/'tag.x[.N]'/'text.x'/'#x'/'.x'/裸tag/[attrs的xptag] 由转换层处理。"""
    m = re.match(r"^(tag|class|id|text)\.(.+)$", tk, re.I)
    kind = m.group(1).lower() if m else None
    rest = m.group(2) if m else tk
    if kind is None:
        if tk.startswith("#"):
            return {"kind": "id", "name": tk[1:], "idx": None}
        if tk.startswith("."):
            name = tk[1:]
            im = re.search(r"\.(-?\d+)$", name)
            idx = int(im.group(1)) if im else None
            if im:
                name = name[: im.start()]
            return {"kind": "class", "name": name, "idx": idx}
        name = tk.split(".")[0]
        return {"kind": "tag", "name": name, "idx": None}
    idx = None
    im = re.search(r"\.(-?\d+)$", rest)
    if im:
        idx = int(im.group(1))
        rest = rest[: im.start()]
    elif re.search(r"\.(all|last)$", rest):
        idx = -1 if re.search(r"\.last$", rest) else None
        rest = re.sub(r"\.(all|last)$", "", rest)
    return {"kind": kind, "name": rest, "idx": idx}


def _run_chain(root, chain, leaf):
    nodes = [root] if isinstance(root, Tag) else []
    for step in chain:
        nodes = _apply_step(nodes, step)
        if step.get("idx") is not None:
            idx = step["idx"]
            if idx < 0:
                idx = len(nodes) + idx
            nodes = [nodes[idx]] if 0 <= idx < len(nodes) else []
        if not nodes:
            break
    return nodes


def _split_leaf(rule_body: str):
    """把规则体按 @ 拆成 (步骤token列表, 叶子名或None)。"""
    toks = []
    cur = ""
    depth = 0
    q = None
    for ch in rule_body:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
            cur += ch
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "@" and depth == 0:
            toks.append(cur)
            cur = ""
        else:
            cur += ch
    if cur or not toks:
        toks.append(cur)
    toks = [t for t in toks if t.strip()]
    if not toks:
        return [], None
    # 最后一段若是叶子 → leaf
    last = toks[-1].strip()
    if last.lower() in ("text", "textnodes", "owntext") or \
       re.match(r"^(href|src|value|alt|title|content|data-[\w\-]+|html|all)$", last, re.I):
        return toks[:-1], last
    return toks, None


def extract_chain(root, rule: str, want="str", *, preserve_breaks=False):
    """统一入口。root: BeautifulSoup/Tag/字典/列表。want='str'|'nodes'|'values'。"""
    rule = (rule or "").strip()
    # @css: 前缀(Legado JSoup 惯用): 剥前缀后按 CSS 子集解析(v1.44)
    css_forced = False
    m_css = re.match(r"^@css\s*[:：]\s*", rule, re.I)
    if m_css:
        css_forced = True
        rule = rule[m_css.end():].strip()
    # 规则内 JS(<js>/@js:):引擎可用时交给 JS,失败归约为空(见 _apply_js_rule)
    if _has_js(rule) and _js() is not None:
        return _apply_js_rule(root, rule, want, preserve_breaks=preserve_breaks)
    # 定位第一个 '##'(括号外)
    hp = _first_hash_hash(rule)
    base, tail = (rule[:hp], rule[hp:]) if hp >= 0 else (rule, "")
    # 顶层 && 拼接交给 extract_value;这里直接按 & 处理为并列
    # JSONPath
    if base.startswith("$"):
        vals = jsonpath_find(root, base)
        if want == "values":
            return vals
        txt = "".join(str(v) for v in vals if not isinstance(v, (dict, list)))
        return apply_replaces(txt, tail)
    if base.startswith("/"):
        steps = _convert_xpath(base)
        leaf = None
        if steps and steps[-1][0] == "attr":
            leaf = steps[-1][1]
            steps = steps[:-1]
        steps2 = [{"kind": "xptag", "name": s[1], "preds": s[2], "idx": s[3]} for s in steps]
        nodes = _run_chain(root, steps2, leaf)
        if want == "nodes":
            return [n for n in nodes if isinstance(n, Tag)]
        return apply_replaces(_node_text(nodes, leaf, preserve_breaks), tail)
    # 元素链 / 叶子自取 / 文字
    if base in ("text", "textNodes", "ownText") or base.lower() in ("textnodes", "owntext"):
        if isinstance(root, Tag):
            out = _node_text([root], base, preserve_breaks)
        else:
            out = ""
        return apply_replaces(out, tail)
    # 当前节点属性(Legado 惯用,如 @onclick/@data-url):@attr
    m = re.match(r"^@([\w\-]+)$", base)
    if m:
        if isinstance(root, Tag):
            return apply_replaces(_node_text([root], m.group(1), preserve_breaks), tail)
        return ""
    if base == "":
        return apply_replaces("", tail)
    # v1.44: CSS 子集路由 —— 显式 @css: 前缀, 或含 CSS 特征(属性选择器、
    # 伪类函数、>+/~ 组合器、tag+多类链)的选择器走 _css_extract; 不支持的
    # 特征照旧判不匹配(归空), 不会比旧版更差。
    toks_css, leaf_css = _split_leaf(base)
    sel_text = "@".join(toks_css) if toks_css else ""
    if css_forced or _looks_css(sel_text):
        return _css_extract(root, sel_text, leaf_css, tail, want, preserve_breaks=preserve_breaks)
    # CSS 简单后代组合器(空格分隔,如 ".catalog_ls li a"):拆成 @ 链。
    # 仅当每段都是无空白的类/tag/id 简写(ASCII 词)时才拆,避免误伤
    # text.含空格文本/字面量;旧版此类规则必空(类名带空格永不匹配),
    # 本转换只可能"从无到有",不改既有命中。
    if " " in base and not base.startswith(("/", "text.", "tag.")):
        parts = base.split()
        if all(re.match(r"^[.#]?[A-Za-z][\w\-]*$", p) for p in parts):
            base = "@".join(parts)
    is_selector = base.startswith(("class.", "id.", "tag.", "text.", "#", ".")) or "@" in base or _TAGLIKE.match(base)
    if not is_selector:
        return apply_replaces(base, tail)  # 字面量
    toks, leaf = _split_leaf(base)
    if not toks:
        if leaf:
            if isinstance(root, Tag):
                return apply_replaces(_node_text([root], leaf, preserve_breaks), tail)
        return ""
    # 后代组合器再补一刀:@ 叶子已摘除后,token 内的空格(".sumchapter a")
    # 同样拆为多步(条件同上:每段都是无空白的 ASCII 简写)
    expanded = []
    for t in toks:
        parts = t.split()
        if len(parts) > 1 and all(re.match(r"^[.#]?[A-Za-z][\w\-]*$", p) for p in parts):
            expanded.extend(parts)
        else:
            expanded.append(t)
    steps = [_parse_token(t) for t in expanded]
    nodes = _run_chain(root, steps, leaf)
    if want == "nodes":
        return [n for n in nodes if isinstance(n, Tag)]
    return apply_replaces(_node_text(nodes, leaf, preserve_breaks), tail)


def _fill_vars(rule: str, root) -> str:
    """root 为 dict/list 时,把规则中的 {{$.xxx}} 用 JSONPath 取值替换。"""
    if not isinstance(root, (dict, list)):
        return rule

    def rep(m):
        expr = m.group(1).strip()
        if expr.startswith("$"):
            try:
                for v in jsonpath_find(root, expr):
                    if not isinstance(v, (dict, list)):
                        return str(v)
            except Exception:
                pass
        return m.group(0)

    return re.sub(r"\{\{([^{}]+)\}\}", rep, rule)


def extract_value(root, rule: str, *, preserve_breaks=False) -> str:
    """单值:支持 || 备选 与 && 拼接;dict/list 根支持 {{$.x}} 变量。
    v1.44:@put:{k:v,...} 变量入库 + @get:{key} 变量回填(参照 Legado
    AnalyzeRule 的 put/get; 作用域 = 当前书源执行上下文, 跨阶段跨线程)。"""
    rule = (rule or "").strip()
    # 规则内 JS:优先于 ||/&& 切分(脚本里可能出现这些分隔符)
    if _has_js(rule) and _js() is not None:
        return _apply_js_rule(root, rule, "str", preserve_breaks=preserve_breaks)
    rule = _apply_put(root, rule)
    # 整条规则就是一次取值(@get:{key} [##替换尾]): 直接返回变量值, 不再当
    # 规则解析 —— 回填值常以 / 或 $ 开头(如目录 URL), 二次解析会被误判成
    # XPath/JSONPath 归空(语料 683 处 ruleBookInfo @get:{url} 即此形态)
    m_get = re.fullmatch(r"\s*@get:\{([^{}]*?)\}\s*(##.*)?", rule)
    if m_get:
        d = _vars_scope() or {}
        return apply_replaces(str(d.get(m_get.group(1).strip(), "")),
                              m_get.group(2) or "")
    rule = _fill_gets(rule)
    if isinstance(root, (dict, list)):
        filled = _fill_vars(rule, root)
        txt = filled if filled != rule else rule
        if txt.startswith("$") or txt.startswith(".[") or txt.startswith("["):
            for v in jsonpath_find(root, txt):
                if not isinstance(v, (dict, list)):
                    return str(v)
            return ""
        if "{{$" in txt or "{{ $." in txt:
            return ""  # 变量无法解析(依赖 JS/上下文)
        return js_fill_expressions(txt)
    alts = _split_outside(rule, ["||"])
    for alt in alts:
        if not alt.strip():
            continue
        parts = _split_outside(alt, ["&&"])
        try:
            seg = "".join(
                extract_chain(root, p, "str", preserve_breaks=preserve_breaks)
                for p in parts if p.strip()
            )
        except RuleError:
            continue
        if seg:
            return seg
    return ""


def extract_list(root, rule: str):
    """集合规则 → 节点列表。规则可为多条 ||。v1.44: 支持 @put/@get。"""
    rule = (rule or "").strip()
    # 规则内 JS:优先于 || 切分(脚本里可能出现分隔符);JS 返回 JSON 数组
    # 可直接作节点列表(extract_value 对 dict/list 根按 JSONPath 取字段)
    if _has_js(rule) and _js() is not None:
        return _apply_js_rule(root, rule, "nodes")
    rule = _apply_put(root, rule)
    rule = _fill_gets(rule)
    out = []
    for alt in _split_outside(rule, ["||"]):
        try:
            out.extend(extract_chain(root, alt, "nodes"))
        except RuleError:
            continue
    return out


def uses_js_text(text: str) -> bool:
    """粗略判断规则文本是否依赖 JS 脚本(误判可接受,倾向跳过)。"""
    if not text:
        return False
    return "<js>" in text or "@js" in text or "@js:" in text


# ========================================================== JS 引擎接线 =====
# v1.7.0:JS 引擎(legado/jsengine.py)为可选依赖,这里只做"注入 + 委托":
# * set_js_engine(模块)/set_js_engine(None) 显式注入或禁用;未注入时首次
#   使用自动导入 jsengine(其 HAS_JS 反映 mini-racer 可用性)。
# * 一切 JS 失败(脚本报错/超时/引擎缺失)归约为空串/空列表,绝不抛出 ——
#   单源失败不影响其它源,更不影响整轮搜索(384 并发)。
# * 页面上下文(base_url/page_text/key…)走线程局部,各线程互不串扰。
_JS = None                       # 引擎模块或 None
_JS_INITED = False               # 是否已初始化(区分"未注入"与"显式禁用")
_TL = threading.local()
_JS_BLOCK = re.compile(r"<js>(.*?)</js>", re.S)
_JS_EXPR = re.compile(r"\{\{(.+?)\}\}", re.S)


def set_js_engine(ctx):
    """注入 JS 引擎模块(需提供 run(script, variables, base_url, page_text,
    src_key, timeout));传 None 显式禁用(回归旧行为)。"""
    global _JS, _JS_INITED
    _JS, _JS_INITED = ctx, True


def set_page_context(**kw):
    """记录当前线程正在处理的页面上下文:base_url(JS 的 baseUrl)、
    page_text(java.getString 用)、key/page(searchUrl JS 用)、src_key。"""
    d = getattr(_TL, "page", None)
    if d is None:
        d = {}
        _TL.page = d
    d.update(kw)


def _js():
    """返回可用的 JS 引擎模块;未注入则延迟导入;不可用/禁用返回 None。"""
    global _JS, _JS_INITED
    if not _JS_INITED:
        from . import jsengine
        _JS, _JS_INITED = jsengine, True
    return _JS if (_JS is not None and getattr(_JS, "HAS_JS", False)) else None


def _js_run(script, result=""):
    """跑一段规则内 JS:注入 result/baseUrl/key/page,失败返回 None。"""
    js = _js()
    if js is None or not script:
        return None
    ctx = getattr(_TL, "page", None) or {}
    base = ctx.get("base_url", "")
    variables = {"result": result or "", "baseUrl": base,
                 "key": ctx.get("key", ""), "searchKey": ctx.get("key", ""),
                 "page": ctx.get("page", "")}
    try:
        return js.run(str(script), variables=variables, base_url=base,
                      page_text=ctx.get("page_text", ""),
                      src_key=ctx.get("src_key") or "js")
    except Exception:
        return None


def _root_from_text(text: str):
    """JS 结果 → 下一段规则的提取根(JSON 优先,否则按 HTML DOM)。"""
    t = (text or "").strip()
    if t[:1] in ("{", "["):
        try:
            return json.loads(t)
        except Exception:
            pass
    return parse_dom(text)


def _apply_js_rule(root, rule: str, want="str", *, preserve_breaks=False):
    """规则内 JS:<js>…</js> 内嵌 与 @js: 前缀(参照 Legado)。

    * 前段规则先跑得 result(如 $.value@js:java.base64Decode(result)),
      JS 返回值即该段结果;<js> 结果不自动抓取 —— java.ajax(result) 已在
      JS 内抓完。
    * JS 之后还有规则段时(如 $.x<js>…</js>$..body),把 JS 结果
      (JSON/HTML)作为新根继续提取。
    * want="nodes"(bookList 等):JS 返回 JSON 数组 → 直接作节点列表。
    """
    rule = (rule or "").strip()
    while rule:
        m = _JS_BLOCK.search(rule)
        if m:
            pre, script, post = rule[:m.start()], m.group(1), rule[m.end():]
        elif "@js:" in rule:
            pre, script = rule.split("@js:", 1)
            post = ""
        else:
            break
        result = extract_chain(root, pre, "str", preserve_breaks=preserve_breaks) if pre.strip() else ""
        out = _js_run(script, result)
        if not out:
            return [] if want == "nodes" else ""
        if not post.strip():
            if want == "nodes":
                r = _root_from_text(out)
                return r if isinstance(r, list) else ([r] if r else [])
            return out
        root, rule = _root_from_text(out), post.strip()
    return extract_chain(root, rule, want, preserve_breaks=preserve_breaks)


def js_fill_expressions(text: str) -> str:
    """其余 {{expr}} 按 JS 表达式求值(注入 result/key/page)。

    {{$ 开头的 JSONPath 变量不在此列(_fill_vars 负责);无引擎时原样
    返回,失败的表达式归约为空串。"""
    if "{{" not in text:
        return text
    if _js() is None:
        return text

    def rep(m):
        expr = m.group(1).strip()
        if not expr or expr.startswith("$"):
            return m.group(0)
        return _js_run(expr) or ""

    return _JS_EXPR.sub(rep, text)


# ====================================================== 源内变量 @put/@get ===
# 参照 Legado AnalyzeRule 的 put/get(上游: putMap + 作用域链 chapter→book→
# ruleData→source)。本实现: 变量按书源执行上下文隔离存储 —— 作用域键 src_id
# =(书源名, 站点URL), 由 engine 在搜索/详情/目录/正文各阶段 set_page_context
# 注入, 跨线程共享(章节线程池每线程都会重设上下文): 搜索期 put 的值, 下载
# 该书时的目录/正文阶段 get 得到。
#
# 语法(与语料实测形态一致, 2026-11-28 采样 267 源):
#   @put:{key:rule,...}        值是规则(JSONPath/选择器链), 先求值再存;
#                              多条逗号分隔, 引号内的逗号/花括号不拆
#   @put:{"key":"rule",...}    带引号写法(真实语料常见 CSS 规则值)
#   @get:{key}                 取出(未存过/无上下文 → 空串)
# 求值时机: @put 在所在规则求值前执行(与上游 putRule 一致), @get 在规则
# 求值前文本回填(与上游 makeUpRule 一致); <js> 脚本内的 @get 不替换。

_VARS = {}                              # src_id -> {key: str}
_VARS_LOCK = threading.Lock()
_GET_RE = re.compile(r"@get:\{\s*([^{}]*?)\s*\}")


def _vars_scope():
    """当前线程所属书源的变量表; 无 src_id 上下文 → None(put/get 全部退化)。"""
    page = getattr(_TL, "page", None) or {}
    sid = page.get("src_id")
    if sid is None:
        return None
    with _VARS_LOCK:
        d = _VARS.get(sid)
        if d is None:
            d = {}
            _VARS[sid] = d
        return d


def _split_put(rule: str):
    """取规则中最后一个 @put:{...}(Legado 惯用尾缀), 花括号配平且引号内不计数。
    返回 (entries_text, 剥除后的规则); 未找到/未闭合返回 (None, 原规则)。"""
    i = rule.rfind("@put:{")
    if i < 0:
        return None, rule
    j = i + len("@put:{")
    depth, q = 1, None
    while j < len(rule) and depth:
        ch = rule[j]
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        j += 1
    if depth:
        return None, rule
    return rule[i + 6: j - 1], (rule[:i] + rule[j:]).strip()


def _split_put_entries(body: str):
    """put 条目按顶层逗号拆分(引号/花括号/方括号/圆括号内不拆)。"""
    parts, cur, depth, q = [], "", 0, None
    for ch in body:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
            cur += ch
            continue
        if ch in "[{(":
            depth += 1
        elif ch in "]})":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return parts


def _eval_put_value(val: str, root) -> str:
    """put 的值本身是规则: || 备选逐个求值, 首个非空即用; 空/异常归空串。
    JSON 根的 JSONPath 直查(缺失键在 extract_value 会归约成 "None" 字符串,
    这里按 None 处理, 让 || 备选正确落到下一项)。"""
    for part in _split_outside(val, ["||"]):
        part = part.strip()
        if not part:
            continue
        try:
            if isinstance(root, (dict, list)) and part.startswith("$"):
                hits = jsonpath_find(root, part)
                r = next((str(v) for v in hits
                          if v is not None and not isinstance(v, (dict, list))), "")
            else:
                r = extract_value(root, part) or ""
        except Exception:
            r = ""
        if r:
            return r
    return ""


def _apply_put(root, rule: str) -> str:
    """规则里的 @put:{...} 求值入库并从规则中剥除; 无 put 原样返回。"""
    body, cleaned = _split_put(rule)
    if body is None:
        return rule
    d = _vars_scope()
    if d is not None:
        for ent in _split_put_entries(body):
            k, _, v = ent.partition(":")
            k = k.strip().strip("\"'")
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            if not k or not v:
                continue
            try:
                d[k] = _eval_put_value(v, root)
            except Exception:
                d[k] = ""
    return cleaned


def _fill_gets(rule: str) -> str:
    """@get:{key} → 源内变量值(无上下文/未存过 → 空串); <js> 脚本内不替换,
    脚本块本身原样保留(re.split 会连标签一起吃掉, 故用 finditer 分段)。"""
    if "@get:{" not in rule:
        return rule
    d = _vars_scope() or {}

    def rep(m):
        return str(d.get(m.group(1).strip(), ""))

    out, pos = [], 0
    for m in _JS_BLOCK.finditer(rule):
        out.append(_GET_RE.sub(rep, rule[pos: m.start()]))
        out.append(m.group(0))
        pos = m.end()
    out.append(_GET_RE.sub(rep, rule[pos:]))
    return "".join(out)


# ======================================================== CSS 选择器子集 ====
# v1.44: @css: 前缀与 CSS 特征规则的翻译层, 产物复用既有步骤执行器(Tag
# find_all + 属性谓词)。支持面 = 语料实测常用子集(2026-11-28 采样 115 源):
#   组合器: 空格(后代) / >(直接子代) / +(紧邻兄弟) / ~(后续兄弟)
#   属性:   [a=b] [a^=b] [a$=b] [a*=b] [a~=b] [a!=b] [a|=b]
#   伪类:   :eq(n) :first :last :not(单选择器) :contains(t) :containsOwn(t)
#           :matches(re) :matchesOwn(re) :nth-child(n) :first-child :last-child
#   逗号多选取并集(保序去重)
# 不支持的伪类(:has 等)与裸属性存在([a] 无 =)一律判不匹配 —— 与旧版
# "整串归空"同效, 绝不出现"从对变错"。tag.a.b 多类链旧版整串当 tag 名归空,
# 现按类交集匹配(从无到有)。

def _looks_css(s: str) -> bool:
    """选择器是否带 CSS 特征(有 = 的属性选择器/伪类函数/组合器/tag+多类链)。"""
    if not s:
        return False
    if re.search(r"\[[^\]]*[\^$*~|!]?=[^\]]*\]", s):
        return True
    if re.search(r"::?[A-Za-z][\w-]*\(", s):
        return True
    if re.search(r"::?(?:first|last|first-child|last-child)\b", s):
        return True
    if re.search(r"[\w\)\]]\s*[>+~]\s*", s):
        return True
    if re.match(r"^[A-Za-z][\w-]*(\.[A-Za-z_][\w-]*){2,}", s):
        return True
    # 空格后代链里有 tag.class 单元(如 "ul.book_list li a")—— 通用链会把
    # "ul.book_list" 当裸 tag 名丢失类过滤(命中全部 ul), CSS 层才是正确语义
    if re.search(r"(?:^|\s)(?!tag\.|class\.|id\.|text\.)[A-Za-z][\w-]*\.[A-Za-z_][\w-]*(?:$|\s|[>+~\[])", s):
        return True
    return False


def _parse_css_unit(s: str):
    """单个复合选择器 → dict(tag, classes, id, attrs, pseudos); 解析不了回 None。
    attrs 项 = (属性名, 运算符, 值), 运算符 "" = 属性存在; pseudos 项 = (名, 参数)。"""
    m = re.match(r"^([A-Za-z*][\w-]*|\*)(?![\w-])", s)
    tag = m.group(1) if m else None
    i = m.end() if m else 0
    classes, attrs, pseudos = [], [], []
    cid = None
    while i < len(s):
        ch = s[i]
        if ch == ".":
            mm = re.match(r"\.([A-Za-z_][\w-]*)", s[i:])
            if not mm:
                return None
            classes.append(mm.group(1))
            i += mm.end()
        elif ch == "#":
            mm = re.match(r"#([\w-]+)", s[i:])
            if not mm:
                return None
            cid = mm.group(1)
            i += mm.end()
        elif ch == "[":
            j = s.find("]", i)
            if j < 0:
                return None
            am = re.match(r"^\s*([\w:-]+)\s*([~^$*|]?=!?)\s*(.*?)\s*$", s[i + 1: j])
            if not am:
                return None
            attrs.append((am.group(1), am.group(2),
                          am.group(3).strip().strip("\"'")))
            i = j + 1
        elif ch == ":":
            mm = re.match(r"::?([A-Za-z][\w-]*)(?:\(([^()]*(?:\([^()]*\))?[^()]*)\))?", s[i:])
            if not mm:
                return None
            pseudos.append((mm.group(1).lower(), (mm.group(2) or "").strip()))
            i += mm.end()
        else:
            return None
    return {"tag": tag, "classes": classes, "id": cid,
            "attrs": attrs, "pseudos": pseudos}


def _split_css_alts(sel: str):
    """逗号多选按顶层逗号拆分(引号/括号/方括号内不拆)。"""
    parts, cur, depth, q = [], "", 0, None
    for ch in sel:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
            cur += ch
            continue
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def _split_css_seq(alt: str):
    """复合选择器 → [(组合器, 单元文本), ...]; 组合器 ∈ {' ', '>', '+', '~'}。"""
    seq, buf, pending = [], "", " "
    depth, q, i = 0, None, 0
    while i < len(alt):
        ch = alt[i]
        if q:
            buf += ch
            if ch == q:
                q = None
            i += 1
            continue
        if ch in "\"'":
            q = ch
            buf += ch
            i += 1
            continue
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth = max(0, depth - 1)
        if depth == 0 and ch in " \t\n>+~":
            if ch in ">+~":
                if buf.strip():
                    seq.append((pending, buf.strip()))
                    buf = ""
                pending = ch
            else:
                # 空格 = 后代组合器: 立即冲刷当前单元; 显式 >+/~ 之后的空格
                # 只结束该单元, 不覆盖组合器语义
                if buf.strip():
                    seq.append((pending if pending in ">+~" else " ", buf.strip()))
                    buf = ""
                pending = " "
            i += 1
            continue
        buf += ch
        i += 1
    if buf.strip():
        seq.append((pending, buf.strip()))
    return seq


def _css_attr_ok(el, name, op, val):
    if not op:
        return el.get(name) is not None
    got = el.get(name)
    if got is None:
        return False
    if isinstance(got, list):
        got = " ".join(got)
    got = str(got)
    if op == "=":
        return got == val
    if op == "!=":
        return got != val
    if op == "^=":
        return bool(val) and got.startswith(val)
    if op == "$=":
        return bool(val) and got.endswith(val)
    if op == "*=":
        return bool(val) and val in got
    if op == "~=":
        return bool(val) and val in got.split()
    if op == "|=":
        return got == val or got.startswith(val + "-")
    return False


def _el_text(el, own=False):
    if own:
        return norm_text("".join(el.find_all(string=True, recursive=False)))
    return norm_text(el.get_text())


def _css_match_el(el, unit):
    """元素是否命中单个复合选择器(:eq/:first/:last 是列表位置过滤, 此处跳过)。"""
    if unit is None:
        return False
    tag = unit["tag"]
    if tag and tag != "*" and (el.name or "").lower() != tag.lower():
        return False
    if unit["id"] and el.get("id") != unit["id"]:
        return False
    cls = el.get("class") or []
    for c in unit["classes"]:
        if c not in cls:
            return False
    for name, op, val in unit["attrs"]:
        if not _css_attr_ok(el, name, op, val):
            return False
    for pname, arg in unit["pseudos"]:
        if pname in ("eq", "first", "last"):
            continue
        if pname == "not":
            inner = _parse_css_unit(arg)
            if inner is not None and _css_match_el(el, inner):
                return False
            continue
        if pname == "contains":
            if arg not in _el_text(el):
                return False
            continue
        if pname == "containsown":
            if arg not in _el_text(el, own=True):
                return False
            continue
        if pname in ("matches", "matchesown"):
            try:
                if not re.search(arg, _el_text(el, own=(pname == "matchesown"))):
                    return False
            except re.error:
                return False
            continue
        if pname in ("nth-child", "first-child", "last-child"):
            parent = el.parent
            if parent is None:
                return False
            sibs = [c for c in parent.children if isinstance(c, Tag)]
            try:
                pos = sibs.index(el) + 1
            except ValueError:
                return False
            if pname == "nth-child":
                try:
                    if pos != int(arg.strip()):
                        return False
                except (ValueError, TypeError):
                    return False
            elif pname == "first-child":
                if pos != 1:
                    return False
            else:
                if pos != len(sibs):
                    return False
            continue
        return False                        # 未支持伪类 → 判不匹配(保持归空语义)
    return True


def _pos_filter(unit, lst):
    """:eq(n)/:first/:last —— 对"本阶段收集结果"做列表位置过滤(JSoup 口径)。"""
    for pname, arg in unit["pseudos"]:
        if pname == "eq":
            try:
                n = int(arg.strip())
            except (ValueError, TypeError):
                return []
            lst = [lst[n]] if -len(lst) <= n < len(lst) else []
        elif pname == "first":
            lst = lst[:1]
        elif pname == "last":
            lst = lst[-1:]
    return lst


def _css_collect(nodes, unit):
    """后代收集: 对 nodes 的全部后代做单元匹配, 再过列表位置伪类。"""
    out = []
    tname = unit["tag"] if unit["tag"] and unit["tag"] != "*" else True
    for nd in nodes:
        if not isinstance(nd, Tag):
            continue
        for el in nd.find_all(tname):
            if _css_match_el(el, unit):
                out.append(el)
    return _pos_filter(unit, out)


def _css_select(root, sel: str):
    """CSS 子集求值: 逗号多选取并集(保序去重); 组合器 空格/>/+/~。"""
    base = [root] if isinstance(root, Tag) else []
    seen, out = set(), []
    for alt in _split_css_alts(sel):
        cur = base
        for comb, utext in _split_css_seq(alt):
            unit = _parse_css_unit(utext)
            if unit is None:
                cur = []
                break
            if comb == " ":
                cur = _css_collect(cur, unit)
            elif comb == ">":
                nxt = []
                tname = unit["tag"] if unit["tag"] and unit["tag"] != "*" else True
                for nd in cur:
                    if not isinstance(nd, Tag):
                        continue
                    for c in nd.find_all(tname, recursive=False):
                        if _css_match_el(c, unit):
                            nxt.append(c)
                cur = _pos_filter(unit, nxt)
            else:                           # '+' 紧邻兄弟 / '~' 后续兄弟
                nxt = []
                for nd in cur:
                    if not isinstance(nd, Tag):
                        continue
                    sibs = []
                    s = nd.next_sibling
                    while s is not None:
                        if isinstance(s, Tag):
                            sibs.append(s)
                        s = s.next_sibling
                    if comb == "+":
                        if sibs and _css_match_el(sibs[0], unit):
                            nxt.append(sibs[0])
                    else:
                        for s2 in sibs:
                            if _css_match_el(s2, unit):
                                nxt.append(s2)
                cur = _pos_filter(unit, nxt)
            if not cur:
                break
        for el in cur:
            k = id(el)
            if k not in seen:
                seen.add(k)
                out.append(el)
    return out


def _css_extract(root, sel: str, leaf, tail: str, want="str", *, preserve_breaks=False):
    """CSS 子集提取入口。旧式 tag./class./id. 前缀 + 多类链(tag.div.bg-x)先
    转纯 CSS(纯数字下标结尾的 tag.a.1 不在此列, 仍走通用链)。"""
    s = sel.strip()
    m = re.match(r"^(tag|class|id)\.(.+)$", s)
    if m and re.match(r"^[A-Za-z][\w-]*(\.[A-Za-z_][\w-]*)+$", m.group(2)):
        s = {"tag": m.group(2), "class": "." + m.group(2),
             "id": "#" + m.group(2)}[m.group(1)]
    nodes = _css_select(root, s)
    if want == "nodes":
        return [n for n in nodes if isinstance(n, Tag)]
    return apply_replaces(_node_text(nodes, leaf, preserve_breaks), tail)


# ========================================================== 正文 HTML→文本 ==
def fragment_to_text(inner_html: str) -> str:
    """章节 innerHTML → 可读纯文本(保留段落结构)。"""
    soup = parse_dom(inner_html or "")
    lines = []
    BLOCK = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
             "section", "article", "blockquote", "pre", "td", "th", "ul", "ol"}
    SKIP = {"script", "style", "noscript", "iframe", "ins"}

    def walk(node):
        if isinstance(node, NavigableString):
            lines.append(str(node))
            return
        if not isinstance(node, Tag):
            return
        nm = (node.name or "").lower()
        if nm in SKIP:
            return
        if nm == "br":
            lines.append("\n")
            return
        if nm in BLOCK:
            lines.append("\n")
        for c in node.children:
            walk(c)
        if nm in BLOCK:
            lines.append("\n")

    for c in soup.children:
        walk(c)
    text = "".join(lines).replace("\xa0", " ")
    raw = text.split("\n")
    out = []
    for ln in raw:
        ln = ln.strip()
        if not ln:
            if out and out[-1] != "":
                out.append("")
            continue
        out.append(ln)
    joined = "\n".join(out)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()
