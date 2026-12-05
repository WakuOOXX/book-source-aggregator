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
import hashlib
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
# 章头: "第N章" 与 "第X乐章" 两种。网文常把分卷写成乐章式章头(如
# "第一乐章 唤醒之诗（1）：序奏"), 不认它就会把整卷并进上一章。
CH_RE = re.compile(
    r"第\s*[\d一二三四五六七八九十百千零两]+\s*章"
    r"|第[零一二三四五六七八九十]+\s*乐章")
# 章头行的收尾标记: 行首的 "第N章"/"第X乐章" 之后必须跟空白或分隔标点,
# 避免把 "第二张：贝多芬《第二十一号钢琴奏鸣曲" 这类正文误判成章头。
# 必须包含中文逗号: 有源的章节名写成 "第一章，乌兰镇的冬夜"(中文逗号后接标题),
# 漏掉它会把整本书读成 0 章 —— 实测《太阳王之证》两个版本各有 500 万字正文,
# 却因章头用"，"分隔而全部读不出来。
#
# 也允许"章号后直接接标题"("第1章伊恩"): 部分站的章节名没有空格分隔,
# 实测《高天之上》一个版本 1096 个这种章头被全部漏判, 结果正文被并进上一章、
# 章数凭空少一半。为免把"这一段第3章讲过"这类正文误判, 额外要求:
# 整行较短(≤80 字, 由 is_chapter_head 把关)且"章"后不是"节/里/中/的"等
# 常见后续字。
CH_HEAD = re.compile(
    r"^\s*(第\s*[\d一二三四五六七八九十百千零两]+\s*章"
    r"|第[零一二三四五六七八九十]+\s*乐章)"
    r"\s*(?:\s|$|[：:、.．，,！!？?—\-·]"
    r"|(?![节里的中前后内外上下说讲写见提过再续课]))")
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


def chap_label(title):
    """章头标识 → ("ch", n) / ("mv", 中文数字) / None。

    乐章式章头没有阿拉伯序号, 用中文数字原样作标识, 保证跨版本可对齐。
    """
    s = (title or "").strip()
    m = re.match(r"^第\s*([\d一二三四五六七八九十百千零两]+)\s*章", s)
    if m:
        n = cn2int(m.group(1))
        return ("ch", n) if n is not None else None
    m = re.match(r"^第([零一二三四五六七八九十]+)\s*乐章", s)
    if m:
        return ("mv", m.group(1))
    return None


def strip_chap_prefix(title):
    """去掉章头序号前缀, 只留标题正文 —— 跨版本对齐用。"""
    s = re.sub(r"^第\s*[\d一二三四五六七八九十百千零两]+\s*章\s*", "", title or "")
    s = re.sub(r"^第[零一二三四五六七八九十]+\s*乐章\s*", "", s)
    return s.strip()


def is_chapter_head(line):
    """该行是否章头。要求行首紧接序号+章/乐章, 且整行是短标题。

    对"章号后无分隔符"的写法做了防误判:
      · 整行必须短(≤80 字), 且不含句末标点(。!?; 等) —— 章名极少带句号;
      · "第N章"后若紧跟"正文/内容/说过"这类词(句子成分), 不算章头。
    """
    s = (line or "").strip()
    if not s or len(s) > 80:
        return False
    if not CH_HEAD.match(s):
        return False
    # 章名里几乎不会以句号收尾: 带了就基本是正文句子("第二章正文。")
    # 问号/感叹号不作判据 —— 真实章名常见 "第8章 通缉犯：恶魔之子！（求追读）"
    if s.endswith("。"):
        return False
    return True


def norm_title(s):
    """书名归一(去空白与标点) —— 多版本分组键。"""
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s or "")


# HTML 实体: 盗版站成品里常见 &#183; &amp; &quot; 之类未解码的残留。
# 不解码的话 &#183; 会被归一成数字 "183", 在不同版本间造成成百上千条
# 假差异(实测两版对比出现大量「183」→「∅」)。
_ENTITIES = (("&#183;", "·"), ("&#183", "·"), ("&amp;", "&"),
             ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'),
             ("&apos;", "'"), ("&nbsp;", " "))


def unescape_entities(s):
    """还原常见 HTML 实体, 支持多重转义(&amp;amp; → &)。

    只还原一遍不够: 实测有站点把 & 转义两次, 正文里留下 "&amp;amp;"。
    归一后它变成 "amp", 与正常版本比对时会产生成串「amp」→「∅」假差异。
    这里迭代到稳定(上限 3 轮防异常输入死循环)。
    """
    if "&" not in s:
        return s
    for _ in range(3):
        before = s
        for a, b in _ENTITIES:
            s = s.replace(a, b)
        s = re.sub(r"&#\d+;?", "", s)
        if s == before:
            break
    return s


def norm_text(s):
    """正文归一(只留中文/字母/数字) —— 消排版差异后再比对。"""
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", unescape_entities(s or ""))


_CONTENT = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")


def _replace_tracked(chars, a, b):
    """chars = [(字符, 原文下标)]; 把子串 a 的每处出现换成 b, 产物记到 a 首字符的下标。"""
    text = "".join(c for c, _ in chars)
    out, pos = [], 0
    for m in re.finditer(re.escape(a), text):
        out.extend(chars[pos:m.start()])
        out.extend((c, chars[m.start()][1]) for c in b)
        pos = m.end()
    out.extend(chars[pos:])
    return out, "".join(c for c, _ in out)


def norm_text_indexed(s):
    """norm_text 的带下标版本 → (归一文本, 每个归一字符在原文中的下标)。

    repair 用它把"归一正文里的位置"映射回原文。与 norm_text 逐步同口径:
    按同一顺序还原实体, 再过滤内容字符。两者一旦不一致, 交叉校验给出的
    上下文就会定位失败, 所以有测试逐例对比两个函数的结果。
    """
    chars = [(c, i) for i, c in enumerate(s or "")]
    text = "".join(c for c, _ in chars)
    if "&" in text:
        for _ in range(3):
            before = text
            for a, b in _ENTITIES:
                chars, text = _replace_tracked(chars, a, b)
            ms = list(re.finditer(r"&#\d+;?", text))
            for m in reversed(ms):
                del chars[m.start():m.end()]
            text = "".join(c for c, _ in chars)
            if text == before:
                break
    keep = [(c, i) for c, i in chars if _CONTENT.match(c)]
    return "".join(c for c, _ in keep), [i for _, i in keep]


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


def _epub_author(path):
    """EPUB 的 dc:creator —— 修复写回要原样带回, 否则重导出一次作者就没了。"""
    try:
        with zipfile.ZipFile(path) as z:
            opf = z.read("OEBPS/content.opf").decode("utf-8", "ignore")
    except Exception:
        return ""
    m = re.search(r"<dc:creator[^>]*>(.*?)</dc:creator>", opf, re.S)
    return _strip_tags(m.group(1)).strip() if m else ""


# TXT 编码候选, 按"误判概率低"排序。GB18030 放在 utf-8 之后: 中文网文
# 存量里 GBK/GB18030 占比很高, 而 errors="ignore" 会把读不动的高位字节
# 静默丢弃 —— 结果是"校验完成"但拿到的是残缺文本, 这是最坏的一种失败。
_TXT_ENCODINGS = ("utf-8-sig", "gb18030", "utf-16")


def _read_txt(path):
    """读出 TXT 文本, 自动探测编码; 全部失败时抛异常而不是静默丢字节。"""
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")            # 有 BOM 直接按 UTF-16
    problems = []
    for enc in _TXT_ENCODINGS:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError) as e:
            problems.append("%s(%s)" % (enc, e.__class__.__name__))
    raise ValueError("无法识别文本编码(已尝试 %s), 请转成 UTF-8 后重试"
                     % "、".join(problems))


def _txt_split(lines):
    """TXT 行 → (头部行, 章节起始下标)。

    头部 = 首个章头之前的全部内容, 去掉 '====' 分隔线和末尾空行: 软件导出
    的成品是 书名/作者/来源书源/章数 四行; 第三方 TXT 没有分隔线, 书名、
    简介、作者信息都在章头之前。头部原样保留在 book["header"], 修复写回时
    不再丢。只认分隔线不够: 分隔线与首个章头之间的行会在写回时丢失。
    """
    start = next((i + 1 for i, ln in enumerate(lines)
                  if set(ln.strip()) == {"="}), 0)
    k = next((i for i in range(start, len(lines))
              if is_chapter_head(lines[i].strip())), len(lines))
    header = [ln for ln in lines[:k] if set(ln.strip()) != {"="}]
    while header and not header[-1].strip():
        header.pop()
    return header, k


def _txt_header_field(header, key):
    for ln in header:
        t = ln.strip()
        if t.startswith(key + ":") or t.startswith(key + "："):
            return t[len(key) + 1:].strip()
    return ""


def _txt_chapters(path):
    """TXT → [(章节名, 正文)]。头部元信息按 '====' 分隔线跳过;
    章节头 = 独占一行且以 第N章 / 第X乐章 开头的短行。

    相邻的重复章头要合并: 部分站点(得奇等)会把章头印两遍——顶格一次、
    正文首行缩进再抄一次, 按章头切分会得到"空章 + 正文章"两个条目,
    章数凭空翻倍(实测 500 章读成 1001)。
    """
    lines = _read_txt(path).splitlines()
    return _txt_chapters_from_lines(lines, _txt_split(lines)[1])


def _txt_chapters_from_lines(lines, start):
    out = []
    cur_title, buf = "", []
    for ln in lines[start:]:
        t = ln.strip()
        if is_chapter_head(t):
            if cur_title and norm_text(cur_title) == norm_text(t):
                continue            # 同一章的重复章头, 丢掉, 正文继续累
            if cur_title or buf:
                out.append((cur_title, "\n".join(buf).strip()))
            cur_title, buf = t, []
        elif cur_title:
            buf.append(ln)
    if cur_title:
        out.append((cur_title, "\n".join(buf).strip()))
    return out


def read_book(path):
    """EPUB/TXT 成品 → {"title","path","chapters":[(名, 正文)]}。不支持的扩展名抛异常。

    另带 author/source (EPUB 取 dc:creator, TXT 取头部"作者:/来源书源:"行);
    TXT 再带 "header" = 头部原始行。修复写回靠它们原样保留头部 —— 此前读不出
    这些信息, 写回一次就把作者和来源写成了空白。
    """
    p = Path(path)
    suf = p.suffix.lower()
    if suf == ".epub":
        chapters = _epub_chapters(p)
        title = p.stem
        extra = {"author": _epub_author(p), "source": ""}
    elif suf == ".txt":
        lines = _read_txt(p).splitlines()
        header, start = _txt_split(lines)
        chapters = _txt_chapters_from_lines(lines, start)
        title = p.stem
        extra = {"header": header,
                 "author": _txt_header_field(header, "作者"),
                 "source": _txt_header_field(header, "来源书源")}
    else:
        raise ValueError("不支持的文件类型: %s(仅 EPUB/TXT)" % p.name)
    # 文件名尾部带书源后缀(_源名)时去掉, 还原书名用于分组。
    title = re.sub(r"_[^_]{1,30}$", "", title) or p.stem
    book = {"title": title, "path": str(p), "chapters": chapters}
    book.update(extra)
    return book


# ------------------------------------------------------------- 本地规则 ----
# 行内垃圾: 会被盗版站插进句子中间, 必须按**片段**删除, 不能删整行。
# 典型: "楼(本章未完！)梯" → "楼梯"; "邃。(本章未完！)晓者" → "邃晓者"。
INLINE_JUNK = [
    re.compile(r"[（(]\s*本章未完[！!]?\s*[）)]"),
    re.compile(r"[（(]\s*未完待续[！!]?\s*[）)]"),
    re.compile(r"[（(]\s*看完记得[^）)]*[）)]"),
    re.compile(r"无错更新@?"),
    re.compile(r"免费阅读[.。]?(?:(?:www|wap|m)\.)?[a-z0-9.\-]*"),
    re.compile(r"(?:www|wap|m)\.[a-z0-9.\-]+\.(?:com|info|net|cc|la|xyz|"
               r"cn|org|top|biz)", re.I),
]
# 整行广告: 整行除了推广语没有正文, 可以整行删。
AD_PATTERNS = [
    re.compile(r"最新网址[:：]?\s*(?:www|wap|m)\.[a-z0-9.\-]+", re.I),
    re.compile(r"(?:全文字更新)?牢记网址\s*(?:www|wap|m)\.[a-z0-9.\-]+", re.I),
    re.compile(r"^[『』「」\s，,：:]*$"),
    re.compile(r"为您提供大神[^\n]*"),
    re.compile(r"最快更新最新章节[！!]*"),
    re.compile(r"^免费阅读[.。]?[^\u4e00-\u9fff]*$"),
    re.compile(r"^[-=—_·]{4,}$"),
    re.compile(r"本章未完[，,]?\s*请点击?下一页?继续?阅读"),
    re.compile(r"点击下一页继续阅读"),
    re.compile(r"^加入书签|方便阅读|快捷键[:：]?$"),
]
# 错别字表: 只收"错写一定不对"的词。以下词**不能**无条件替换, 已移出:
#   在次 —— "在次强拍""在次月""在次日""在次一等" 都是正确用法;
#   分辩 —— "没有分辩"(辩解) 是正确词;
#   必需 —— "必需的脂肪""生活必需品" 是正确词。
TYPO_PAIRS = [("其它", "其他"), ("做为", "作为"), ("帐号", "账号"),
              ("座标", "坐标")]
# 需要看上下文才敢判的错字: (错法正则, 正确写法, 说明)
TYPO_CONTEXT = [
    (re.compile(r"做为(?=所欲为)"), None),        # "做为所欲为" 应为 "作"
]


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
        for pat in INLINE_JUNK + AD_PATTERNS:
            for m in pat.finditer(text):
                hits.add(m.group(0)[:30])
        if hits:
            issues.append(_is("local", "watermark", name,
                              "检测到站点水印/推广: %s" % "、".join(list(hits)[:3]),
                              "清除水印片段"))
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
                              "全书替换 %s → %s" % (wrong, right),
                              pair=(wrong, right)))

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


def _is(engine, kind, ch, text, fix, pair=None, ctx=None, file=None):
    """构造一条 issue。pair=(错误写法, 正确写法) 供 repair 按词精确定位。

    v1.44.1: typo 类必须带上 pair —— 否则 repair 只能整表替换, 用户勾一个
    词会连带改掉全书其它词("在次强拍"曾被改成"再次强拍")。
    ctx=(前文, 后文): pair 在**出错版本**归一正文里的上下文。交叉校验的单字
    差异(他/她、的/地)一章里到处都是, repair 靠 ctx 才能只改对的那一处。
    file: 这条问题要改哪个(些)版本文件 —— 版本文件名列表。repair.apply 按
    它分发; 不带的话按组里第一个版本处理, 修复会落到不相干的书上。
    """
    it = {"engine": engine, "kind": kind, "ch": ch, "text": text, "fix": fix,
          "action": _ACTION.get(kind, "manual")}
    if pair:
        it["pair"] = list(pair)
    if ctx:
        it["ctx"] = list(ctx)
    if file:
        it["file"] = list(file) if isinstance(file, (list, tuple)) else [file]
    return it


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
def _title_key(title):
    """章节对齐键: 归一化标题正文(去掉"第N章/第X乐章"前缀)。

    不能只用章号: 网文分卷重启章号(一份 8 轮"第一章", 另一份 3 轮),
    也不能用"第几次出现": 两边轮数不同, 后续轮次会被整段误判成缺章。
    标题正文才是最稳的锚点(实测两份文件标题序列相似度 0.96)。
    """
    return norm_text(strip_chap_prefix(title))


def _chapter_index(chapters):
    """[(章头, 正文)] → {(标题键, 同标题出现序号): (章头, 归一正文)}。

    标题键相同时用出现序号区分(同名章确实可能存在), 但不会因为"章号重复
    轮数不同"而把整卷误报成缺章。
    """
    out, seen = {}, {}
    for title, text in chapters:
        key = _title_key(title)
        if not key:
            # 章头只有序号没有标题(如"第2章"): 用章头本身作键, 保证报告里
            # 显示的是"第2章"而不是裸数字 "2"。
            key = norm_text(title)
        if not key:
            continue
        k = seen.get(key, 0)
        seen[key] = k + 1
        out[(key, k)] = (title, norm_text(text))
    return out


def _label_display(key, titles):
    """报告里的章节显示名: 取该键在版本里的原始章头(键可能只是归一标题)。"""
    title, k = key
    name = titles.get(key) or title
    return name if not k else "%s(第%d次)" % (name, k + 1)


def _num_span(book):
    """该书的章号区间 (最小, 最大); 无章号返回 None。"""
    nums = [n for n in (chap_no(t) for t, _ in book["chapters"]) if n is not None]
    return (min(nums), max(nums)) if nums else None


def _should_have(key, group, keyed, have):
    """某版本缺少这一章, 是否算"真缺章"。

    判定: 该章号是否落在缺失版本自身的章号区间内。分卷成品(1-500 册 +
    501-720 册)的区间互不重叠, 501-720 册缺第 1 章属正常分册; 而整本
    1-720 的版本缺第 300 章就是真缺。

    区间判断对"单册只剩一两章"的极端情况不可靠(区间 1-1 不能证明它没打算
    收第 2 章), 所以只要该版本有 ≥2 章, 就按区间判定; 不足 2 章时保守报缺,
    交给人工判断 —— 宁可多报一条, 不静默丢掉真缺章。
    """
    label = key[0]
    no = cn2int(label) if str(label).isdigit() else chap_no(str(label))
    if no is None:
        # 看不出章号的(乐章式/纯标题), 退化为"只要有一版有就不报缺"
        return False
    for j in range(len(group)):
        if j in have:
            continue
        book = group[j]
        span = _num_span(book)
        if span is None:
            continue
        if span[0] <= no <= span[1]:
            return True          # 该版本区间覆盖此章号却没这章 → 真缺
        if span[0] == span[1] and len(book["chapters"]) < 2:
            return True          # 样本太小, 无法判断分卷意图, 保守报缺
    return False


# 交叉校验差异的上下文长度(前/后各取多少个归一字符)。repair 用它把"错写"定位
# 到出错版正文里的唯一一处; 章节短于 2×_CTX 时取到章头/章尾为止。
_CTX = 12


def cross_scan(group, on_progress=None, stop=None):
    """同名书多版本逐章多数表决。group: [book_dict] (≥2 个)。

    ≥3 版: 多数队为基准找单源差异(去标点归一后 difflib, ≤4 字差异视为错字
    候选, 更长记"整段差异"); =2 版: 只报差异不判对错。缺章按覆盖差报告。
    """
    issues = []
    names = [Path(b["path"]).name for b in group]
    keyed = [_chapter_index(b["chapters"]) for b in group]
    # 各版本全书归一长度 —— 多数表决的"体量闸"用它识别残缺版。
    volumes = [sum(len(t) for _, t in d.values()) for d in keyed]
    # 键 → 原始章头(报告显示用; 章头只有序号时键是"2", 显示仍需"第2章")
    titles = {}
    for b in group:
        for title, text in b["chapters"]:
            key = _title_key(title) or norm_text(title)
            if key:
                titles.setdefault((key, 0), title)
    # 按"主版本里的出现顺序"排序, 保证报告条目与阅读顺序一致。
    order = {k: i for i, k in enumerate(keyed[0])}
    for d in keyed[1:]:
        for k in d:
            order.setdefault(k, len(order))
    all_keys = sorted(set().union(*[set(d) for d in keyed]),
                      key=lambda k: (order.get(k, 1 << 30), k[1]))
    total = max(1, len(all_keys))
    for i, key in enumerate(all_keys):
        if on_progress:
            on_progress(i + 1, total, "章节对比")
        if stop is not None and stop.is_set():
            break
        have = [j for j in range(len(group)) if key in keyed[j]]
        if not have:
            issues.append(_is("cross", "gap", _label_display(key, titles),
                              "缺章: 所有版本都没有这一章正文", "从其它源补齐"))
            continue
        # 分卷成品很常见(《海盗王权》拆成 1-500 / 501-720 两册): 缺席版本若
        # 自身章号区间并不覆盖该章, 属正常分册而非缺章, 只在它本该有才报。
        if len(have) < len(group):
            lack = [names[j] for j in range(len(group)) if key not in keyed[j]]
            if _should_have(key, group, keyed, have):
                owner = names[have[0]]
                issues.append(_is("cross", "gap", _label_display(key, titles),
                                  "缺章: %s 缺, %s 有正文"
                                  % ("、".join(lack), owner), "从 %s 补齐" % owner,
                                  file=lack))
                continue
        # 比对只在"有这一章"的版本之间做(≥2 版才有意义)。
        if len(have) < 2:
            continue
        texts = [keyed[j][key][1] for j in have]
        if len(set(texts)) == 1:
            continue
        # 多数表决: 归一文本相同的归一队, 最大队为基准。
        # 下标一律是 have 里的位置(不是 group 下标), 映射回真实版本用 gi()。
        def gi(pos):
            return have[pos]

        buckets = {}
        for pos, t in enumerate(texts):
            buckets.setdefault(t, []).append(pos)
        base_text = max(buckets, key=lambda t: len(buckets[t]))
        base_team = buckets[base_text]
        # 表决资格: 基准队 ≥2 版**且该队整体不是残缺版**才算真多数。
        #
        # 只数票数会被"残缺镜像"骗: 实测《高天之上》两个镜像站来自同一残缺源
        # (各 1083 章、每章中位仅 173 字、逐字相同), 凑成 2 票多数队, 把 3 个
        # 每章 2673 字的完整版全判成"单源差异"并标"采用基准版" —— 用户点一下
        # 就把完整正文换成残缺版。闸门必须看**全书体量**(volumes 是各版本全文
        # 归一长度), 单章长度不行: 残缺版往往个别章是完整的, 只在别的章缺内容。
        team_vol = max(volumes[gi(p)] for p in base_team) if base_team else 0
        max_vol = max(volumes[gi(p)] for p in range(len(have)))
        len_ok = team_vol >= _config.TEXT_RATIO * max_vol and max_vol > 0
        if len(base_team) >= 2 and len_ok:
            label, judge = "单源差异", True
        else:
            label = "两版差异" if len(have) == 2 else "多版差异"
            judge = False
        for pos in range(len(have)):
            if pos in base_team:
                continue
            j = gi(pos)
            sm = difflib.SequenceMatcher(None, base_text, texts[pos], autojunk=False)
            shown = 0
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal" or shown >= 3:
                    continue
                a, b = base_text[i1:i2], texts[pos][j1:j2]
                if not a and not b:
                    continue
                kind = "typo" if len(a) + len(b) <= 4 else "para"
                # 「b」→「a」: b 是这一版(出错版)里的写法, a 是基准版的写法。
                # 展示方向 = 修复方向 —— 之前写成「a」→「b」且 pair=(a, b),
                # repair 在出错版里找 a(它本来就没有)或误伤别处, 判对了也修不对。
                issues.append(_is("cross", kind, keyed[j][key][0][:30],
                                  "%s[%s]: 「%s」→「%s」%s" % (
                                      label, names[j], b[:24] or "∅", a[:24] or "∅",
                                      "(基准: %s)" % "、".join(names[gi(x)] for x in base_team)
                                      if judge else ""),
                                  "采用基准版" if judge else "人工核对",
                                  pair=(b, a) if kind == "typo" and judge else None,
                                  ctx=(texts[pos][max(0, j1 - _CTX):j1],
                                       texts[pos][j2:j2 + _CTX])
                                  if kind == "typo" and judge else None,
                                  file=names[j]))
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
def _sampled_shingles(book, n=20, size=120):
    """(采样段集合, 完整归一正文) —— 同书识别的特征。

    片段要短: 不同源的同一本书常有一方整段缺失(如每章缺开头), 长片段只要
    跨到缺口就匹配不上; 短片段多点采样对局部缺失更稳(实测同一本书一份缺
    开头段, 120 字×20 点命中 75%, 200 字×5 点只有 20%)。
    """
    body = norm_text("".join(t for _, t in book["chapters"]))
    if len(body) < size * 3:
        return (set(), body)
    step = max(1, len(body) // (n + 1))
    segs = {body[i * step:i * step + size] for i in range(1, n + 1)
            if body[i * step:i * step + size]}
    return (segs, body)


def _same_book(feat_a, feat_b, ratio=0.5):
    """两份文件的采样段互相命中 ratio 以上 → 判为同一本书。

    比对对象是对方的**完整归一正文**, 不是对方的采样段清单: 两边采样位置
    不同, 片段对片段几乎不可能重合。
    """
    segs, other = feat_a
    if not segs or not other:
        return False
    hit = sum(1 for s in segs if s in other)
    return hit >= max(2, int(min(len(segs), len(feat_b[0])) * ratio))


def book_fingerprint(book, chars=3000):
    """书名归一 —— 仅在采样不可用(正文过短)时作为分组兜底。"""
    body = norm_text("".join(t for _, t in book["chapters"]))[:chars]
    return "fp:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


def _group_books(books):
    """同书归组: 正文采样段互相比对, 文件名/书名都不作依据。

    下载成品按"书名_源名"命名(旧日音乐家.txt / 283725.txt), 用书名分组会把
    同一本书拆成两本, 交叉校验直接失效。这里用正文相似度连通聚类。
    """
    feats = [_sampled_shingles(b) for b in books]
    parent = list(range(len(books)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[ry] = rx

    for i in range(len(books)):
        for j in range(i + 1, len(books)):
            if _same_book(feats[i], feats[j]) or \
                    book_fingerprint(books[i]) == book_fingerprint(books[j]):
                union(i, j)

    buckets = {}
    for i, b in enumerate(books):
        buckets.setdefault(find(i), []).append(b)
    out = []
    for group in buckets.values():
        # 组名: 优先取含中文的书名(源站常把书名存成数字 ID, 如 283725),
        # 同条件下取更长的一个。
        name = max((b["title"] for b in group),
                   key=lambda s: (bool(re.search(r"[\u4e00-\u9fff]", s)), len(s)))
        out.append((name, group))
    return out


def _report_path(book_title, report_dir=None, versions=None):
    """报告路径: 书名 + 版本(文件名)短哈希, 避免不同版本互相覆盖。

    此前 read_book 剥掉 "_校对版" 之类后缀再 safe_name, 原件与校对版的报告
    落到同一路径, 先后校验会互相覆盖, 无法对照。
    """
    d = Path(report_dir or (Path(_config.DEFAULT_OUT) / _config.REPORT_DIRNAME))
    d.mkdir(parents=True, exist_ok=True)
    stem = safe_name(book_title)
    if versions:
        tag = hashlib.sha256("|".join(sorted(versions)).encode("utf-8")).hexdigest()[:8]
        stem = "%s.%s" % (stem, tag)
    return d / ("%s.review.json" % stem)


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

    groups = _group_books(books)
    if mode == "cross" and all(len(g) < 2 for _, g in groups):
        emit(("log", "[注意] 没有可交叉的版本组: 交叉校验需要同一本书的多个"
                    "下载版本(搜索页同名书选多个源下载)。本次仅执行本地规则。"))

    cfg = load_ai_config() if (mode == "cross" and ai) else {}
    if mode == "cross" and ai and not (cfg.get("url") and cfg.get("model")):
        emit(("log", "[注意] AI 服务未配置, 本轮差异将按类型分组交人工处理;"
                    "可在「校验」页配置 AI 服务后重新校验。"))

    for title, group in groups:
        if stop is not None and stop.is_set():
            break
        primary = max(group, key=lambda b: len(b["chapters"]))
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
        # 本地规则与 AI 审校只扫主版本, 它们的问题都归主版本; 交叉校验的问题
        # 已自带 file (具体出错版本 / 缺章的版本)。
        primary_file = Path(primary["path"]).name
        for it in all_issues:
            counts[it["engine"]] = counts.get(it["engine"], 0) + 1
            it.setdefault("file", [primary_file])
            emit(("arhit", (title, it)))
        versions = [Path(b["path"]).name for b in group]
        rp = _report_path(title, report_dir, versions=versions)
        _write_report(rp, {
            "title": title, "mode": mode, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "versions": versions,
            # v1.44.2: 带上绝对路径 —— 前端「生成校对版」「应用修复」都要用,
            # 让前端自己拼 downloads/ 目录既不可靠也重复劳动。
            "paths": [str(Path(b["path"]).resolve()) for b in group],
            "counts": counts, "issues": all_issues})
        emit(("ardone", (title, len(all_issues), str(rp), counts)))
