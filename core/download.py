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


# ------------------------------------------------------------- 单本导出 ----
def export_one(book, out, fmt, batch, emit=None):
    """按选定格式导出。batch=True 时同名不同源自动加书源后缀,避免覆盖。

    fmt="auto"(书源能力检测):先按 EPUB 导出,失败降级 TXT ——
    load_book 产物是纯内存 book,重试零网络成本;返回 path 的扩展名
    即本书实际落盘的格式。
    """
    def _do(ext):
        suffix = ""
        if batch and (Path(out) / ("%s.%s" % (export.safe_name(book["title"]),
                                              ext))).exists():
            suffix = "_" + export.safe_name(book.get("source", ""))
        fn = export.export_txt if ext == "txt" else export.export_epub
        return fn(book, out, suffix)

    if fmt == "txt":
        return _do("txt")
    if fmt != "auto":
        return _do("epub")
    try:
        return _do("epub")
    except Exception as e:
        if emit:
            emit(("log", "↻ 《%s》EPUB 导出失败(%s),降级 TXT"
                  % (book["title"], e)))
        return _do("txt")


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
    toc = engine.fetch_toc(h["source"], h["book_url"], stop=stop,
                           timeout=6, deadline=time.time() + 15)
    if not toc:
        raise RuntimeError("目录为空(书源被封或需登录)")
    # 正文阶段整本限时: 到点置位 book_stop, load_book 每章检查后会提前收尾。
    limit = _config.BOOK_DEADLINE if book_deadline is None else book_deadline
    book_stop = threading.Event()
    timed_out = {"hit": False}

    if limit and limit > 0:
        def _watch():
            if book_stop.wait(float(limit)):
                return                  # 正文已结束(被主流程置位), 不判超时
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
    if stop.is_set():
        # 用户取消整批: 什么都不产出, 交给调用方按"取消"收尾。
        raise RuntimeError("已取消")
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
                 workers=None, gate=None):
    """逐本下载循环(前台编排入口,工作线程中调用)。

    hit_idx:hits 各元素在 UI self.hits 中的真实下标(用于标红失败行)。
    workers:章节抓取并发(None = core.config.DOWNLOAD_WORKERS 默认)。
    gate:暂停门闸(返回 True = 暂停中, 每章开抓前等待)。
    异常可见性:经 log+dlerr 事件上报后 **re-raise** —— 调用方(server 任务
    注册表/cli 工作线程)依赖异常把任务标成失败, 吞掉会让任务"假完成"。
    """
    try:
        _download_inner(hits, out, mode, fmt, emit=emit, stop=stop,
                        hit_idx=hit_idx, workers=workers, gate=gate)
    except Exception:
        emit(("log", "[失败] 下载线程异常: %s" % traceback.format_exc()[-500:]))
        emit(("dlerr", "下载线程异常,已终止: %s" % traceback.format_exc()[-200:]))
        raise


def _download_inner(hits, out, mode, fmt, *, emit, stop, hit_idx=None,
                    workers=None, gate=None):
    n = len(hits)
    hit_idx = hit_idx or list(range(n))

    def prog(done, total, msg):
        emit(("dlprog", (done, total, msg)))

    ok_list, fail_list = [], []
    for bi, h in enumerate(hits):
        if stop.is_set():
            break
        srcname = h["source"].get("bookSourceName", "?")
        emit(("dlbook", (bi, n, h["name"], srcname,
                         "探测目录(超时 6s,失败自动换源)…")))
        # 限流事件桥: 本书所属域触发限流 → dlcool(前端"进程页"冷却状态)。
        host = _throttle.host_of(h.get("book_url") or "")

        def _on_throttle(hh, info, _bi=bi, _n=n):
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
            continue              # 被封/失败 → 单一模式换下一个,合并模式继续下一本
        finally:
            _throttle.remove_listener(_on_throttle)
        ok_list.append((book, path))
        emit(("dlone", (book, path, bi, n)))
        if mode == "single":
            break                 # 单一模式:只保留第一本成功的,其余丢弃
    if stop.is_set():
        emit(("dlcancel", (ok_list, fail_list)))
    else:
        emit(("dldone", (mode, fmt, ok_list, fail_list)))
