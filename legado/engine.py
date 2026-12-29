# -*- coding: utf-8 -*-
"""下载编排:搜索 → 目录 → 并发抓正文。GUI/CLI 共用。"""
import json
import re
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from queue import Empty, SimpleQueue
from urllib.parse import urljoin

from . import rules
from . import jsengine
from . import fetcher
from .fetcher import fetch, DEFAULT_UA
from .normalize import (clean_author, clean_kind, clean_last_chapter,
                        clean_name, dedupe_hits, merge_hits)

BOOK_SOURCE_FILE = "bookSource.json"

# 单章抓取容错 (参照 legado CacheBookShared.onError): 失败/空正文隔 1s 重试至多 3 次。
CHAPTER_RETRIES = 3
CHAPTER_RETRY_DELAY = 1.0

# 目录翻页上限。这不是"网页最多几页"的假设, 而是防死循环的兜底:
# 几千章的书目录常分 20~60 页, 原来的 8 页上限会把后面的章节静默截掉
# (下载出来的书只有前 8 页的章, 没有任何提示)。真正的环由 seen_pages 断掉。
TOC_MAX_PAGES = 400

# ---------------------------------------------------------------- 登录头 ----
# 每源用户登录态(Cookie/自定义 header),key = bookSourceUrl。
# GUI 从 shuyuan/auth_state.json 加载并经 set_auth() 注入;没有 GUI 时为空表,
# 行为与旧版一致(只用书源自带 header)。注入优先级:书源 header 字段 <
# 内嵌请求头(searchUrl/bookUrl 的 ,{json})< 用户登录头(最高,凭据优先)。
_AUTH = {}


def set_auth(auth):
    """GUI 启动/保存登录头时刷新模块级注入表。auth = {bookSourceUrl: {...}}"""
    global _AUTH
    _AUTH = dict(auth or {})


def source_headers(source, extra=None) -> dict:
    """构造该源请求基础头:书源 header 字段 → extra(内嵌请求头)→ 用户登录头。

    用户 Cookie 整体覆盖低层同名字段。UA 缺省回退 DEFAULT_UA,让校验等
    不依赖 session 的裸请求也带现代 UA。
    """
    headers = dict(rules.parse_header(source.get("header")) or {})
    if extra:
        headers.update(extra)
    user = _AUTH.get((source.get("bookSourceUrl") or "").strip()) or {}
    uh = user.get("header")
    if isinstance(uh, dict):
        headers.update(uh)
    if user.get("cookie"):
        headers["Cookie"] = str(user["cookie"])
    if not headers.get("User-Agent"):
        headers["User-Agent"] = DEFAULT_UA
    return headers


def load_sources(path=BOOK_SOURCE_FILE):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return [d for d in data if isinstance(d, dict)]


def source_groups(sources):
    from collections import Counter
    c = Counter((d.get("bookSourceGroup") or "").strip() or "(未分组)" for d in sources)
    return c.most_common()


def critical_js(src) -> str:
    """返回用到的关键规则中是否含 @js/<js>。有则返回说明串,否则 ''。

    v1.7.0:JS 引擎(mini-racer)可用时不再整源跳过 —— 含 JS 的源照常参与
    搜索/下载,脚本失败由规则层归约为空结果;无引擎时行为不变。
    """
    if jsengine.HAS_JS:
        return ""
    fields = [
        ("search", src.get("searchUrl", "")),
        ("header", src.get("header", "")),
        ("ruleSearch", json.dumps(src.get("ruleSearch") or {}, ensure_ascii=False)),
        ("ruleToc", json.dumps(src.get("ruleToc") or {}, ensure_ascii=False)),
        ("ruleContent", json.dumps(src.get("ruleContent") or {}, ensure_ascii=False)),
        ("ruleBookInfo", json.dumps(src.get("ruleBookInfo") or {}, ensure_ascii=False)),
    ]
    for name, text in fields:
        if rules.uses_js_text(str(text)):
            return name
    return ""


def _clamp_timeout(src):
    rt = src.get("respondTime") or 8000
    try:
        rt = int(rt) / 1000.0
    except Exception:
        rt = 8
    return min(max(rt, 4), 12)


def _err_reason(e) -> str:
    """异常 → 失效原因串,与 GUI 校验 _check_one 同口径:
    timeout / connect(连不上、DNS 死)/ http_<状态码>。"""
    if isinstance(e, fetcher.TIMEOUT_EXCS):
        return "timeout"
    code = getattr(getattr(e, "response", None), "status_code", None)
    if code:
        return "http_%d" % code
    return "connect"


# ------------------------------------------------------------ 深度校验 -----
# 深度校验(v1.8.0,GUI 调用):活性探测之后对每个活源追加"试搜 + 分类探测"
# 两步真实业务探测。本节只提供单源探测原语,并发编排与产物落盘在 core.verify / core.artifacts。

_DEEP = {}          # (书源名, bookSourceUrl) -> 试搜判定(ok/no_result/error/no_search)


def set_deep(table):
    """GUI 启动/深度校验完成时刷新模块级深度判定表(搜索过滤联动用)。"""
    global _DEEP
    _DEEP = dict(table or {})


def deep_search_ok(s):
    """该源试搜判定:True=试搜通过;False=试搜未通过(空转/失败,搜索时应跳过);
    None=无深度记录或无法试搜(no_search)—— 调用方不应过滤。

    键与 normalize.source_identity(§5.7 跨文件去重身份)同口径。
    """
    from .normalize import source_identity
    v = _DEEP.get(source_identity(s))
    if v in ("ok", "no_result", "error"):
        return v == "ok"
    return None


def search_one(source, key, timeout=None):
    """单源试搜(深度校验用),复用 search_sources 的单源任务逻辑。

    返回 (hits, err_reason):err_reason 为空串 = 网络存活(命中数看 hits,
    可为 0 = 空转);非空 = 失败原因(timeout/connect/http_XXX),另有
    "no_search"(无 searchUrl / ruleSearch 不合规 / 规则依赖 JS 且无引擎
    —— 无法试搜,不判死)。timeout 缺省按 respondTime 夹取 [4,12]s。
    """
    rs = source.get("ruleSearch") or {}
    if not (source.get("searchUrl") and isinstance(rs, dict) and rs.get("bookList")):
        return [], "no_search"
    if critical_js(source):
        return [], "no_search"
    return _search_task(source, key, timeout)


def _first_explore_url(eu) -> str:
    """exploreUrl 多入口(多行 / 分类::URL / JSON 数组)取第一个入口的 URL。"""
    raw = (eu or "").strip()
    if raw.startswith("["):
        try:
            arr = json.loads(raw)
            for item in arr if isinstance(arr, list) else []:
                if isinstance(item, dict) and (item.get("url") or "").strip():
                    return str(item["url"]).strip()
                if isinstance(item, str) and item.strip():
                    return item.strip()
        except Exception:
            pass
    for ln in raw.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        if "::" in ln:                       # "分类名::URL" 取 URL 段
            ln = ln.split("::", 1)[1].strip()
        if ln:
            return ln
    return raw


def explore_first_page(source, timeout=None):
    """单源分类探测(深度校验用):exploreUrl 第一个入口 → 请求 →
    ruleExplore.bookList 计数。

    返回 (items, err_reason):items 为解析出的节点数(只计数,不清洗);
    err_reason 空串 = 请求成功;"none" = 该源无分类能力(无 exploreUrl 或
    ruleExplore 无 bookList,不判死);其余 = 失败原因(同 _check_one 口径)。
    exploreUrl 缺 {{page}} 等变量按 searchUrl 同款默认值(page=1)展开。
    """
    re_ = source.get("ruleExplore")
    eu = source.get("exploreUrl")
    if not eu or not (isinstance(re_, dict) and re_.get("bookList")):
        return 0, "none"
    first = _first_explore_url(eu)
    if not first:
        return 0, "none"
    try:
        base = (source.get("bookSourceUrl") or "").strip()
        rules.set_page_context(page=1, src_key=source.get("bookSourceName", "?"),
                               base_url=base, src_id=_src_id(source))
        req = rules.parse_request(first, {"key": "", "page": 1, "baseUrl": base})
        if base and not req["url"].lower().startswith(("http://", "https://")):
            req["url"] = urljoin(base, req["url"])
        headers = source_headers(source, req.get("headers"))
        url, text = fetch(source.get("bookSourceName", "?"), req["url"],
                          req["method"], req.get("body", ""), headers,
                          timeout if timeout else _clamp_timeout(source),
                          retry=req.get("retry") or 0,
                          charset=req.get("charset") or "")
        if not text:
            return 0, "empty"
        dom = rules.parse_dom(text)
        rules.set_page_context(base_url=url, page_text=text)
        items = rules.extract_list(dom, re_.get("bookList") or "")
        return len(items), ""
    except Exception as e:
        return 0, _err_reason(e)


def norm_key(key: str) -> str:
    """关键词/字段规范化:全角→半角(NFKC)+ 去空白与标点(密排)。

    搜索词常带粘贴杂质("斗破 苍穹"、书名号、全角标点),站点标题也各有
    写法;判定与变体生成统一用密排形式,消除这类假性不匹配。
    """
    s = unicodedata.normalize("NFKC", key or "").lower()
    return re.sub(r"[\s\W_]+", "", s, flags=re.UNICODE)


# 变体停用词(v1.45.0): 这些词单独作为"段"时没有检索价值, 还会把无关书
# 判成相关(《诡秘之主》精校 → 变体含"精校" → relevant 认为书名带"精校"的
# 无关书也相关)。只过滤"整段等于停用词"的情况, 2 字书名(剑来)不受影响。
_VARIANT_STOPWORDS = frozenset((
    "精校", "精校版", "全本", "完结", "txt", "下载", "小说", "著", "作者",
    "免费", "在线阅读", "全文", "无弹窗", "完整版", "修订版",
))


def make_key_variants(key: str):
    """模糊搜索关键词变体:密排、逐段(≤3)、去尾字、截前段。不含原词、至少 2 字。"""
    key = (key or "").strip()
    if not key:
        return []
    dense = norm_key(key)
    segs = [s for s in (p.strip() for p in
                        re.split(r"[\s,，。、;；/|·]+|[《》\"'“”()（）]", key)) if s]
    out, seen = [], {key, dense} if dense and dense != key else {key}

    def add(s):
        s = (s or "").strip()
        if len(s) >= 2 and s not in seen:
            if s.lower() in _VARIANT_STOPWORDS:
                return                       # 纯修饰词/站务词, 不进变体
            seen.add(s)
            out.append(s)

    if dense and len(dense) >= 2 and dense != key:
        out.append(dense)                       # 密排(去空格/标点/全角)
    for s in segs[:3]:                          # 逐段(兼容"书名 作者"两种粘贴序)
        add(s)
        add(norm_key(s))
    base = norm_key(segs[0]) if segs else dense
    if len(base) >= 4:
        add(base[:-1])                          # 去尾字(如 斗破苍X → 斗破苍)
    if len(base) >= 6:
        add(base[:4])                           # 超长时截前4字
    return out


def _searchable(s) -> bool:
    rs = s.get("ruleSearch") or {}
    if not (s.get("enabled", True)):
        return False
    if not (s.get("searchUrl") and isinstance(rs, dict) and rs.get("bookList")):
        return False
    return not critical_js(s)


def _src_id(s):
    """@get/@put 源内变量的作用域键 ((书源名, 站点URL), 与深度判定表同口径)。"""
    return (s.get("bookSourceName", "?"), s.get("bookSourceUrl", ""))


def _search_task(s, k, timeout=None):
    """单源搜索任务(search_sources 与深度试搜 search_one 共用,口径一致):
    展开 searchUrl → 请求(含 source_headers 登录头注入/JS 引擎)→ 解析
    bookList → 清洗四字段。

    返回 (hits, err):err 为空串 = 网络存活(HTTP 成功且页面非空),与
    search_sources 的 alive 口径一致(命中数可为 0);非空 = 失败原因
    (timeout / connect / http_XXX / empty / parse)。"""
    rs = s.get("ruleSearch") or {}
    try:
        base = (s.get("bookSourceUrl") or "").strip()
        # 页面上下文:searchUrl JS(签名/时间戳等)需要 key/baseUrl
        rules.set_page_context(key=k, page=1, src_key=s.get("bookSourceName", "?"),
                               base_url=base, src_id=_src_id(s))
        req = rules.parse_request(s["searchUrl"], {"key": k, "page": 1, "baseUrl": base})
        if base and not req["url"].lower().startswith(("http://", "https://")):
            req["url"] = urljoin(base, req["url"])
        headers = source_headers(s, req.get("headers"))
        url, text = fetch(s.get("bookSourceName", "?"), req["url"], req["method"],
                          req.get("body", ""), headers,
                          timeout if timeout else _clamp_timeout(s),
                          retry=req.get("retry") or 0,
                          charset=req.get("charset") or "")
        # 搜索页上下文:ruleSearch 内 JS(java.getString 等)可用
        rules.set_page_context(base_url=url, page_text=text)
    except Exception as e:
        return [], _err_reason(e)
    if not text:
        return [], "empty"
    try:
        dom = rules.parse_dom(text)
    except Exception:
        return [], "parse"
    out = []
    try:
        items = rules.extract_list(dom, rs.get("bookList") or "")
        for it in items:
            try:
                name = clean_name(rules.extract_value(it, rs.get("name") or ""))
                if not name:
                    continue
                bu = rules.extract_value(it, rs.get("bookUrl") or "")
                if not bu:
                    continue
                out.append({
                    "source": s,
                    "name": name,
                    "author": clean_author(name, rules.extract_value(it, rs.get("author") or "")),
                    "kind": clean_kind(name, rules.extract_value(it, rs.get("kind") or "")),
                    "book_url": urljoin(url, bu),
                    "last_chapter": clean_last_chapter(name, rules.extract_value(it, rs.get("lastChapter") or "")),
                    "intro": rules.extract_value(it, rs.get("intro") or ""),
                })
            except Exception:
                continue
    except Exception:
        pass
    return out, ""


def search_sources(sources, key, on_progress=None, stop=None, workers=24,
                   on_hit=None, fuzzy=False, enough=None, pause=None):
    """并发搜索。

    - 返回候选列表(同源同URL去重 + 跨源同书合并后)。每个候选为
      dict(source/name/author/book_url/...),并注记 _group_key/_src_count/
      _group_first(同书分组信息,同组行在返回列表中相邻)。
    - on_progress(done, total, msg):每完成一个源回调一次(整批源只预筛一次)。
    - on_hit(hit):每命中一条即时回调(供 GUI 增量上屏)。
      【取舍(2026-09-09 定案)】即时回调的条目**不带**同书分组注记
      (跨源合并需等整轮结果才能算),GUI 过程态用 fallback key 自成一组,
      无害;搜索结束事件里 GUI 必做 merge_hits(dedupe_hits(hits)) 整表
      重建,分组/相邻/排序以最终态为准。换来的是结果逐条即时可见,
      而非整轮结束才一次性上屏。
    - fuzzy=True:直搜无"可接受"命中时,自动用 make_key_variants 生成的
      变体,仅对"本轮网络存活的源"重试,直到有可接受命中或变体耗尽。
      "可接受"由 enough 谓词判定(参照 legado SearchModel 的本地过滤
      范式):enough=None 时任一命中即可(旧口径);传入相关判定(如
      「只看相关结果」)时,站点无视搜索词回热门书充数也会触发兜底重试。
    """
    if stop is None:
        stop = threading.Event()
    usable = [s for s in sources if _searchable(s)]
    all_hits = []

    def good_enough(hs):
        return any(enough(h) for h in hs) if enough else bool(hs)

    def ready():
        while pause is not None and pause.is_set() and not stop.is_set():
            stop.wait(0.05)
        return not stop.is_set()

    def run_round(cands, k, label):
        total = len(cands)
        done = 0
        round_hits, round_alive = [], []

        def one(s):
            if not ready():
                return s, [], False
            # 单源任务抽至 _search_task(深度校验 search_one 复用同一份逻辑)
            hs, err = _search_task(s, k)
            return s, hs, not err          # err 空 = 网络存活(旧 alive 口径)

        # 暂停时只缓存已发出请求的回复；停止时不等待在途请求的网络超时。
        remaining = iter(cands)
        completed = SimpleQueue()
        limit = max(2, workers)
        ex = ThreadPoolExecutor(max_workers=limit)
        futs = {}
        try:
            while done < total and ready():
                while len(futs) < limit and ready():
                    src = next(remaining, None)
                    if src is None:
                        break
                    future = ex.submit(one, src)
                    futs[future] = src
                    future.add_done_callback(completed.put)
                try:
                    fut = completed.get(timeout=0.05)
                except Empty:
                    continue
                if not ready():
                    break
                done += 1
                s = futs.pop(fut)
                try:
                    _, hs, ok = fut.result()
                except Exception:
                    _, hs, ok = s, [], False
                if ok:
                    round_alive.append(s)
                round_hits.extend(hs)
                if on_hit:
                    for h in hs:
                        if not ready():
                            break
                        try:
                            on_hit(h)
                        except Exception:
                            pass
                if on_progress and ready():
                    try:
                        on_progress(done, total, "%s%s ×%d" % (label, s.get("bookSourceName", "?"), len(hs)))
                    except Exception:
                        pass
        finally:
            ex.shutdown(wait=not stop.is_set(), cancel_futures=True)
        return round_hits, round_alive

    alive = list(usable)
    all_hits, alive = run_round(alive, key, "")
    # 模糊兜底:直搜无可接受命中 → 变体重试(仅对本轮存活源,每变体至多一轮;
    # 变体命中累加而非覆盖,直搜结果仍有价值)
    if fuzzy and not good_enough(all_hits) and alive and not stop.is_set():
        for v in make_key_variants(key):
            if not ready():
                break
            if on_progress:
                try:
                    on_progress(0, 0, "直搜无果 → 模糊变体「%s」重试 %d 源" % (v, len(alive)))
                except Exception:
                    pass
            vhits, alive = run_round(alive, v, "[模糊]")
            all_hits += vhits
            if good_enough(vhits):
                break
    # 去重(同源同 URL) + 跨源同书合并(注记 _group_key/_src_count/_group_first)
    return merge_hits(dedupe_hits(all_hits))


def fetch_book_info(source, book_url, timeout=None):
    """按 ruleBookInfo 抓书籍详情页,返回清洗后的元数据 dict(name/author/
    kind/last_chapter/intro,仅含非空项);失败或规则含 JS 时返回 {}。

    用途(P1 元数据补全):搜索列表的字段清洗只能"救"错列文本,
    详情页按语义标签抽取的值更干净,下载前用它覆盖搜索列表脏值。
    """
    rbi = source.get("ruleBookInfo") or {}
    if not isinstance(rbi, dict) or not rbi:
        return {}
    # 规则含 JS:无引擎时跳过(旧行为);有引擎时交给 JS 引擎跑
    if rules.uses_js_text(json.dumps(rbi, ensure_ascii=False)) and not jsengine.HAS_JS:
        return {}
    try:
        req = rules.parse_request(book_url, {})
        headers = source_headers(source, req.get("headers"))
        url, text = fetch(source.get("bookSourceName", "?"), req["url"],
                          req["method"], req.get("body", ""), headers,
                          timeout if timeout else _clamp_timeout(source),
                          retry=req.get("retry") or 0,
                          charset=req.get("charset") or "")
        if not text:
            return {}
        dom = rules.parse_dom(text)
        rules.set_page_context(base_url=url, page_text=text, src_id=_src_id(source))
        out = {}
        for field, key in (("name", "name"), ("author", "author"),
                           ("kind", "kind"), ("lastChapter", "last_chapter"),
                           ("intro", "intro")):
            rule = rbi.get(field)
            if not rule:
                continue
            try:
                raw = (rules.extract_value(dom, rule) or "").strip()
            except Exception:
                raw = ""
            if not raw:
                continue
            if key == "name":
                v = clean_name(raw)
            elif key == "author":
                v = clean_author(out.get("name", ""), raw)
            elif key == "kind":
                v = clean_kind(out.get("name", ""), raw)
            elif key == "last_chapter":
                v = clean_last_chapter(out.get("name", ""), raw)
            else:
                v = raw
            if v:
                out[key] = v
        return out
    except Exception:
        return {}


def _resolve_toc_url(source, book_url, timeout=None):
    """部分源需在书籍页找目录链接。默认书页即目录页。"""
    toc_rule = (source.get("ruleToc") or {}).get("tocUrl")
    if not toc_rule:
        toc_rule = (source.get("ruleBookInfo") or {}).get("tocUrl")
    if not toc_rule:
        return book_url
    try:
        req = rules.parse_request(book_url, {})
        headers = source_headers(source, req.get("headers"))
        url, text = fetch(source.get("bookSourceName", "?"), req["url"], req["method"],
                          req.get("body", ""), headers,
                          timeout if timeout else _clamp_timeout(source),
                          retry=req.get("retry") or 0,
                          charset=req.get("charset") or "")
        dom = rules.parse_dom(text)
        rules.set_page_context(base_url=url, page_text=text, src_id=_src_id(source))
        href = rules.extract_value(dom, toc_rule)
        if href:
            return urljoin(url, href)
    except Exception:
        pass
    return book_url


def fetch_toc(source, book_url, on_progress=None, stop=None, timeout=None, deadline=None):
    """抓目录,返回章节列表 [(name, url), ...]。分页(option 类)一并并入。

    timeout: 单次请求超时秒数(缺省按书源 respondTime 夹取 [4,12])。
    deadline: time.time() 时间戳,超过后停止翻页(探测阶段用来限制总耗时)。
    """
    rc = source.get("ruleContent") or {}
    if (isinstance(rc, dict)
            and rules.uses_js_text(json.dumps(rc, ensure_ascii=False))
            and not jsengine.HAS_JS):
        raise RuntimeError("该源正文规则依赖 JS,且 JS 引擎不可用")
    toc_url = _resolve_toc_url(source, book_url, timeout)
    rt = source.get("ruleToc") or {}
    if not isinstance(rt, dict) or not rt.get("chapterList"):
        raise RuntimeError("缺少 ruleToc.chapterList")
    chapters = []
    seen = set()
    seen_pages = {toc_url}           # 翻页去重: nextTocUrl 环直接断掉 (参照 legado BookChapterList)
    cur = toc_url
    guard = 0
    headers = source_headers(source)
    rules.set_page_context(src_key=source.get("bookSourceName", "?"),
                           src_id=_src_id(source))
    while cur and guard < TOC_MAX_PAGES:
        guard += 1
        if deadline is not None and time.time() > deadline and guard > 1:
            break                     # 探测限时:已有首页结果,不再翻页
        try:
            req = rules.parse_request(cur, {})
            hd = dict(headers or {})
            if req.get("headers"):
                hd.update(req["headers"])
            url, text = fetch(source.get("bookSourceName", "?"), req["url"], req["method"],
                              req.get("body", ""), hd,
                              timeout if timeout else _clamp_timeout(source),
                              retry=req.get("retry") or 0,
                              charset=req.get("charset") or "")
        except Exception as e:
            if guard == 1:
                raise RuntimeError("目录页抓取失败: %s" % e)
            break
        dom = rules.parse_dom(text)
        rules.set_page_context(base_url=url, page_text=text)
        nodes = rules.extract_list(dom, rt.get("chapterList") or "")
        added = 0
        for n in nodes:
            try:
                nm = rules.extract_value(n, rt.get("chapterName") or "text")
                cu = rules.extract_value(n, rt.get("chapterUrl") or "href")
                if not nm or not cu:
                    continue
                cu = urljoin(url, cu)
                if cu in seen:
                    continue
                seen.add(cu)
                chapters.append((nm, cu))
                added += 1
            except Exception:
                continue
        if on_progress:
            on_progress(len(chapters), 0, "")
        nxt = (rt.get("nextTocUrl") or "").strip()
        if not nxt:
            break
        try:
            nxt_url = rules.extract_value(dom, nxt)
        except Exception:
            nxt_url = ""
        if not nxt_url:
            break
        nxt_page = urljoin(url, nxt_url)
        if nxt_page == cur or nxt_page in seen_pages:
            break
        seen_pages.add(nxt_page)
        cur = nxt_page
        if stop is not None and stop.is_set():
            break
    else:
        # 翻页到上限还没走完: 宁可报错也不能交出一份缺章的书(此前干脆静默
        # 截断, 下载/校验都以为目录就是这些章)。
        if cur:
            raise RuntimeError("目录翻页超过 %d 页仍未结束(已抓 %d 章), "
                               "疑似分页规则异常, 请换源" % (TOC_MAX_PAGES,
                                                          len(chapters)))
    return chapters


def _fetch_chapter(source, url, base, headers, stop=None):
    req = rules.parse_request(url, {})
    hd = dict(headers or {})
    if req.get("headers"):
        hd.update(req["headers"])
    page_url, text = fetch(source.get("bookSourceName", "?"), req["url"], req["method"],
                           req.get("body", ""), hd, _clamp_timeout(source),
                           retry=req.get("retry") or 0,
                           charset=req.get("charset") or "", stop=stop)
    dom = rules.parse_dom(text)
    rules.set_page_context(base_url=page_url, page_text=text,
                           src_key=source.get("bookSourceName", "?"),
                           src_id=_src_id(source))
    parts = []
    # 多页正文
    rc = source.get("ruleContent") or {}
    if isinstance(rc, str):
        content_rule = rc
        next_rule, replace_rules = "", []
    else:
        content_rule = (rc.get("content") or "")
        next_rule = (rc.get("nextContentUrl") or "")
        replace_rules = rc.get("replaceRegex") or ""
    if not content_rule:
        raise RuntimeError("无正文规则")
    guard = 0
    cur_dom = dom
    cur_page = page_url
    seen_pages = {page_url}          # 翻页去重: A↔B 互指的环直接断掉 (参照 legado BookChapterList)
    while guard < 20:
        guard += 1
        raw = rules.extract_value(cur_dom, content_rule, preserve_breaks=True)
        if not raw:
            if guard == 1:
                raise RuntimeError("正文规则未匹配到内容")
            break
        if "<" in raw and ">" in raw:
            raw = rules.fragment_to_text(raw)
        parts.append(raw.strip())
        if not next_rule or guard >= 20:
            break
        try:
            nx = rules.extract_value(cur_dom, next_rule)
        except Exception:
            nx = ""
        if not nx:
            break
        nurl = urljoin(cur_page, nx)
        if nurl == cur_page or nurl in seen_pages:
            break
        seen_pages.add(nurl)
        cur_page, text = fetch(source.get("bookSourceName", "?"), nurl, "GET",
                               "", hd, _clamp_timeout(source), stop=stop)
        cur_dom = rules.parse_dom(text)
        rules.set_page_context(base_url=cur_page, page_text=text)
    body = "\n".join(p for p in parts if p)
    # replaceRegex(可能多行多条)
    if replace_rules:
        if isinstance(replace_rules, list):
            rules_list = replace_rules
        else:
            rules_list = [ln for ln in str(replace_rules).splitlines() if ln.strip()]
        for rr in rules_list:
            body = rules.apply_replaces(body, str(rr).strip())
    return body


def load_book(hit, on_progress=None, stop=None, workers=8, toc=None, gate=None):
    """下载整本书。on_progress(done, total, chapter_name)。返回 dict(title/author/chapters)。

    toc:已抓好的目录 [(name, url)]。传入则可跳过目录抓取(探测书源时用)。
    gate:可选暂停门闸 —— 返回 True 时每章开抓前原地等待(配合 stop 可退出)。
    单章失败隔 1s 重试至多 CHAPTER_RETRIES 次(空正文也算失败) —— 参照 legado
    CacheBookShared.onError 的"失败重新入队"模式; 抖动章节能救回, 封死源 3 次后放弃。

    stop 置位时**不抛异常**: 返回已抓到的部分结果, 并带 "stopped": True。
    两种停法(用户取消整批 / 这一本超时)语义不同, 由调用方看自己的 stop 区分:
    抛异常的话两边都只能看到"已取消", 超时被误报成用户取消, 已抓的章节也
    跟着丢了(v1.44.4)。
    """
    if stop is None:
        stop = threading.Event()
    source = hit["source"]
    title = hit["name"]
    if toc is None:
        toc = fetch_toc(source, hit["book_url"], on_progress=None, stop=stop)
    total = len(toc)
    if total == 0:
        raise RuntimeError("目录为空(可能需登录或被封)")
    chapters = [None] * total
    headers = source_headers(source)
    base = hit["book_url"]

    def one(i):
        nm, cu = toc[i]
        while gate is not None and gate() and not stop.is_set():
            time.sleep(0.2)
        err = ""
        for attempt in range(CHAPTER_RETRIES):
            if stop.is_set():
                break
            try:
                body = _fetch_chapter(source, cu, base, headers, stop=stop)
                if not body.strip():
                    raise RuntimeError("正文为空")
                return i, nm, body, None
            except Exception as e:
                err = str(e)
                if attempt < CHAPTER_RETRIES - 1:
                    stop.wait(CHAPTER_RETRY_DELAY)   # 可被取消打断
        return i, nm, "", err

    done = 0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = [ex.submit(one, i) for i in range(total)]
        for fut in as_completed(futs):
            i, nm, body, err = fut.result()
            chapters[i] = {"name": nm, "text": body, "error": err}
            done += 1
            if on_progress:
                try:
                    on_progress(done, total, nm)
                except Exception:
                    pass
            if stop.is_set():
                for f2 in futs:
                    f2.cancel()
                break
    ok = sum(1 for c in chapters if c and c["text"] and not c["error"])
    return {"title": title, "author": hit.get("author", ""),
            "kind": hit.get("kind", ""), "source": source.get("bookSourceName", "?"),
            "book_url": hit["book_url"], "chapters": [c for c in chapters if c],
            "total": total, "ok": ok, "stopped": stop.is_set()}
