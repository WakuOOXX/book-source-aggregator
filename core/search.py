# -*- coding: utf-8 -*-
"""core.search —— 搜索编排与相关性判定(自 app.py 剥离,零 tkinter)。

emit 接收**单个 (kind, payload) 元组**;keep 谓词(「只看相关结果」过滤)
原属 UI 的 hit 事件分支,现上移至此 —— UI 只渲染,不再做业务过滤。
"""
import difflib

from legado import engine

from core.config import SEARCH_WORKERS


# --------------------------------------------------------- 相关性判定 -------
def rel_terms(key):
    """相关性判定词:关键词 + 其模糊变体(变体重试产生的结果也算相关)。

    判定词统一过 norm_key(全角→半角、去空白标点,密排),与 relevant 的
    字段侧规范化配套 —— 消除"《斗破苍穹》/斗破 苍穹/全角标题"式假性不匹配。
    """
    k = (key or "").strip()
    if not k:
        return []
    terms = [k] + engine.make_key_variants(k)
    return [t for t in (engine.norm_key(t) for t in terms) if len(t) >= 2]


def _norm_text(text):
    """字段侧规范化,与 engine.norm_key 同口径。"""
    return engine.norm_key(text or "")


def relevant(h, key, domain="自动"):
    """只看相关结果:按域(自动/书名/作者/分类)判定是否保留。

    自动:书名/作者/分类/简介至少一处命中(现有行为)。
    书名/作者/分类:仅该域命中关键词或其变体时保留。
    匹配前双方都做 norm_key 规范化(正确性修复,不受「模糊搜索」开关控制)。
    很多小站无视搜索词、返回热门书充数,本地不过滤就会混进无关结果。
    """
    terms = rel_terms(key)
    if not terms:
        return True
    if domain == "书名":
        name = _norm_text(h.get("name"))
        return any(t in name for t in terms)
    elif domain == "作者":
        author = _norm_text(h.get("author"))
        return any(t in author for t in terms)
    elif domain == "分类":
        kind = _norm_text(h.get("kind"))
        return any(t in kind for t in terms)
    # 自动:四域任一命中
    text = _norm_text(" ".join((h.get("name") or "", h.get("author") or "",
                                h.get("kind") or "", h.get("intro") or "")))
    return any(t in text for t in terms)


def score_hit(h, key):
    """相关度:书名同名/含词 > 作者含词 > 分类含词 > 简介含词 > 字符相似度。

    匹配口径与 relevant 一致(双方 norm_key 规范化)。
    """
    k = engine.norm_key(key)
    if not k:
        return 0
    name = _norm_text(h.get("name"))
    s = 0
    if k == name:
        s += 100
    elif k in name:
        s += 80
    else:
        for v in rel_terms(key):             # 变体命中书名也给分
            if v != k and v in name:
                s += 60
                break
    if k in _norm_text(h.get("author")):
        s += 40
    if k in _norm_text(h.get("kind")):
        s += 25
    if k in _norm_text(h.get("intro")):
        s += 15
    if s == 0:
        s += difflib.SequenceMatcher(None, k, name).ratio() * 30
    return s


# ------------------------------------------------------------- 搜索编排 ----
def search_run(srcs, key, *, emit, stop, fuzzy=True, workers=None, keep=None,
               progress_cb=None, pause=None):
    """并发搜索并按事件上报。返回引擎全量结果列表。

    - 进度 → ("sprog", "done/total 源 · msg");v1.43 新增可选 progress_cb
      (done, total, msg):server 侧任务计数用,数字源,不影响 wire 格式
      (模糊重试轮次会归零重计,调用方自行处理);
    - 每条命中 → ("hit", h):先按 (book_url, 书源名) 去重(保持引擎去重
      语义:同一URL只入一次),再过 keep 谓词(「只看相关结果」,UI 传入;
      keep=None 不过滤)—— 过滤从 UI 的 hit 事件分支上移至此,UI 只渲染;
      keep 同时作为模糊兜底的 enough 谓词(无相关命中即触发变体重试);
    - 结束 → ("sres", (len(hits), fuzzy, order)):order 为**已上屏命中**
      (去重+keep 过滤后)按 merge_hits 口径(组间按组内最高相关度、同书
      相邻、组内按字段完整度)排好的 [book_url, 书源名] 键序列,UI 收到
      sres 后按键重排结果表 —— 流式上屏保持到达序(实时性),结算时一次
      性重排(打分口径与 CLI 收尾同源,不在前端复刻)。order 异常时为空
      表,UI 保持到达序。
    """
    if workers is None:
        workers = SEARCH_WORKERS
    seen = set()
    emitted = []

    def prog(done, total, msg):
        if progress_cb is not None:
            try:
                progress_cb(done, total, msg)
            except Exception:
                pass
        emit(("sprog", "%d/%d 源 · %s" % (done, total, msg)))

    def onhit(h):
        k = (h.get("book_url"), (h.get("source") or {}).get("bookSourceName"))
        if k in seen:
            return
        seen.add(k)
        if keep is not None and not keep(h):
            return
        emitted.append(h)
        emit(("hit", h))

    try:
        hits = engine.search_sources(srcs, key, on_progress=prog, stop=stop,
                                     workers=workers, on_hit=onhit, fuzzy=fuzzy,
                                     enough=keep, pause=pause)
    except Exception as e:
        emit(("log", "搜索异常: %s" % e))
        hits = []
    order = [] if stop is not None and stop.is_set() else _final_order(emitted)
    emit(("sres", (len(hits), fuzzy, order)))
    return hits


def _final_order(emitted):
    """已上屏命中 → merge_hits 口径的排序键序列(异常退化为空表=到达序)。"""
    try:
        from legado.normalize import merge_hits, dedupe_hits
        ordered = merge_hits(dedupe_hits(list(emitted)))
        return [[(h.get("book_url") or ""),
                 ((h.get("source") or {}).get("bookSourceName") or "")]
                for h in ordered]
    except Exception:
        return []
