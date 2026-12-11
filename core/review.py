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


# 文本归一化统一收敛到 core/textnorm(v1.45.0): norm_text / norm_text_indexed
# 原来定义在这里, 现在由 textnorm 提供, 此处 re-export 保持既有 import 面
# (core/repair.py 与 tests/ 都按 `review.norm_text` 引用)。口径改动见
# textnorm 模块文档: NFKC 归一一律先做, 全角字母/数字不再被整段丢掉。
from core.textnorm import (                  # noqa: E402  (re-export)
    align_normalize, align_normalize_indexed, norm_equiv, norm_equiv_indexed,
    norm_text, norm_text_indexed, raw_span_of_equiv, unescape_entities,
)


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
#
# v1.45.0: 行内删只保留两类"结构确定"的片段 ——(a) 括号包裹的固定串,
# (b) 网址本身。原第 5 条 `免费阅读[a-z0-9.\-]*` 的后缀可空, 单独"免费阅读"
# 就命中, 实测把"他免费阅读了这本书"删成"他了这本书"(不可逆丢字), 已改为
# 必须跟着域名/协议头才触发。
INLINE_JUNK = [
    re.compile(r"[（(]\s*本章未完[！!]?\s*[）)]"),
    re.compile(r"[（(]\s*未完待续[！!]?\s*[）)]"),
    re.compile(r"[（(]\s*看完记得[^）)]*[）)]"),
    re.compile(r"无错更新@?"),
    # "免费阅读.www.abc.com" / "免费阅读http://..." 才删; 裸"免费阅读"不动。
    re.compile(r"免费阅读[.。,]?\s*(?=(?:https?://)?(?:www|wap|m)\.)"),
    # 网址本身(含协议头/裸域名/IP:端口)。域后缀白名单放宽到常见 TLD。
    # 注意别用 \b 当前置锚: 中文是 \w, "阅读www.abc.com" 之间没有词边界,
    # 用了会整片漏匹配(实测)。
    re.compile(r"https?://[^\s\u4e00-\u9fff<>\"']+", re.I),
    re.compile(r"(?:www|wap|m)\.[a-z0-9\-]+\.(?:com|info|net|cc|la|xyz|cn|org|"
               r"top|biz|me|vip|co|io|tv|app|site|shop|club|tw|hk)"
               r"(?::\d+)?(?:/[^\s\u4e00-\u9fff]*)?", re.I),
    re.compile(r"(?<![a-z0-9.\-])[a-z0-9][a-z0-9\-]+\."
               r"(?:com|info|net|cc|la|xyz|cn|org|top|biz|me|vip|co|io|tv|app|"
               r"site|shop|club|tw|hk)(?::\d+)?(?:/[^\s\u4e00-\u9fff]*)?", re.I),
]
# 整行广告: 整行除了推广语没有正文, 可以整行删。
# v1.45.0: 一律要求整行语义 —— `^...$` 加在每条上, 且真正判"能不能删整行"
# 由 _is_ad_line 二次校验(删完还剩正文的不删)。原来第 3 条 `*` 能匹配空串、
# 第 10 条 `^加入书签|方便阅读|快捷键$` 优先级写错(方便阅读一支无锚), 都会
# 把含该词的正文整行删掉。
AD_PATTERNS = [
    re.compile(r"最新网址[:：]?\s*(?:https?://)?(?:www|wap|m)\.[a-z0-9.\-]+.*$",
               re.I),
    re.compile(r"(?:全文字更新)?牢记网址\s*(?:https?://)?(?:www|wap|m)\."
               r"[a-z0-9.\-]+.*$", re.I),
    re.compile(r"^[『』「」\s，,：:]+$"),
    re.compile(r"为您提供大神[^\n]*$"),
    re.compile(r"最快更新最新章节[！!]*$"),
    re.compile(r"^免费阅读[.。]?[^\u4e00-\u9fff]*$"),
    re.compile(r"^[-=—_·\s]{4,}$"),
    re.compile(r"本章未完[，,]?\s*请点击?下一页?继续?阅读.*$"),
    re.compile(r"点击下一页继续阅读.*$"),
    re.compile(r"^加入书签$"),
    re.compile(r"^方便阅读$"),
    re.compile(r"^快捷键[:：]?$"),
    # 行尾"最新网址/最新章节"类推广尾缀(前面可能只剩"请访问…阅读"这类话术,
    # 网址已由 INLINE_JUNK 删除)。_is_ad_line 会先删 INLINE_JUNK 再测这一条。
    re.compile(r"(?:最新网址|最新域名|发布页)[:：]?$"),
    re.compile(r"请(?:访问|记住).{0,10}(?:阅读|网址|域名)"),
    # 整行只有网址(前后可以有点缀标点/空白 / 裸协议头), 没有别的内容。
    re.compile(r"^[\s，,。.：:、!！?？\"“”'‘’()（）【】]*"
               r"(?:https?://)?(?:www|wap|m\.)?[a-z0-9][a-z0-9\-.]+"
               r"\.[a-z]{2,10}(?::\d+)?(?:/[^\s\u4e00-\u9fff]*)?"
               r"[\s，,。.：:、!！?？\"“”'‘’()（）【】]*$", re.I),
]
# 判"这行删了不心疼"的句末标点: 有句号/感叹/问号/省略号/收引号的, 说明
# 这行是正文句子, 即使命中推广词也不能整行删。括号类(』」）】)不算句末 ——
# 整行只有引号括号的行本身就是广告。
_SENTENCE_END = "。！？…\"”"
# INLINE_JUNK 里属于"网址本身"的两条(供 _is_ad_line 判断行内是否带网址)。
_URL_JUNK = frozenset(INLINE_JUNK[-2:])
# 与网址同现时可以把整行判成广告的推广词(去掉网址后仍只剩这些 → 推广行)。
_PROMO_WORDS = ("免费阅读", "免费", "最新网址", "最新域名", "牢记", "记住",
                "请访问", "请收藏", "请加入", "书签", "发布页", "首发",
                "无错更新", "最快更新", "最新章节", "全文字", "无弹窗",
                "阅读网", "小说网", "更新最快", "为你", "欢迎", "本站",
                "本书", "手机版", "电脑版")


def _is_ad_line(line):
    """整行广告判定(删前二次校验)。True = 整行只有推广语, 可以删。

    规则(按序):
      1. 空行永不删(段落结构)。
      2. 去掉行内网址/推广片段后不剩正文 → 整行广告, 删。
      3. 命中 AD_PATTERNS 且整行没有句末标点 → 删。有句号/感叹/问号/省略号/
         收引号的说明这行是正文句子, 即使含推广词也不整行删 ——
         "为您提供大神之作并不容易。"因此得以保留。
      4. 行内含网址、去掉网址后剩余正文很短(<20 归一字符)且无句末标点
         → 判为"网址 + 一句推广话术", 删。
    """
    s = (line or "").strip()
    if not s:
        return False
    # 2) 行内片段全删后是否还剩正文
    stripped = s
    hit_url = False
    for pat in INLINE_JUNK:
        if pat.search(stripped):
            if pat in _URL_JUNK:
                hit_url = True
            stripped = pat.sub("", stripped)
    if not norm_text(stripped):
        return True
    saw_end = any(ch in s for ch in _SENTENCE_END)
    # 3) 整行推广语
    if any(pat.search(s) for pat in AD_PATTERNS) and not saw_end:
        return True
    # 4) 网址 + 推广话术(去掉网址后剩下的仍只是推广词)。
    #    不能只看"剩余够短" —— 实测"他打开www.abc.com这个网站"只剩 7 个字,
    #    但它是正文(没有推广词)。必须剩余文本仍属推广词汇才判广告。
    if hit_url and not saw_end:
        rest = norm_text(stripped)
        if rest and any(w in rest for w in _PROMO_WORDS):
            return True
    return False


def strip_ad_lines(text):
    """整段文本按行清广告, 保留空行结构(连续空行压成一个)。"""
    out = []
    for ln in (text or "").split("\n"):
        if _is_ad_line(ln):
            continue
        if not ln.strip():
            if out and not out[-1].strip():
                continue              # 连续空行只留一个
            out.append("")
            continue
        out.append(ln)
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out)


# 错别字表: 只收"错写一定不对"的词。以下词**不能**无条件替换, 已移出:
#   在次 —— "在次强拍""在次月""在次日""在次一等" 都是正确用法;
#   分辩 —— "没有分辩"(辩解) 是正确词;
#   必需 —— "必需的脂肪""生活必需品" 是正确词。
TYPO_PAIRS = [("其它", "其他"), ("做为", "作为"), ("帐号", "账号"),
              ("座标", "坐标")]
# 需要看上下文才敢判的错字: (错法正则, 正确写法, 说明)。
# v1.45.0: 本条**优先于** TYPO_PAIRS —— 先跑上下文规则, 命中则该位置跳过
# 无条件替换(否则"做为所欲为"会被 pairs 改成"作为所欲为", 而正确答案是
# "作所欲为" 之外的"为所欲为"语义边界, 只能整词判)。正确写法 None 表示
# "这条只报不改", 由人工定夺。
TYPO_CONTEXT = [
    (re.compile(r"做为(?=所欲为)"), None),        # "做为所欲为" 应为 "作"
]

# 用户词典: <DATA_DIR>/shuyuan/typo_dict.json
#   {"pairs": [["错","对"], ...], "context": [["正则","替换或null"], ...]}
# 覆盖语义: 用户 pairs 与内置合并(用户优先, 同"错写"以后者为准);
# 用户 context 追加在内置之前(先生效)。单字对默认只报不改(action=manual)。
_TYPO_DICT_CACHE = {"mtime": None, "pairs": None, "context": None}


def typo_dict_path():
    return Path(_config.SOURCE_DIR) / "typo_dict.json"


def _single_char_pairs(pairs):
    return [p for p in pairs if len(p[0]) == 1]


def load_typo_dict():
    """读用户词典并与内置表合并。文件缺失/损坏时只用内置表(不抛)。

    返回 (pairs, context)。pairs 是 [(错, 对)]; context 是
    [(compiled_regex, 替换或 None)]。
    """
    path = typo_dict_path()
    try:
        mtime = path.stat().st_mtime
    except Exception:
        mtime = None
    cache = _TYPO_DICT_CACHE
    if cache["pairs"] is not None and cache["mtime"] == mtime:
        return cache["pairs"], cache["context"]

    pairs = list(TYPO_PAIRS)
    context = list(TYPO_CONTEXT)
    if mtime is not None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        if isinstance(data, dict):
            user_pairs = []
            for it in data.get("pairs") or []:
                if (isinstance(it, (list, tuple)) and len(it) == 2
                        and all(isinstance(x, str) and x for x in it)):
                    user_pairs.append((it[0], it[1]))
            # 用户条目覆盖同"错写"的内置条目
            seen = {w for w, _r in user_pairs}
            pairs = user_pairs + [p for p in pairs if p[0] not in seen]
            user_ctx = []
            for it in data.get("context") or []:
                if not (isinstance(it, (list, tuple)) and len(it) == 2):
                    continue
                pat, rep = it
                if not isinstance(pat, str) or not pat:
                    continue
                try:
                    user_ctx.append((re.compile(pat),
                                     rep if isinstance(rep, str) else None))
                except re.error:
                    continue
            context = user_ctx + context
    cache.update({"mtime": mtime, "pairs": pairs, "context": context})
    return pairs, context


def _local_decision(did, ch, ch_occ, text, off, end, skel_file,
                    action="replace", new_text="", note=""):
    """本地规则的决策表条目(与 cross_scan 的 decision 同形, repair 靠它定位)。

    text 传的是**该章原始正文**, off/end 是原始正文坐标。
    decision["text"] 放**替换后**的文本; 原文切片只存在 versions[is_skeleton]
    —— repair 的切片守卫只认后者(decision["text"] 会被 AI 裁决覆盖)。
    """
    return {
        "id": did,
        "ch": ch,
        "ch_occ": ch_occ,          # ★ 同名章的出现序号, 跨文件定位用
        "scope": "处",
        "action": action,
        "source": "本地",
        "text": new_text,
        "confidence": None,
        "note": note,
        "context": {"before": text[max(0, off - _CTX):off],
                    "after": text[end:end + _CTX]},
        "offset": off,
        "offset_end": end,
        "norm_offset": None,
        "versions": ([{"id": "A", "file": skel_file, "text": text[off:end],
                       "is_skeleton": True}] if skel_file else []),
        "excluded": [],
    }


def local_scan(title, chapters, on_progress=None, stop=None,
               include_gap=True, skeleton_file=None):
    """本地规则扫描, 返回 issue 列表。issue: engine/kind/ch/text/fix。

    v1.43: include_gap=False 时跳过章号断档检测 —— 单版本的书没有对照,
    章号/页数差异不可判, 按"单版本不报不管"原则直接不产出 (多版本组由
    cross_scan 的交叉逻辑报缺口, 并给出补章来源)。

    v1.45.0: 改为**一处一条** —— 每处错字/每段水印各出一条带 decision 的
    issue(offset = 该章原始正文坐标), repair 直接按它切片。行数因此暴涨,
    前端报告区必须虚拟化。skeleton_file 给出这批章所属的版本文件名,
    decision.versions 据此标 is_skeleton(repair 靠它定位基准文本)。
    """
    issues = []
    total = max(1, len(chapters))
    typo_pairs, typo_ctx = load_typo_dict()
    # 同名章的出现序号(按原始章名计) —— 与 cross_scan 的 ch_occ 同口径,
    # repair 靠它在跨文件取章时区分同名章。
    name_occ = {}
    occ_of = []
    for _n, _t in chapters:
        k = name_occ.get(_n, 0)
        occ_of.append(k)
        name_occ[_n] = k + 1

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
        # 水印/推广: 一处一条。INLINE_JUNK 是纯片段(网址、"本章未完"括注),
        # 按 offset 删与旧的整章 pat.sub 语义等价; AD_PATTERNS 是**整行**语义,
        # 删不删要靠 _is_ad_line 二次校验(历史毁数据事故的防线), 不能按 offset
        # 盲删 —— 只报不给决策, 交人工确认。
        seen_spans = set()
        for pat in INLINE_JUNK:
            for m in pat.finditer(text):
                if m.end() <= m.start() or (m.start(), m.end()) in seen_spans:
                    continue
                seen_spans.add((m.start(), m.end()))
                it = _is("local", "watermark", name,
                         "行内水印/推广片段: %s" % m.group(0)[:30],
                         "删除该片段")
                it["decision"] = _local_decision(
                    "l%d-w%d" % (i, len(seen_spans)), name, occ_of[i], text,
                    m.start(), m.end(), skeleton_file,
                    action="replace", new_text="", note="行内水印片段")
                it["local"] = True  # ★ 本地决策: AI 裁决不介入(量太大, 且无歧义)
                issues.append(it)
        ad_hits = set()
        for pat in AD_PATTERNS:
            for m in pat.finditer(text):
                ad_hits.add(m.group(0)[:30])
        if ad_hits:
            issues.append(_is("local", "watermark", name,
                              "检测到整行推广语: %s" % "、".join(list(ad_hits)[:3]),
                              "整行清理需人工确认"))
        dq, cq = text.count("“"), text.count("”")
        if abs(dq - cq) > _config.QUOTE_DIFF:
            issues.append(_is("local", "quote", name,
                              "中文引号不配对(“ %d 处 / ” %d 处, 差 %+d)"
                              % (dq, cq, dq - cq), None))
        if text.count("�") >= 3:
            issues.append(_is("local", "garbled", name,
                              "乱码字符 � ×%d, 疑似编码错误" % text.count("�"),
                              "换源重下该章"))
        # 错别字: 一处一条。上下文规则优先(决策 15) —— 落在上下文规则命中区间内
        # 的位置不自动替换("做为所欲为" 不能被 pairs 改成 "作为所欲为")。
        guard_spans = []
        for pat, _rep in typo_ctx:
            for m in pat.finditer(text):
                guard_spans.append((m.start(), m.end()))
        for wrong, right in typo_pairs:
            single = len(wrong) == 1          # 单字对只报不改(整章全换风险)
            pos = text.find(wrong)
            hit = 0
            while pos >= 0:
                end = pos + len(wrong)
                hit += 1
                # 落在上下文规则区间内的位置不自动替换("做为所欲为" 不能被
                # pairs 改成 "作为所欲为") —— 由下面的上下文规则循环单独报。
                if any(pos < ge and end > gs for gs, ge in guard_spans):
                    pos = text.find(wrong, end)
                    continue
                if single:
                    issues.append(_is(
                        "local", "typo", name,
                        "「%s」(单字, 需人工确认)" % wrong,
                        None, pair=(wrong, right)))
                else:
                    it = _is("local", "typo", name,
                             "「%s」应为「%s」" % (wrong, right),
                             "替换为「%s」" % right, pair=(wrong, right))
                    it["decision"] = _local_decision(
                        "l%d-t%d" % (i, hit), name, occ_of[i], text, pos, end,
                        skeleton_file, action="replace", new_text=right,
                        note="错字替换")
                    it["local"] = True  # ★ 本地决策: AI 裁决不介入
                    issues.append(it)
                pos = text.find(wrong, end)

    # 上下文规则: 命中即单独报一条(只报不改, 交人工定夺)
    for pat, rep in typo_ctx:
        for name, text in chapters:
            for m in pat.finditer(text):
                seg = text[max(0, m.start() - 4):m.end() + 4]
                issues.append(_is(
                    "local", "typo", name,
                    "上下文错字: …%s…" % seg,
                    ("改为「%s」" % rep) if rep else "需人工判断", pair=None))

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
            # 章号断档只报: 缺失章在本版本里不存在, 没有章头可定位, 补章要靠
            # cross_scan 的跨版本缺口(它带精确章名与来源文件)。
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


# ------------------------------------------------------- 交叉校验(v1.45.0) ----
# 决策表里 offset 的上下文: 前/后各 N 字。
_CTX = 12
# AI 附送上下文窗口: 差异 <10 词(≈20 归一字符) 时前后各 10 字, 否则 100 字。
CTX_SMALL = 10
CTX_LARGE = 100
DIFF_WORD_THRESHOLD = 20          # "≥10 词" 归一化为 ≥20 个归一字符
_ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _version_id(i):
    return _ALPHA[i] if i < len(_ALPHA) else "A%d" % (i + 1)


def _group_opcodes(opcodes):
    """把相邻的非 equal opcode 聚成"一处", 返回基准文本上的 [(start, end)]。

    一段 3000 字的整段改写算 1 处, 而不是几百个 1 字处 —— 否则报告膨胀到
    不可用, AI 调用也会爆量。
    """
    spans, cur = [], None
    for tag, i1, i2, _j1, _j2 in opcodes:
        if tag == "equal":
            if cur is not None:
                spans.append(cur)
                cur = None
            continue
        if cur is None:
            cur = [i1, i2]
        else:
            cur[1] = i2
    if cur is not None:
        spans.append(cur)
    return [(s, e) for s, e in spans]


def _chapter_index_src(chapters):
    """[(章头, 正文)] → 与 _chapter_index 同键的 {key: (章头, 原始正文)}。"""
    out, seen = {}, {}
    for title, text in chapters:
        key = _title_key(title) or norm_text(title)
        if not key:
            continue
        k = seen.get(key, 0)
        seen[key] = k + 1
        out[(key, k)] = (title, text)
    return out


def _chapter_occ(chapters, name, key):
    """该章在 chapters 里的"同名出现序号"(与 key 的出现序号同源, 但按**原始
    章名**计), 以及绝对下标。找不到回 (None, None)。

    repair 要跨文件取章: 决策表的 offset 相对逐章骨架文件, 而它要定位到全局
    骨架的章节表里 —— 绝对下标在两套文件间互不相干, 只有"同名第几次出现"
    才是可移植的键。
    """
    seen_key = {}
    occ = 0
    for i, (title, _t) in enumerate(chapters):
        k = _title_key(title) or norm_text(title)
        if not k:
            continue
        n = seen_key.get(k, 0)
        seen_key[k] = n + 1
        if (k, n) != key:
            if title == name:
                occ += 1
            continue
        if title != name:
            return None, None
        return occ, i
    return None, None


def _segment_for_span(clean_text, base_norm_seg, other_norm_seg, digits,
                      norm_enabled):
    """在一版清洗文本里取出"对应这一处差异"的原始片段。

    优先用**该版自己的**差异段归一文本找锚(它一定存在); 找不到再退回骨架
    的差异段(处理"这一版多一段/少一段"的空侧)。都锚不到返回空串 ——
    宁可少给文本, 不给错位的文本。
    """
    _c, c2r = align_normalize_indexed(clean_text)
    _e, _e2c, e2raw = norm_equiv_indexed(_c, digits=digits,
                                         enabled=norm_enabled, raw_of=c2r)
    for seg in (other_norm_seg, base_norm_seg):
        if not seg:
            continue
        pos = _e.find(seg)
        if pos < 0:
            continue
        a, b = raw_span_of_equiv(pos, pos + len(seg), e2raw)
        return clean_text[a:b]
    return ""


def cross_scan(group, on_progress=None, stop=None, norm_enabled=True,
               digits=False):
    """多版本逐章比对: **全量上报 + N 路打包**(v1.45.0 重写)。

    与旧实现的区别(旧的多数表决已删除):
      · 不再投票、不判"谁对谁错" —— 每处差异把所有版本文本一起打包, 交给
        AI/用户裁决(N 个版本给 N 个 keep_x 选项);
      · 取消"每章最多 3 条"与"≤4 字才算错字"两个上限: 归一后差 1 个字就成
        一处, 差多少字都报;
      · 差异按连续段聚成一处, 段内保留各版本原文;
      · 唯一保留的过滤是**全书体量闸**: 某版全书归一字数不到最大版的
        TEXT_RATIO → 进 excluded, 不进备选(防残缺镜像被选成正文)。局部缺章
        的版本不受影响。

    骨架 = 该章归一字数最多的版本。offset 由三级映射得到:
        原始骨架文本 → align_normalize 副本 → norm_equiv 归一文本 → 反查
    写进决策表的 offset **是原始骨架文本坐标**, repair 直接按它切片。
    """
    issues = []
    names = [Path(b["path"]).name for b in group]
    keyed = [{k: (t, align_normalize(x))
              for k, (t, x) in _chapter_index_src(b["chapters"]).items()}
             for b in group]
    # 全书归一长度: 体量闸唯一依据(必须看全书 —— 残缺版个别章可能完整)。
    volumes = [len(norm_equiv("".join(t for _n, t in b["chapters"]),
                              digits=digits, enabled=norm_enabled))
               for b in group]
    max_vol = max(volumes) if volumes else 0
    excluded_idx = {i for i, v in enumerate(volumes)
                    if max_vol > 0 and v < _config.TEXT_RATIO * max_vol}

    titles = {}
    for b in group:
        for title, text in b["chapters"]:
            key = _title_key(title) or norm_text(title)
            if key:
                titles.setdefault((key, 0), title)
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
        if len(have) < len(group):
            lack = [names[j] for j in range(len(group)) if key not in keyed[j]]
            if _should_have(key, group, keyed, have):
                owner = names[have[0]]
                issues.append(_is("cross", "gap", _label_display(key, titles),
                                  "缺章: %s 缺, %s 有正文"
                                  % ("、".join(lack), owner),
                                  "从 %s 补齐" % owner, file=lack))
                continue
        if len(have) < 2:
            continue

        def chap_len(j):
            return len(norm_equiv(keyed[j][key][1], digits=digits,
                                  enabled=norm_enabled))
        # 骨架: 该章归一字数最多的**可信**版本(平手取 group 顺序靠前的)
        eligible = [j for j in have if j not in excluded_idx]
        if len(eligible) < 2:
            # 只剩一版可信(或全被排除): 无可比对, 跳过
            continue
        # 被体量闸排除的版本(只用于写 excluded 提示, 不参与比对)
        dropped = [j for j in have if j in excluded_idx]
        skel = max(eligible, key=lambda j: (chap_len(j), -j))
        have = eligible
        variants = {j: norm_equiv(keyed[j][key][1], digits=digits,
                                  enabled=norm_enabled) for j in have}
        if len(set(variants.values())) == 1:
            continue

        # 三级映射(以骨架为准): 原始正文 → 清洗副本 → 归一文本
        raw_text = _chapter_index_src(group[skel]["chapters"]).get(
            key, (None, ""))[1]
        _clean, clean_to_raw = align_normalize_indexed(raw_text)
        _equiv, _e2c, e2raw = norm_equiv_indexed(
            _clean, digits=digits, enabled=norm_enabled, raw_of=clean_to_raw)

        base_equiv = variants[skel]
        others = [j for j in have if j != skel]
        spans = {}
        for j in others:
            sm = difflib.SequenceMatcher(None, base_equiv, variants[j],
                                         autojunk=False)
            for s, e in _group_opcodes(sm.get_opcodes()):
                spans.setdefault((s, e), []).append(j)

        for n, ((s, e), participants) in enumerate(sorted(spans.items()), 1):
            span_len = max(1, e - s)
            base_seg = base_equiv[s:e]
            per_version = []
            for pos, j in enumerate(have):
                txt = keyed[j][key][1]
                if j == skel:
                    seg = raw_text[raw_span_of_equiv(s, e, e2raw)[0]:
                                   raw_span_of_equiv(s, e, e2raw)[1]]
                else:
                    # 该版在这一处的差异段(相对骨架)
                    sm2 = difflib.SequenceMatcher(None, base_equiv,
                                                  variants[j], autojunk=False)
                    other_seg = ""
                    for tag, a1, a2, b1, b2 in sm2.get_opcodes():
                        if tag != "equal" and a1 <= s and a2 >= e:
                            other_seg = variants[j][b1:b2]
                            break
                    seg = _segment_for_span(txt, base_seg, other_seg,
                                            digits, norm_enabled)
                per_version.append({
                    "id": _version_id(pos),
                    "file": names[j],
                    "text": seg,
                    "is_skeleton": j == skel,
                })
            exc = [{"id": _version_id(j), "file": names[j],
                    "reason": "全书体量不足最大版 %d%%"
                              % int(_config.TEXT_RATIO * 100)}
                   for j in dropped]
            # offset: 归一坐标 → 原始骨架文本坐标(repair 直接按它切片)
            raw_start, raw_end = raw_span_of_equiv(s, e, e2raw)
            before_raw = raw_text[max(0, raw_start - _CTX):raw_start]
            after_raw = raw_text[raw_end:raw_end + _CTX]
            label = "、".join(names[j] for j in participants)
            issue = _is("cross", "typo" if span_len <= 4 else "para",
                        keyed[skel][key][0][:40],
                        "第%d处 差异[%s]: 骨架「%s」, 各版详见决策表"
                        % (n, label, (base_seg or "∅")[:24]),
                        None, file=names[skel])
            issue["decision"] = {
                "id": "c%d-d%02d" % (i, n),
                "ch": keyed[skel][key][0],
                # ★ 同名章的出现序号: cross_scan 用 (标题键, 出现序号) 区分同名章,
                # 但 ch 只留了章名字符串 —— repair 按名定位会恒落到第一个同名章
                # 上。绝对下标在两套文件间不可移植, "同名第几次出现"才是。
                "ch_occ": _chapter_occ(group[skel]["chapters"],
                                       keyed[skel][key][0], key)[0],
                "scope": "处",
                "action": "keep",          # 默认保留骨架, 等裁决覆盖
                "source": "本地",
                "text": raw_text[raw_start:raw_end],
                "confidence": None,
                "note": "",
                "context": {"before": before_raw, "after": after_raw},
                "offset": raw_start,       # ★ 原始骨架文本坐标
                "offset_end": raw_end,
                "norm_offset": s,          # 仅调试, 不得用于替换
                "versions": per_version,
                "excluded": exc,
            }
            issues.append(issue)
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


# ----------------------------------------------- AI 逐处裁决协议(v1.45.0) ---
# 与上面的 ai_scan(找问题) 是三套不同用途: ai_scan 扫单版本正文找语病;
# 这里对**交叉校验的每一处差异**做唯一裁决(选哪一版 / 全删 / 自己写)。
AI_DECISION_SYSTEM = (
    "你是中文网络小说的校对员。每个待裁决项给出同一处文字在若干版本里的"
    "写法, 以及前后文。请判断应保留哪个版本, 或者把这一处全部删除, 或者"
    "自己给出最终文字。\n"
    "严格只输出 JSON 数组, 每项字段固定为 id / decision / custom_text / "
    "confidence:\n"
    '  {"id":"c1-d01","decision":"keep_B","custom_text":"No","confidence":0.9}\n'
    "decision 取值只能是 keep_<版本ID>(如 keep_A / keep_B / keep_C…)、"
    "drop_all、或 No。\n"
    "decision 不是 No 时, custom_text 必须写成字符串 \"No\";\n"
    "decision 是 No 时, custom_text 必须是这一处的最终正文(不要任何解释)。\n"
    "输出顺序必须与输入顺序完全一致, 数量必须等于输入数量。\n"
    "不要输出 JSON 以外的任何内容, 不要 Markdown 围栏, 不要推理过程。"
)
AI_DECISION_MODES = ("keep", "drop_all", "No")


def _decision_prompt_items(decisions):
    """把决策表条目编排成 AI 输入文本(按"处", 上下文窗口按差异长度分档)。"""
    parts = []
    for d in decisions:
        span = d.get("text") or ""
        n = len(norm_equiv(span))
        w = CTX_SMALL if n < DIFF_WORD_THRESHOLD else CTX_LARGE
        before = (d.get("context") or {}).get("before") or ""
        after = (d.get("context") or {}).get("after") or ""
        before = before[-w:]
        after = after[:w]
        lines = ["【%s】章节: %s" % (d["id"], d.get("ch") or "")]
        for v in d.get("versions") or []:
            lines.append("  %s (%s)%s: %s" % (
                v["id"], v.get("file") or "",
                " [骨架]" if v.get("is_skeleton") else "",
                (v.get("text") or "∅")))
        if d.get("excluded"):
            lines.append("  另有残缺版本未列入选项: %s" % "、".join(
                x.get("file") or "" for x in d["excluded"]))
        lines.append("  前文: …%s" % before)
        lines.append("  后文: %s…" % after)
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def parse_ai_decisions(content, expect_ids, id_to_versions=None):
    """解析 AI 裁决输出。极严: 任何一条不合规就整批返回 None。

    合规要求:
      · 能取出 JSON 数组(容忍 ```json 围栏与前后废话);
      · 数量等于 expect_ids;
      · 顺序与 expect_ids 完全一致(逐位相等);
      · 每项是 dict, 且含 id / decision / custom_text 三个键;
      · decision 形如 keep_<X>(X 必须存在于该条的 versions, 见 id_to_versions)、
        drop_all、或 No;
      · decision != No 时 custom_text 必须等于 "No"(字符串, 区分大小写);
      · decision == No 时 custom_text 必须是非空字符串。

    id_to_versions: {decision_id: [version_id, ...]}, 用于校验 keep_<X> 的 X
    是否真的存在。不传则只校验 X 非空。
    返回 [{id, decision, custom_text, confidence}] 或 None。
    """
    ids = list(expect_ids or [])
    t = re.sub(r"```(?:json)?", "", content or "")
    lft, rgt = t.find("["), t.rfind("]")
    if lft < 0 or rgt <= lft:
        return None
    try:
        data = json.loads(t[lft:rgt + 1])
    except Exception:
        return None
    if not isinstance(data, list) or len(data) != len(ids):
        return None
    out = []
    for pos, it in enumerate(data):
        if not isinstance(it, dict):
            return None
        did = str(it.get("id") or "")
        if did != str(ids[pos]):
            return None
        dec = str(it.get("decision") or "").strip()
        ctext = it.get("custom_text")
        if dec == "No":
            if not isinstance(ctext, str) or not ctext.strip():
                return None
        elif dec == "drop_all" or dec.startswith("keep_"):
            if dec.startswith("keep_"):
                vid = dec[len("keep_"):]
                if not vid:
                    return None
                if id_to_versions is not None:
                    allowed = {str(v) for v in (id_to_versions.get(did) or [])}
                    if vid not in allowed:
                        return None
            if ctext != "No":
                return None
        else:
            return None
        conf = it.get("confidence")
        if not isinstance(conf, (int, float)):
            conf = None
        out.append({"id": did, "decision": dec,
                    "custom_text": ctext, "confidence": conf})
    return out


# 错误页/异常页关键词: 混进这类文本说明抓的是错误页, 不能当正文。
_ERROR_PAGE_WORDS = ("404", "页面不存在", "页面未找到", "您访问的页面",
                     "验证码", "访问过于频繁", "请稍后再试", "站点已关闭",
                     "该页面无法访问", "Not Found", "Forbidden", "Access Denied")


def validate_decision(decision, versions):
    """本地安全校验: 不通过返回 (False, 原因); 通过返回 (True, None)。

    检查项(决策 8):
      · 空/纯空白;
      · 错误页关键词;
      · 长度 > 该处原文(骨架)的 3 倍, 或 < 原文的 10%(原文为空时跳过长下限);
      · JSON/Markdown 残留(以 { [ ``` 开头)。
    """
    text = decision.get("custom_text")
    if decision.get("decision") != "No":
        return True, None                # keep_x / drop_all 的文本来自原文, 不校验
    if not isinstance(text, str) or not text.strip():
        return False, "正文为空"
    if any(w in text for w in _ERROR_PAGE_WORDS):
        return False, "含错误页关键词"
    stripped = text.lstrip()
    if stripped.startswith(("{", "[", "```", "#")):
        return False, "疑似 JSON/Markdown 残留"
    base = ""
    for v in versions or []:
        if v.get("is_skeleton"):
            base = v.get("text") or ""
            break
    if base:
        nb, nt = len(norm_equiv(base)), len(norm_equiv(text))
        if nt > nb * 3:
            return False, "长度超过原文 3 倍"
        if nt < nb * 0.1:
            return False, "长度不足原文 10%"
    return True, None


def _chunk_decisions(decisions, max_chars=None):
    """把决策表条目按 AI_MAX_CHARS 打包(一条一个单位, 不拆条目)。"""
    limit = _config.AI_MAX_CHARS if max_chars is None else max_chars
    batches, cur, used = [], [], 0
    for d in decisions:
        cost = len(_decision_prompt_items([d]))
        if cur and used + cost > limit:
            batches.append(cur)
            cur, used = [], 0
        cur.append(d)
        used += cost
    if cur:
        batches.append(cur)
    return batches


def ai_decide(decisions, cfg, emit=None, stop=None, gate=None):
    """并发送 AI 逐处裁决。返回 (decisions_out, rejected, fails)。

    decisions_out: 决策表条目(已应用 AI 结果, 或保留骨架+未采纳)。
    rejected: 本地安全校验两次都没过的条数(不写正文, 只旁注)。
    fails: 批次级失败(请求异常)的次数。

    失败重发一次(附失败原因); 仍不通过 → 保留骨架 + note="未采纳 AI"。不阻塞。
    """
    if not decisions:
        return [], 0, 0
    if not (cfg.get("url") and cfg.get("model")):
        return list(decisions), 0, 0

    def log(msg):
        if emit:
            try:
                emit(("log", msg))
            except Exception:
                pass

    batches = _chunk_decisions(decisions)
    results = [None] * len(batches)
    rejected_ct = [0]
    fail_ct = [0]
    lock = threading.Lock()
    done = [0]

    def ask(batch, extra=""):
        user = _decision_prompt_items(batch)
        if extra:
            user += "\n\n上一次输出不合规: %s\n请严格按格式重发。" % extra
        out = ai_request(cfg, [{"role": "system", "content": AI_DECISION_SYSTEM},
                               {"role": "user", "content": user}],
                         max_tokens=4000)
        ids = [d["id"] for d in batch]
        idmap = {d["id"]: [v.get("id") for v in (d.get("versions") or [])]
                 for d in batch}
        parsed = parse_ai_decisions(out, ids, id_to_versions=idmap)
        if parsed is None:
            return None, "输出不是合法的判决 JSON 数组(数量/顺序/id/字段不符)"
        return parsed, ""

    def run_one(bi):
        while gate is not None and gate():
            time.sleep(0.2)
        if stop is not None and stop.is_set():
            return bi, None
        batch = batches[bi]
        try:
            parsed, why = ask(batch)
            if parsed is None:
                parsed, why = ask(batch, why)       # 重发一次
        except Exception as e:
            # 请求异常(网络/额度/格式)也算批次失败 —— 重发一次仍失败则放弃该批
            try:
                parsed, why = ask(batch, "请求失败: %s" % e)
            except Exception:
                return bi, ("fail", str(e)[:120])
        if parsed is None:
            return bi, ("fail", why)
        # 逐条本地安全校验(不通过的只记 rejected, 保留骨架)
        applied, rej = [], 0
        for d, p in zip(batch, parsed):
            nd = dict(d)
            nd["source"] = "AI"
            nd["confidence"] = p.get("confidence")
            dec = p["decision"]
            if dec.startswith("keep_"):
                vid = dec[len("keep_"):]
                seg = next((v.get("text") or "" for v in d.get("versions") or []
                            if str(v.get("id")) == vid), None)
                if seg is None:
                    rej += 1
                    nd["note"] = "未采纳 AI"
                else:
                    nd["action"], nd["text"] = "keep", seg
                    nd["note"] = "AI 选 %s" % vid
            elif dec == "drop_all":
                ok, why2 = validate_decision({"decision": "No", "custom_text": ""},
                                             d.get("versions"))
                nd["action"], nd["text"] = "replace", ""
                nd["note"] = "AI 判为整处删除"
            else:                               # No
                ok, why2 = validate_decision(p, d.get("versions"))
                if not ok:
                    ok2, why2 = (False, why2)
                    # 单条重发代价太高: 直接记 rejected(决策 8 允许"不阻塞")
                    rej += 1
                    nd["action"], nd["text"] = "keep", nd.get("text") or ""
                    nd["note"] = "未采纳 AI(%s)" % why2
                else:
                    nd["action"], nd["text"] = "No", p["custom_text"]
                    nd["note"] = "AI 自写"
            applied.append(nd)
        return bi, ("ok", applied, rej)

    with ThreadPoolExecutor(max_workers=max(1, _config.AI_CONCURRENCY)) as ex:
        futs = [ex.submit(run_one, i) for i in range(len(batches))]
        for fut in as_completed(futs):
            if stop is not None and stop.is_set():
                for f in futs:
                    f.cancel()
                break
            try:
                bi, res = fut.result()
            except Exception:
                bi, res = None, ("fail", "请求异常")
            with lock:
                if bi is not None:
                    results[bi] = res
                    if res and res[0] == "fail":
                        fail_ct[0] += 1
                    elif res and res[0] == "ok":
                        rejected_ct[0] += res[2]
                done[0] += 1
                if emit:
                    try:
                        emit(("arprog", ("逐处裁决", done[0], len(batches), "AI 裁决")))
                    except Exception:
                        pass

    out = []
    for bi, res in enumerate(results):
        if res and res[0] == "ok":
            out.extend(res[1])
        else:
            # 整批失败: 该批所有条目保留骨架 + 未采纳
            for d in batches[bi]:
                nd = dict(d)
                nd["source"] = "AI"
                nd["action"] = "keep"
                nd["note"] = "未采纳 AI(批次失败)"
                out.append(nd)
    if fail_ct[0]:
        log("[注意] %d/%d 个 AI 裁决批次失败, 相关处保留骨架原文"
            % (fail_ct[0], len(batches)))
    return out, rejected_ct[0], fail_ct[0]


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

    正文不足 size*3 时按实际长度缩短片段与采样数, 不留空集: 空集会让短书
    永远归不了组(只在不足 3×size 的小样本, 实战里多见于试读/残缺源)。
    """
    body = norm_text("".join(t for _, t in book["chapters"]))
    if not body:
        return (set(), body)
    size = min(size, max(16, len(body) // 3))
    step = max(1, len(body) // (n + 1))
    segs = {body[i * step:i * step + size] for i in range(1, n + 1)
            if body[i * step:i * step + size]}
    return (segs, body)


def _same_book(feat_a, feat_b, ratio=0.5):
    """两份文件的采样段互相命中 ratio 以上 → 判为同一本书。

    比对对象是对方的**完整归一正文**, 不是对方的采样段清单: 两边采样位置
    不同, 片段对片段几乎不可能重合。

    两个方向任一命中即算同书: 短版本(如某站只有前 50 章)的采样点全在书头,
    长版本的采样点分布到全书, 反向比对必然落空 —— 只看单向会让"哪个文件排
    在前面"决定归组结果。判定阈值按两侧采样段数的较小值算, 不因长版采样点
    多而抬高门槛。
    """
    segs_a, body_a = feat_a
    segs_b, body_b = feat_b
    if not segs_a or not segs_b or not body_a or not body_b:
        return False
    need = max(2, int(min(len(segs_a), len(segs_b)) * ratio))
    hit = max(sum(1 for s in segs_a if s in body_b),
              sum(1 for s in segs_b if s in body_a))
    return hit >= need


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


def _ai_decide_issues(issues, cfg, on_progress=None, stop=None, gate=None):
    """对交叉校验产出的决策表条目跑 AI 裁决, 结果写回同一批 issue。

    返回: 逐处裁决的汇总 issue(ardone 计数用) + 无法裁决的原因提示。
    真正的产物是**原地更新** issues 里那些带 decision 的条目 —— 修复阶段
    读报告里的决策表即可。
    """
    targets = [it for it in issues
               if isinstance(it.get("decision"), dict) and not it.get("local")]
    if not targets:
        return []
    decisions = [it["decision"] for it in targets]
    out, rejected, fails = ai_decide(decisions, cfg, emit=None, stop=stop,
                                    gate=gate)
    # 按 id 回写(顺序在 ai_decide 里保持, 但用 id 更稳)
    by_id = {d.get("id"): d for d in out}
    for it in targets:
        nd = by_id.get(it["decision"].get("id"))
        if nd is not None:
            it["decision"] = nd
    extra = []
    if rejected:
        extra.append(_is("ai", "parse_warn", "AI 裁决",
                         "%d 处 AI 输出未通过本地安全校验, 已保留骨架原文"
                         % rejected, None))
    if fails:
        extra.append(_is("ai", "parse_warn", "AI 裁决",
                         "%d 批 AI 裁决请求失败, 相关处保留骨架原文" % fails,
                         None))
    return extra


def review_run(paths, mode, emit, stop=None, report_dir=None, gate=None,
               ai=False, norm=None):
    """校验编排入口(server / cli 工作线程调用)。

    paths: 成品文件路径列表; mode: "local" | "cross"(多源交叉)。
    ai: 是否启用 AI 逐处裁决(仅 cross 有意义)。
    gate: 暂停门闸(AI 批次开跑前等待)。
    norm: {"enabled": bool, "digits": bool} 归一化口径(v1.45.0);
          缺省 enabled=True, digits=False。生成的决策表 offset 依赖它,
          所以必须写进报告供修复阶段复用。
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
    norm_cfg = {"enabled": True, "digits": False}
    if isinstance(norm, dict):
        norm_cfg["enabled"] = bool(norm.get("enabled", True))
        norm_cfg["digits"] = bool(norm.get("digits", False))

    for title, group in groups:
        if stop is not None and stop.is_set():
            break
        primary = max(group, key=lambda b: len(b["chapters"]))
        primary_file = Path(primary["path"]).name
        all_issues = []
        ai_on = bool(cfg.get("url") and cfg.get("model"))

        def prog(done, total, stage):
            emit(("arprog", (title, done, total, stage)))

        try:
            prog(1, 3, "章节分类")
            # 单版本书: 章号/页数差异不可判, 不报 gap (v1.43 定稿)。
            # skeleton_file 告诉 repair: 本地决策的 offset 是相对哪个文件的正文
            # (本地规则只扫 primary, 它的 offset 只能切 primary 的章)。
            all_issues.extend(local_scan(title, primary["chapters"],
                                         on_progress=prog, stop=stop,
                                         include_gap=len(group) >= 2,
                                         skeleton_file=primary_file))
            if mode == "cross":
                prog(2, 3, "章节对比")
                if len(group) >= 2:
                    all_issues.extend(cross_scan(
                        group, on_progress=prog, stop=stop,
                        norm_enabled=norm_cfg["enabled"],
                        digits=norm_cfg["digits"]))
                else:
                    emit(("log", "[注意] 《%s》只有 1 个版本, 跳过多源交叉"
                                "(搜索页同名书选多个源下载即可凑版本)" % title))
                prog(3, 3, "AI 裁决" if ai_on else "分类型人工处理")
                if ai_on:
                    all_issues.extend(_ai_decide_issues(
                        all_issues, cfg, on_progress=prog, stop=stop,
                        gate=gate))
        except Exception as e:
            emit(("arerr", "《%s》校验失败: %s" % (title, e)))
            continue

        counts = {}
        # 本地规则与 AI 审校只扫主版本, 它们的问题都归主版本; 交叉校验的问题
        # 已自带 file (具体出错版本 / 缺章的版本)。
        for it in all_issues:
            counts[it["engine"]] = counts.get(it["engine"], 0) + 1
            it.setdefault("file", [primary_file])
            emit(("arhit", (title, it)))
        versions = [Path(b["path"]).name for b in group]
        rp = _report_path(title, report_dir, versions=versions)
        _write_report(rp, {
            "version": 1,
            "title": title, "mode": mode, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "versions": versions,
            "norm": norm_cfg,
            # v1.44.2: 带上绝对路径 —— 前端「应用修复」要用。
            "paths": [str(Path(b["path"]).resolve()) for b in group],
            "counts": counts, "issues": all_issues})
        emit(("ardone", (title, len(all_issues), str(rp), counts)))
