# -*- coding: utf-8 -*-
"""core.merge —— 多版本合并成一本校对版书稿。

背景: 校验(review)原本只出差异清单, 不产出成品。多源下载后用户手里是
N 个版本 + 一份问题表, 还得手工拼。本模块负责把 N 个版本合成一本。

分层设计(每层单一职责, 便于单测):
  1. load_clean(path)          编码探测 + 乱码修复 + 标点归一 → 干净文本
  2. parse_chapters(text)      文本 → [(章头, 正文)]  (复用 review 的章头规则)
  3. diff_segments(a, b)       两段文本的字符级差异(dmp), 供 HTML 高亮
  4. pick_base(books)          选底本(章数最多 → 字数最多)
  5. merge_group(paths)        主干合并: 补缺章 / 缝合段 / 替换残缺章
  6. collect_suspicious(...)   提取争议块(实质差异 / 拼接处 / 疑似错字)
  7. ai_refine(blocks, cfg)    线程池并发请 AI 修争议块(可关)
  8. write_outputs(...)        写出合并书 + HTML 高亮报告 + 处理日志

设计取向:
  * 不在合并链路里改 review 的既有行为 —— review 的 read_book/_chapter_index
    仍服务于差异清单, 合并用自己的一套, 互不影响。
  * AI 是可选增强: 关掉开关时只跑纯代码合并, 完全离线可用。
  * 不引入 asyncio/aiohttp: 后端现有 AI 调用就是 requests + 线程池
    (core.review.AI_CONCURRENCY), 再引一套异步运行时只会增加维护成本。
"""
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from legado.export import safe_name

# ---- 可选依赖: 缺了要能降级, 不能 import 就崩 ----
try:
    from charset_normalizer import from_bytes as _cn_from_bytes
    HAS_CHARSET_NORMALIZER = True
except Exception:                                  # pragma: no cover
    _cn_from_bytes = None
    HAS_CHARSET_NORMALIZER = False

try:
    import ftfy as _ftfy
    HAS_FTFY = True
except Exception:                                  # pragma: no cover
    _ftfy = None
    HAS_FTFY = False

try:
    from diff_match_patch import diff_match_patch as _DMP
    HAS_DMP = True
except Exception:                                  # pragma: no cover
    _DMP = None
    HAS_DMP = False

from core import config as _config
from core.review import is_chapter_head, norm_text, strip_chap_prefix

# ---------------------------------------------------------------- 常量 ----
# 编码兜底顺序: 探测失败时按此序试, 每个都用 errors='replace'(不丢字节但可读)
_FALLBACK_ENCODINGS = ("utf-8", "gbk", "gb18030", "big5")
# 底本章"残缺"判定: 字数低于其它版本该章平均值的该比例 → 整章替换
STUB_RATIO = 0.7
# 段落对齐相似度阈值: 低于此值视为"不同段", 不参与缝合
PARA_SIMILARITY = 0.6
# 段落被判定为"争议"的字数差比例阈值
SUSPICIOUS_LEN_RATIO = 0.3
# 极短段落(空行/分隔符残留)视为缺失, 允许用别的版本补
MIN_PARA_CHARS = 20
# AI 上下文长度(前后各取这么多字), 与产品要求一致
CONTEXT_CHARS = 200


# ============================================================ 1. 编码清洗 ==
def detect_encoding(raw):
    """探测字节串编码。返回 (编码名, 置信度)。

    charset_normalizer 比 chardet 更准(尤其短文本和中日韩), 但它对极短
    或纯 ASCII 文本会返回 None —— 此时按 utf-8 处理即可。
    """
    if not HAS_CHARSET_NORMALIZER or not raw:
        return "utf-8", 0.0
    try:
        best = _cn_from_bytes(raw).best()
        if best is None:
            return "utf-8", 0.0
        return (best.encoding or "utf-8"), float(best.percent_chaos or 0) and \
            (100.0 - float(best.percent_chaos)) / 100.0
    except Exception:
        return "utf-8", 0.0


def decode_bytes(raw):
    """字节串 → 文本。先探测, 失败按兜底表 errors='replace' 硬解。

    为什么不用 errors='ignore': ignore 会静默丢字节, 读出来是一份"看着正常
    但缺字"的文本 —— 比报错更糟。replace 至少留下 U+FFFD 让后续能发现。
    """
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    enc, _conf = detect_encoding(raw)
    try:
        return raw.decode(enc)
    except (UnicodeDecodeError, LookupError):
        pass
    for enc in _FALLBACK_ENCODINGS:
        try:
            return raw.decode(enc, errors="replace")
        except Exception:
            continue
    return raw.decode("utf-8", errors="replace")


# 标点归一表: 全角数字/字母 → 半角, 统一省略号与破折号。
# 只归一"排版层面的差异", 不动中文标点本身(引号/顿号保留原样)。
_PUNCT_MAP = {
    "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
    "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
    "Ａ": "A", "Ｂ": "B", "Ｃ": "C", "Ｄ": "D", "Ｅ": "E",
    "ａ": "a", "ｂ": "b", "ｃ": "c", "ｄ": "d", "ｅ": "e",
    "．": ".", "％": "%", "＆": "&", "＃": "#", "＠": "@",
}
_PUNCT_TABLE = str.maketrans(_PUNCT_MAP)


def normalize_text(text):
    """标点归一 + 空行压缩。不改变文字内容, 只消排版差异。"""
    if not text:
        return ""
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    t = t.translate(_PUNCT_TABLE)
    t = re.sub(r"\.{3,}", "……", t)        # 三个以上英文句点 → 中文省略号
    t = re.sub(r"…{2,}", "……", t)         # 多个省略号收敛成一对
    t = re.sub(r"-{3,}|—{3,}", "——", t)    # 连字符串 → 中文破折号
    t = re.sub(r"[ \t]+\n", "\n", t)       # 行尾空白
    t = re.sub(r"\n{3,}", "\n\n", t)       # 三个以上换行压成两个
    return t.strip()


def load_clean(path):
    """读文件 → 干净文本(str)。编码探测 + ftfy 修乱码 + 标点归一。"""
    raw = Path(path).read_bytes()
    text = decode_bytes(raw)
    if HAS_FTFY and "�" in text or (HAS_FTFY and _looks_mojibake(text)):
        try:
            text = _ftfy.fix_text(text)
        except Exception:
            pass
    return normalize_text(text)


def _looks_mojibake(text, sample=4000):
    """粗判是否可疑乱码: 常见乱码片段命中即认为是。"""
    head = text[:sample]
    for marker in ("锟斤拷", "烫烫烫", "屯屯屯", "Ã", "â€", "ï¿½"):
        if marker in head:
            return True
    return False


# ============================================================ 2. 章节解析 ==
def parse_chapters(text):
    """干净文本 → [(章头, 正文)]。

    章头规则复用 core.review.is_chapter_head(已覆盖"第N章"/"第X乐章"/
    中文逗号分隔/无空格分隔等形态)。

    相邻重复章头要去重 —— 三种形态都要覆盖:
      ① 同一行原样印两遍("第1章 甲" / "第1章 甲")
      ② 顶格一次 + 正文首行缩进再抄一次
      ③ 同一章两种写法("第1章 伊恩" 与 "第1章伊恩"): 归一后相同,
         但 norm_text 不去空格差异以外的差别不在这里 —— 必须用
         chapter_key(去掉序号前缀+归一) 比较, 否则一条章会被拆成两条,
         实测《高天之上》因此虚报 946 个重复章。
    """
    lines = text.splitlines()
    heads = []
    seen_keys = []
    seen_nos = {}
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not is_chapter_head(s):
            continue
        k = chapter_key(s)
        no = chapter_no(s)
        # "同一章印两遍"才跳过 —— 必须**章号和标题都相同**。
        # 只比标题会误删真章: 第10章叫"窥探"、第11章也叫"窥探"(同作者常用
        # 同名章), 实测《高天之上》因此整章丢失、正文被并进上一章。
        if heads and seen_keys and k == seen_keys[-1]:
            prev_no = chapter_no(heads[-1][1])
            if prev_no is None or no is None or prev_no == no:
                continue
        # 同章号已在前面出现过(不管隔多远) → 也是重复。
        # 站点常把一章印两遍、用不同写法("第11章 窥探" / "第11章窥探"),
        # 且中间可能夹着别的章, 只比相邻章头抓不住(实测残留 132 个)。
        # 但**分卷重启章号**是合法的(第二卷第1章 ≠ 第一卷第1章), 所以
        # 还要求标题相似才判重, 避免把不同卷的同号章误删。
        if no is not None and no in seen_nos:
            prev = seen_nos[no]
            if _titles_alike(prev, s):
                continue
        heads.append((i, s))
        seen_keys.append(k)
        if no is not None:
            seen_nos[no] = s
    out = []
    for k, (i, title) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        body_lines = lines[i + 1:end]
        # 正文首行常把章头再抄一遍(可能还是另一种写法: "第1章 伊恩" 下面
        # 紧跟 "第1章伊恩"), 必须剥掉 —— 否则合并后的成书里会有成倍的
        # 伪章头, 阅读器和后续校验都会把它当成新章节。
        tkey = chapter_key(title)
        while body_lines:
            first = body_lines[0].strip()
            if not first:
                body_lines.pop(0)
                continue
            if is_chapter_head(first) and chapter_key(first) == tkey:
                body_lines.pop(0)       # 重复章头, 丢掉
                continue
            break
        body = "\n".join(body_lines).strip()
        out.append((title, body))
    return out


def read_version(path):
    """读一个版本 → {title, path, name, chapters:[(章头,正文)], chars}。"""
    text = load_clean(path)
    chapters = parse_chapters(text)
    total = sum(len(norm_text(t)) for _, t in chapters)
    p = Path(path)
    return {
        "title": re.sub(r"__.*$", "", p.stem),   # 去掉 "__源名" 后缀
        "name": p.name,
        "path": str(p),
        "chapters": chapters,
        "chars": total,
    }


def chapter_key(title):
    """跨版本对齐键: 去掉"第N章"前缀后的归一标题。

    与 core.review._title_key 同口径, 但这里独立实现, 避免合并链路
    依赖 review 的内部函数(后者改动会波及合并)。
    """
    return norm_text(strip_chap_prefix(title))


def chapter_no(title):
    """章号(int)或 None —— 用于按序号兜底对齐。"""
    from core.review import chap_no
    return chap_no(title)


def _strip_foreign_headings(title, body):
    """剔掉正文中"不属于本章"的章头行及其重复行。

    只删章头行本身(以及紧随的重复章头), 不动正文内容 —— 目的是让成书里
    每章只有一个章头。这种情况来自底本原文的章界错误(下一章的章头连
    正文一起被吞进上一章), 内容本身不丢, 只是原本该独立成章的标题行
    不该留在上一章正文里。
    """
    if not body:
        return body
    tkey = chapter_key(title)
    out = []
    for ln in body.splitlines():
        s = ln.strip()
        if is_chapter_head(s) and chapter_key(s) != tkey:
            continue        # 别的章的章头行, 不属于本章正文
        out.append(ln)
    # 压缩因删除产生的多余空行
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _strip_inline_heading(title, body):
    """剥掉正文里重复的章头行(可能与 title 写法不同: "第1章 伊恩"/"第1章伊恩")。

    parse 阶段已处理过一次, 但 stitch/replace 换进来的正文来自别的版本,
    可能自带章头 —— 不剥的话成书里会出现成倍的伪章头(实测 1106 章的书
    写出 1226 个章头)。
    """
    if not body:
        return body
    tkey = chapter_key(title)
    lines = body.splitlines()
    while lines:
        first = lines[0].strip()
        if not first:
            lines.pop(0)
            continue
        if is_chapter_head(first) and chapter_key(first) == tkey:
            lines.pop(0)
            continue
        break
    return "\n".join(lines).strip()


def _titles_alike(a, b):
    """两行章头是否"同一章"(容忍空格/标点差异, 但不同标题算不同章)。

    用于同章号去重时排除"分卷重启章号": 第一卷第1章"序幕"与第二卷第1章
    "抵达"章号相同但标题不同, 不能当重复删掉。
    """
    import difflib
    ka, kb = chapter_key(a), chapter_key(b)
    if ka == kb:
        return True
    if not ka or not kb:
        return False
    return difflib.SequenceMatcher(None, ka, kb, autojunk=False).ratio() >= 0.8


# ============================================================ 3. 差异层 ==
def diff_segments(a, b, cleanup=True):
    """两段文本的字符级差异 → [{op, text}]。

    op ∈ equal/insert/delete。
    **注意**: dmp 做的是字符级 diff, 不做段落对齐。段落对齐在
    align_paragraphs() 里用 difflib 相似度完成, 对齐后逐对调用本函数。

    dmp 的 diff_cleanupSemantic 会合并碎片化差异, 让结果更适合人读,
    但也可能吞掉"一两个字"的细微差别 —— 判"是否同一段"用原始相似度,
    只有生成展示用数据时才 cleanup。
    """
    if not HAS_DMP:
        # 降级: 无 dmp 时用一个极简实现, 保证功能可用
        if a == b:
            return [{"op": "equal", "text": a}] if a else []
        return [{"op": "delete", "text": a}, {"op": "insert", "text": b}]
    dmp = _DMP()
    diffs = dmp.diff_main(a or "", b or "")
    if cleanup:
        dmp.diff_cleanupSemantic(diffs)
    names = {0: "equal", -1: "delete", 1: "insert"}
    return [{"op": names[op], "text": txt} for op, txt in diffs]


def paragraph_similarity(a, b):
    """两段的相似度 0..1(用归一文本的 difflib ratio)。"""
    import difflib
    na, nb = norm_text(a), norm_text(b)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    return difflib.SequenceMatcher(None, na, nb, autojunk=False).ratio()


def _split_paras(text):
    """正文 → 段落列表(按空行切, 去空段)。"""
    if not text:
        return []
    parts = re.split(r"\n\s*\n", text)
    return [p.strip() for p in parts if p.strip()]


def align_paragraphs(a_paras, b_paras):
    """段落对齐 → [(i, j) 或 (i, None) 或 (None, j)]。

    用 difflib 的 SequenceMatcher 在"段落序列"上对齐(不是字符级),
    相似度不足的段落视为插入/删除。这样 dmp 只需处理已配对的段落。
    """
    import difflib
    sm = difflib.SequenceMatcher(None, a_paras, b_paras, autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                pairs.append((i1 + k, j1 + k))
        elif tag == "replace":
            # 逐段配对, 相似度够的算"同段", 不够的各自单列
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                i, j = i1 + k, j1 + k
                if paragraph_similarity(a_paras[i], b_paras[j]) >= PARA_SIMILARITY:
                    pairs.append((i, j))
                else:
                    pairs.append((i, None))
                    pairs.append((None, j))
            for k in range(n, i2 - i1):
                pairs.append((i1 + k, None))
            for k in range(n, j2 - j1):
                pairs.append((None, j1 + k))
        elif tag == "delete":
            for k in range(i1, i2):
                pairs.append((k, None))
        elif tag == "insert":
            for k in range(j1, j2):
                pairs.append((None, k))
    return pairs


# ============================================================ 4. 选底本 ==
def pick_base(versions):
    """选底本: 章数最多优先, 章数相同取字数最多。

    返回 (base_version, sorted_others)。others 按"与底本的互补价值"降序
    —— 简单起见按字数降序: 越完整的版本越可能补到底本缺的内容。
    """
    if not versions:
        raise ValueError("没有可合并的版本")
    base = max(versions, key=lambda v: (len(v["chapters"]), v["chars"]))
    others = sorted((v for v in versions if v is not base),
                    key=lambda v: -v["chars"])
    return base, others


# ============================================================ 5. 主干合并 ==
def merge_group(paths, emit=None, stop=None):
    """N 个版本 → 合并后章节序列 + 统计。

    返回 (merged, stats, suspicion_pool):
      merged: [(章头, 正文)]  按底本章序, 补入的章按插入位置放
      stats:  各类计数(供报告)
      suspicion_pool: 争议块候选(交给 collect_suspicious 细筛)
    """
    def log(msg):
        if emit:
            emit(("log", msg))

    versions = [read_version(p) for p in paths]
    if stop is not None and stop.is_set():
        return [], {}, []
    base, others = pick_base(versions)
    log("底本: %s(%d 章 / %d 字), 另有 %d 版可参照"
        % (base["name"], len(base["chapters"]), base["chars"], len(others)))

    stats = {"versions": len(versions), "base": base["name"],
             "base_chapters": len(base["chapters"]), "base_chars": base["chars"],
             "filled_chapters": 0, "replaced_chapters": 0,
             "stitched_paras": 0, "total_chapters": 0, "total_chars": 0}

    # --- 建索引: 每个版本 章键 → (章头, 正文) ---
    def index_of(ver):
        d = {}
        for title, body in ver["chapters"]:
            k = chapter_key(title)
            if k and k not in d:
                d[k] = (title, body)
        return d

    idx_others = [(v, index_of(v)) for v in others]

    # --- 第一轮: 遍历底本章节, 做补缺与替换 ---
    merged = []          # [(title, body, source_tag)]
    suspicion = []
    for pos, (title, body) in enumerate(base["chapters"]):
        if stop is not None and stop.is_set():
            break
        key = chapter_key(title)
        base_len = len(norm_text(body))
        # 收集其它版本同名章的候选
        cands = []
        for ver, idx in idx_others:
            got = idx.get(key)
            if got:
                cands.append((ver, got[1], len(norm_text(got[1]))))

        chosen_body, tag = body, "base"
        if cands:
            lens = [c[2] for c in cands if c[2] > 0]
            avg_other = sum(lens) / len(lens) if lens else 0
            # --- 残缺替换: 底本这章明显短于其它版本平均 → 整章换最全的 ---
            if avg_other > 0 and base_len < avg_other * STUB_RATIO:
                best = max(cands, key=lambda c: c[2])
                chosen_body, tag = best[1], "replaced"
                stats["replaced_chapters"] += 1
            else:
                # --- 段落级缝合: 底本缺失/极短的段, 用其它版本补 ---
                stitched, changed = _stitch_paragraphs(body, cands)
                if changed:
                    chosen_body, tag = stitched, "stitched"
                    stats["stitched_paras"] += changed
        # 争议候选: 本章存在实质差异的配对段落
        for ver, other_body, _n in cands:
            pair = _suspicious_by_len(title, body, other_body)
            if pair:
                suspicion.extend(pair)
        merged.append((title, chosen_body, tag))

    # --- 第二轮: 补入底本没有的章(按 键 或 章号 判缺) ---
    # 只按标题键判缺会重复: 各站章节标题常有出入(同一章 A 站写"第64章 就要像爱
    # 那样…"、B 站多/少几个字), 键对不上就被当缺章补入, 实测《高天之上》会多出
    # 1000+ 重复章。所以章号也算"已存在"的依据。
    # 同一缺章可能被多个版本提供 → 先收集, 每组取正文最长的那个。
    base_keys = {chapter_key(t) for t, _ in base["chapters"]}
    base_nos = {n for n in (chapter_no(t) for t, _ in base["chapters"]) if n}
    cand = {}                       # 判重键 → (章号, 章头, 正文, 来源)
    for ver, idx in idx_others:
        for key, (title, body) in idx.items():
            if key in base_keys or not body.strip():
                continue
            no = chapter_no(title)
            if no and no in base_nos:
                continue            # 章号已存在 → 不是缺章
            k = ("no", no) if no else ("key", key)
            old = cand.get(k)
            if old is None or len(norm_text(body)) > len(norm_text(old[2])):
                cand[k] = (no or 0, title, body, ver["name"])
    extra = list(cand.values())
    stats["filled_chapters"] = len(extra)
    # 缺章按章号插到正确位置
    if extra:
        merged = _insert_extras(merged, extra)
        log("从其它版本补入 %d 章" % len(extra))

    # 最终统一剥离正文里残留的章头行 —— stitch/replace 换进来的正文来自
    # 别的版本, 自带章头, 不剥会让成书的章头数虚高(实测 1106 章写出 1226 个)。
    merged = [(title, _strip_inline_heading(title, body), tag)
              for title, body, tag in merged]

    log("合并完成: %d 章, 补齐 %d 章, 替换 %d 章, 缝合 %d 段"
        % (len(merged), stats["filled_chapters"],
           stats["replaced_chapters"], stats["stitched_paras"]))

    stats["total_chapters"] = len(merged)
    stats["total_chars"] = sum(len(norm_text(b)) for _, b, _ in merged)
    return merged, stats, suspicion


def _stitch_paragraphs(base_body, cands):
    """底本正文的段落级缝合。返回 (新正文, 改动段数)。

    规则: 底本某段为空或极短(<MIN_PARA_CHARS 字), 而其它版本对应位置
    有较长内容 → 用那段替换。找不到对应位置就不动(避免错位乱插)。
    """
    base_paras = _split_paras(base_body)
    if not base_paras:
        # 底本整章为空: 直接取最长的候选
        if cands:
            best = max(cands, key=lambda c: c[2])
            return best[1], 1
        return base_body, 0

    changed = 0
    out = list(base_paras)
    for ver, other_body, _n in cands:
        other_paras = _split_paras(other_body)
        if not other_paras:
            continue
        pairs = align_paragraphs(out, other_paras)
        for i, j in pairs:
            if i is None:
                continue
            cur = out[i]
            if len(norm_text(cur)) >= MIN_PARA_CHARS:
                continue
            if j is None:
                continue
            repl = other_paras[j]
            # 不把"含章头的内容"当正文缝进来 —— 别的版本整章被当段落对齐时,
            # 章头会跟着进来, 成书里就出现夹在正文中间的伪章头
            # (实测《高天之上》第 10 章中间插进一个"第11章 窥探"整章块)。
            # 注意: 这里要查段落**内部**的每一行, 光看首行不够 ——
            # 那个章头块本身是多行的一个"段落"。
            if any(is_chapter_head(ln.strip()) for ln in repl.splitlines()):
                continue
            if len(norm_text(repl)) > len(norm_text(cur)):
                out[i] = repl
                changed += 1
    if changed:
        return "\n\n".join(out), changed
    return base_body, 0


def _insert_extras(merged, extra):
    """把补来的章插进 merged, **不动底本原有的章序**。

    此前按章号把整表重排: 底本分卷重启章号时(第 1-500 章一册、第 1-220 章
    又一册), 两册会按数字交错排成 1,1,2,2,…,成书顺序彻底打乱。现在只在
    底本章序里找位置插入: 取"第一个章号大于它的底本章"作插入点, 找不到就
    接在末尾; 多个补章按章号升序处理, 插入点只向后走, 相对次序稳定。
    无章号的补章接在末尾(无从判断位置, 不猜)。
    """
    out = list(merged)
    start = 0
    numbered = sorted((r for r in extra if r[0]), key=lambda r: r[0])
    for no, title, body, _src in numbered:
        idx = len(out)
        for i in range(start, len(out)):
            cur = chapter_no(out[i][0])
            if cur is not None and cur > no:
                idx = i
                break
        out.insert(idx, (title, body, "filled"))
        start = idx + 1
    for _no, title, body, _src in extra:
        if not _no:
            out.append((title, body, "filled"))
    return out


def _suspicious_by_len(title, a_body, b_body):
    """配对段落中"相似度够但字数差很大"的段 → 争议候选。"""
    a_paras, b_paras = _split_paras(a_body), _split_paras(b_body)
    if not a_paras or not b_paras:
        return []
    out = []
    for i, j in align_paragraphs(a_paras, b_paras):
        if i is None or j is None:
            continue
        pa, pb = a_paras[i], b_paras[j]
        la, lb = len(norm_text(pa)), len(norm_text(pb))
        if la == 0 or lb == 0:
            continue
        ratio = abs(la - lb) / max(la, lb)
        if ratio <= SUSPICIOUS_LEN_RATIO:
            continue
        sim = paragraph_similarity(pa, pb)
        if sim < PARA_SIMILARITY:
            continue
        out.append({
            "chapter": title, "para_index": i,
            "text": pa, "other": pb,
            "reason": "字数差 %d%%(本版 %d 字 / 他版 %d 字)"
                      % (int(ratio * 100), la, lb),
        })
    return out


# ============================================================ 6. 争议提取 ==
def collect_suspicious(merged, suspicion_pool, limit=400):
    """细筛争议块, 补全上下文, 供 AI 精修。

    三类来源:
      1. 段落级实质差异(来自 merge_group 的 suspicion_pool)
      2. 拼接处(某章 tag 为 stitched/replaced/filled 的首尾段)
      3. 含疑似错字的段落(复用 review.TYPO_PAIRS)

    limit: 上限, 防止一次送太多把 AI 账单打爆(按争议强度取前 N 条)。
    """
    from core.review import TYPO_PAIRS
    bad_words = [w for w, _ in TYPO_PAIRS]

    blocks = []
    # --- 1. 段落差异 ---
    for item in suspicion_pool:
        blocks.append({
            "chapter": item["chapter"],
            "kind": "para_diff",
            "text": item["text"],
            "note": item["reason"],
            "context": _context_of(merged, item["chapter"], item["para_index"]),
        })
    # --- 2. 拼接处 ---
    for title, body, tag in merged:
        if tag == "base":
            continue
        paras = _split_paras(body)
        if not paras:
            continue
        blocks.append({
            "chapter": title,
            "kind": "stitch",
            "text": paras[0],
            "note": "本章来自「%s」, 与相邻章存在拼接接缝" % tag,
            "context": _context_of(merged, title, 0),
        })
    # --- 3. 疑似错字 ---
    for title, body, _tag in merged:
        for w in bad_words:
            if w in body:
                for para in _split_paras(body):
                    if w in para:
                        blocks.append({
                            "chapter": title,
                            "kind": "typo",
                            "text": para,
                            "note": "含疑似错字「%s」" % w,
                            "context": "",
                        })
                        break
                break
    return blocks[:limit]


def _chapter_map(merged):
    """合并结果 → {章头: 正文}, 供上下文查找(避免每块都线性扫)。"""
    return {t: b for t, b, _tag in merged}


def _context_of(merged, chapter, para_index):
    """取指定章指定段落的前后 CONTEXT_CHARS 字上下文。"""
    cmap = _chapter_map(merged)
    body = cmap.get(chapter, "")
    paras = _split_paras(body)
    if not paras:
        return ""
    idx = min(max(para_index, 0), len(paras) - 1)
    before = "\n\n".join(paras[:idx])[-CONTEXT_CHARS:]
    after = "\n\n".join(paras[idx + 1:])[:CONTEXT_CHARS]
    return (before + "\n〔待校〕\n" + after).strip()


# ============================================================ 7. AI 精修 ==
AI_FIX_SYSTEM = (
    "你是一个专业的文字校对员。以下文本由于多版本合并可能存在错别字"
    "（如形近字、OCR 错误）或上下文逻辑断层。请结合上下文修正错误，"
    "保证逻辑连贯。只输出修正后的正文，不要任何解释。"
)


def ai_refine(blocks, cfg, emit=None, stop=None, gate=None):
    """并发送 AI 修争议块。返回 ({块索引: 修正文本}, 失败数)。

    并发沿用 _config.AI_CONCURRENCY(现为 2)—— 刻意压低, 避免把用户
    的 AI 配额或网关打爆。请求复用 core.review.ai_request(自带私网
    地址守卫与超时)。
    单块失败不影响其它块: 失败块保持原文, 只在报告里记一笔。
    """
    from core.review import ai_request

    def log(msg):
        if emit:
            emit(("log", msg))

    fixed, fails = {}, 0
    if not blocks:
        return fixed, 0
    if not (cfg.get("url") and cfg.get("model")):
        log("[注意] AI 服务未配置, 跳过精修")
        return fixed, 0

    done = [0]
    lock = __import__("threading").Lock()

    def run_one(i):
        while gate is not None and gate():
            time.sleep(0.2)
        if stop is not None and stop.is_set():
            return i, None
        blk = blocks[i]
        user = ""
        if blk.get("context"):
            user += "【上下文】\n%s\n\n" % blk["context"]
        user += "【待校正文】\n%s" % blk["text"]
        out = ai_request(cfg, [{"role": "system", "content": AI_FIX_SYSTEM},
                               {"role": "user", "content": user}],
                         max_tokens=2000)
        text = (out or "").strip()
        return i, text if text else None

    with ThreadPoolExecutor(max_workers=max(1, _config.AI_CONCURRENCY)) as ex:
        futs = [ex.submit(run_one, i) for i in range(len(blocks))]
        for fut in as_completed(futs):
            if stop is not None and stop.is_set():
                for f in futs:
                    f.cancel()
                break
            try:
                i, text = fut.result()
                if text:
                    fixed[i] = text
                else:
                    fails += 1
            except Exception:
                fails += 1
            with lock:
                done[0] += 1
                if emit:
                    emit(("arprog", ("合并", done[0], len(blocks), "AI 精修")))
    return fixed, fails


def apply_ai_fixes(merged, blocks, fixed):
    """把 AI 修正回填到合并结果。返回回填块数。

    回填按"章 + 原段落文本"定位 —— 不用段索引, 因为同一个块可能来自
    不同版本的行, 索引会漂。
    """
    if not fixed:
        return 0
    touched = set()
    n = 0
    for i, new_text in fixed.items():
        if i >= len(blocks):
            continue
        blk = blocks[i]
        touched.add((blk["chapter"], blk["text"]))
        n += 1
    if not touched:
        return 0
    out = []
    for title, body, tag in merged:
        repl = {old: fixed[i] for i in range(len(blocks))
                for old in [blocks[i]["text"]]
                if i in fixed and blocks[i]["chapter"] == title}
        if not repl:
            out.append((title, body, tag))
            continue
        paras = _split_paras(body)
        new_paras = [repl.get(p, p) for p in paras]
        out.append((title, "\n\n".join(new_paras), tag))
    merged[:] = out
    return n


# ============================================================ 8. 产物层 ==
def write_outputs(merged, title, out_dir, report_dir=None, stats=None,
                  html_rows=None):
    """写三样东西: 合并书 / HTML 高亮报告 / 处理日志。

    merged 元素是 (章头, 正文, tag), tag ∈ base/replaced/stitched/filled。
    返回 {"book":path, "html":path, "log":path}。
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_dir = Path(report_dir) if report_dir else out_dir / _config.REPORT_DIRNAME
    report_dir.mkdir(parents=True, exist_ok=True)

    safe = safe_name(title)
    book_path = out_dir / ("%s_校对版.txt" % safe)
    # 最终防线: 把正文里"不属于本章"的章头行整块剔掉。
    # 底本原文本身就可能把下一章吞进上一章(章界缺失), 单靠 parse 阶段
    # 的相邻去重抓不全; 这里对成书内容做最后一次清理, 保证输出里的
    # 章头数与实际章节数一致(否则阅读器会把一章拆成两章)。
    merged = [(t, _strip_foreign_headings(t, b), g) for t, b, g in merged]
    total = len(merged)
    ok = sum(1 for _t, b, _g in merged if b.strip())
    head = "%s\n作者:\n来源书源: 多版本合并\n共 %d 章,成功 %d 章\n" % (
        title, total, ok)
    parts = [head, "=" * 40]
    for ch_title, body, _tag in merged:
        parts.append("\n%s\n\n%s\n" % (ch_title, body or "[本章无正文]"))
    book_path.write_text("\n".join(parts), encoding="utf-8-sig")

    html_path = report_dir / ("%s.merge.html" % safe)
    html_path.write_text(_render_html(title, merged, stats, html_rows),
                         encoding="utf-8")

    log_path = report_dir / ("%s.merge.json" % safe)
    import json
    log_path.write_text(json.dumps({
        "title": title,
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "stats": stats or {},
        "book": str(book_path),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"book": str(book_path), "html": str(html_path),
            "log": str(log_path)}


_TAG_LABEL = {
    "base": "底本原文",
    "replaced": "整章替换（底本残缺）",
    "stitched": "段落缝合（补缺失段）",
    "filled": "从其它版本补入",
}


def _render_html(title, merged, stats, html_rows=None):
    """HTML 高亮报告: 标出补缺/替换/缝合/AI 修复/冲突未定。"""
    esc = html.escape
    rows = []
    color = {"base": "#ffffff", "replaced": "#e8f0fe",
             "stitched": "#fff4e5", "filled": "#e6f4ea"}
    for ch_title, body, tag in merged:
        bg = color.get(tag, "#ffffff")
        badge = ""
        if tag != "base":
            badge = ('<span class="badge">%s</span>'
                     % esc(_TAG_LABEL.get(tag, tag)))
        rows.append(
            '<section style="background:%s">'
            '<h3>%s %s</h3><pre>%s</pre></section>'
            % (bg, esc(ch_title), badge, esc(body[:4000])))
    stats_html = "".join(
        "<li>%s: %s</li>" % (esc(k), esc(str(v)))
        for k, v in (stats or {}).items())
    return """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>%(title)s · 合并报告</title>
<style>
body{font-family:system-ui,"Microsoft YaHei",sans-serif;max-width:900px;margin:2em auto;padding:0 1em;color:#222}
h1{font-size:1.4em}h3{font-size:1em;margin:.6em 0}
section{border-left:3px solid #ccc;margin:.8em 0;padding:.4em .8em;border-radius:4px}
pre{white-space:pre-wrap;word-break:break-word;font-family:inherit;margin:0;line-height:1.7}
.badge{font-size:.75em;background:#333;color:#fff;padding:1px 6px;border-radius:3px;margin-left:.5em}
.legend span{display:inline-block;padding:2px 8px;margin-right:8px;border-radius:3px;font-size:.85em}
ul{font-size:.9em;color:#555}
</style></head><body>
<h1>%(title)s · 合并报告</h1>
<div class="legend">
<span style="background:#e6f4ea">从其它版本补入</span>
<span style="background:#e8f0fe">整章替换（底本残缺）</span>
<span style="background:#fff4e5">段落缝合</span>
<span style="background:#fff">底本原文</span>
</div>
<ul>%(stats)s</ul>
%(rows)s
</body></html>""" % {
        "title": esc(title), "stats": stats_html, "rows": "\n".join(rows)}


# ============================================================ 编排入口 ===
def merge_run(paths, emit, ai=False, out_dir=None, stop=None, gate=None):
    """合并编排入口(server 工作线程调用)。

    paths: 版本文件绝对路径列表; ai: 是否启用 AI 精修(跟随「AI 审校」开关)。
    事件: mrprog / mrdone / mrerr(log 复用)。
    """
    from core.review import load_ai_config

    def log(msg):
        emit(("log", msg))

    if not paths:
        emit(("arerr", "merge 缺少待合并的版本文件"))
        return
    t0 = time.time()
    try:
        merged, stats, pool = merge_group(paths, emit=emit, stop=stop)
    except Exception as e:
        emit(("arerr", "合并失败: %s" % e))
        return
    if stop is not None and stop.is_set():
        # 中途取消时 merge_group 返回的是部分结果: 绝不能写成品 —— 一本
        # 只有前半截的"校对版"会被当成正常成品, 而且和真成品同名, 之后再
        # 合并一次还会互相覆盖。用户要的是"取消就什么都不产出"。
        emit(("arerr", "合并已取消, 未写出成品"))
        return
    if not merged:
        emit(("arerr", "合并结果为空(所有版本都读不出章节)"))
        return

    title = Path(paths[0]).stem.split("__")[0]
    out_dir = Path(out_dir or _config.DEFAULT_OUT)

    ai_fixed, ai_fails = 0, 0
    blocks = collect_suspicious(merged, pool)
    if ai and blocks:
        cfg = load_ai_config()
        if cfg.get("url") and cfg.get("model"):
            log("AI 精修: %d 个争议块" % len(blocks))
            fixed, ai_fails = ai_refine(blocks, cfg, emit=emit, stop=stop,
                                        gate=gate)
            ai_fixed = apply_ai_fixes(merged, blocks, fixed)
            log("AI 修复 %d 块, 失败 %d 块" % (ai_fixed, ai_fails))
        else:
            log("[注意] AI 未配置, 本轮只做纯代码合并")
    elif ai:
        log("未发现需要 AI 精修的争议块")

    stats["ai_blocks"] = len(blocks)
    stats["ai_fixed"] = ai_fixed
    stats["ai_failed"] = ai_fails
    stats["elapsed_sec"] = round(time.time() - t0, 1)

    if stop is not None and stop.is_set():
        # AI 精修阶段被取消: 同理不写成品(半套修复的书比不产出更糟)。
        emit(("arerr", "合并已取消, 未写出成品"))
        return

    try:
        outs = write_outputs(merged, title, out_dir, stats=stats)
    except Exception as e:
        emit(("arerr", "写出成品失败: %s" % e))
        return
    # 事件形状与校验一致(ardone: 名/数/路径/计数表), 前端无需新增解析:
    # 计数表里放合并统计, 日志页与进程页都能直接看到结果。
    emit(("ardone", (title + "（校对版）", len(merged),
                     outs["book"], {k: str(v) for k, v in stats.items()})))
    emit(("log", "校对版已生成: %s" % outs["book"]))
    emit(("log", "合并报告: %s" % outs["html"]))
