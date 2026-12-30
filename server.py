# -*- coding: utf-8 -*-
"""server.py —— WinUI 3 前端的 Python 后端子进程(JSONL over stdio,零 tkinter)。

结构照抄 cli.py,复用同一套模式:
  _discover_files / _init_engine(_merge_sources) 引擎注入与工作源合并、
  core.search.search_run / core.verify.verify_run / core.download.download_run
  三个 core 编排入口、后台线程 + threading.Event 的停止语义(run_with_cancel)。
差别只有一处:cli.py 把事件 print 到终端,本进程把事件 json.dumps 成一行写
stdout —— 「print 输出」换成「JSONL 输出」。

协议(计划 §3.2 方案 A + §8):
  前端 → stdin:每行一个 {"cmd": ...} JSON 命令;
  后端 → stdout:每行一个 {"type": ...} JSON 对象(ensure_ascii=False, UTF-8,
  flush=True,整行原子写)。

后端 → 前端的消息类型:
  hello  init 的应答(版本 / JS 引擎 / 源统计);
  event  core 的 20 种 kind 原样平移(下载事件额外带 task_id 归属):
         {"type":"event","kind":<kind>,"payload":<payload>};
  ack    命令受理确认与只读查询结果(stop / sources.* / auth.* / config.get),
         带 "cmd" 字段与命令专属数据;
  busy   已有重操作在跑,拒绝新的重操作(带 "cmd");
  error  协议级错误(JSON 解析失败 / 未知命令 / 参数错误 / 编排异常),
         区别于业务 dlerr。

线程模型(与计划 §3.2 一致):主线程只循环读 stdin 以便随时收 stop;
重操作(search / verify / download / auth.fetch)跑在后台线程,同一时刻只允许
一个(busy 字段);stop 置当前线程的 threading.Event。emit 回调带锁整行原子写,
保证并发工作线程的事件不会撕裂 stdout 行。

发射契约关键点:core 工作线程调用 emit((kind, payload)) —— **单个二元组**,
不是 emit(kind, payload) 两个参数。emit 里按下标解包,arity 不符即回协议级
error(Android 线踩过"两参调用"的真 bug,此处固化防线)。

零 tkinter:本文件对 tkinter 零依赖(守卫测试覆盖)。--selftest 自检协议。

唯一两处协议适配(见 _project_book):dlone / dldone 的 book 结构里含全书正文
(engine.load_book 的 "chapters" 字段),整本正文走 JSONL 无意义 —— 仅剔除该
字段,其余字段名与 core 结构逐字同名;章级进度仍由 dlprog 事件承载。
"""
import collections
import http.server
import json
import os
import secrets
import shutil
import sys
import threading
import time
from pathlib import Path

from legado import engine, jsengine
from legado import throttle
from legado.normalize import dedupe_sources

import core
from core import config as _config
from core import mem as core_mem
from core import auth_manager as core_auth
from core import sitespeed as core_sitespeed
from core.artifacts import (collect_groups, filter_by_group, is_verify_artifact,
                            load_auth_state, _url_host, file_fingerprint)
from core.download import download_run
from core.review import (review_run, load_ai_config, save_ai_config,
                         test_ai_config)
from core.search import relevant, search_run
from core.verify import load_deep_tables, verify_run

try:
    from core import cdp_cookie
except Exception:                                  # 无 CDP 依赖时降级(仍给接口)
    cdp_cookie = None

VERSION = "0.1.0-beta.1"

# 重操作(auth.fetch)仍走单槽 busy 语义; v1.43 起 search/verify 也迁入任务
# 注册表(可多会话并发、进进程表、可停止), busy 单槽只兜 auth.fetch。

# 任务并发上限: 下载同时 2 个(章节抓取本身还有每书 DOWNLOAD_WORKERS 线程),
# AI 审校同时 2 个(按量计费, 不放大并发), 搜索同时 3 个(多会话, 384 并发
# 全量书源 ×3, 超出的排队), 书源校验同一时刻 1 个, 登录头批量 1 个。
# v1.45.0: 下载改为"每本一个任务", 任务槽放大到 4 —— 同时可跑 4 本书;
# 真正的站点压力由 core.download.BookHostGate(每域并行本数 2)控制。
MAX_DL_TASKS = 4
MAX_DL_BATCHES = 2
MAX_RV_TASKS = 2
MAX_SEARCH_TASKS = 3
MAX_VERIFY_TASKS = 1
MAX_AUTH_TASKS = 1


# ------------------------------------------------------------ JSONL 输出 -----
def _reconfigure_stdio():
    """UTF-8 输入输出(Windows 控制台/管道默认 cp936,中文事件会乱码/报错)。"""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _project_book(book):
    """dlone/dldone 的 book 去正文:剔除全书 "chapters" 大字段。

    其余字段名与 core 结构逐字同名(不改名);章级细节由 dlprog 事件承载。
    """
    if isinstance(book, dict):
        return {k: v for k, v in book.items() if k != "chapters"}
    return book


def _clamp_workers(v):
    """前端并发档位:None/缺省/非法 → None(core 用各自默认);否则 2~512。"""
    if v is None or v == "":
        return None
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return max(2, min(512, n))


class _DownloadBatch:
    """一批下载任务的协调器(v1.45.0 "每本一个任务")。

    为什么需要它: 拆成 N 个子任务后, 每个子任务都发 dldone/dlcancel 会让
    前端收到 N 次"整批结束"。这里把所有子任务的终态收口, 只在**最后一个**
    子任务收尾时 emit 一次整批结果, 事件契约保持不变。

    记账规则:
      · 成功 → ok_list 追加 (book, path);
      · 失败/取消 → fail_list 追加 (hit_idx, name, srcname, err);
      · 用户整批取消 → 终态发 dlcancel(而不是 dldone)。

    `remap(kind, payload)` 负责把子任务的 dlbook/dlprog/dlone 里的书籍序号
    换成整批的全局序号, 并把子任务的 dldone/dlcancel 吞掉(返回 None)。
    """

    def __init__(self, srv, batch_id, hits, mode, fmt):
        self._srv = srv
        self.batch_id = batch_id
        self.admitted = threading.Event()
        # 给另一个批次预留下载槽位，避免一大批书占满所有工作线程。
        self.slots = threading.Semaphore(MAX_DL_TASKS // MAX_DL_BATCHES)
        self.hits = list(hits)
        self.mode = mode
        self.fmt = fmt
        self.ok_list = []
        self.fail_list = []
        self._lock = threading.Lock()
        self._task_ids = []
        # 子任务线程在 spawn 后立刻就可能跑完, 所以 pending 必须在**拉起线程
        # 之前**一次性预置为总数, 不能每 spawn 一个 +1 —— 否则先跑完的那个
        # 会把 pending 减到 0 并提前发终态(实测只记到 1 本)。
        self._pending = 1 if mode == "single" else len(self.hits)
        self._canceled = False
        self._emitted = False
        self._seen_ok = set()          # 防同一本重复记成功
        self._seen_fail = set()

    # ---------------------------------------------------- 任务登记/收尾 --
    def add_task(self, tid):
        with self._lock:
            self._task_ids.append(tid)

    def task_finished(self):
        """子任务收尾(成功/失败/异常都调)。最后一个负责发整批终态。"""
        with self._lock:
            self._pending -= 1
            if self._pending > 0 or self._emitted:
                return
            self._emitted = True
            canceled = self._canceled
            ok = list(self.ok_list)
            fail = list(self.fail_list)
            mode, fmt = self.mode, self.fmt
        with self._srv._task_lock:
            self._srv._batches.pop(self.batch_id, None)
            self._srv._admit_batches()
        if canceled:
            self._emit(("dlcancel", (ok, fail)))
        else:
            self._emit(("dldone", (mode, fmt, ok, fail)))

    def _emit(self, ev):
        kind, payload = ev
        try:
            self._srv.reply("event",
                            scope=_scope_of(kind) or "download",
                            kind=kind,
                            payload=_project_payload(kind, payload),
                            batch_id=self.batch_id)
        except Exception:
            pass

    # ------------------------------------------------------------ 记账 --
    def record_result(self, bi, ok, book, path, name, srcname, err):
        with self._lock:
            if ok and bi not in self._seen_ok:
                self._seen_ok.add(bi)
                self.ok_list.append((book, path))
            elif not ok and bi not in self._seen_fail:
                self._seen_fail.add(bi)
                self.fail_list.append((bi, name, srcname, err))

    def record_fail(self, bi, h, err):
        name = h.get("name") or "?"
        srcname = ((h.get("source") or {}).get("bookSourceName", "?")
                   if isinstance(h.get("source"), dict) else "?")
        with self._lock:
            if bi in self._seen_ok or bi in self._seen_fail:
                return
            self._seen_fail.add(bi)
            self.fail_list.append((bi, name, srcname, err))

    def mark_canceled(self):
        with self._lock:
            self._canceled = True

    # ---------------------------------------------------------- 事件改写 --
    def remap(self, kind, payload):
        """子任务事件 → 整批口径。返回 None 表示这条事件不该由子任务发。"""
        if kind in ("dldone", "dlcancel"):
            # 万里挑一由内核顺序换源，终态已包含每个尝试过的候选的真实序号。
            if self.mode == "single":
                with self._lock:
                    self.ok_list, self.fail_list = payload[-2:]
                    self._canceled = self._canceled or kind == "dlcancel"
            return None                # 终态由协调器统一发
        if kind == "dlbook" and isinstance(payload, tuple) and len(payload) >= 2:
            # (book_idx, n, name, srcname, msg) → 保留全局序号, n 换成整批本数
            return (payload[0], len(self.hits)) + tuple(payload[2:])
        return payload


def _scope_of(kind):
    """事件 kind → 日志页来源分组(v1.43 日志页筛选用, 非契约 kind 集)。"""
    if kind.startswith("v"):
        return "verify"
    if kind.startswith("ar"):
        return "review"
    if kind.startswith("dl"):
        return "download"
    if kind in ("sprog", "hit", "sres"):
        return "search"
    return None


def _project_payload(kind, payload):
    """事件 payload 的 JSON 投影。除 dlone/dldone 去正文外一律原样。

    返回的字段名与 core 结构逐字同名;payload 本体类型(元组)保持不变,
    json 序列化时元组自然落为数组。
    """
    if kind == "dlone":
        book, path, bi, n = payload
        return (_project_book(book), path, bi, n)
    if kind == "dldone":
        mode, fmt, ok_list, fail_list = payload
        ok2 = [(_project_book(b), p) for b, p in ok_list]
        return (mode, fmt, ok2, fail_list)
    if kind == "hit":
        # 补 blocked 标记:该命中所属源"试搜未通过"(深度判定表有记录且未通过)
        # → 前端红徽标标红。判定表缺失时为 None,不算 blocked。
        h = dict(payload)
        h["blocked"] = engine.deep_search_ok(h.get("source") or {}) is False
        return h
    return payload


# ------------------------------------------------------ 引擎注入 / 工作源 ----
def _sniff_source_kind(path):
    """粗判文件是书源 / RSS 订阅源 / 无效 JSON(v1.44.2)。

    只看第一条对象的字段:
      有 bookSourceUrl 或 bookSourceName → "book"
      有 ruleArticles / sortUrl / sourceUrl → "rss"
      其他 → "invalid"
    用途: sources.add 时拒收订阅源, 避免用户把 RSS 源当书源导入后
    反复困惑"为什么校验 0 源、搜索没它"。
    """
    import json as _json
    try:
        data = _json.loads(Path(path).read_bytes().decode("utf-8-sig"))
    except Exception:
        try:
            data = _json.loads(Path(path).read_bytes().decode("gb18030"))
        except Exception:
            return "invalid"
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not data:
        return "invalid"
    first = data[0]
    if not isinstance(first, dict):
        return "invalid"
    if "bookSourceUrl" in first or "bookSourceName" in first:
        return "book"
    if any(k in first for k in ("ruleArticles", "sortUrl", "sourceUrl")):
        return "rss"
    return "invalid"


def _discover_files(source_dir):
    """书源目录下的原始表清单(剔除校验产物与 auth_state.json)。与 cli.py 同口径。"""
    source_dir = Path(source_dir)
    if not source_dir.exists():
        return []
    return sorted(p for p in source_dir.iterdir()
                  if p.is_file() and p.suffix.lower() == ".json"
                  and not is_verify_artifact(p.name)
                  and p.name not in ("auth_state.json", "ai_config.json"))


def _seed_source(log=None):
    """内置书源播种:数据目录无 bookSource.json 且安装包自带 seed/ 时复制过去。

    覆盖两个场景:① 全新安装(数据目录空)首次就绪;② 清除数据后恢复出厂内置
    书源。种子文件随 exe 打包(installer 把构建机 shuyuan/bookSource.json 放进
    seed/);无种子则静默跳过(仓库开发形态本就有真实 bookSource.json)。
    """
    try:
        if _config.DEFAULT_SOURCE.exists() or not _config.SEED_SOURCE.exists():
            return False
        _config.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(_config.SEED_SOURCE), str(_config.DEFAULT_SOURCE))
        if log:
            log("已播种内置书源: %s" % _config.DEFAULT_SOURCE.name)
        return True
    except Exception as e:
        if log:
            log("[注意] 内置书源播种失败: %s" % e)
        return False


def _init_engine(source_dir, log=None):
    """启动注入:播种内置书源 + 登录头 + 深度判定表(对应 cli._init_engine)。

    set_auth 灌登录头,load_deep_tables 灌深度判定表。log 为消息回调(可省)。
    """
    _config.SOURCE_DIR = Path(source_dir)
    _seed_source(log)
    auth = load_auth_state()
    core.set_auth(auth)
    fns = [p.name for p in _discover_files(_config.SOURCE_DIR)]
    deep = load_deep_tables(fns) if fns else {}
    if log:
        log("书源目录: %s" % _config.SOURCE_DIR)
        log("已注入登录头 %d 条 · 深度判定 %d 条。" % (len(auth), len(deep)))
    return auth, deep


def _merge_sources(source_dir, files=None, log=None, state_file=None):
    """合并工作源(照抄 cli._merge_sources):有 .good.json 用有效表,否则全量表,
    跨文件按 (书源名, 站点 URL) 去重、有效表来源优先。

    files: 只加载这些文件名(服务端=sources 清单;None=目录下全部原始表,
    与 cli.py 语义一致)。
    state_file: sel_state 路径(可选)。传入时校验信任记录 verify_dones[fn]
    的 origin 指纹与当前文件不符 → 视为陈旧,该文件回退全量表(源文件被
    替换后旧校验结果不再冒充有效表)。无记录的文件保持旧行为(兼容旧数据)。
    """
    source_dir = Path(source_dir)
    names = None if files is None else set(files)
    dones = {}
    if state_file:
        try:
            dones = core_mem.load_state(state_file).get("verify_dones") or {}
        except Exception:
            dones = {}
    merged = []
    for p in _discover_files(source_dir):
        if names is not None and p.name not in names:
            continue
        try:
            srcs = engine.load_sources(str(p))
        except Exception as e:
            if log:
                log("[失败] 书源文件读取失败,已跳过: %s(%s)" % (p.name, e))
            continue
        good = p.with_name(p.stem + ".good.json")
        use, use_good = srcs, False
        rec = dones.get(p.name) or {}
        stale = bool(rec.get("origin")) and rec["origin"] != file_fingerprint(p)
        if stale:
            if log:
                log("[注意] %s 的校验结果已过期(源文件已变更), 使用全量表; 重校验后恢复有效表。"
                    % p.name)
        elif good.exists():
            try:
                use = engine.load_sources(str(good))
                use_good = True
            except Exception:
                use = srcs
        for s in use:
            s["_file"] = p.name
            s["_from_good"] = use_good
        if log:
            log("已加载 %s:%s %d 源"
                % (p.name, "有效表" if use_good else "全量", len(use)))
        merged.extend(use)
    srcs, n_dup = dedupe_sources(merged)
    if log:
        log("合并工作源 %d 个(去重 %d)。" % (len(srcs), n_dup))
    return srcs


# ------------------------------------------------------------- 服务主体 ------
class _BridgeHandler(http.server.BaseHTTPRequestHandler):
    """AI 联动桥请求处理:仅 127.0.0.1、Bearer 令牌鉴权。"""

    server_version = "bookdl-bridge/1.43.1"

    def _authorized(self):
        token = getattr(self.server, "token", "")
        return bool(token) and self.headers.get("Authorization", "") == \
            "Bearer " + token

    def _reply(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            return None
        if n <= 0 or n > 262144:
            return None
        try:
            data = json.loads(self.rfile.read(n).decode("utf-8"))
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def do_GET(self):
        srv = self.server.srv
        if not self._authorized():
            self._reply(401, {"error": "unauthorized"})
            return
        if self.path.split("?")[0] == "/health":
            self._reply(200, {"ok": True, "version": VERSION,
                              "pid": os.getpid()})
        elif self.path.split("?")[0] == "/events":
            since = -1
            wait = 0.0
            for part in self.path.split("?")[1:]:
                kv = part.split("=", 1)
                try:
                    if kv[0] == "since":
                        since = int(kv[1])
                    elif kv[0] == "wait":
                        wait = float(kv[1])
                except (IndexError, ValueError):
                    pass
            self._reply(200, srv.bridge_events(since, wait))
        else:
            self._reply(404, {"error": "not found"})

    def do_POST(self):
        srv = self.server.srv
        if not self._authorized():
            self._reply(401, {"error": "unauthorized"})
            return
        if self.path.split("?")[0] == "/tasks":
            with srv._task_lock:
                items = [srv._task_payload(t) for t in
                         sorted(srv._tasks.values(), key=lambda t: -t["id"])]
            self._reply(200, {"items": items})
            return
        if self.path.split("?")[0] == "/cmd":
            body = self._body()
            if body is None or not body.get("cmd"):
                self._reply(400, {"error": "bad request"})
                return
            self._reply(200, {"type": "result",
                              "replies": srv.bridge_dispatch(body)})
            return
        self._reply(404, {"error": "not found"})

    def log_message(self, *args):
        pass    # 静默:不向 stderr 刷访问日志(避免污染诊断输出)


class Server:
    """JSONL 命令服务:handle_line 逐行处理,emit 回调写事件。"""

    def __init__(self, out=None, source_dir=None, state_file=None):
        self.out = out if out is not None else sys.stdout
        self.source_dir = Path(source_dir) if source_dir else _config.SOURCE_DIR
        # state_file=None 时读真实 sel_state.json 恢复 sources 清单;测试传
        # state_file=False 跳过(等价"全选")。
        self._state_file = _config.STATE_FILE if state_file is None else state_file
        self._wlock = threading.Lock()
        self._lock = threading.Lock()
        self.busy = False
        self._busy_cmd = ""
        self._stop = None
        self._thread = None
        self._auth_handle = None            # CDP 抓取浏览器句柄(单站两段式)
        self._auth_mgr = None               # 登录头批量三段式状态机(AuthManager)
        # ---- 任务注册表(v1.42): 下载/校验审查都是任务, 可多个并行 ----
        self._tasks = {}                    # id -> task dict
        self._task_seq = 0
        self._task_lock = threading.Lock()
        # v1.45.0: 下载批次 —— batch_id -> _DownloadBatch(整批终态收口)
        self._batches = {}
        self._batch_seq = 0
        self._dl_sem = threading.Semaphore(MAX_DL_TASKS)
        self._rv_sem = threading.Semaphore(MAX_RV_TASKS)
        self._sr_sem = threading.Semaphore(MAX_SEARCH_TASKS)
        self._vf_sem = threading.Semaphore(MAX_VERIFY_TASKS)
        self._au_sem = threading.Semaphore(MAX_AUTH_TASKS)
        # v1.43 AI 联动桥: 事件环形缓冲(供 GET /events 轮询) + 桥请求线程的
        # 响应收集器(thread-local, 收集期间 reply 只进收集器不写 stdout)。
        self._bridge = None
        self._bridge_info = None
        self._bridge_local = threading.local()
        self._ev_lock = threading.Lock()
        self._ev_cond = threading.Condition(self._ev_lock)
        self._ev_seq = 0
        self._ev_buf = collections.deque(maxlen=5000)
        self._auth_task = None
        try:
            core_sitespeed.apply(throttle, core_sitespeed.load())
        except Exception:
            pass
        self.checked_files = self._load_checked()   # None = 清单未定(用全部)
        self._groups = None                     # 分组名缓存(sources 变更后置 None 重算)

    # ---------------------------------------------------------- 底层输出 ----
    def _write(self, obj):
        """整行原子写(工作线程并发 emit 时防撕裂)。

        v1.43 分流:桥请求线程(thread-local 收集器在位)的 reply 只进收集器
        由 POST /cmd 返回;其余走 stdout,同时事件进入环形缓冲供桥轮询。
        事件不走收集器 —— 桥命令在本线程同步发出的事件(如"[AI 联动] 调用"
        日志)此前被收集器吞掉, 前端日志页与联动页"最近调用"读的是 stdout,
        结果每次 AI 调用都看不到(v1.44.3 修正, 回归见 TestBridgeAllowlist)。
        """
        is_event = isinstance(obj, dict) and obj.get("type") == "event"
        collector = None if is_event else getattr(self._bridge_local, "reply", None)
        if collector is not None:
            collector.append(obj)
            return
        line = json.dumps(obj, ensure_ascii=False)
        with self._wlock:
            self.out.write(line + "\n")
            try:
                self.out.flush()
            except Exception:
                pass
        if is_event:
            with self._ev_lock:
                self._ev_seq += 1
                self._ev_buf.append((self._ev_seq, obj))
            with self._ev_cond:
                self._ev_cond.notify_all()

    def reply(self, typ, scope=None, **kw):
        """v1.43: scope 可选标记事件来源(日志页筛选用), 随信封下发。"""
        obj = {"type": typ}
        if scope:
            obj["scope"] = scope
        obj.update(kw)
        self._write(obj)

    def ack(self, cmd, **kw):
        self.reply("ack", cmd=cmd, **kw)

    def error(self, message, cmd=None):
        obj = {"type": "error", "message": str(message)}
        if cmd:
            obj["cmd"] = cmd
        self._write(obj)

    def emit(self, ev, *, scope=None):
        """core 的 emit 回调:接收**单个 (kind, payload) 元组**。

        arity 不符(误写成 emit(kind, payload))时这里解包失败,回协议级
        error —— 固化"单元组 vs 两参"的真 bug 防线。
        v1.43: 可选 scope 标记事件来源(日志页筛选用), 随信封下发。
        """
        try:
            kind, payload = ev
        except Exception:
            self.error("emit 契约错误:需要单个 (kind, payload) 单元组,收到 %r"
                       % (ev,))
            return
        self.reply("event", scope=scope, kind=kind,
                   payload=_project_payload(kind, payload))

    def emit_log(self, msg, *, scope=None):
        self.emit(("log", msg), scope=scope)

    # ------------------------------------------------------ 重操作调度 ------
    def _start_heavy(self, cmd, fn):
        """起后台线程跑重操作;已有重操作在跑则回 busy 拒绝。返回是否起成功。"""
        with self._lock:
            if self.busy:
                self.reply("busy", cmd=cmd, running=self._busy_cmd)
                return False
            self.busy = True
            self._busy_cmd = cmd
            self._stop = threading.Event()
            stop = self._stop

        def run():
            try:
                fn(stop)
            except Exception as e:
                self.error("重操作异常(%s): %s" % (cmd, e), cmd=cmd)
            finally:
                with self._lock:
                    self.busy = False
                    self._busy_cmd = ""
                    self._stop = None

        self.ack(cmd)                       # 受理确认
        t = threading.Thread(target=run, daemon=True)
        self._thread = t
        t.start()
        return True

    def join(self, timeout=5.0):
        """测试/收尾用:等当前重操作线程结束(含全部任务线程)。"""
        t = self._thread
        if t is not None:
            t.join(timeout)
        with self._task_lock:
            threads = [task["_thread"] for task in self._tasks.values()
                       if task["_thread"] is not None]
        for th in threads:
            th.join(timeout)
        return not (t is not None and t.is_alive()) and \
            all(not th.is_alive() for th in threads)

    # -------------------------------------------------- 任务注册表 ----------
    # 下载与校验审查(v1.42): 每个任务一条线程 + 独立 stop/pause Event,
    # 事件全部带 task_id, 前端「进程」页按 task_id 归行。并发上限用信号量
    # 控制(下载 2 / 审查 2), 超出的任务排队等槽位。
    def _spawn_task(self, kind, title, meta, run_fn, batch_id=None, *,
                    on_skip=None, keyword=None):
        """登记并启动一个任务。run_fn(stop, pause) 在工作线程里执行。
        返回 task_id; kind: "download" | "review"。
        batch_id: 下载批次号(同一次 download 命令拆出的 N 个任务共用),
        用于"整批取消"与前端按批次归组。"""
        with self._task_lock:
            self._task_seq += 1
            tid = self._task_seq
            task = {"id": tid, "kind": kind, "title": title, "meta": meta,
                    "status": "queued", "done": 0, "total": 0, "note": "",
                    "stop": threading.Event(), "pause": threading.Event(),
                    "batch_id": batch_id, "_thread": None}
            if keyword is not None:
                task["keyword"] = keyword
            self._tasks[tid] = task

        def run():
            sem = {"download": self._dl_sem, "review": self._rv_sem,
                   "search": self._sr_sem, "verify": self._vf_sem,
                   "auth": self._au_sem}.get(kind, self._dl_sem)
            self._current_task_id.v = tid
            # 排队下载被取消后也要及时结算，不能一直等其他批次让出槽位。
            acquired = False
            batch = self._batches.get(batch_id) if kind == "download" else None
            slot = False
            while not acquired and not task["stop"].is_set():
                if batch:
                    if not batch.admitted.wait(0.1):
                        continue
                    if task["pause"].is_set():
                        task["stop"].wait(0.1)
                        continue
                    slot = batch.slots.acquire(timeout=0.1)
                    if not slot:
                        continue
                acquired = sem.acquire(timeout=0.1 if kind == "search" or on_skip else None)
                if acquired and batch and task["pause"].is_set():
                    sem.release()
                    acquired = False
                if slot and not acquired:
                    batch.slots.release()
                    slot = False
            try:
                if task["stop"].is_set():
                    with self._task_lock:
                        task["status"] = "cancel"
                    if on_skip:
                        on_skip()
                    return
                # 排队期间被暂停的任务: 进槽后保持 pause 态, 不覆盖为 run
                # (status 写入统一走 _task_lock, 与 task.pause 命令互斥)。
                with self._task_lock:
                    task["started"] = True
                    task["status"] = "pause" if task["pause"].is_set() \
                        else "run"
                try:
                    run_fn(task["stop"], task["pause"])
                except Exception as e:
                    with self._task_lock:
                        task["status"] = "fail"
                        task["note"] = str(e)[:200]
                    self.emit_log("[失败] %s任务《%s》: %s" % (kind, title, e))
                else:
                    with self._task_lock:
                        if task["stop"].is_set():
                            task["status"] = "cancel"
                        elif task["status"] in ("run", "queued"):
                            task["status"] = "done"
            finally:
                if acquired:
                    sem.release()
                if slot:
                    batch.slots.release()

        th = threading.Thread(target=run, daemon=True)
        task["_thread"] = th
        self.ack_task(tid)
        th.start()
        return tid

    def ack_task(self, tid):
        task = self._tasks.get(tid)
        if task:
            self.ack("task", id=tid, kind=task["kind"], title=task["title"],
                     batch_id=task.get("batch_id"), meta=task.get("meta"))

    def _task_payload(self, task):
        return {"id": task["id"], "kind": task["kind"], "title": task["title"],
                "meta": task["meta"], "status": task["status"],
                "done": task["done"], "total": task["total"],
                "note": task["note"], "batch_id": task.get("batch_id"),
                "keyword": task.get("keyword")}

    def _cmd_tasks_list(self, msg):
        with self._task_lock:
            items = [self._task_payload(t) for t in
                     sorted(self._tasks.values(), key=lambda t: -t["id"])]
        self.ack("tasks.list", items=items)

    def _get_task(self, tid, cmd):
        try:
            tid = int(tid)
        except (TypeError, ValueError):
            self.error("%s 缺少有效 id" % cmd, cmd=cmd)
            return None
        task = self._tasks.get(tid)
        if task is None:
            self.error("任务不存在: %s" % tid, cmd=cmd)
        return task

    def _cmd_task_stop(self, msg):
        # v1.45.0: 支持"整批取消" —— 带 batch_id 时停掉该批全部子任务。
        batch_id = msg.get("batch_id")
        if batch_id is not None:
            try:
                batch_id = int(batch_id)
            except (TypeError, ValueError):
                self.error("task.stop 的 batch_id 无效", cmd="task.stop")
                return
            with self._task_lock:
                targets = [t for t in self._tasks.values()
                           if t.get("batch_id") == batch_id]
            self._mark_batch_canceled(batch_id)
            with self._task_lock:
                for t in targets:
                    if t["status"] in ("run", "pause", "queued"):
                        t["stop"].set()
                        t["pause"].clear()
                        t["status"] = "cancel"
            self.ack("task.stop", batch_id=batch_id, stopping=True,
                     count=len(targets))
            return
        task = self._get_task(msg.get("id"), "task.stop")
        if task is None:
            return
        with self._task_lock:
            if task["status"] not in ("done", "fail", "cancel"):
                if task["kind"] in ("search", "download"):
                    task["status"] = "cancel"
                task["stop"].set()
                task["pause"].clear()
        self.ack("task.stop", id=task["id"], stopping=True)

    def _mark_batch_canceled(self, batch_id):
        """让批次协调器知道这次是"整批取消", 终态发 dlcancel 而不是 dldone。"""
        coord = getattr(self, "_batches", {}).get(batch_id)
        if coord is not None:
            coord.mark_canceled()

    def _cmd_task_pause(self, msg):
        if "batch_id" in msg:
            batch_id = msg["batch_id"]
            with self._task_lock:
                targets = [t for t in self._tasks.values()
                           if batch_id is not None and t.get("batch_id") == batch_id]
            for t in targets:
                self._pause_download(t, msg, batch=True)
            self.ack("task.pause", batch_id=batch_id, paused=bool(msg.get("value", True)))
            return
        task = self._get_task(msg.get("id"), "task.pause")
        if task is None:
            return
        if task["kind"] == "download":
            self._pause_download(task, msg, batch=False)
            self.ack("task.pause", id=task["id"], paused=task["pause"].is_set())
            return
        want = bool(msg.get("value", True))
        with self._task_lock:
            if want and task["status"] not in ("done", "cancel", "fail"):
                task["pause"].set()
            else:
                task["pause"].clear()
            # 线程已收尾或已处终态的任务不改写状态 —— 防止刚完结的瞬间
            # 收到 pause 把终态覆盖成"已暂停"永久卡显示(与 run() 的收尾
            # 写入互斥, 消除 TOCTOU)。
            finished = task["_thread"] is not None and \
                not task["_thread"].is_alive()
            if not finished:
                if want and task["status"] == "run":
                    task["status"] = "pause"
                elif not want and task["status"] == "pause":
                    task["status"] = "run"
        self.ack("task.pause", id=task["id"], paused=task["pause"].is_set())

    def _pause_download(self, task, msg, *, batch):
        with self._task_lock:
            if task["stop"].is_set() or task["status"] in ("done", "fail", "cancel"):
                return
            key = "batch_pause" if batch else "book_pause"
            task[key] = bool(msg.get("value", True))
            if not batch:
                task["note"] = "已停止" if msg.get("stopped") and task[key] else ""
            if task.get("batch_pause") or task.get("book_pause"):
                task["pause"].set()
                task["status"] = "pause"
            else:
                task["pause"].clear()
                task["status"] = "run" if task.get("started") else "queued"

    def _cmd_task_remove(self, msg):
        task = self._get_task(msg.get("id"), "task.remove")
        if task is None:
            return
        with self._task_lock:
            finished = task["status"] in ("done", "cancel", "fail")
            settled = task["_thread"] is None or not task["_thread"].is_alive()
            removed = finished and settled
            if removed:
                self._tasks.pop(task["id"], None)
        self.ack("task.remove", id=task["id"], removed=removed)

    def _cmd_tasks_clear(self, msg):
        removed = []
        with self._task_lock:
            for tid in list(self._tasks):
                t = self._tasks[tid]
                if t["status"] in ("done", "cancel", "fail") and \
                        (t["_thread"] is None or not t["_thread"].is_alive()):
                    self._tasks.pop(tid, None)
                    removed.append(tid)
        self.ack("tasks.clear", removed=removed)

    def _cmd_policy_set(self, msg):
        """限流策略: auto(默认)/gentle/std/aggr, 运行时全局生效。"""
        p = (msg.get("policy") or "").strip() or _config.DOWNLOAD_POLICY
        if not throttle.set_policy(p):
            self.error("未知限流策略: %s(auto/gentle/std/aggr)" % p,
                       cmd="policy.set")
            return
        self.ack("policy.set", policy=throttle.policy())

    # ------------------------------------------------------- 命令分发 -------
    def handle_line(self, line):
        line = (line or "").strip()
        if not line:
            return
        try:
            msg = json.loads(line)
        except Exception as e:
            self.error("JSON 解析失败: %s" % e)
            return
        if not isinstance(msg, dict):
            self.error("命令必须是 JSON 对象")
            return
        cmd = msg.get("cmd") or ""
        fn = getattr(self, "_cmd_" + str(cmd).replace(".", "_"), None)
        if fn is None:
            self.error("未知命令: %s" % (cmd or "(空)"), cmd=cmd or None)
            return
        try:
            fn(msg)
        except Exception as e:
            self.error("命令 %s 处理失败: %s" % (cmd, e), cmd=cmd)

    # --------------------------------------------------- sources 清单 -------
    def _load_checked(self):
        """从运行记忆恢复书源清单(键 = sel_state["sources"])。"""
        if not self._state_file:
            return None
        try:
            mem = core_mem.load_state(self._state_file)
            s = mem.get("sources")
            return list(s) if s is not None else None
        except Exception:
            return None

    def _all_files(self):
        return [p.name for p in _discover_files(self.source_dir)]

    def _checked(self):
        """清单生效值:未定(None)→ 目录下全部原始表;否则仅清单内且存在的文件。"""
        allf = self._all_files()
        if self.checked_files is None:
            return allf
        return [fn for fn in self.checked_files if fn in allf]

    # ------------------------------------------------------- 命令实现 -------
    def _cmd_init(self, msg):
        files = self._all_files()
        srcs = _merge_sources(self.source_dir, self._checked(), log=None,
                            state_file=self._state_file)
        auth = load_auth_state()
        self._groups = collect_groups(srcs)
        info = dict(self._paths_info())
        info["source_dir"] = str(self.source_dir)   # 实例口径优先(测试注入)
        self.reply("hello", cmd="init", version=VERSION,
                   js=bool(jsengine.HAS_JS), sources=len(srcs),
                   files=len(files), checked=len(self._checked()),
                   auth=len(auth), groups=self._groups, **info)

    def _get_groups(self):
        """分组名列表(缓存):hello 未发/清单变更后按需合并工作源重算。"""
        if self._groups is None:
            srcs = _merge_sources(self.source_dir, self._checked(), log=None,
                            state_file=self._state_file)
            self._groups = collect_groups(srcs)
        return self._groups

    def _cmd_config_get(self, msg):
        C = _config
        self.ack("config.get",
                 search_workers=C.SEARCH_WORKERS,
                 verify_workers=C.VERIFY_WORKERS,
                 download_workers=C.DOWNLOAD_WORKERS,
                 download_policy=throttle.policy(),
                 deep_keyword=C.DEEP_KEYWORD,
                 auto_para_tabs=C.AUTO_PARA_TABS,
                 version=VERSION, js=bool(jsengine.HAS_JS),
                 **self._paths_info())

    # ------------------------------------------------ data 目录命令族 -------
    def _paths_info(self):
        """当前数据布局(前端展示/迁移确认都以这里为准)。"""
        C = _config
        return {"data_dir": str(C.DATA_DIR),
                "source_dir": str(C.SOURCE_DIR),
                "default_source": str(C.DEFAULT_SOURCE),
                "default_out": str(C.DEFAULT_OUT),
                "state_file": str(C.STATE_FILE),
                "auth_profile_dir": str(C.AUTH_PROFILE_DIR)}

    def _guard_idle(self, cmd):
        """轻量命令也要门禁:重操作或下载/校验任务在跑时拒绝(返回 True = 拒了)。"""
        with self._lock:
            busy = self.busy
            running = self._busy_cmd
        if busy:
            self.reply("busy", cmd=cmd, running=running)
            return True
        with self._task_lock:
            active = sorted({t["kind"] for t in self._tasks.values()
                             if t["status"] in ("run", "queued", "pause")})
        if active:
            self.reply("busy", cmd=cmd, running="task:" + ",".join(active))
            return True
        return False

    def _cmd_data_getdir(self, msg):
        self.ack("data.getdir", **self._paths_info())

    def _cmd_data_setdir(self, msg):
        """切换数据存储目录;migrate=true(默认)把已有数据整体搬到新目录。

        搬迁清单 = 数据目录下的固定项(shuyuan/downloads/auth_profile/
        sel_state.json)。目标已存在同名项 → 保留双方不覆盖并在 moved 里
        标注;任何一项搬失败 → 已搬项原路移回后回 error(半迁移不留)。
        完成切换后按新目录重新播种并重跑引擎注入(auth/deep 表)。
        """
        if self._guard_idle("data.setdir") or self._reject_auth_batch("data.setdir"):
            return
        raw = (msg.get("path") or "").strip()
        if not raw:
            self.error("data.setdir 缺少 path", cmd="data.setdir")
            return
        try:
            new = Path(raw).resolve()
        except Exception as e:
            self.error("data.setdir 路径非法: %s" % e, cmd="data.setdir")
            return
        old = Path(_config.DATA_DIR).resolve()
        if new == old:
            self.ack("data.setdir", moved=[], unchanged=True,
                     **self._paths_info())
            return
        migrate = bool(msg.get("migrate", True))
        moved, kept_old = [], []
        if migrate:
            try:
                new.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                self.error("data.setdir 目标目录创建失败: %s" % e,
                           cmd="data.setdir")
                return
            try:
                from legado import cookie_store
                cookie_store.flush()        # 内存镜像先落旧库,随文件一起搬
            except Exception:
                pass
            failed = []
            for name in ("shuyuan", "downloads", "auth_profile",
                         "sel_state.json", "ad_rules.json", "chapter_rules.json"):
                src = old / name
                if not src.exists():
                    continue
                if (new / name).exists():
                    kept_old.append(name)   # 目标已有:双方都留,不动旧文件
                    continue
                try:
                    shutil.move(str(src), str(new / name))
                    moved.append(name)
                except Exception as e:
                    failed.append("%s: %s" % (name, e))
                    break
            if failed:
                undone = []
                for name in moved:
                    try:
                        shutil.move(str(new / name), str(old / name))
                        undone.append(name)
                    except Exception:
                        pass
                n_moved = len(moved)
                moved[:] = undone
                self.error("data.setdir 迁移失败已回滚(%s): %s"
                           % (failed[0], "旧目录数据未动" if len(undone) ==
                              n_moved else "部分回滚,请检查"),
                           cmd="data.setdir")
                return
        _config.set_data_dir(new)
        self._reattach_paths()
        self.ack("data.setdir", moved=moved, kept_old=kept_old,
                 migrate=migrate, **self._paths_info())

    def _reattach_paths(self):
        """set_data_dir 后把实例状态与引擎重新指到新目录(与启动同口径)。"""
        self.source_dir = _config.SOURCE_DIR
        if self._state_file is not False:
            self._state_file = _config.STATE_FILE
        self.checked_files = self._load_checked()
        self._groups = None
        _init_engine(self.source_dir, log=self.emit_log)

    # --------------------------------------------------- 清理命令族 ---------
    def _reject_auth_batch(self, cmd):
        """批量抓取进行中时拒绝目录/清理/单站抓取类命令(浏览器句柄与路径一致性)。"""
        if self._auth_mgr is not None:
            self.error("批量抓取进行中, 请先结束批量再执行该操作", cmd=cmd)
            return True
        return False

    def _cmd_cache_clear(self, msg):
        """清缓存:只删可再生的校验产物 + 校验记忆,选项回默认。

        保留:书源勾选清单、登录头(auth_state.json)、cookie 库、书源文件、
        已下载的书。语义与旧版 app._cache_clear 同口径。
        """
        if self._guard_idle("cache.clear") or self._reject_auth_batch("cache.clear"):
            return
        sd = Path(self.source_dir)
        deleted, failed, freed = [], [], 0
        if sd.exists():
            for p in sorted(sd.iterdir()):
                if not (p.is_file() and is_verify_artifact(p.name)):
                    continue
                try:
                    freed += p.stat().st_size
                    p.unlink()
                    deleted.append(p.name)
                except Exception as e:
                    failed.append("%s: %s" % (p.name, e))
        if self._state_file:
            try:
                mem = core_mem.load_state(self._state_file)
                mem.update({"selected": [], "verify_origin": "",
                            "verify_done": {}, "verify_dones": {},
                            "fuzzy": True, "rel": True, "deep_only": False,
                            "para_tabs": _config.AUTO_PARA_TABS})
                core_mem.save_state(self._state_file, mem)
            except Exception as e:
                failed.append("sel_state: %s" % e)
        _init_engine(sd, log=None)      # 判定表已随产物清空,重载
        self.ack("cache.clear", deleted=deleted, failed=failed,
                 freed_bytes=freed,
                 note="校验产物与校验记忆已清;登录头/书源/下载保留")

    def _cmd_data_clear(self, msg):
        """清除数据:登录头 + cookie 库 + 抓取 profile + 全部书源文件(内置与
        导入)+ 运行记忆,恢复出厂状态。downloads 不动(书是用户资产)。

        清完从 seed/ 重新播种内置书源,应用仍可开箱使用。
        """
        if self._guard_idle("data.clear") or self._reject_auth_batch("data.clear"):
            return
        from legado import cookie_store
        sd = Path(self.source_dir)
        deleted, failed = [], []

        def _rm(target, label):
            try:
                p = Path(target)
                if not p.exists():
                    return
                if p.is_dir():
                    shutil.rmtree(str(p))
                else:
                    p.unlink()
                deleted.append(label)
            except Exception as e:
                failed.append("%s: %s" % (label, e))

        try:
            cookie_store.clear()        # 内存镜像清空(同时向库写空表)
        except Exception:
            pass
        db = cookie_store.db_path()
        _rm(db, "cookies.db")
        _rm(Path(str(db) + "-wal"), "cookies.db-wal")
        _rm(Path(str(db) + "-shm"), "cookies.db-shm")
        _rm(sd / "auth_state.json", "auth_state.json")
        _rm(_config.AUTH_PROFILE_DIR, "auth_profile")
        if self._state_file:
            _rm(self._state_file, "sel_state.json")
        if sd.exists():
            for p in sorted(sd.iterdir()):
                if p.is_file() and p.suffix.lower() == ".json":
                    _rm(p, p.name)
        try:
            core.set_auth({})
        except Exception as e:
            failed.append("engine auth: %s" % e)
        self.checked_files = None       # 清单随书源文件一起归零
        self._groups = None
        _init_engine(sd, log=self.emit_log)   # 内含内置书源播种
        self.ack("data.clear", deleted=deleted, failed=failed,
                 note="登录头/书源文件/记忆已清,内置书源已恢复;"
                      "下载目录未动")

    # ------------------------------------------------ downloads 命令族 ------
    def _downloads_root(self):
        return Path(_config.DEFAULT_OUT).resolve()

    def _repaired_root(self):
        return (Path(_config.DEFAULT_OUT) / "repaired").resolve()

    def _safe_download_path(self, raw, repaired=False):
        """downloads.* 路径门禁:只允许对应根目录本身或其下文件(防任意删/开)。

        repaired=True 时门禁切到 downloads/repaired(修复版页签用)。
        """
        if not raw:
            return None
        root = self._repaired_root() if repaired else self._downloads_root()
        try:
            p = Path(str(raw)).resolve()
        except Exception:
            return None
        return p if p == root or root in p.parents else None

    def _cmd_downloads_list(self, msg):
        # repaired=true → 列 修复版(repaired/)子目录; 默认只列下载目录本身
        # (repaired 是子目录, 靠 is_file() 天然不进默认列表)。
        repaired = bool(msg.get("repaired"))
        request_id = msg.get("request_id")
        root = self._repaired_root() if repaired else self._downloads_root()
        items = []
        try:
            if root.exists():
                for p in root.iterdir():
                    if p.is_file() and p.suffix.lower() in (".txt", ".epub"):
                        st = p.stat()
                        notes = p.with_suffix(".notes.json")
                        items.append({
                            "name": p.stem, "file": p.name, "path": str(p),
                            "ext": p.suffix.lower().lstrip("."),
                            "size": st.st_size, "mtime": st.st_mtime,
                            "has_notes": notes.is_file()})
        except Exception as e:
            self.reply("error", message="downloads.list 读取失败: %s" % e,
                       cmd="downloads.list", request_id=request_id)
            return
        items.sort(key=lambda d: -d["mtime"])
        if msg.get("group_books"):
            from core.review import group_downloads

            def group():
                try:
                    with self._rv_sem:
                        groups = group_downloads([item for item in items
                                                  if self._safe_download_path(item["path"], repaired)])
                    self.ack("downloads.list", request_id=request_id, groups=groups)
                except Exception as exc:
                    self.reply("error", message="书籍分组失败: %s" % exc,
                               cmd="downloads.list", request_id=request_id)

            # 桌面端在后台读取正文，联动桥需在当前线程收集回复。
            if getattr(self._bridge_local, "reply", None) is not None:
                group()
            else:
                threading.Thread(target=group, daemon=True).start()
            return
        self.ack("downloads.list", dir=str(root), repaired=repaired,
                 items=items, request_id=request_id)

    def _cmd_downloads_open(self, msg):
        p = self._safe_download_path(msg.get("path"),
                                     repaired=bool(msg.get("repaired")))
        if p is None or not p.exists():
            self.error("downloads.open 路径无效或不在下载目录内",
                       cmd="downloads.open")
            return
        try:
            if msg.get("reveal") and p.is_file():
                os.startfile(str(p.parent), "explore")   # 打开目录并选中
            else:
                os.startfile(str(p))
            self.ack("downloads.open", path=str(p))
        except Exception as e:
            self.error("downloads.open 失败: %s" % e, cmd="downloads.open")

    def _cmd_downloads_delete(self, msg):
        if self._guard_idle("downloads.delete"):
            return
        p = self._safe_download_path(msg.get("path"),
                                     repaired=bool(msg.get("repaired")))
        if p is None or not p.is_file():
            self.error("downloads.delete 路径无效或不在下载目录内",
                       cmd="downloads.delete")
            return
        try:
            p.unlink()
            # 修复版删除时把同名旁注一起带走(旁注脱离正文没有意义)
            if msg.get("repaired"):
                notes = p.with_suffix(".notes.json")
                if notes.is_file():
                    notes.unlink()
            self.ack("downloads.delete", path=str(p), deleted=True)
        except Exception as e:
            self.error("downloads.delete 失败: %s" % e, cmd="downloads.delete")

    def _cmd_downloads_notes(self, msg):
        """读取修复版的同名旁注(.notes.json) —— AI 裁决依据与被拒原因只在里面。

        门禁与 downloads.open/delete 同口径: 只放行 downloads/repaired 下
        (旁注只对修复版有意义, 原文件没有)。
        """
        p = self._safe_download_path(msg.get("path"), repaired=True)
        if p is None or not p.is_file():
            self.error("downloads.notes 路径无效或不在修复版目录内",
                       cmd="downloads.notes")
            return
        notes = p.with_suffix(".notes.json")
        if not notes.is_file():
            self.error("该修复版没有旁注文件", cmd="downloads.notes")
            return
        try:
            data = json.loads(notes.read_text(encoding="utf-8"))
        except Exception as e:
            self.error("旁注读取失败: %s" % e, cmd="downloads.notes")
            return
        self.ack("downloads.notes", path=str(p), notes=data)

    def _cmd_search(self, msg):
        key = (msg.get("keyword") or "").strip()
        if not key:
            self.error("search 缺少 keyword", cmd="search")
            return
        fuzzy = bool(msg.get("fuzzy", True))
        rel = bool(msg.get("rel", True))
        domain = msg.get("domain") or "自动"
        deep_only = bool(msg.get("deep_only", False))
        group = (msg.get("group") or "全部").strip()
        # v1.43: 搜索迁入任务注册表(多会话并发, 事件带 task_id)。
        self._spawn_task(
            "search", "搜索 " + key, ("模糊搜索 · " if fuzzy else "精确 · ") + group,
            lambda stop, pause: self._run_search(
                key, fuzzy, rel, domain, deep_only, group, stop,
                workers=_clamp_workers(msg.get("workers")), pause=pause),
            keyword=key, on_skip=lambda: self.reply(
                "event", scope="search", kind="sres", payload=(0, fuzzy, [], True),
                task_id=self._current_task_id.v, stopped=True))

    def _run_search(self, key, fuzzy, rel, domain, deep_only, group, stop,
                    workers=None, pause=None):
        tid = getattr(self._current_task_id, "v", None)
        task = self._tasks.get(tid) if tid is not None else None
        progress = None

        def emit2(ev):
            kind, payload = ev
            # 一次书源可返回多条命中，逐条检查。停止时不再发布进度、命中或排序。
            while True:
                with self._task_lock:
                    stopped = stop.is_set()
                    if stopped and kind != "sres":
                        return
                    if stopped or pause is None or not pause.is_set():
                        if kind == "sprog" and task is not None and progress is not None:
                            task["done"], task["total"] = progress
                        if kind == "sres":
                            if stopped:
                                payload = (payload[0], payload[1], [], True)
                            if task is not None:
                                task["status"] = "cancel" if stopped else "done"
                                if not stopped:
                                    task["done"] = task["total"]
                        break
                stop.wait(0.05)
            self.reply("event", scope=_scope_of(kind), kind=kind,
                       payload=_project_payload(kind, payload), task_id=tid,
                       **({"stopped": stopped} if kind == "sres" else {}))

        srcs = _merge_sources(self.source_dir, self._checked(),
                              log=lambda m: self.emit_log(m, scope="search"),
                              state_file=self._state_file)
        if group and group != "全部":
            total = len(srcs)
            srcs = filter_by_group(srcs, group)
            self.emit_log("分组「%s」: %d/%d 源参与搜索" % (group, len(srcs), total),
                          scope="search")
        if deep_only:
            skipped = [s for s in srcs if engine.deep_search_ok(s) is False]
            if skipped:
                srcs = [s for s in srcs if engine.deep_search_ok(s) is not False]
                self.emit_log("深度过滤:已跳过 %d 个试搜未通过源" % len(skipped),
                              scope="search")
        if not srcs:
            self.emit_log("没有可用书源,无法搜索。", scope="search")
            emit2(("sres", (0, fuzzy, [])))
            return
        keep = (lambda h: relevant(h, key, domain)) if rel else None

        def progress_cb(d, t, m):
            nonlocal progress
            progress = (d, t)

        search_run(srcs, key, emit=emit2, stop=stop, fuzzy=fuzzy, keep=keep,
                   workers=workers, progress_cb=progress_cb, pause=pause)

    def _cmd_verify(self, msg):
        deep = bool(msg.get("deep", False))
        files = msg.get("files") or None
        if files is not None and not isinstance(files, list):
            self.error("verify 的 files 必须是数组", cmd="verify")
            return
        fl = self._verify_file_list(files)
        if not fl:
            # 保持旧契约: 空表仍发一次 vdone 收尾(前端据此解锁), 不登记任务。
            self.emit_log("没有可校验的书源文件(书源目录为空或文件缺失)。",
                          scope="verify")
            self.emit(("vdone", (0, 0, 0, 0.0, False)), scope="verify")
            return
        # v1.43: 书源校验迁入任务注册表(进进程表, 可停止, 同一时刻 1 个)。
        self._spawn_task(
            "verify", "校验 %d 个文件" % len(fl),
            "深度校验" if deep else "快速校验",
            lambda stop, pause: self._run_verify(
                deep, fl, stop, workers=_clamp_workers(msg.get("workers"))))

    def _verify_file_list(self, files):
        """解析 verify 的 files 参数 → [(文件名, 路径)]; 相对路径拼 source_dir。"""
        if files:
            fl = []
            for f in files:
                p = Path(f)
                if not p.is_absolute():
                    p = self.source_dir / f
                if p.exists():
                    fl.append((p.name, p))
                else:
                    self.emit_log("[注意] 校验跳过缺失文件: %s" % f,
                                  scope="verify")
            return fl
        return [(p.name, p) for p in _discover_files(self.source_dir)]

    def _run_verify(self, deep, fl, stop, workers=None):
        tid = getattr(self._current_task_id, "v", None)
        task = self._tasks.get(tid) if tid is not None else None

        def emit2(ev):
            kind, payload = ev
            if task is not None and isinstance(payload, tuple) and \
                    len(payload) >= 2 and kind in ("vfile", "vprog"):
                task["done"], task["total"] = payload[0], payload[1]
            elif task is not None and kind == "vdone":
                task["done"] = task["total"]
            self.reply("event", scope=_scope_of(kind) or "verify", kind=kind,
                       payload=_project_payload(kind, payload), task_id=tid)

        if deep:
            self.emit_log("深度校验: 有效源追加 试搜 → 分类探测 → 抽正文 三段判定",
                          scope="verify")
        verify_run(fl, emit=emit2, stop=stop, deep=deep,
                   reload_files=[fn for fn, _ in fl],
                   state_file=self._state_file, workers=workers)
        if deep:
            # 深度校验写了新的 .deep.json → 重载判定表,搜索的 blocked 标记/深度
            # 过滤立即生效(与启动注入同口径)。
            core.set_deep(load_deep_tables([fn for fn, _ in fl]))
            self.emit_log("深度判定表已重载。", scope="verify")

    def _admit_batches(self):
        """调用方持有 _task_lock，按创建顺序放行最多两个未结束批次。"""
        for coord in list(self._batches.values())[:MAX_DL_BATCHES]:
            coord.admitted.set()

    def _cmd_download(self, msg):
        hits = msg.get("hits")
        if not isinstance(hits, list) or not hits:
            self.error("download 缺少非空 hits", cmd="download")
            return
        # 前端口径 merge → core 内部口径 batch(照抄 cli.cmd_download 的映射)。
        mode = "batch" if (msg.get("mode") or "single") == "merge" else "single"
        # v1.45.0: 导出格式只认 txt/epub(删了 auto)。旧前端仍可能发 "auto",
        # 一律按 txt 处理并留一条日志 —— 静默换格式会让用户以为设置没生效。
        raw_fmt = msg.get("fmt")
        fmt = str(raw_fmt or "").strip().lower() or "txt"
        if fmt not in ("txt", "epub"):
            if raw_fmt:
                self.emit_log("[注意] 未知导出格式 %r, 按 TXT 处理"
                              % (raw_fmt,), scope="download")
            fmt = "txt"
        out = str(msg.get("out") or _config.DEFAULT_OUT)
        policy = (msg.get("policy") or "").strip()
        if policy:
            throttle.set_policy(policy)
        try:
            Path(out).mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.reply("error", message="导出目录创建失败: %s" % e,
                       cmd="download", request_id=msg.get("request_id"))
            return
        workers = _clamp_workers(msg.get("workers"))

        # 全部下载每本独立调度，万里挑一共用一个任务，按用户选择顺序试源。
        with self._task_lock:
            self._batch_seq += 1
            batch_id = self._batch_seq
            coord = _DownloadBatch(self, batch_id, hits, mode, fmt)
            self._batches[batch_id] = coord
            self._admit_batches()
        if msg.get("request_id") is not None:
            self.ack("download", request_id=msg["request_id"], batch_id=batch_id)
        for bi, h in enumerate(hits if mode == "batch" else hits[:1]):
            srcname = (h.get("source") or {}).get("bookSourceName", "?") \
                if isinstance(h.get("source"), dict) else "?"
            name = h.get("name") or "下载"
            if mode == "single" and len(hits) > 1:
                title = "万里挑一 · %d 个候选" % len(hits)
            else:
                title = "《%s》· %s" % (name, srcname) if len(hits) > 1 else name
            tid = self._spawn_task(
                "download", title,
                {"mode": mode, "fmt": fmt, "n": len(hits), "batch_id": batch_id,
                 "book_index": bi, "book_count": len(hits),
                 "name": name, "source": srcname},
                lambda stop, pause, _bi=bi, _h=h: self._run_download_single(
                    coord, _bi, _h, out, mode, fmt, stop, pause, workers),
                batch_id=batch_id, on_skip=coord.task_finished)
            coord.add_task(tid)

    def _run_download_single(self, coord, bi, h, out, mode, fmt, stop, pause,
                             workers=None):
        """一次下载任务，负责一本书或一组顺序尝试的候选。

        结果统一交给批次协调器: 成功/失败都记进批次, 最后一位到达时由
        协调器 emit 一次 dldone/dlcancel。本函数抛出的异常同样交给协调器
        记账, 不再让任务"静默失败却不计入整批结果"。
        """
        tid = getattr(self._current_task_id, "v", None)
        task = self._tasks.get(tid) if tid is not None else None

        def gate():
            return task is not None and task["pause"].is_set() and \
                not task["stop"].is_set()

        def emit2(ev):
            # 子任务事件补 task_id; dlbook/dlprog 的书籍序号已由协调器改写。
            kind, payload = ev
            if task is not None:
                if kind in ("dlprog", "dlbook"):
                    while gate():
                        stop.wait(0.1)
                    if stop.is_set():
                        return
                if kind == "dlprog" and isinstance(payload, tuple) and \
                        len(payload) >= 2:
                    task["done"], task["total"] = payload[0], payload[1]
                elif kind == "dlbook" and isinstance(payload, tuple) and \
                        len(payload) >= 2:
                    task["total"] = task["total"] or payload[1]
                elif kind == "dlone":
                    with self._task_lock:
                        if not stop.is_set():
                            task["status"] = "done"
                            task["done"] = task["total"]
                elif kind == "dldone":
                    _, _, ok, fail = payload
                    with self._task_lock:
                        if not stop.is_set() and ok:
                            task["status"] = "done"
                            task["done"] = task["total"]
                        elif not stop.is_set() and fail:
                            task["status"] = "fail"
                            task["note"] = fail[-1][-1]
                    if not ok and fail and not stop.is_set():
                        emit2(("dlerr", task["note"]))
            payload = coord.remap(kind, payload)
            if payload is None:
                return                # 协调器吞掉子任务的 dldone/dlcancel
            self.reply("event", scope=_scope_of(kind) or "download", kind=kind,
                       payload=_project_payload(kind, payload), task_id=tid,
                       batch_id=coord.batch_id)

        try:
            if mode == "single":
                download_run(coord.hits, out, mode, fmt, emit=emit2, stop=stop,
                             workers=workers, gate=gate)
            else:
                download_run([h], out, mode, fmt, emit=emit2, stop=stop,
                             workers=workers, gate=gate, book_index=bi,
                             book_count=len(coord.hits),
                             on_result=lambda *result: coord.record_result(bi, *result))
        except Exception as e:
            coord.record_fail(bi, h, str(e))
            raise
        finally:
            coord.task_finished()

    # ------------------------------------------------- 校验(AI 审查) 命令族 --
    _current_task_id = threading.local()

    def _cmd_review(self, msg):
        paths = msg.get("paths")
        if not isinstance(paths, list) or not paths:
            self.error("review 缺少非空 paths(成品文件路径)", cmd="review")
            return
        mode = msg.get("mode") or "local"
        if mode not in ("local", "cross"):
            self.error("review 的 mode 必须是 local 或 cross", cmd="review")
            return
        ai = bool(msg.get("ai", False))      # v1.43: AI 审校定夺独立开关
        root = self._downloads_root()
        ok = []
        for raw in paths:
            try:
                p = Path(str(raw)).resolve()
            except Exception:
                continue
            if p == root or root in p.parents:
                ok.append(str(p))
        if not ok:
            self.error("review 的路径都不在下载目录内", cmd="review")
            return
        title = "校验 %d 本" % len(ok)
        norm = msg.get("norm") if isinstance(msg.get("norm"), dict) else None
        self._spawn_task("review", title, {"mode": mode, "n": len(ok)},
                         lambda stop, pause: self._run_review(
                             ok, mode, stop, ai=ai, norm=norm))

    def _cmd_repair_apply(self, msg):
        """repair.apply: 生成修复版(原文件不动)。

        v1.45.0 新协议:
          paths[]:  参与修复的版本文件绝对路径(须在下载目录内);
          fixes[]:  决策表条目 {ch, scope, action, source, text, offset,
                    offset_end, context, versions, note, id};
          refetch[]:补章指令 {ch, from_file}(单独路径, 不进决策表)。

        旧协议向后兼容: 只给 path + group_paths 时, 把它们合成 paths 并把
        fixes 转成决策表条目(缺 offset 的条目会被 build_repair_variant 跳过
        并记 warning)。

        产物: downloads/repaired/<前缀>_修复版[_时间戳].(txt|epub) + .notes.json。
        """
        from core import repair as core_repair
        fixes = msg.get("fixes")
        if not isinstance(fixes, list):
            self.error("repair.apply 缺少 fixes", cmd="repair.apply")
            return

        # ---- 收集 paths(新协议 paths[], 旧协议 path + group_paths) ----
        raw_paths = msg.get("paths")
        if isinstance(raw_paths, list) and raw_paths:
            candidates = [str(x) for x in raw_paths if isinstance(x, str)]
        else:
            path = msg.get("path")
            if not path:
                self.error("repair.apply 缺少 paths 或 path", cmd="repair.apply")
                return
            candidates = [str(path)] + [str(x) for x in
                                        (msg.get("group_paths") or [])
                                        if isinstance(x, str)]
        paths = []
        for raw in candidates:
            q = self._safe_download_path(raw)
            if q is None:
                self.error("repair.apply 的路径无效或不在下载目录内: %s"
                           % Path(raw).name, cmd="repair.apply")
                return
            paths.append(str(q))

        refetch = [r for r in (msg.get("refetch") or []) if isinstance(r, dict)]
        decisions = [f for f in fixes if isinstance(f, dict)]
        if not decisions and not refetch:
            self.error("repair.apply 没有可执行的修复项", cmd="repair.apply")
            return

        tid = getattr(self._current_task_id, "v", None)

        def emit(ev):
            self.reply("event", scope="review", kind=ev[0],
                       payload=ev[1], task_id=tid)

        outcome = {"res": None}

        def run(stop, pause):
            res = core_repair.build_repair_variant(
                paths, decisions,
                out_dir=str(_config.DEFAULT_OUT / core_repair.REPAIRED_DIRNAME),
                refetch=refetch, emit=emit, norm=msg.get("norm"))
            outcome["res"] = res
            for w in res.get("warnings") or []:
                emit(("log", "[修复] 注意: %s" % w))
            # 任务 note 里带上产物名, 前端进程页可见("已生成 xxx, 原文件未改动")
            task = self._tasks.get(getattr(self._current_task_id, "v", None))
            if task is not None:
                task["note"] = "已生成 %s(原文件未改动)" % Path(
                    res["book"]).name

        title = ("修复 %s" % Path(paths[0]).name if len(paths) == 1
                 else "修复 %d 个版本" % len(paths))
        self._spawn_task("review", title,
                         "生成修复版 %d 项" % len(decisions), run)

    def _run_review(self, paths, mode, stop, ai=False, norm=None):
        tid = getattr(self._current_task_id, "v", None)
        task = self._tasks.get(tid) if tid is not None else None

        def gate():
            return task is not None and task["pause"].is_set() and \
                not task["stop"].is_set()

        def emit2(ev):
            kind, payload = ev
            if task is not None and kind == "arprog" and \
                    isinstance(payload, tuple) and len(payload) >= 3:
                task["done"], task["total"] = payload[1], payload[2]
            elif task is not None and kind == "ardone":
                task["done"] = task["total"]
            self.reply("event", scope=_scope_of(kind) or "review", kind=kind,
                       payload=_project_payload(kind, payload), task_id=tid)
        review_run(paths, mode, emit2, stop=stop, gate=gate, ai=ai, norm=norm)

    def _cmd_reading_rules(self, msg):
        from core import reading_rules, review

        request_id = msg.get("request_id")
        action = msg.get("action")

        def run():
            try:
                scope, pattern = msg.get("scope"), msg.get("pattern")
                sample = msg.get("sample")
                if action == "list":
                    builtins = reading_rules.reading_rules()
                    result = {"ads": review.ad_rows(), "chapters": builtins["chapters"],
                              "chapter_settings": reading_rules.chapter_settings()}
                elif action == "chapter":
                    result = {"chapter_settings": reading_rules.save_chapter_choice(
                        msg.get("book"), msg.get("chapter_rule"))}
                elif action == "preview":
                    result = review.preview_ad_rule(scope, pattern, sample)
                elif action == "suggest":
                    result = review.suggest_ad_rule(scope, sample, pattern or "")
                elif action == "save":
                    preview = review.preview_ad_rule(scope, pattern, sample)
                    if not preview["count"]:
                        raise ValueError("样例没有可清理的匹配")
                    rule_id = msg.get("id")
                    if rule_id and not any(row["id"] == rule_id for row in review.ad_rows()):
                        raise ValueError("规则已变更，请重新载入")
                    reading_rules.save_ad(rule_id, scope, pattern)
                    result = {"ads": review.ad_rows()}
                elif action == "lookup":
                    term = msg.get("term")
                    if not isinstance(term, str) or not term.strip() or len(term.strip()) > 80:
                        raise ValueError("请输入不超过 80 字的查询词")
                    result = {"definitions": reading_rules.lookup(term.strip())}
                else:
                    raise ValueError("未知的书籍校验设置操作")
                self.ack("reading.rules", request_id=request_id, **result)
            except Exception as exc:
                self.ack("reading.rules", request_id=request_id, error=str(exc))

        if action in ("suggest", "lookup"):
            threading.Thread(target=run, daemon=True).start()
        else:
            run()

    def _cmd_ai_config(self, msg):
        """AI 服务配置: 无参=读取; save=true=保存(url/model/key/provider/
        allow_private); test=true=连通性测试(用请求里带的临时配置, 不落盘)。

        key 空串 = 保留已存密钥(前端密钥框"留空则不修改"的承诺); 清除密钥
        需手动删 shuyuan/ai_config.json。
        """
        if msg.get("save"):
            cfg = {k: msg.get(k) for k in ("provider", "url", "model", "key",
                                           "allow_private")}
            if not (cfg.get("url") and cfg.get("model")):
                self.error("ai.config 保存需要 url 与 model", cmd="ai.config")
                return
            if not (cfg.get("key") or "").strip():
                old = load_ai_config().get("key") or ""
                if old:
                    cfg["key"] = old       # 只改 url/model 时不丢已存密钥
            save_ai_config(cfg)
            self.ack("ai.config", saved=True)
            return
        if msg.get("test"):
            cfg = {k: msg.get(k) for k in ("provider", "url", "model", "key",
                                           "allow_private")}
            if not (cfg.get("url") and cfg.get("model")):
                self.error("ai.config 测试需要 url 与 model", cmd="ai.config")
                return
            ok, note = test_ai_config(cfg)
            self.ack("ai.config", tested=True, ok=ok, note=note)
            return
        cfg = load_ai_config()
        cfg.pop("key", None)                     # 密钥不下发, 只报是否已配置
        cfg["has_key"] = bool(load_ai_config().get("key"))
        self.ack("ai.config", **cfg)

    def _cmd_reports_get(self, msg):
        """读取校验报告(downloads/reports/<name>.review.json)。"""
        name = (msg.get("name") or "").strip()
        if not name:
            self.error("reports.get 缺少 name", cmd="reports.get")
            return
        root = (Path(_config.DEFAULT_OUT) / _config.REPORT_DIRNAME).resolve()
        p = (root / name).resolve()
        if root not in p.parents or not p.is_file():
            self.error("报告不存在或路径无效", cmd="reports.get")
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            self.error("报告读取失败: %s" % e, cmd="reports.get")
            return
        self.ack("reports.get", report=data)

    def _cmd_stop(self, msg):
        with self._lock:
            stop = self._stop
            busy = self.busy
            running = self._busy_cmd
        if stop is not None:
            stop.set()
        self.ack("stop", stopped=bool(stop), busy=busy, running=running)

    # ---------------------------------------------------- sources 命令族 -----
    def _verify_dones(self):
        """信任记录表(读失败按空表)。"""
        if not self._state_file:
            return {}
        try:
            return core_mem.load_state(self._state_file).get("verify_dones") or {}
        except Exception:
            return {}

    def _verify_summary(self, fn, dones=None):
        """单文件的校验产物摘要(供清单展示,无产物返回 None):
        good(有效表源数) / total+failed+reasons(error 表 _meta) /
        deep(深度判定计数) / stale(源文件变更后校验结果过期)。"""
        base = self.source_dir / fn
        out = {}
        try:
            good = base.with_name(base.stem + ".good.json")
            if good.exists():
                data = json.loads(good.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    out["good"] = len(data)
        except Exception:
            pass
        try:
            err = base.with_name(base.stem + ".error.json")
            if err.exists():
                meta = (json.loads(err.read_text(encoding="utf-8"))
                        .get("_meta") or {})
                if meta.get("total"):
                    out["total"] = meta.get("total")
                if meta.get("failed") is not None:
                    out["failed"] = meta.get("failed")
                if meta.get("reason_summary"):
                    out["reasons"] = meta.get("reason_summary")
        except Exception:
            pass
        try:
            deep = base.with_name(base.stem + ".deep.json")
            if deep.exists():
                meta = (json.loads(deep.read_text(encoding="utf-8"))
                        .get("_meta") or {})
                lv = {k: meta[k] for k in ("search_ok", "search_no_result",
                                           "search_error", "no_search",
                                           "content_ok", "content_fail")
                      if meta.get(k)}
                if lv:
                    out["deep"] = lv
        except Exception:
            pass
        try:
            rec = (dones if dones is not None else self._verify_dones()).get(fn) or {}
            if rec.get("origin") and rec["origin"] != file_fingerprint(base):
                out["stale"] = True
        except Exception:
            pass
        return out or None

    def _cmd_sources_list(self, msg):
        allf = self._all_files()
        checked = set(self._checked())
        dones = self._verify_dones()
        self.ack("sources.list",
                 files=[{"name": fn, "checked": fn in checked,
                         "exists": (self.source_dir / fn).exists(),
                         "summary": self._verify_summary(fn, dones)}
                        for fn in allf],
                 checked=self._checked(), dir=str(self.source_dir),
                 groups=self._get_groups())

    def _cmd_sources_restore(self, msg):
        """恢复已移出(v1.44.2): 把目录下全部原始表重新纳入清单并持久化。

        配合前端「移出清单 = 直接隐藏」—— 隐藏后没有恢复入口就会让文件
        永久失联, 所以必须有这一步。
        """
        allf = self._all_files()
        self.checked_files = list(allf)
        self._groups = None
        saved = self._persist_sources(list(allf))
        self.ack("sources.restore", restored=len(allf), checked=list(allf),
                 saved=saved)

    def _cmd_sources_add(self, msg):
        paths = msg.get("paths")
        if not isinstance(paths, list) or not paths:
            self.error("sources.add 缺少 paths", cmd="sources.add")
            return
        try:
            self.source_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.error("书源目录创建失败: %s" % e, cmd="sources.add")
            return
        checked = list(self._checked())
        added, copied, skipped, rejected = [], [], [], []
        for p in paths:
            src = Path(p)
            if is_verify_artifact(src.name):     # 校验产物=缓存,不能当书源输入
                skipped.append(src.name)
                continue
            # v1.44.2: 拒收非书源格式(RSS 订阅源等)。
            # 这类文件没有 bookSourceUrl, 校验永远 0 源、搜索不参与,
            # 混在书源列表里只会让人反复困惑"为什么扫不到"。
            kind = _sniff_source_kind(src)
            if kind == "rss":
                rejected.append((src.name,
                                 "这是 RSS 订阅源(规则字段 ruleArticles/"
                                 "sortUrl), 不是书源格式"))
                continue
            if kind == "invalid":
                rejected.append((src.name, "不是合法的书源 JSON"))
                continue
            dest = self.source_dir / src.name
            try:
                if src.resolve() != dest.resolve():
                    shutil.copy2(str(src), str(dest))   # 不在 shuyuan/ 的复制进去
                    copied.append(src.name)
            except Exception as e:
                self.error("复制失败 %s: %s" % (src, e), cmd="sources.add")
                continue
            if src.name not in checked:
                checked.append(src.name)
                added.append(src.name)
        self.checked_files = checked
        self._groups = None
        self._persist_sources(checked)
        self.ack("sources.add", added=added, copied=copied, skipped=skipped,
                 rejected=[{"file": f, "reason": r} for f, r in rejected],
                 checked=checked)

    def _persist_sources(self, checked):
        """把清单写回 sel_state.json; 失败只记日志, 不打断主流程。"""
        if not self._state_file:
            return False
        try:
            mem = core_mem.load_state(self._state_file)
            mem["sources"] = list(checked)
            core_mem.save_state(self._state_file, mem)
            return True
        except Exception as e:
            self.emit_log("[注意] 清单未能持久化: %s" % e, scope="sources")
            return False

    def _cmd_sources_remove(self, msg):
        """移出清单(v1.44.2): 从清单移除 + 持久化 + 未命中不再假成功。

        此前三个问题导致"点了移除文件还在":
          ① 只改内存 checked_files, 从不写回 sel_state.json → 重启后复活;
          ② 文件不在清单里时 checked.remove 不生效, 但照样 ack 成功;
          ③ sources.list 返回目录全集, 前端按全集重建列表。
        ③ 由前端按 checked 过滤解决, ①② 在这里修。
        """
        fn = msg.get("file")
        if not fn:
            self.error("sources.remove 缺少 file", cmd="sources.remove")
            return
        checked = list(self._checked())
        if fn not in checked:
            # 不在清单里就不是"移出" —— 明确告知, 不再假成功
            self.ack("sources.remove", removed=None, checked=checked,
                     note="「%s」本来就不在清单内, 未做改动" % fn)
            return
        checked.remove(fn)
        self.checked_files = checked
        self._groups = None
        saved = self._persist_sources(checked)
        self.ack("sources.remove", removed=fn, checked=checked, saved=saved,
                 note="已移出清单并持久化; 磁盘文件保留在数据目录")

    # ------------------------------------------------------- auth 命令族 -----
    def _cmd_auth_list(self, msg):
        auth = load_auth_state()
        self.ack("auth.list", count=len(auth),
                 entries=[{"url": u,
                           "cookie": (c or {}).get("cookie") or "",
                           "header": (c or {}).get("header") or {}}
                          for u, c in auth.items()])

    def _cmd_auth_save(self, msg):
        urls = msg.get("urls")
        if not urls and msg.get("url"):
            urls = [msg["url"]]
        if not isinstance(urls, list) or not urls:
            self.error("auth.save 缺少 urls", cmd="auth.save")
            return
        header = msg.get("header") or {}
        if isinstance(header, str):
            header = core_auth.parse_header(header)
        if header is None:
            self.error("header 不是合法的 {\"键\": \"值\"} JSON", cmd="auth.save")
            return
        cookie = msg.get("cookie") or ""
        auth = load_auth_state()
        # 两项都空 = 移除所选源的配置(与 app.save_sel 语义一致)。
        core_auth.apply_to_urls(auth, urls, cookie, header)
        core_auth.persist(auth)
        self.ack("auth.save", urls=urls, count=len(auth))

    def _cmd_auth_fetch(self, msg):
        """浏览器登录抓取(单站,两段式,对应 app 的 launch→grab):

        {"cmd":"auth.fetch","url":"https://…"}         → 拉起浏览器打开登录页
        {"cmd":"auth.fetch","grab":true,"host":"xx.com"} → 抓取该主机 Cookie 并关浏览器
        """
        if cdp_cookie is None:
            self.error("cdp_cookie 不可用,无法抓取", cmd="auth.fetch")
            return
        if self._reject_auth_batch("auth.fetch"):
            return
        if msg.get("grab"):
            self._start_heavy("auth.fetch", lambda stop: self._run_auth_grab(msg))
        elif (msg.get("url") or "").strip():
            self._start_heavy("auth.fetch", lambda stop: self._run_auth_launch(msg))
        else:
            self.error("auth.fetch 需要 url(启动)或 grab=true(抓取)",
                       cmd="auth.fetch")

    def _run_auth_launch(self, msg):
        url = (msg.get("url") or "").strip()
        profile = _config.AUTH_PROFILE_DIR
        try:
            self._auth_handle = cdp_cookie.launch_for_auth(url, profile)
        except Exception as e:
            self.error("启动抓取浏览器失败: %s" % e, cmd="auth.fetch")
            return
        self.ack("auth.fetch", phase="launched", url=url,
                 grab_host=_url_host(url))

    def _run_auth_grab(self, msg):
        url = (msg.get("url") or "").strip()
        host = (msg.get("host") or _url_host(url) or "").lower()
        handle = self._auth_handle
        if handle is None:
            self.error("尚无已启动的抓取浏览器(先发 auth.fetch 带 url)",
                       cmd="auth.fetch")
            return
        try:
            cookie = cdp_cookie.fetch_cookies(handle, host)
        except Exception as e:
            self.error("抓取失败: %s" % e, cmd="auth.fetch")
            return
        try:
            cdp_cookie.close(handle)
        except Exception:
            pass
        self._auth_handle = None
        self.ack("auth.fetch", phase="captured", host=host,
                 cookie=cookie or "")

    # ------------------------------------------------ 登录头批量三段式 -----
    # 批量不占重操作槽:三段式是长驻操作(登录扫可能持续几十分钟),锁 busy
    # 会把搜索/校验/下载全堵死。与 _start_heavy 线程互不干扰;代价是批量期间
    # 再跑 384 并发搜索/校验会与 K 路浏览器标签叠加站点压力(文档已注明)。
    _AUTH_BATCH_PASSTHROUGH = ("pprog", "lprog", "login_stage", "auto_done",
                               "log")

    def _auth_batch_emit(self, ev):
        """AuthManager 事件 → 协议事件:白名单直通,其余转成 log 文本。

        stat/launched/captured/batch_opening/batch_done/error 不上事件契约
        (避免扩契约面,且事件形态 error 会与协议级 error 撞名);captured 的
        payload 是 Cookie 本体,严禁原样进日志,只报长度。
        """
        kind, payload = ev
        if kind in self._AUTH_BATCH_PASSTHROUGH:
            task = self._tasks.get(self._auth_task) \
                if self._auth_task is not None else None
            if task is not None and kind == "pprog" and \
                    isinstance(payload, tuple) and len(payload) >= 2:
                task["done"], task["total"] = payload[0], payload[1]
            if kind == "auto_done" and task is not None:
                task["done"] = task["total"]
                self._auth_task = None
            self.emit(ev, scope="auth")
            if kind == "auto_done":
                self._auth_mgr = None     # 状态机收尾(线程内赋值,GIL 安全)
            return
        if kind == "error":
            self.emit(("log", "[失败] %s" % payload))
        elif kind == "captured":
            self.emit(("log", "[已抓取] Cookie 已写入登录头(长度 %d)。"
                       % len(payload or "")))
        elif kind == "launched":
            self.emit(("log", payload or "浏览器已打开。"))
        elif kind == "stat":
            self.emit(("log", str(payload[0] if isinstance(payload, tuple)
                                  else payload)))
        elif kind == "batch_opening":
            idx, total, host = payload
            self.emit(("log", "批量 (%d/%d) 打开 %s" % (idx, total, host)))
        elif kind == "batch_done":
            self.emit(("log", str(payload)))

    def _cmd_auth_batch_start(self, msg):
        """批量自动抓取(三段式):秒过 → 并行扫 → 登录扫。

        目标收集在服务端:工作源全集的 bookSourceUrl 按主机去重,可跳过已配
        Cookie 站点;loginUrl 映射也只有服务端能建(前端拿不到 loginUrl)。
        """
        if cdp_cookie is None:
            self.error("cdp_cookie 不可用,无法批量抓取", cmd="auth.batch.start")
            return
        if self._auth_mgr is not None:
            self.error("已有批量抓取在进行, 先「结束批量」再重新开始",
                       cmd="auth.batch.start")
            return
        if self.busy:
            self.error("当前正忙(%s), 稍后再启动批量抓取" % self._busy_cmd,
                       cmd="auth.batch.start")
            return
        try:
            k = int(msg.get("k"))
        except (TypeError, ValueError):
            k = _config.AUTO_PARA_TABS
        k = max(2, min(20, k))
        if "urls" in msg:
            if not isinstance(msg["urls"], list):
                self.error("urls 必须是列表", cmd="auth.batch.start")
                return
            urls = [u.strip() for u in msg["urls"] if isinstance(u, str) and u.strip()]
            if not urls:
                self.ack("auth.batch.start", hosts=0, skipped=0, n_all=0)
                return
        skip = bool(msg.get("skip_configured", False))
        srcs = _merge_sources(self.source_dir, self._checked(),
                              log=self.emit_log, state_file=self._state_file)
        # 只有省略 urls 才使用工作源全集。
        if "urls" not in msg:
            urls = [s["bookSourceUrl"] for s in srcs if s.get("bookSourceUrl")]
        auth = load_auth_state()
        targets, skipped, n_all = core_auth.collect_targets(urls, auth, skip)
        if not targets:
            self.ack("auth.batch.start", hosts=0, skipped=skipped, n_all=n_all)
            return
        mgr = core_auth.AuthManager(auth, self._auth_batch_emit,
                                    profile_dir=_config.AUTH_PROFILE_DIR)
        mgr.begin(list(targets), targets, core_auth.build_login_map(srcs),
                  k, auto=True)
        self._auth_mgr = mgr
        mgr.launch()
        # v1.43: 批量抓取登记为任务(进程表可见/可停止); run_fn 只等待收尾,
        # 真正的扫描线程仍在 AuthManager 内部。
        def _auth_wait(stop, pause):
            while not stop.is_set() and self._auth_mgr is not None:
                time.sleep(0.5)
            if stop.is_set() and self._auth_mgr is not None:
                self._cmd_auth_batch_stop({})
        self._auth_task = self._spawn_task(
            "auth", "登录头批量抓取", "自动抓取 · 并行 %d 个标签页" % k,
            _auth_wait)
        self.emit_log("批量抓取启动:%d/%d 站(跳过已配 %d)· 并行标签 %d。"
                      % (len(targets), n_all, skipped, k), scope="auth")
        self.ack("auth.batch.start", hosts=len(targets), skipped=skipped,
                 n_all=n_all, k=k)

    def _cmd_auth_batch_pause(self, msg):
        mgr = self._auth_mgr
        if mgr is None:
            self.error("当前没有进行中的批量抓取", cmd="auth.batch.pause")
            return
        want = bool(msg.get("value", True))
        if mgr.paused != want:
            mgr.toggle_pause()
        self.ack("auth.batch.pause", paused=mgr.paused)

    def _cmd_auth_batch_stop(self, msg):
        mgr = self._auth_mgr
        if mgr is None:
            self.error("当前没有进行中的批量抓取", cmd="auth.batch.stop")
            return
        mgr.request_stop()                    # 登录扫:优雅收尾, 已抓到的保留
        if mgr.stage != "login":
            mgr.active = False                # 秒过/并行扫阶段:立即止损
            mgr.close_browser()
        self.ack("auth.batch.stop", stopping=True)

    # --------------------------------------------------- AI 联动桥 ---------
    # 本机回环 HTTP 服务(v1.43): 只绑 127.0.0.1、Bearer 令牌鉴权, 供 AI
    # 助手(Skill)在软件运行期间安全调用。默认关闭, 由侧边栏开关控制。
    # 事件走环形缓冲( GET /events 轮询), 命令走 handle_line 原分发。

    # 桥命令白名单(v1.44.3): 持有令牌的 AI 助手只能搜索/校验/下载、控制任务、
    # 做只读查询。登录头(auth.*)、AI 配置(ai.config)、数据目录与清理(data.*、
    # cache.clear)、打开/删除成品(downloads.open/delete)、修复写回(repair.apply)、
    # 桥自身开关(bridge.start/stop)一律不经桥下发; 将来 AI 助手要改配置, 另开
    # 受控命令, 不放宽这张表。新增命令默认不在白名单(显式加入才对桥开放)。
    _BRIDGE_ALLOW = frozenset((
        "init", "config.get", "tasks.list",
        "search", "verify", "download", "review", "reports.get",
        "sources.list", "downloads.list",
        "site.list", "site.set", "site.remove",
        "task.stop", "task.pause", "task.remove", "tasks.clear",
        "policy.set", "bridge.status", "stop",
    ))

    def bridge_dispatch(self, cmd_obj):
        """桥命令执行: thread-local 收集本线程产生的 reply, 事件照常广播。"""
        cmd = str(cmd_obj.get("cmd") or "")
        if cmd not in self._BRIDGE_ALLOW:
            self.emit_log("[AI 联动] 已拒绝 %s(不在桥命令白名单)" % cmd,
                          scope="bridge")
            return [{"type": "error", "cmd": cmd,
                     "message": "联动桥不允许该命令: %s" % cmd}]
        collector = []
        self._bridge_local.reply = collector
        try:
            self.emit_log("[AI 联动] 调用 %s" % (cmd_obj.get("cmd") or "?"),
                          scope="bridge")
            self.handle_line(json.dumps(cmd_obj, ensure_ascii=False))
        finally:
            self._bridge_local.reply = None
        return collector

    def bridge_events(self, since, wait=0.0):
        """环形缓冲增量事件; wait>0 时长轮询(秒), 有新事件或超时即返回。"""
        deadline = time.time() + max(0.0, min(wait, 30.0))
        # _ev_cond 是以 _ev_lock 为底的非重入锁: 持 condition 期间不能再进
        # _ev_lock, 否则同线程二次获取直接死锁(会让全局事件发布一起卡死)。
        with self._ev_cond:
            while self._ev_seq <= since and time.time() < deadline:
                self._ev_cond.wait(timeout=0.5)
            items = [dict(e, seq=s) for s, e in self._ev_buf if s > since]
            nxt = self._ev_seq
        return {"events": items, "next": nxt}

    def bridge_start(self):
        if self._bridge is not None:
            return self._bridge_info
        token = secrets.token_urlsafe(24)
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _BridgeHandler)
        httpd.srv = self
        httpd.token = token
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self._bridge = httpd
        port = httpd.server_address[1]
        info = {"port": port, "token": token, "pid": os.getpid(),
                "version": VERSION,
                "started_at": time.strftime("%Y-%m-%d %H:%M:%S")}
        # 发现文件(原子写): Skill 与 AI 由此自动发现端口与令牌。
        # 数据目录可能是全新的(第一次启动/刚换目录), 必须先建出来, 否则
        # 写 tmp 直接 ENOENT —— 表现为"开关一点就报错", 联动桥起不来。
        p = Path(_config.DATA_DIR) / "bridge.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)
        self._bridge_info = info
        self.emit_log("[AI 联动] 服务已启动 · http://127.0.0.1:%d" % port,
                      scope="bridge")
        return info

    def bridge_stop(self):
        if self._bridge is None:
            return
        try:
            self._bridge.shutdown()
            self._bridge.server_close()
        except Exception:
            pass
        self._bridge = None
        self._bridge_info = None
        try:
            (Path(_config.DATA_DIR) / "bridge.json").unlink()
        except Exception:
            pass
        self.emit_log("[AI 联动] 服务已关闭", scope="bridge")

    def _cmd_bridge_start(self, msg):
        self.ack("bridge.start", **(self.bridge_start() or {}))

    def _cmd_bridge_stop(self, msg):
        self.bridge_stop()
        self.ack("bridge.stop", stopped=True)

    def _cmd_bridge_status(self, msg):
        on = self._bridge is not None
        self.ack("bridge.status", enabled=on,
                 info=self._bridge_info if on else None)

    # ------------------------------------------------------ 站点速度表 -----
    def _cmd_site_list(self, msg):
        data = core_sitespeed.load()
        sites = [{"host": h, **cfg} for h, cfg in
                 sorted(data["sites"].items())]
        self.ack("site.list", sites=sites, default=throttle.policy())

    def _cmd_site_set(self, msg):
        host = (str(msg.get("host") or "")).strip().lower()
        if not host:
            self.error("site.set 缺少 host", cmd="site.set")
            return
        policy = msg.get("policy")
        workers = msg.get("workers")
        data = core_sitespeed.load()
        cfg = data["sites"].setdefault(host, {})
        if policy:
            cfg["policy"] = str(policy)
        if workers is not None:
            try:
                cfg["workers"] = max(1, min(64, int(workers)))
            except (TypeError, ValueError):
                pass
        if not throttle.set_domain(host, cfg.get("policy"),
                                   cfg.get("workers")):
            self.error("未知速度档: %s" % cfg.get("policy"), cmd="site.set")
            return
        core_sitespeed.save(data)
        self.ack("site.set", host=host, policy=cfg.get("policy"),
                 workers=cfg.get("workers"))

    def _cmd_site_remove(self, msg):
        host = (str(msg.get("host") or "")).strip().lower()
        if not host:
            self.error("site.remove 缺少 host", cmd="site.remove")
            return
        data = core_sitespeed.load()
        data["sites"].pop(host, None)
        core_sitespeed.save(data)
        throttle.remove_domain(host)
        self.ack("site.remove", host=host, removed=True)


# ------------------------------------------------------------- 自检 ----------
def _selftest():
    """不联网自检:跑 init / config.get / 未知命令,校验协议输出形状。"""
    import io
    buf = io.StringIO()
    srv = Server(out=buf, source_dir=_config.SOURCE_DIR, state_file=False)
    srv.handle_line('{"cmd":"init"}')
    srv.handle_line('{"cmd":"config.get"}')
    srv.handle_line('{"cmd":"nope"}')
    lines = [l for l in buf.getvalue().splitlines() if l.strip()]
    objs = [json.loads(l) for l in lines]
    kinds = [o.get("type") for o in objs]
    assert "hello" in kinds, kinds
    assert any(o.get("cmd") == "config.get" for o in objs), objs
    assert any(o.get("type") == "error" for o in objs), objs
    sys.stdout.write("selftest OK · %d 条输出\n%s\n"
                     % (len(objs), "\n".join(lines)))
    return 0


# -------------------------------------------------------------- main ---------
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return _selftest()
    _reconfigure_stdio()
    srv = Server()
    _init_engine(srv.source_dir, log=srv.emit_log)
    srv.emit_log("后端就绪:server.py %s · JS 引擎%s"
                 % (VERSION, "已启用" if jsengine.HAS_JS else "未安装"))
    for line in sys.stdin:
        srv.handle_line(line)
    srv.bridge_stop()          # 退出前清理 bridge.json 发现文件
    return 0


if __name__ == "__main__":
    sys.exit(main())
