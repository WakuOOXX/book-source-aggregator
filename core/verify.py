# -*- coding: utf-8 -*-
"""core.verify —— 书源校验/深度校验编排(自 app.py 剥离,零 tkinter)。

线程纪律:后台线程一律 emit((kind, payload)) 上报(UI 侧 queue 消费),
绝不碰 tk 控件;取消用注入的 threading.Event(stop)。
emit 接收**单个 (kind, payload) 元组**。
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED

from legado import engine, fetcher

from core import config as _config
from core.config import (VERIFY_WORKERS, SEARCH_FALLBACK_REASONS, DEEP_KEYWORD)
from core.artifacts import (good_table_path, deep_table_path, deep_classify,
                            write_deep_table, _fmt_deep_summary,
                            _fmt_reason_summary, cleanup_verify_artifacts,
                            file_fingerprint, prune_good_by_deep)

# 收割循环的 stop 轮询间隔(秒):停止响应延迟的上限,同时限制空转频率。
POLL_INTERVAL = 0.5

# 深度修剪 good 表的大面积保护阈值:被剔除源超过保留总数一半时,更可能是
# 断网/环境问题而非源批量死掉,保留 good 表不剔(与活性层全失效保护同思路)。
PRUNE_MASS_FAIL_RATIO = 0.5


def _write_good_table(table, good):
    """good 表原子写(与 error/deep 表同风格)。"""
    tmp = table.with_name(table.name + ".tmp")
    tmp.write_text(json.dumps(good, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, table)


def _record_trust(state_file, fn, origin, deep):
    """落盘校验信任记录 verify_dones[fn] = {origin: 文件指纹, time, deep}。

    供 _merge_sources 判定陈旧:源文件变更后 good 表自动失效,回退全量表。
    技术文档 §5.6 声称的信任规则在 v1.37 前只落了一半,这里补全落盘点。
    """
    if not state_file:
        return
    from core import mem as core_mem
    try:
        mem = core_mem.load_state(state_file)
        dones = mem.get("verify_dones") or {}
        dones[fn] = {"origin": file_fingerprint(origin),
                     "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                     "deep": bool(deep)}
        mem["verify_dones"] = dones
        core_mem.save_state(state_file, mem)
    except Exception:
        pass                                  # 记忆落盘失败不阻断校验


# ------------------------------------------------------------ 单源探测 ------
def check_one(s, *, stop, timeout=12):
    """探测单源,返回 (reason, status, elapsed_ms)。

    reason ∈ ok / timeout / connect(连不上、DNS 死)/ http_<code> / invalid_url;
    status 为最后一次 HTTP 状态码(非 HTTP 失败为 None);elapsed_ms 含重试的
    总耗时(回写 respondTime 供搜索排序);中止返回 None。
    """
    if stop.is_set():
        return None                                          # None = 中止未检测
    url = (s.get("bookSourceUrl") or "").strip()
    if not url:
        return ("invalid_url", None, 0)
    t0 = time.time()
    reason, status = ("connect", None)
    for _attempt in (0, 1):                                  # 失败重试一次
        if stop.is_set():
            return None
        try:
            hd = engine.source_headers(s)                    # 含用户登录头/Cookie
            r = fetcher.request("GET", url, headers=hd, timeout=timeout,
                                verify=False, allow_redirects=True)
            if r.status_code < 400:
                return ("ok", r.status_code, int((time.time() - t0) * 1000))
            reason, status = ("http_%d" % r.status_code, r.status_code)
        except fetcher.TIMEOUT_EXCS:
            reason, status = ("timeout", None)
        except Exception:
            reason, status = ("connect", None)
    return (reason, status, int((time.time() - t0) * 1000))


def write_error_table(origin, fn, srcs, results, rescued=0):
    """写机器可读失效记录 <原名>.error.json,返回原因分布 dict。

    面向 agent/脚本解析:_meta.reason_summary 一眼拿到失效原因分布,
    failures 逐源记录 name/url/reason/status。后缀已在校验产物后缀中,
    「清除缓存」与重校验前的清理会把它当可再生缓存带走。
    """
    fails, summary = [], {}
    n_untested = 0
    for s, r in zip(srcs, results):
        if r is None:                                        # 中止未检测,不计入
            n_untested += 1
            continue
        if r[0] == "ok":
            continue
        reason, status = r[0], r[1]
        summary[reason] = summary.get(reason, 0) + 1
        fails.append({"source_name": (s.get("bookSourceName") or "").strip(),
                      "url": (s.get("bookSourceUrl") or "").strip(),
                      "reason": reason, "status": status,
                      "elapsed_ms": r[2] if len(r) > 2 else None})
    table = {"_meta": {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                       "source_file": fn, "total": len(srcs),
                       "ok": len(srcs) - len(fails) - n_untested,
                       "failed": len(fails), "untested": n_untested,
                       "rescued_by_search": rescued,
                       "reason_summary": summary},
             "failures": fails}
    out = origin.with_name(origin.stem + ".error.json")
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(table, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, out)
    return summary


# ---------------------------------------------------------- 深度校验阶段 ----


def deep_search_one(s, *, stop, emit, keyword=DEEP_KEYWORD):
    """试搜单源 → (reason, hits, ms, first_book_url);中止返回 None。
    reason 空串=网络存活;first_book_url = 命中第一本的详情页地址
    (空串=无命中),供抽正文档使用。"""
    if stop.is_set():
        return None
    t0 = time.time()
    try:
        hits, err = engine.search_one(s, keyword)
    except Exception as e:                     # 引擎层不该抛,兜底归因
        hits, err = [], "connect"
        emit(("log", "[注意] 试搜异常(%s): %s"
              % (s.get("bookSourceName", "?"), e)))
    return (err, len(hits), int((time.time() - t0) * 1000),
            (hits[0].get("book_url") or "") if hits else "")


def deep_explore_one(s, *, stop, emit):
    """分类探测单源 → (reason, items, ms);中止返回 None。"""
    if stop.is_set():
        return None
    t0 = time.time()
    try:
        items, err = engine.explore_first_page(s)
    except Exception as e:
        items, err = 0, "connect"
        emit(("log", "[注意] 分类探测异常(%s): %s"
              % (s.get("bookSourceName", "?"), e)))
    return (err, items, int((time.time() - t0) * 1000))


def deep_content_one(s, book_url, *, stop, emit):
    """抽正文档:对试搜命中的源,取第一本书抓目录并抽第 1 章正文。

    返回 (reason, ok_flag, ms);reason ∈ ""(抓到非空正文) /
    toc_empty(目录为空,书源被封或需登录) / content_empty(正文规则匹配
    空白,VIP 墙或选择器失效) / 其他(网络失败,不判死);中止返回 None。
    只发 2 个请求(目录首页 + 第 1 章),预算远小于整本下载。
    """
    if stop.is_set() or not book_url:
        return None
    t0 = time.time()
    try:
        toc = engine.fetch_toc(s, book_url, timeout=6,
                               deadline=time.time() + 15, stop=stop)
        if not toc:
            return ("toc_empty", False, int((time.time() - t0) * 1000))
        body = engine._fetch_chapter(s, toc[0][1], book_url,
                                     engine.source_headers(s))
        if not body.strip():
            return ("content_empty", False, int((time.time() - t0) * 1000))
        return ("", True, int((time.time() - t0) * 1000))
    except Exception as e:
        emit(("log", "[注意] 抽正文异常(%s): %s"
              % (s.get("bookSourceName", "?"), e)))
        return ("connect", False, int((time.time() - t0) * 1000))


def deep_stage(fi, n_files, fn, origin, srcs, results, *, emit, stop,
               workers=None, reload_files=None):
    """对活性通过的源跑深度阶段(试搜+分类+抽正文)并写 <原名>.deep.json
    + 日志分布摘要,返回 (verdicts, tested) 供 good 表修剪:
    verdicts = {bookSourceUrl: search_verdict},tested = 已测试搜的 url 集合。

    中途停止:已测源结果照常写 deep.json(_meta.interrupted),与 good 表
    "停止不写"不同 —— 深度结果是分析产物,部分数据也有价值。
    reload_files:完成后重灌深度判定表的文件名清单(缺省=本文件)。
    """
    if workers is None:
        workers = VERIFY_WORKERS
    if reload_files is None:
        reload_files = [fn]
    alive = [s for s, r in zip(srcs, results) if r and r[0] == "ok"]
    if not alive:
        return {}, set()
    pool = ThreadPoolExecutor(max_workers=workers)

    def _run_phase(fn_one, phase, out, targets=None):
        """并发跑一个探测阶段:轮询收割并节流上报进度(vdeep)。

        targets: 参与本阶段的 alive 下标子集(缺省=全部);out 按 alive
        全长分配,未参与的下标保持 None。
        收割用 wait 轮询而非 as_completed:stop 置位时能每 POLL_INTERVAL
        秒检查一次,立即 cancel 排队中的任务并跳出,不等在飞请求超时
        (在飞请求留在后台线程自然结束,shutdown(wait=False) 不等待)。
        """
        idx = list(range(len(alive))) if targets is None else list(targets)
        total = len(idx)
        if total == 0:
            return out
        futs = {pool.submit(fn_one, alive[i]): i for i in idx}
        done = 0
        pending = set(futs)
        while pending:
            if stop.is_set():
                for f in pending:
                    f.cancel()
                # 零超时扫一遍:只收已经完成的结果,不等待在飞请求。
                finished = {f for f in pending if f.done()}
                for fut in finished:
                    i = futs[fut]
                    try:
                        out[i] = fut.result()
                    except Exception:
                        out[i] = None
                    pending.discard(fut)
                break
            finished, pending = wait(pending, timeout=POLL_INTERVAL,
                                     return_when=FIRST_COMPLETED)
            for fut in finished:
                i = futs[fut]
                try:
                    out[i] = fut.result()
                except Exception:
                    out[i] = None                  # 与中止同样按未测处理
                done += 1
                if done % 25 == 0 or done == total:
                    emit(("vdeep", (fi + 1, n_files, fn, phase, done, total)))
        return out

    try:
        emit(("vdeep", (fi + 1, n_files, fn, "试搜", 0, len(alive))))
        sres = _run_phase(lambda s: deep_search_one(s, stop=stop, emit=emit),
                          "试搜", [None] * len(alive))
        stopped = any(r is None for r in sres)
        eres = [None] * len(alive)
        if not stopped and not stop.is_set():
            emit(("vdeep", (fi + 1, n_files, fn, "分类", 0, len(alive))))
            eres = _run_phase(lambda s: deep_explore_one(s, stop=stop, emit=emit),
                              "分类", eres)
        else:
            stopped = True
        # 抽正文档(v1.38):只对试搜命中的源跑(有书才有目录/正文可验)。
        cres = [None] * len(alive)
        if not stopped and not stop.is_set():
            targets, book_by_url = [], {}
            for i, sr in enumerate(sres):
                if sr is not None and sr[0] == "" and sr[1] >= 1 and sr[3]:
                    targets.append(i)
                    book_by_url[(alive[i].get("bookSourceUrl") or "").strip()] = sr[3]
            if targets:
                emit(("vdeep", (fi + 1, n_files, fn, "正文", 0, len(targets))))
                cres = _run_phase(
                    lambda s: deep_content_one(
                        s, book_by_url.get(
                            (s.get("bookSourceUrl") or "").strip(), ""),
                        stop=stop, emit=emit),
                    "正文", cres, targets)
    finally:
        pool.shutdown(wait=False)
    rows = []
    verdicts, tested = {}, set()
    for s, sr, er, cr in zip(alive, sres, eres, cres):
        if sr is None:                         # 中止未检测,不进结果
            continue
        if er is None:                         # 分类阶段未测到(搜索阶段已中止)
            raw_ev, eitems, ems = None, 0, None
        else:
            raw_ev, eitems, ems = er
        url = (s.get("bookSourceUrl") or "").strip()
        tested.add(url)
        # 与 deep_classify 同口径的试搜判定(供 good 表修剪)
        if sr[0] == "no_search":
            verdicts[url] = "no_search"
        elif sr[0]:
            verdicts[url] = "error"
        elif sr[1] >= 1:
            verdicts[url] = "ok"
        else:
            verdicts[url] = "no_result"
        cdata = None                           # None = 未测(含无书可抽/中止)
        if cr is not None:
            cdata = (cr[0], cr[1], cr[2])
        sv, ev, cv, level = deep_classify(sr[0], sr[1], raw_ev, eitems,
                                          content=cdata)
        rows.append({
            "name": (s.get("bookSourceName") or "").strip(),
            "url": url,
            "level": level,
            "search": {"verdict": sv, "hits": sr[1], "ms": sr[2],
                       "reason": sr[0] or None},
            "explore": {"verdict": ev, "items": eitems, "ms": ems,
                        "reason": (raw_ev or None) if raw_ev is not None
                        else "untested"},
            "content": {"verdict": cv,
                        "ms": cr[2] if cr is not None else None,
                        "reason": (cr[0] or None) if cr is not None
                        else "untested"},
        })
    interrupted = stopped or stop.is_set()
    counts = write_deep_table(origin, fn, rows, DEEP_KEYWORD,
                              interrupted=interrupted)
    emit(("vdeep", (fi + 1, n_files, fn, "完成", len(rows), len(alive))))
    emit(("log", "深度结果(%s): %s%s"
          % (fn, _fmt_deep_summary(counts),
             " · 已中止,部分源未测" if interrupted else "")))
    # 深度判定灌入引擎(搜索过滤联动):全部文件合并后统一 set_deep
    load_deep_tables(reload_files)
    return verdicts, tested


def load_deep_tables(fns, source_dir=None):
    """扫描清单内各文件的 .deep.json,合并灌入 engine.set_deep(搜索过滤用)。

    键 = (书源名, bookSourceUrl),与跨文件去重身份同口径;
    多文件合并去重后同一身份只留一条判定,重复源覆盖次序 = 清单顺序。
    返回判定表 dict(供 UI 缓存展示)。
    """
    table = {}
    for fn in fns:
        dp = deep_table_path((_config.SOURCE_DIR if source_dir is None
                              else source_dir) / fn)
        try:
            data = json.loads(dp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for row in (data.get("results") or []):
            k = ((row.get("name") or "").strip(),
                 (row.get("url") or "").strip())
            sv = (row.get("search") or {}).get("verdict")
            if k[0] and k[1] and sv:
                table[k] = sv
    engine.set_deep(table)
    return table


# ---------------------------------------------------------- 校验主循环 ------
def verify_run(files, *, emit, stop, deep=False, workers=None,
               reload_files=None, state_file=None):
    """逐文件校验循环。files = [(filename, Path), ...]

    deep=True(v1.8.0 深度校验):活性校验照旧跑完全套(good/error 表
    语义不变),之后对每个活性通过的源追加试搜 + 分类探测 + 抽正文,写
    <原名>.deep.json;深度试搜失败的源(v1.38)会从 good 表剔除。全部
    失效的文件不进入深度阶段。
    reload_files:深度阶段结束后重灌深度判定表的文件名清单(UI 传入完整
    勾选清单;缺省 = files 里的文件名)。
    state_file:sel_state 路径(可选)。传入时每个文件校验完成后落盘信任
    记录 verify_dones[fn](文件指纹),供工作源合并时判定陈旧。
    """
    if workers is None:
        workers = VERIFY_WORKERS
    if reload_files is None:
        reload_files = [fn for fn, _ in files]
    t_total = time.time()
    n_files = len(files)
    tot_ok, tot_bad = 0, 0
    aborted = False
    for fi, (fn, origin) in enumerate(files):
        if stop.is_set():
            aborted = True
            break
        emit(("vfile", (fi + 1, n_files, fn)))
        try:
            srcs = engine.load_sources(str(origin))
        except Exception as e:
            emit(("log", "[失败] 文件 %s 读取失败,跳过: %s" % (fn, e)))
            continue
        if not srcs:
            emit(("log", "[注意] 文件 %s 无书源,跳过。" % fn))
            continue
        t0 = time.time()
        results = [None] * len(srcs)
        done = 0
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            # wait 轮询收割而非 pool.map:map 会按序阻塞到本文件全部收完,
            # stop 置位后要等 384 个在飞请求逐个超时(单源最坏 ~24s)才有响应;
            # 轮询每 POLL_INTERVAL 秒检查一次 stop,置位即 cancel 排队任务并
            # 跳出(在飞请求留在后台线程自然结束,shutdown(wait=False) 不等)。
            # 结果按提交索引回填,保持与 srcs 逐位对齐(写表按 zip 配对)。
            futs = {pool.submit(check_one, s, stop=stop): i
                    for i, s in enumerate(srcs)}
            pending = set(futs)
            while pending:
                if stop.is_set():
                    for f in pending:
                        f.cancel()
                    # 零超时扫一遍:只收已完成的结果,不等待在飞请求。
                    for f in {f for f in pending if f.done()}:
                        results[futs[f]] = f.result()
                        done += 1
                    break
                finished, pending = wait(pending, timeout=POLL_INTERVAL,
                                         return_when=FIRST_COMPLETED)
                for f in finished:
                    results[futs[f]] = f.result()
                    done += 1
                    if done % 25 == 0 or done == len(srcs):
                        n_ok = sum(1 for x in results if x and x[0] == "ok")
                        n_bad = sum(1 for x in results if x and x[0] != "ok")
                        emit(("vprog", (fi + 1, n_files, fn,
                                        done, len(srcs), n_ok, n_bad)))
        except Exception as e:
            emit(("log", "校验异常(%s): %s" % (fn, e)))
        finally:
            pool.shutdown(wait=False)
        n_bad = sum(1 for x in results if x and x[0] != "ok")
        n_ok = sum(1 for x in results if x and x[0] == "ok")
        n_untested = sum(1 for x in results if x is None)
        elapsed = time.time() - t0
        tot_ok += n_ok
        tot_bad += n_bad
        table = good_table_path(origin)
        if n_untested:
            emit(("log", "文件 %s 校验中止(未检测 %d 个)" % (fn, n_untested)))
            aborted = True
            break
        # 搜索兜底救援:403/超时类源用真实搜索规则复测,搜到书即改判有效。
        n_rescued = 0
        if not stop.is_set():
            cands = [s for s, r in zip(srcs, results)
                     if r and r[0] in SEARCH_FALLBACK_REASONS]
            if cands:
                emit(("log", "搜索兜底: 对 %d 个 403/超时类源用真实搜索规则复测…"
                      % len(cands)))
                rescued = set()

                def _on_hit(h, _rescued=rescued):
                    _rescued.add(((h.get("source") or {}).get("bookSourceUrl")
                                  or "").strip())

                try:
                    engine.search_sources(cands, DEEP_KEYWORD, workers=workers,
                                          stop=stop, on_hit=_on_hit)
                except Exception as e:
                    emit(("log", "搜索兜底异常: %s" % e))
                for i, (s, r) in enumerate(zip(srcs, results)):
                    if (r and r[0] in SEARCH_FALLBACK_REASONS
                            and (s.get("bookSourceUrl") or "").strip() in rescued):
                        # 显式三元组(无单源耗时,不编数字):respondTime 不回写
                        results[i] = ("ok", None, None)
                        n_rescued += 1
                if n_rescued:
                    n_ok = sum(1 for x in results if x and x[0] == "ok")
                    n_bad = sum(1 for x in results if x and x[0] != "ok")
                    emit(("log", "搜索兜底救回 %d 个(文件 %s)"
                          % (n_rescued, fn)))
        if n_ok == 0:
            # 断网保护:全部失效时清掉旧产物,避免 offline 全灭被缓存成"没有可用源"。
            cleanup_verify_artifacts(fn, origin, log=lambda m: emit(("log", m)))
            emit(("log", "[注意] 文件 %s 全部 %d 个源失效(耗时 %.0fs),已清理旧有效表。"
                  % (fn, n_bad, elapsed)))
        # 机器可读的失效记录(含原因分布)落盘,供 agent/脚本读取分析;
        # 全失效分支上面刚清过旧产物,这里写的是本次的新记录。
        try:
            summary = write_error_table(origin, fn, srcs, results,
                                        rescued=n_rescued)
            if summary:
                emit(("log", "失效原因(%s): %s"
                      % (fn, _fmt_reason_summary(summary))))
        except Exception as e:
            emit(("log", "[失败] %s 失效记录写入失败: %s" % (fn, e)))
        if n_ok == 0:
            continue
        seen, good = set(), []
        for s, r in zip(srcs, results):
            if r and r[0] == "ok":
                u = (s.get("bookSourceUrl") or "").strip()
                if u not in seen:
                    seen.add(u)
                    g = dict(s)
                    if len(r) > 2 and r[2]:              # 响应耗时回写(Legado 同名字段)
                        g["respondTime"] = r[2]
                    good.append(g)
        try:
            _write_good_table(table, good)
        except Exception as e:
            emit(("log", "[失败] %s 有效表写入失败: %s" % (fn, e)))
            continue
        _record_trust(state_file, fn, origin, deep)
        emit(("vfile_done", (fn, str(origin), n_ok, n_bad, elapsed)))
        # 深度校验阶段:活源试搜 + 分类探测 + 抽正文 → deep.json(全失效文件不进入)
        if deep and n_ok > 0:
            if stop.is_set():
                aborted = True
                break
            try:
                verdicts, tested = deep_stage(fi, n_files, fn, origin, srcs,
                                              results, emit=emit, stop=stop,
                                              workers=workers,
                                              reload_files=reload_files)
                # 深度试搜参与 good 表口径(v1.38):试搜网络/HTTP 失败的源
                # (首页活着但搜索接口死)从 good 表剔除;no_result(无收录)
                # 与未测源保留。剔除过半视为疑似断网,整体保留防误杀。
                if not stop.is_set() and tested:
                    kept, removed_urls = prune_good_by_deep(good, verdicts,
                                                            tested)
                    if removed_urls and len(removed_urls) <= len(good) * PRUNE_MASS_FAIL_RATIO:
                        if kept:
                            _write_good_table(table, kept)
                        else:
                            table.unlink(missing_ok=True)
                        n_ok -= len(removed_urls)
                        tot_ok -= len(removed_urls)
                        emit(("log", "深度试搜剔除 %d 个假活源(%s), good 表已更新"
                              % (len(removed_urls), fn)))
                    elif removed_urls:
                        emit(("log", "[注意] 试搜失败过半(%d/%d), 疑似网络问题, "
                              "good 表保留不剔。" % (len(removed_urls), len(good))))
            except Exception as e:
                emit(("log", "[失败] %s 深度校验异常: %s" % (fn, e)))
            if stop.is_set():      # 深度阶段中途停止:后续文件不再开始
                aborted = True
                break
    elapsed_total = time.time() - t_total
    emit(("vdone", (n_files, tot_ok, tot_bad, elapsed_total, aborted)))
