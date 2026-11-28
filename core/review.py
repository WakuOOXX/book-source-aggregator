# -*- coding: utf-8 -*-
"""core.review —— 书籍正文校验(v1.42): 本地规则 + 多源交叉 + AI 审校。

校验对象 = downloads/ 下的成品(EPUB/TXT)。两种方式(对应前端「校验」页下拉):
  local 本地规则: 水印残留 / 引号配对 / 错别字候选对 / 章号断档 / 短章空壳 /
       乱码 —— 离线免费;
  deep 交叉+AI: 同名书 ≥2 个版本自动逐章多数表决(单源错字、缺章, 逻辑源自
       _local/xcheck.py 的实战验证) + 其余章节交 AI 审语义问题(文不对题、
       串章、漏段、前后矛盾); AI 需要 shuyuan/ai_config.json。

review_run 只做编排与事件发射(arprog/arhit/ardone/arerr), 报告落盘
downloads/reports/<书名>.review.json。v1.42 报告只读: 单章修复/补章动作
留给后续版本, 报告里的 fix 字段是给人工处理的建议。

事件契约(元组, 经 server 原样投影):
  arprog  (书名, done, total, 阶段名)
  arhit   (书名, issue_dict)          issue: engine/kind/ch/text/fix
  ardone  (书名, 问题数, 报告路径, {engine: n})
  arerr   (错误文本)
"""
import difflib
import ipaddress
import json
import re
import socket
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

import requests

from core import config as _config
from legado.export import safe_name

# ---------------------------------------------------------------- 基础工具 --
CH_RE = re.compile(r"第\s*[\d一二三四五六七八九十百千零两]+\s*章")
CN_NUM = {'零': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5,
          '六': 6, '七': 7, '八': 8, '九': 9}


def cn2int(s):
    """中文数字 → int(阿拉伯数字原样; 解析失败返回 None)。"""
    s = (s or "").strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    total = num = 0
    ok = False
    for ch in s:
        if ch in CN_NUM:
            num, ok = CN_NUM[ch], True
        elif ch in '十百千':
            total += (num or 1) * {'十': 10, '百': 100, '千': 1000}[ch]
            num = 0
        else:
            return None
    return total + num if ok else None


def chap_no(title):
    m = re.search(r"第\s*([\d一二三四五六七八九十百千零两]+)\s*章", title or "")
    return cn2int(m.group(1)) if m else None


def norm_title(s):
    """书名归一(去空白与标点) —— 多版本分组键。"""
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s or "")


def norm_text(s):
    """正文归一(只留中文/字母/数字) —— 消排版差异后再比对。"""
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s or "")


# ------------------------------------------------------------ 成品读取 ----
def _strip_tags(fragment):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", fragment, flags=re.S | re.I)
    return re.sub(r"<[^>]+>", "", t)


def _epub_chapters(path):
    """EPUB → [(章节名, 正文)]。正文 = h2 后所有 <p> 拼接; 失败章 = '[抓取失败]'。"""
    out = []
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist()
                       if re.match(r"OEBPS/chap\d+\.xhtml$", n))
        for n in names:
            html = z.read(n).decode("utf-8", "ignore")
            m = re.search(r"<h2[^>]*>(.*?)</h2>", html, re.S)
            title = _strip_tags(m.group(1)).strip() if m else ""
            ps = re.findall(r"<p[^>]*>(.*?)</p>", html, re.S)
            text = "\n".join(_strip_tags(p).strip() for p in ps if _strip_tags(p).strip())
            failed = "[抓取失败]" in text and len(norm_text(text)) < 20
            out.append((title, "" if failed else text))
    return out


def _txt_chapters(path):
    """TXT → [(章节名, 正文)]。头部元信息按 '====' 分隔线跳过;
    章节头 = 独占一行且含 第N章 的短行。"""
    raw = Path(path).read_text(encoding="utf-8-sig", errors="ignore")
    lines = raw.splitlines()
    start = 0
    for i, ln in enumerate(lines):
        if set(ln.strip()) == {"="}:
            start = i + 1
            break
    out = []
    cur_title, buf = "", []
    for ln in lines[start:]:
        t = ln.strip()
        if t and len(t) <= 60 and CH_RE.search(t) and chap_no(t) is not None:
            if cur_title or buf:
                out.append((cur_title, "\n".join(buf).strip()))
            cur_title, buf = t, []
        elif cur_title:
            buf.append(ln)
    if cur_title:
        out.append((cur_title, "\n".join(buf).strip()))
    return out


def read_book(path):
    """EPUB/TXT 成品 → {"title","path","chapters":[(名, 正文)]}。不支持的扩展名抛异常。"""
    p = Path(path)
    suf = p.suffix.lower()
    if suf == ".epub":
        chapters = _epub_chapters(p)
        title = p.stem
    elif suf == ".txt":
        chapters = _txt_chapters(p)
        title = p.stem
    else:
        raise ValueError("不支持的文件类型: %s(仅 EPUB/TXT)" % p.name)
    # 文件名尾部带书源后缀(_源名)时去掉, 还原书名用于分组。
    title = re.sub(r"_[^_]{1,30}$", "", title) or p.stem
    return {"title": title, "path": str(p), "chapters": chapters}


# ------------------------------------------------------------- 本地规则 ----
AD_PATTERNS = [
    re.compile(r"最新网址[:：]?\s*(?:www|wap|m)\.[a-z0-9.\-]+", re.I),
    re.compile(r"(?:全文字更新)?牢记网址\s*(?:www|wap|m)\.[a-z0-9.\-]+", re.I),
    re.compile(r"(?:www|wap|m)\.[a-z0-9.\-]+\.(?:com|info|net|cc|la|xyz|"
               r"cn|org|top|biz)", re.I),
    re.compile(r"\(?第\s*\d+\s*/\s*\d+\s*页\)?"),
    re.compile(r"本章未完[，,]?\s*请点击?下一页?继续?阅读"),
    re.compile(r"点击下一页继续阅读"),
    re.compile(r"加入书签|方便阅读|快捷键[:：]?"),
]
TYPO_PAIRS = [("其它", "其他"), ("做为", "作为"), ("帐号", "账号"),
              ("在次", "再次"), ("座标", "坐标"), ("分辩", "分辨"),
              ("必需", "必须")]


def local_scan(title, chapters, on_progress=None, stop=None,
               include_gap=True):
    """本地规则扫描, 返回 issue 列表。issue: engine/kind/ch/text/fix。

    v1.43: include_gap=False 时跳过章号断档检测 —— 单版本的书没有对照,
    章号/页数差异不可判, 按"单版本不报不管"原则直接不产出 (多版本组由
    cross_scan 的交叉逻辑报缺口, 并给出补章来源)。
    """
    issues = []
    total = max(1, len(chapters))
    typo_count = {w: [] for w, _ in TYPO_PAIRS}

    for i, (name, text) in enumerate(chapters):
        if on_progress:
            on_progress(i + 1, total, "章节分类")
        if stop is not None and stop.is_set():
            break
        n = len(norm_text(text))
        if n == 0:
            issues.append(_is("local", "empty", name, "正文为空(抓取失败章或空壳)", None))
            continue
        if n < _config.EMPTY_CHAPTER:
            issues.append(_is("local", "empty", name,
                              "正文仅 %d 字, 疑似空壳/缺页" % n, "换源补齐该章"))
        elif n < _config.SHORT_CHAPTER:
            issues.append(_is("local", "short", name,
                              "正文仅 %d 字, 疑似请假条/短章, 建议核对" % n, None))
        hits = set()
        for pat in AD_PATTERNS:
            for m in pat.finditer(text):
                hits.add(m.group(0)[:30])
        if hits:
            issues.append(_is("local", "watermark", name,
                              "检测到站点水印/推广: %s" % "、".join(list(hits)[:3]),
                              "清除水印行"))
        dq, cq = text.count("“"), text.count("”")
        if abs(dq - cq) > _config.QUOTE_DIFF:
            issues.append(_is("local", "quote", name,
                              "中文引号不配对(“ %d 处 / ” %d 处, 差 %+d)"
                              % (dq, cq, dq - cq), None))
        if text.count("�") >= 3:
            issues.append(_is("local", "garbled", name,
                              "乱码字符 � ×%d, 疑似编码错误" % text.count("�"),
                              "换源重下该章"))
        for wrong, right in TYPO_PAIRS:
            if wrong in text:
                typo_count[wrong].append(name)

    for wrong, right in TYPO_PAIRS:
        chs = typo_count[wrong]
        if chs:
            issues.append(_is("local", "typo",
                              "%s 等 %d 章" % (chs[0], len(chs)),
                              "「%s」出现于 %d 章, 应为「%s」"
                              % (wrong, len(chs), right),
                              "全书替换 %s → %s" % (wrong, right)))

    if not include_gap:
        return issues
    nums = [n for n in (chap_no(t) for t, _ in chapters) if n is not None]
    nums.sort()
    if len(nums) >= 2:
        missing = []
        prev = nums[0]
        for x in nums[1:]:
            if x > prev + 1:
                missing.append((prev + 1, x - 1))
            prev = x
        if missing:
            segs = "、".join(("第%d章" % a) if a == b else ("第%d~%d章" % (a, b))
                             for a, b in missing[:8])
            if len(missing) > 8:
                segs += " 等 %d 处" % len(missing)
            issues.append(_is("local", "gap", "全书",
                              "章号断档 %d 处: %s" % (len(missing), segs),
                              "从其他版本补齐"))
    return issues


def _is(engine, kind, ch, text, fix):
    return {"engine": engine, "kind": kind, "ch": ch, "text": text, "fix": fix,
            "action": _ACTION.get(kind, "manual")}


# v1.43: 分类型处理动作映射 (报告"应用修复"按 action 分派)。
_ACTION = {
    "typo": "replace",           # 人工确认后文本替换
    "watermark": "replace",      # AI 广告段识别并剔除
    "garbled": "replace",        # 文本替换
    "gap": "refetch",            # 多版本: 从另一源重抓单章补入
    "missing": "refetch",
    "empty": "refetch",          # 空壳章同缺章处理
    "short": "manual",
    "quote": "manual",
    "para": "manual",
    "mismatch": "manual",
    "contradiction": "manual",
}


# ------------------------------------------------------------- 多源交叉 ----
def cross_scan(group, on_progress=None, stop=None):
    """同名书多版本逐章多数表决。group: [book_dict] (≥2 个)。

    ≥3 版: 多数队为基准找单源差异(去标点归一后 difflib, ≤4 字差异视为错字
    候选, 更长记"整段差异"); =2 版: 只报差异不判对错。缺章按覆盖差报告。
    """
    issues = []
    names = [Path(b["path"]).name for b in group]
    keyed = []
    for b in group:
        d = {}
        for title, text in b["chapters"]:
            n = chap_no(title)
            if n is not None:
                d.setdefault(n, (title, norm_text(text)))
        keyed.append(d)
    all_nums = sorted(set().union(*[set(d) for d in keyed]))
    total = max(1, len(all_nums))
    for i, num in enumerate(all_nums):
        if on_progress:
            on_progress(i + 1, total, "章节对比")
        if stop is not None and stop.is_set():
            break
        have = [j for j in range(len(group)) if num in keyed[j]]
        if len(have) < len(group):
            lack = [names[j] for j in range(len(group)) if num not in keyed[j]]
            owner = names[have[0]] if have else "?"
            issues.append(_is("cross", "gap", "第%d章" % num,
                              "缺章: %s 缺, %s 有正文"
                              % ("、".join(lack), owner), "从 %s 补齐" % owner))
            continue
        texts = [keyed[j][num][1] for j in range(len(group))]
        if len(set(texts)) == 1:
            continue
        # 多数表决: 归一文本相同的归一队, 最大队为基准
        buckets = {}
        for j, t in enumerate(texts):
            buckets.setdefault(t, []).append(j)
        base_text = max(buckets, key=lambda t: len(buckets[t]))
        base_team = buckets[base_text]
        # 表决资格: 基准队 ≥2 版才算真多数; 2 版或各版全不同(无多数)只报
        # 差异不判对错 —— 单票基准不构成"采用基准版"的依据。
        if len(base_team) >= 2:
            label, judge = "单源差异", True
        else:
            label = "两版差异" if len(group) == 2 else "多版差异"
            judge = False
        for j in range(len(group)):
            if j in base_team:
                continue
            sm = difflib.SequenceMatcher(None, base_text, texts[j], autojunk=False)
            shown = 0
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal" or shown >= 3:
                    continue
                a, b = base_text[i1:i2], texts[j][j1:j2]
                if not a and not b:
                    continue
                kind = "typo" if len(a) + len(b) <= 4 else "para"
                issues.append(_is("cross", kind, keyed[j][num][0][:30],
                                  "%s[%s]: 「%s」→「%s」%s" % (
                                      label, names[j], a[:24] or "∅", b[:24] or "∅",
                                      "(基准: %s)" % "、".join(names[x] for x in base_team)
                                      if judge else ""),
                                  "采用基准版" if judge else "人工核对"))
                shown += 1
    return issues


# --------------------------------------------------------------- AI 审校 ----
AI_SYSTEM = ("你是中文网络小说的校对员。对给出的章节正文找出问题: 错别字、"
             "文不对题(正文与章节标题无关/串章)、漏段(情节明显中断)、"
             "前后矛盾(人名或称呼前后不一致)。只输出 JSON 数组, 每项形如 "
             '{"ch":"章节名片段","type":"typo|mismatch|missing|contradiction",'
             '"quote":"原文片段(30字内)","suggest":"修改建议"}; 没有问题输出 []。'
             "不要输出 JSON 以外的任何内容。")
AI_KIND = {"typo": "typo", "mismatch": "mismatch", "missing": "missing",
           "contradiction": "contradiction"}


def ai_config_path() -> Path:
    return _config.SOURCE_DIR / "ai_config.json"


def load_ai_config() -> dict:
    try:
        data = json.loads(ai_config_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_ai_config(cfg: dict) -> None:
    """明文原子写(与 auth_state.json 同口径 —— 数据目录内的用户凭据)。"""
    p = ai_config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({
        "provider": (cfg.get("provider") or "").strip(),
        "url": (cfg.get("url") or "").strip(),
        "model": (cfg.get("model") or "").strip(),
        "key": (cfg.get("key") or "").strip(),
        "allow_private": bool(cfg.get("allow_private", False)),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def _chat_url(base):
    u = (base or "").strip().rstrip("/")
    if not u:
        return ""
    return u if u.endswith("/chat/completions") else u + "/chat/completions"


def _guard_url(url, cfg):
    """AI 端点守卫: 协议限 http(s); 默认解析并阻断私网/环回/链路本地/保留地址。

    本机与局域网 AI 网关(new-api 等)是合法端点 —— 用户在 ai_config 里显式
    设置 allow_private=true 后放行内网地址。重定向一律禁止。
    该 URL 只来自用户自己在界面保存的 ai_config, 不是外部输入。
    """
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise RuntimeError("API 地址必须是 http(s):// 开头的有效 URL")
    if cfg.get("allow_private"):
        return url
    host = p.hostname
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception:
        raise RuntimeError("API 地址主机无法解析: %s" % host)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_reserved or ip.is_multicast):
            raise RuntimeError(
                "API 地址指向内网/本机(%s)。使用本地 AI 网关请在 AI 服务配置里"
                "开启「允许内网端点」" % ip)
    return url


def ai_request(cfg, messages, max_tokens=4096):
    """单次 OpenAI 兼容对话请求。成功返回 content 文本, 失败抛 RuntimeError。

    max_tokens 只封顶不计费(正常无问题时输出极短), 给足上限防止问题多的
    批次输出 JSON 被截断 —— 截断后既解析不出也不报错, 等于静默丢结果。
    """
    url = _guard_url(_chat_url(cfg.get("url")), cfg)
    if not cfg.get("model"):
        raise RuntimeError("AI 服务未配置模型")
    headers = {"Content-Type": "application/json"}
    if cfg.get("key"):
        headers["Authorization"] = "Bearer %s" % cfg["key"]
    body = {"model": cfg["model"], "messages": messages,
            "temperature": 0, "max_tokens": max_tokens}
    try:
        r = requests.post(url, json=body, headers=headers,
                          timeout=_config.AI_TIMEOUT, allow_redirects=False)
    except Exception as e:
        raise RuntimeError("AI 请求失败: %s" % e)
    if r.status_code >= 400:
        raise RuntimeError("AI 服务返回 %d: %s"
                           % (r.status_code, r.text[:120]))
    try:
        return r.json()["choices"][0]["message"]["content"] or ""
    except Exception:
        raise RuntimeError("AI 响应格式异常: %s" % r.text[:120])


def test_ai_config(cfg) -> tuple:
    """连通性测试: 发一条最小请求。返回 (ok, 消息)。"""
    try:
        out = ai_request(cfg, [{"role": "user", "content": "回复两个字: 正常"}],
                         max_tokens=16)
        return True, (out.strip()[:40] or "已连接")
    except Exception as e:
        return False, str(e)


def _parse_ai_issues(content):
    """从模型输出里提取 JSON 数组(容忍 ```json 围栏与前后废话)。

    返回 list(可为空 = 模型确认无问题); 找不到合法数组返回 None
    (无法解析 —— 输出被 max_tokens 截断或模型未按格式回复)。调用方必须
    把 None 当批次失败处理, 不能静默当作"无问题"。
    """
    t = re.sub(r"```(?:json)?", "", content or "")
    lft, rgt = t.find("["), t.rfind("]")
    if lft < 0 or rgt <= lft:
        return None
    try:
        data = json.loads(t[lft:rgt + 1])
    except Exception:
        return None
    if not isinstance(data, list):
        return None
    out = []
    for it in data:
        if isinstance(it, dict) and it.get("type") in AI_KIND:
            out.append({"engine": "ai", "kind": AI_KIND[it["type"]],
                        "ch": str(it.get("ch") or "")[:40],
                        "text": "「%s」%s" % (str(it.get("quote") or "")[:40],
                                             str(it.get("suggest") or "")),
                        "fix": None})
    return out


def _ai_batches(chapters):
    """章节打包: 每包正文合计 ≤ AI_MAX_CHARS(单章截断), 请求次数大幅下降。"""
    batches, cur, used = [], [], 0
    for name, text in chapters:
        t = norm_text(text)
        if len(t) < 60:                      # 空/极短章交给本地规则, 不耗 AI
            continue
        body = text[:_config.AI_MAX_CHARS]
        cur.append((name, body))
        used += len(norm_text(body))
        if used >= _config.AI_MAX_CHARS:
            batches.append(cur)
            cur, used = [], 0
    if cur:
        batches.append(cur)
    return batches


def ai_scan(book, cfg, on_progress=None, stop=None, gate=None):
    """AI 审校。逐批请求(并发 AI_CONCURRENCY), 全部批次失败才算失败。"""
    batches = _ai_batches(book["chapters"])
    issues = [None] * len(batches)
    fails = []
    lock = threading.Lock()
    done_ct = [0]

    def run_one(bi):
        batch = batches[bi]
        while gate is not None and gate():
            time.sleep(0.2)
        content = "\n\n".join("【%s】\n%s" % (n, t) for n, t in batch)
        out = ai_request(cfg, [{"role": "system", "content": AI_SYSTEM},
                               {"role": "user", "content": content}])
        got = _parse_ai_issues(out)
        if got is None:
            raise RuntimeError("AI 输出无法解析(疑被截断/未按格式回复): %s"
                               % (out or "")[:80])
        return bi, got

    with ThreadPoolExecutor(max_workers=max(1, _config.AI_CONCURRENCY)) as ex:
        futs = [ex.submit(run_one, i) for i in range(len(batches))]
        for fut in as_completed(futs):
            if stop is not None and stop.is_set():
                for f in futs:
                    f.cancel()
                break
            try:
                bi, got = fut.result()
                issues[bi] = got
            except Exception as e:
                with lock:
                    fails.append(str(e))
            with lock:
                done_ct[0] += 1
                if on_progress:
                    on_progress(done_ct[0], len(batches), "AI 审校")
    if batches and len(fails) == len(batches):
        raise RuntimeError("AI 审校全部批次失败: %s" % fails[0][:160])
    out = []
    for got in issues:
        if got:
            out.extend(got)
    if fails:
        # 部分批次失败(请求异常或输出无法解析)不能无声吞掉 —— 报告里留痕。
        out.append(_is("ai", "parse_warn", "AI 批次",
                       "%d/%d 个 AI 批次失败(请求异常或输出无法解析), "
                       "该批结果缺失" % (len(fails), len(batches)), None))
    return out


# --------------------------------------------------------------- 编排 ------
def _report_path(book_title, report_dir=None):
    d = Path(report_dir or (Path(_config.DEFAULT_OUT) / _config.REPORT_DIRNAME))
    d.mkdir(parents=True, exist_ok=True)
    return d / ("%s.review.json" % safe_name(book_title))


def _write_report(path, payload):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(path)


def review_run(paths, mode, emit, stop=None, report_dir=None, gate=None,
               ai=False):
    """校验编排入口(server / cli 工作线程调用)。

    paths: 成品文件路径列表; mode: "local" | "cross"(多源交叉)。
    ai: 是否启用 AI 审校定夺(仅 cross 有意义)—— False 时差异按类型分组
    交人工处理。单版本书的章号/页数差异不报不管(v1.43 定稿)。
    gate: 暂停门闸(AI 批次开跑前等待)。
    """
    if mode not in ("local", "cross"):
        emit(("arerr", "未知校验方式: %s" % mode))
        return
    books = []
    for raw in paths:
        try:
            books.append(read_book(raw))
        except Exception as e:
            emit(("log", "[失败] 无法读取 %s: %s" % (raw, e)))
    if not books:
        emit(("arerr", "没有可校验的文件"))
        return

    groups = {}
    for b in books:
        groups.setdefault(norm_title(b["title"]), []).append(b)

    cfg = load_ai_config() if (mode == "cross" and ai) else {}
    if mode == "cross" and ai and not (cfg.get("url") and cfg.get("model")):
        emit(("log", "[注意] AI 服务未配置, 本轮差异将按类型分组交人工处理;"
                    "可在「校验」页配置 AI 服务后重新校验。"))

    for _, group in groups.items():
        if stop is not None and stop.is_set():
            break
        primary = max(group, key=lambda b: len(b["chapters"]))
        title = primary["title"]
        all_issues = []
        ai_on = bool(cfg.get("url") and cfg.get("model"))

        def prog(done, total, stage):
            emit(("arprog", (title, done, total, stage)))

        try:
            prog(1, 3, "章节分类")
            # 单版本书: 章号/页数差异不可判, 不报 gap (v1.43 定稿)。
            all_issues.extend(local_scan(title, primary["chapters"],
                                         on_progress=prog, stop=stop,
                                         include_gap=len(group) >= 2))
            if mode == "cross":
                prog(2, 3, "章节对比")
                if len(group) >= 2:
                    all_issues.extend(cross_scan(group, on_progress=prog,
                                                 stop=stop))
                else:
                    emit(("log", "[注意] 《%s》只有 1 个版本, 跳过多源交叉"
                                "(搜索页同名书选多个源下载即可凑版本)" % title))
                prog(3, 3, "AI 定夺" if ai_on else "分类型人工处理")
                if ai_on:
                    all_issues.extend(ai_scan(primary, cfg, on_progress=prog,
                                              stop=stop, gate=gate))
        except Exception as e:
            emit(("arerr", "《%s》校验失败: %s" % (title, e)))
            continue

        counts = {}
        for it in all_issues:
            counts[it["engine"]] = counts.get(it["engine"], 0) + 1
            emit(("arhit", (title, it)))
        rp = _report_path(title, report_dir)
        _write_report(rp, {
            "title": title, "mode": mode, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "versions": [Path(b["path"]).name for b in group],
            "counts": counts, "issues": all_issues})
        emit(("ardone", (title, len(all_issues), str(rp), counts)))
