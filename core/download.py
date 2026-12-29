# -*- coding: utf-8 -*-
"""core.download —— 正文下载/导出编排(自 app.py 剥离,零 tkinter)。

dldone/dlcancel 的结构化汇总(成功/失败清单)由本模块 emit,UI 只负责
弹窗展示与标红;messagebox 等交互留在 UI 层。
emit 接收**单个 (kind, payload) 元组**。
"""
import threading
import time
import traceback
from pathlib import Path

from legado import engine, export
from legado import throttle as _throttle

from core import config as _config
from core.config import DOWNLOAD_WORKERS


class _ComboStop:
    """把两个 threading.Event 合成一个 stop 接口(stop 只需 .is_set/.wait)。

    正文阶段要同时响应"用户取消(整批)"和"单本超时(只这一本)", 但
    engine.load_book 只接受一个 stop 对象 —— 用组合对象桥接, 避免为了
    超时去改整批的 stop(那会连后面的书一起取消)。
    """

    __slots__ = ("_a", "_b")

    def __init__(self, a, b):
        self._a, self._b = a, b

    def is_set(self):
        return bool(self._a and self._a.is_set()) or bool(self._b and self._b.is_set())

    def wait(self, timeout=None):
        end = time.time() + timeout if timeout else None
        while not self.is_set():
            left = 0.05 if end is None else max(0, end - time.time())
            if end is not None and left <= 0:
                return False
            time.sleep(min(0.05, left) if end else 0.05)
        return True


# ------------------------------------------------------- 每域并行本数闸 ---
class BookHostGate:
    """同域"同时在下的书数"闸(v1.45.0)。

    四层并发的最外层: 任务槽(server.MAX_DL_TASKS)管同时跑几个下载任务,
    本闸管**同一站点**同时有几本书在抓, DOWNLOAD_WORKERS 管单本内部章节
    并发, throttle.max_concurrent 管单个 HTTP 请求。

    站点的反爬最在意"整本书连续抓", 所以按书限流比按请求限流更有效。
    上限是"允许"不是"强制": 只提交 1 本时本闸不会凭空多开。

    limit<=0 = 不限。release 必须成对调用(try/finally), 否则名额永久泄漏。
    """

    __slots__ = ("_limit", "_lock", "_cond", "_inflight")

    def __init__(self, limit=None):
        self._limit = int(_config.PER_DOMAIN_BOOKS if limit is None else limit)
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._inflight = {}                # host -> 正在下载的本数

    def acquire(self, host, stop=None):
        """占一个该域的名额; 不限/无域名直接返回 True。被 stop 打断返回 False。"""
        h = (host or "").strip().lower()
        if not h or self._limit <= 0:
            return True
        with self._cond:
            while self._inflight.get(h, 0) >= self._limit:
                if stop is not None and stop.is_set():
                    return False
                self._cond.wait(0.2)       # 有界等待: stop 也能及时生效
            self._inflight[h] = self._inflight.get(h, 0) + 1
            return True

    def release(self, host):
        h = (host or "").strip().lower()
        if not h or self._limit <= 0:
            return
        with self._cond:
            n = self._inflight.get(h, 0) - 1
            if n > 0:
                self._inflight[h] = n
            else:
                self._inflight.pop(h, None)
            self._cond.notify_all()

    def inflight(self, host):
        with self._lock:
            return self._inflight.get((host or "").strip().lower(), 0)


# 模块级默认闸(server 与 cli 共用同一份, 所以跨任务也生效)。
_DEFAULT_GATE = None
_GATE_LOCK = threading.Lock()


def default_gate():
    """进程级共享的每域本数闸(首用时按 config.PER_DOMAIN_BOOKS 建)。"""
    global _DEFAULT_GATE
    with _GATE_LOCK:
        if _DEFAULT_GATE is None:
            _DEFAULT_GATE = BookHostGate()
        return _DEFAULT_GATE


def set_per_domain_books(n):
    """运行时调整每域本数上限(测试/配置用)。"""
    global _DEFAULT_GATE
    with _GATE_LOCK:
        _DEFAULT_GATE = BookHostGate(n)
        return _DEFAULT_GATE


# ------------------------------------------------------------- 单本导出 ----
def export_one(book, out, fmt, batch, emit=None):
    """按选定格式导出。batch=True 时同名不同源自动加书源后缀,避免覆盖。

    fmt 只有 "txt" / "epub" 两种(v1.45.0 删除 auto):
    调用方(server/cli)负责把非法值归一到 "txt","auto" 不再被接受。
    """
    fmt = "epub" if str(fmt or "").lower() == "epub" else "txt"

    def _do(ext):
        suffix = ""
        if batch and (Path(out) / ("%s.%s" % (export.safe_name(book["title"]),
                                              ext))).exists():
            suffix = "_" + export.safe_name(book.get("source", ""))
        fn = export.export_txt if ext == "txt" else export.export_epub
        return fn(book, out, suffix)

    return _do(fmt)


def try_one(h, prog, out, fmt, batch, *, emit, stop, workers=None, gate=None,
            book_deadline=None):
    """探测并下载一本书。返回 (book, path) 或抛异常。被封源直接抛 RuntimeError。

    探测(目录)阶段限时:单请求 6s、总 15s——半死源快速失败,
    "下载单一"模式能尽快换下一个候选,不会长时间停在探测上。

    book_deadline:正文阶段整本时限(秒,缺省 _config.BOOK_DEADLINE)。
    原来正文抓取没有任何总时限, 极慢源会一章一章地把整本上千章拖下去,
    实测某源卡在正文阶段十余分钟不动, 后面的候选源全部排不上队。
    超时用独立 Event + 旁路线程实现, 不污染调用方的 stop(那会取消整批)。
    gate:暂停门闸(engine.load_book 每章开抓前等待)。
    """
    srcname = h["source"].get("bookSourceName", "?")
    # 每域并行本数闸(v1.45.0): 同一站点同时在抓的书不超过 PER_DOMAIN_BOOKS。
    # 名额在**整个函数**范围内持有(含目录探测 + 正文), 因为站点压力来自
    # 整本书的连续请求。stop 打断时直接抛"已取消", 不占名额。
    _host = _throttle.host_of(h.get("book_url") or "")
    _gate = default_gate()
    if not _gate.acquire(_host, stop=stop):
        raise RuntimeError("已取消")
    try:
        return _try_one_locked(h, prog, out, fmt, batch, emit=emit, stop=stop,
                               workers=workers, gate=gate,
                               book_deadline=book_deadline)
    finally:
        _gate.release(_host)


def _try_one_locked(h, prog, out, fmt, batch, *, emit, stop, workers=None,
                    gate=None, book_deadline=None):
    """try_one 的主体(每域名额已持有)。真正的探测 + 抓取 + 导出。"""
    def wait_for_resume():
        while gate and gate() and not stop.is_set():
            stop.wait(0.1)
        if stop.is_set():
            raise RuntimeError("已取消")

    wait_for_resume()
    srcname = h["source"].get("bookSourceName", "?")
    # P1 元数据补全:详情页按语义标签抽取,比搜索列表干净;失败回退搜索值。
    # 只影响导出文件的书名/作者/分类/最新章节,不影响该行选中(键=源+URL)。
    try:
        info = engine.fetch_book_info(h["source"], h["book_url"], timeout=6)
    except Exception:
        info = {}
    if info:
        for k in ("name", "author", "kind", "last_chapter"):
            if info.get(k):
                h[k] = info[k]
        emit(("log", "↻ 元数据已按详情页修正: [%s]《%s》" % (srcname, h["name"])))
    wait_for_resume()
    toc = engine.fetch_toc(h["source"], h["book_url"], stop=stop,
                           timeout=6, deadline=time.time() + 15)
    wait_for_resume()
    if not toc:
        raise RuntimeError("目录为空(书源被封或需登录)")
    # 正文阶段整本限时: 到点置位 book_stop, load_book 每章检查后会提前收尾。
    limit = _config.BOOK_DEADLINE if book_deadline is None else book_deadline
    book_stop = threading.Event()
    timed_out = {"hit": False}

    if limit and limit > 0:
        def _watch():
            # 等待用户继续时不计入单本超时，避免恢复后只能拿到半本。
            remaining = float(limit)
            while remaining > 0:
                started = time.monotonic()
                if book_stop.wait(min(0.2, remaining)):
                    return
                if not gate or not gate():
                    remaining -= time.monotonic() - started
            timed_out["hit"] = True
            book_stop.set()

        threading.Thread(target=_watch, daemon=True).start()
        effective_stop = _ComboStop(stop, book_stop)
    else:
        effective_stop = stop           # 时限关闭时直接用调用方的 stop

    try:
        book = engine.load_book(h, toc=toc, on_progress=prog,
                                stop=effective_stop,
                                workers=workers or DOWNLOAD_WORKERS, gate=gate)
    finally:
        book_stop.set()                 # 通知 watcher 退出
    wait_for_resume()
    # book["stopped"] 也可能是这一本被时限中止(load_book 不再抛异常, 只置标志)。
    stopped = bool(book.get("stopped")) or timed_out["hit"]
    if stopped and book["ok"] == 0:
        raise RuntimeError("正文下载超时(%ds), 0 章抓取成功" % int(limit or 0))
    if book["ok"] == 0:
        raise RuntimeError("正文 0/%d 章成功(书源被封)" % book["total"])
    path = export_one(book, out, fmt, batch, emit=emit)
    if stopped:
        # 超时但已抓到部分: 照样导出(用户的章节能用一章是一章), 再报失败原因,
        # 让调用方把它计为"部分成功", 不至于白跑一趟。
        emit(("log", "《%s》 超时收尾 %d/%d 章 · 源[%s] → %s"
              % (book["title"], book["ok"], book["total"], srcname, path)))
        raise RuntimeError("正文下载超时(%ds),已导出 %d/%d 章 → %s"
                           % (int(limit), book["ok"], book["total"], path))
    emit(("log", "《%s》 %d/%d 章 · 源[%s] → %s" %
          (book["title"], book["ok"], book["total"], srcname, path)))
    return book, path


# ------------------------------------------------------------- 下载主循环 ---
def download_run(hits, out, mode, fmt, *, emit, stop, hit_idx=None,
                 workers=None, gate=None, book_index=None, book_count=None,
                 on_result=None):
    """逐本下载循环(前台编排入口,工作线程中调用)。

    hit_idx:hits 各元素在 UI self.hits 中的真实下标(用于标红失败行)。
    workers:章节抓取并发(None = core.config.DOWNLOAD_WORKERS 默认)。
    gate:暂停门闸(返回 True = 暂停中, 每章开抓前等待)。

    v1.45.0 "每本一个任务"形态:传入 book_index/book_count 时只下这一本,
    事件的书籍序号用调用方给的全局序号, 且**不发** dldone/dlcancel ——
    整批结果由 server 的批次协调器统一收口(否则 N 个任务会发 N 次终态)。

    on_result(ok, book, path, name, srcname, err):每本的结果回调(可选),
    供协调器记账; 正常逐本循环形态下不需要。

    异常可见性:经 log+dlerr 事件上报后 **re-raise** —— 调用方(server 任务
    注册表/cli 工作线程)依赖异常把任务标成失败, 吞掉会让任务"假完成"。
    """
    single_book = book_index is not None and book_count is not None
    try:
        _download_inner(hits, out, mode, fmt, emit=emit, stop=stop,
                        hit_idx=hit_idx, workers=workers, gate=gate,
                        book_index=book_index, book_count=book_count,
                        on_result=on_result,
                        emit_final=not single_book)
    except Exception:
        emit(("log", "[失败] 下载线程异常: %s" % traceback.format_exc()[-500:]))
        emit(("dlerr", "下载线程异常,已终止: %s" % traceback.format_exc()[-200:]))
        raise


def _download_inner(hits, out, mode, fmt, *, emit, stop, hit_idx=None,
                    workers=None, gate=None, book_index=None, book_count=None,
                    on_result=None, emit_final=True):
    n = len(hits) if book_count is None else int(book_count)
    base_index = 0 if book_index is None else int(book_index)
    hit_idx = hit_idx or list(range(n))

    def prog(done, total, msg):
        emit(("dlprog", (done, total, msg)))

    ok_list, fail_list = [], []
    for bi, h in enumerate(hits):
        if stop.is_set():
            break
        srcname = h["source"].get("bookSourceName", "?")
        display_i = base_index + bi
        emit(("dlbook", (display_i, n, h["name"], srcname,
                         "探测目录(超时 6s,失败自动换源)…")))
        # 限流事件桥: 本书所属域触发限流 → dlcool(前端"进程页"冷却状态)。
        host = _throttle.host_of(h.get("book_url") or "")

        def _on_throttle(hh, info, _bi=display_i, _n=n):
            if hh and hh == host:
                emit(("dlcool", (_bi, _n, hh, int(info.get("cooldown") or 0),
                                 int(info.get("retry") or 0))))
        _throttle.add_listener(_on_throttle)
        try:
            book, path = try_one(h, prog, out, fmt, batch=(mode == "batch"),
                                 emit=emit, stop=stop, workers=workers,
                                 gate=gate)
        except Exception as e:
            emit(("log", "[失败] 跳过[%s]《%s》: %s" % (srcname, h["name"], e)))
            fail_list.append((hit_idx[bi], h["name"], srcname, str(e)))
            if on_result:
                try:
                    on_result(False, None, None, h["name"], srcname, str(e))
                except Exception:
                    pass
            continue              # 被封/失败 → 单一模式换下一个,合并模式继续下一本
        finally:
            _throttle.remove_listener(_on_throttle)
        ok_list.append((book, path))
        emit(("dlone", (book, path, display_i, n)))
        if on_result:
            try:
                on_result(True, book, path, h["name"], srcname, "")
            except Exception:
                pass
        if mode == "single":
            break                 # 单一模式:只保留第一本成功的,其余丢弃
    if emit_final:
        if stop.is_set():
            emit(("dlcancel", (ok_list, fail_list)))
        else:
            emit(("dldone", (mode, fmt, ok_list, fail_list)))
