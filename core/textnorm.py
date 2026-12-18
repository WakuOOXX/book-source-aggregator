# -*- coding: utf-8 -*-
"""core.textnorm —— 全书共用的文本归一化层(v1.45.0)。

三层口径, 各司其职:

  norm_text / norm_text_indexed
      比对底线: 还原 HTML 实体 → 全角转半角(NFKC) → 只留中文/字母/数字。
      交叉校验、修复定位都以它为准。带下标版本产出「归一下标 → 原文下标」
      映射, repair 靠它把归一位置映射回原文。

  align_normalize / align_normalize_indexed
      排版清洗: 统一换行、行首尾去空白、连续空行压成一个、段内空白压单空格。
      TXT 一行一段、EPUB 一个 <p> 一段, 不清洗会在 diff 里产生成片排版性
      假差异。只作用于**比对副本**, 不改产物文本。

  norm_equiv / norm_equiv_indexed
      归一化等价层(可关): 在 norm_text 基础上再抹掉繁简、零宽字符、可选数字
      写法差异。仅用于"这两处算不算同一处"的判定, 永不用于输出。

三级坐标映射(交叉校验 offset 的唯一合法来源):

    原始文本 --align_normalize_indexed--> 清洗副本 --norm_equiv_indexed--> 归一文本

`norm_equiv_indexed(clean, raw_of=...)` 同时给出「归一→清洗」与「归一→原始」
两张表; 决策表里写入的 offset 必须取**原始文本**坐标系, 否则修复阶段按它
切原文字符串会整体错位。

HTML 实体还原不受归一化开关控制 —— 不还原的话 `&#183;` 会被归一成数字
183, 多版本之间产生成百上千条假差异(v1.44.1 已修)。
"""
import re
import unicodedata

# --------------------------------------------------------- HTML 实体 ------
# 盗版站成品里常见 &#183; &amp; &quot; 之类未解码的残留。
_ENTITIES = (("&#183;", "·"), ("&#183", "·"), ("&amp;", "&"),
             ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'),
             ("&apos;", "'"), ("&nbsp;", " "))
_ENTITY_NUM = re.compile(r"&#\d+;?")

# 内容字符: 基本区 + ASCII + CJK 扩展 B~G(生僻字别丢)。
_CONTENT = re.compile(r"[\u4e00-\u9fffA-Za-z0-9\U00020000-\U0003134F]")
# 过滤用: 非内容字符整体删除(re.sub 比逐字符判断快得多)。
_FILTER = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9\U00020000-\U0003134F]")
# 需要 NFKC 才能归一的字符(全角区 + 表意空格)。普通中文文本命中不到,
# 走正则快路径; 命中才逐字符 NFKC(带缓存), 兼顾正确与性能。
_NEEDS_NFKC = re.compile(r"[\uFF01-\uFF5E\u3000]")


def unescape_entities(s):
    """还原常见 HTML 实体, 支持多重转义(&amp;amp; → &)。

    只还原一遍不够: 实测有站点把 & 转义两次, 正文里留下 "&amp;amp;"。
    归一后它变成 "amp", 与正常版本比对时会产生成串「amp」→「∅」假差异。
    这里迭代到稳定(上限 3 轮防异常输入死循环)。
    """
    if not s or "&" not in s:
        return s or ""
    for _ in range(3):
        before = s
        for a, b in _ENTITIES:
            s = s.replace(a, b)
        s = _ENTITY_NUM.sub("", s)
        if s == before:
            break
    return s


# ------------------------------------------------------------ NFKC --------
_NFKC_CACHE = {}


def _nfkc_char(c):
    """单字符 NFKC(带缓存)。返回可能多字符(如 ㎏ → kg)。"""
    r = _NFKC_CACHE.get(c)
    if r is None:
        r = unicodedata.normalize("NFKC", c)
        _NFKC_CACHE[c] = r
    return r


def _nfkc_text(s):
    """整串 NFKC: 无全角字符时原样返回(快路径)。"""
    if not _NEEDS_NFKC.search(s):
        return s
    return "".join(_nfkc_char(c) for c in s)


# --------------------------------------------------- norm_text(比对底线) ---
def norm_text(s):
    """正文归一(只留中文/字母/数字) —— 消排版差异后再比对。

    全角字母/数字先转半角再过滤: 原实现直接过滤, `ＡＢＣ` 会整段变空,
    一版写全角一版写半角就产生"整段删除 + 整段插入"的假差异。
    """
    return _FILTER.sub("", _nfkc_text(unescape_entities(s or "")))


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


def _entity_indexed(chars):
    """在 [(字符, 下标)] 上还原实体, 保持下标跟随。"""
    text = "".join(c for c, _ in chars)
    if "&" not in text:
        return chars
    for _ in range(3):
        before = text
        for a, b in _ENTITIES:
            chars, text = _replace_tracked(chars, a, b)
        ms = list(_ENTITY_NUM.finditer(text))
        for m in reversed(ms):
            del chars[m.start():m.end()]
        text = "".join(c for c, _ in chars)
        if text == before:
            break
    return chars


def norm_text_indexed(s):
    """norm_text 的带下标版本 → (归一文本, 每个归一字符在原文中的下标)。

    repair 用它把"归一正文里的位置"映射回原文。与 norm_text 逐步同口径:
    还原实体 → NFKC → 过滤内容字符。两者一旦不一致, 交叉校验给出的上下文
    就会定位失败, 所以有测试逐例对比两个函数的结果。
    """
    chars = [(c, i) for i, c in enumerate(s or "")]
    chars = _entity_indexed(chars)
    text = "".join(c for c, _ in chars)
    if _NEEDS_NFKC.search(text):
        expanded = []
        for c, i in chars:
            for ch in _nfkc_char(c):
                expanded.append((ch, i))
        chars = expanded
    keep = [(c, i) for c, i in chars if _CONTENT.match(c)]
    return "".join(c for c, _ in keep), [i for _, i in keep]


# ------------------------------------------------ align_normalize(排版) ---
def align_normalize_indexed(s):
    """排版清洗的带下标版本 → (清洗文本, 清洗下标 → 原文下标)。

    规则(按序): \\r\\n/\\r → \\n; 行首尾空白去掉; 段内连续空格/制表压成一个
    空格; 连续 3 个以上换行压成 2 个(即保留一个空行)。单空行不消失 ——
    段落结构是 diff 的对齐依据。
    """
    chars = [(c, i) for i, c in enumerate(s or "") if c != "\r"]
    # 按 \n 切行, 保留换行字符本身
    lines, cur = [], []
    for c, i in chars:
        if c == "\n":
            lines.append((cur, (c, i)))
            cur = []
        else:
            cur.append((c, i))
    lines.append((cur, None))

    out = []
    pending_blank = 0
    for content, nl in lines:
        # 行首尾空白
        a, b = 0, len(content)
        while a < b and content[a][0].isspace():
            a += 1
        while b > a and content[b - 1][0].isspace():
            b -= 1
        body = content[a:b]
        if not body:
            pending_blank += 1
            continue
        # 段内空白压单空格
        compact = []
        prev_space = False
        for c, i in body:
            if c.isspace() or c in "\u3000":
                if not prev_space:
                    compact.append((" ", i))
                prev_space = True
            else:
                compact.append((c, i))
                prev_space = False
        if out:
            # 与上一段之间: 有空白行则一个空行(两个 \n), 否则一个 \n
            sep = (nl[1] if nl else (out[-1][1] if out else 0))
            out.append(("\n", sep))
            if pending_blank:
                out.append(("\n", sep))
        pending_blank = 0
        out.extend(compact)
    text = "".join(c for c, _ in out)
    return text, [i for _, i in out]


def align_normalize(s):
    """排版清洗(不带下标); 见 align_normalize_indexed。"""
    return align_normalize_indexed(s)[0]


# ------------------------------------------------ 拼音注音剔除(v1.46.0) ---
# 盗版站常在生僻字后加注音: "饕餮(tāo tiè)" / "饕餮[tāo tiè]"。
# 只认"括号内全部是拉丁字母/声调符号/空格/分隔点"的片段 —— 正常括注
# "(他笑了)"、"（第一部）" 不含拉丁字母, 不会被误删。
_PINYIN_CHARS = r"A-Za-z\u00C0-\u024F\u0300-\u036F\u02B0-\u02FF\u00B7'’ "
_PINYIN = re.compile(r"[(\[（【]\s*[%s]{2,}\s*[)\]）】]" % _PINYIN_CHARS)


def strip_pinyin_indexed(s):
    """剔除括号注音 → (文本, 每个字符在原文中的下标)。仅用于比对层。"""
    chars = [(c, i) for i, c in enumerate(s or "")]
    text = "".join(c for c, _ in chars)
    if not _PINYIN.search(text):
        return text, [i for _, i in chars]
    keep, pos = [], 0
    for m in _PINYIN.finditer(text):
        keep.extend(chars[pos:m.start()])
        pos = m.end()
    keep.extend(chars[pos:])
    return "".join(c for c, _ in keep), [i for _, i in keep]


def strip_pinyin(s):
    """剔除括号注音(不带下标)。仅用于比对层, 永不写回产物。"""
    return strip_pinyin_indexed(s)[0]


def strip_pinyin_indexed_map(text, idx_map):
    """在 (文本, 下标表) 上剔除括号注音, 下标跟随。"""
    if not _PINYIN.search(text):
        return text, list(idx_map)
    out_s, out_i, pos = [], [], 0
    for m in _PINYIN.finditer(text):
        out_s.append(text[pos:m.start()])
        out_i.extend(idx_map[pos:m.start()])
        pos = m.end()
    out_s.append(text[pos:])
    out_i.extend(idx_map[pos:])
    return "".join(out_s), out_i


def replace_pairs_indexed(text, idx_map, wrong, right):
    """把 wrong 全部替换成 right, 下标跟随(产物记到 wrong 首字符下标)。

    与 _replace_tracked 同口径; 用于"错别字归一"到比对层: 两版一处写
    "帐号" 一处写 "账号" 时, 抹平后再比对就不会产生假差异。
    """
    if not wrong or wrong not in text:
        return text, list(idx_map)
    out_s, out_i, pos, n = [], [], 0, len(wrong)
    while True:
        k = text.find(wrong, pos)
        if k < 0:
            out_s.append(text[pos:])
            out_i.extend(idx_map[pos:])
            break
        out_s.append(text[pos:k])
        out_i.extend(idx_map[pos:k])
        base = idx_map[k] if k < len(idx_map) else 0
        for ch in right:
            out_s.append(ch)
            out_i.append(base)
        pos = k + n
    return "".join(out_s), out_i


# ------------------------------------------------ 繁简(可选, 懒加载) ------
_T2S = {"obj": None, "failed": False}
_T2S_CACHE = {}


def _t2s_char(c):
    """单字繁体→简体; opencc 不可用时原样返回(降级, 不抛)。"""
    r = _T2S_CACHE.get(c)
    if r is not None:
        return r
    if _T2S["obj"] is None and not _T2S["failed"]:
        try:
            import opencc                      # 可选依赖, 缺了照样能跑
            _T2S["obj"] = opencc.OpenCC("t2s")
        except Exception:
            _T2S["failed"] = True
    try:
        r = _T2S["obj"].convert(c) if _T2S["obj"] is not None else c
    except Exception:
        r = c
    _T2S_CACHE[c] = r
    return r


def _t2s_text(s):
    """整串繁→简; 纯 ASCII/常用简体之外的字符才逐字转换(带缓存)。"""
    if not s:
        return s
    return "".join(_t2s_char(c) for c in s)


# --------------------------------------------------- 数字写法(可选) -------
_CN_DIGIT = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNIT = {"十": 10, "百": 100, "千": 1000}
_CN_NUM_RUN = re.compile(r"[零〇一二三四五六七八九十百千]{1,12}")


def _cn_num_to_int(run):
    """'十二' → 12; '两百零五' → 205; 解析不了返回 None。"""
    total, cur = 0, 0
    for ch in run:
        if ch in _CN_DIGIT:
            cur = _CN_DIGIT[ch]
        elif ch in _CN_UNIT:
            unit = _CN_UNIT[ch]
            total += (cur or 1) * unit
            cur = 0
        else:
            return None
    return total + cur


def _digits_normalize(s):
    """中文数字串 → 阿拉伯数字(只在整段都是数字字符时转换)。"""
    def rep(m):
        v = _cn_num_to_int(m.group(0))
        return str(v) if v is not None else m.group(0)
    return _CN_NUM_RUN.sub(rep, s)


# ------------------------------------------------- norm_equiv(等价层) -----
def norm_equiv(s, digits=False, enabled=True):
    """归一化等价文本: 繁简/零宽/空白/标点全部抹平, 可选数字写法。

    enabled=False 时只做"还原实体 + NFKC + 去非内容字符"(即 norm_text 口径),
    只关掉繁简/数字这类**语义级**等价, 排版层差异仍然抹平 —— 否则关掉开关
    会把全半角差异重新变成假差异。

    本函数的输出只用于比较, 永不写回文件。
    """
    t = unescape_entities(s or "")
    t = _nfkc_text(t)
    if enabled:
        t = _t2s_text(t)
    t = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", t)
    if digits:
        t = _digits_normalize(t)
    return _FILTER.sub("", t)


def norm_equiv_indexed(s, digits=False, enabled=True, raw_of=None):
    """norm_equiv 的带下标版本。

    返回 (归一文本, idx_equiv_to_clean, idx_equiv_to_raw)。

    raw_of: 清洗下标 → 原文下标 的映射(align_normalize_indexed 的第二个返回值)。
            传入时第三张表按它复合; 不传时与第二张表相同(即 s 就是原文)。
    """
    chars = [(c, i) for i, c in enumerate(s or "")]

    # 1) 实体还原(保持下标)
    chars = _entity_indexed(chars)
    text = "".join(c for c, _ in chars)

    # 2) NFKC(单字符展开, 产物全记到原字符下标)
    if _NEEDS_NFKC.search(text):
        expanded = []
        for c, i in chars:
            for ch in _nfkc_char(c):
                expanded.append((ch, i))
        chars = expanded

    # 3) 繁简(整串转换会改变长度, 这里逐字/逐段转换并保持下标)
    if enabled:
        converted = []
        for c, i in chars:
            for ch in (_t2s_char(c) if c not in " \t\n" else c):
                converted.append((ch, i))
        chars = converted

    # 4) 去零宽
    chars = [(c, i) for c, i in chars
             if c not in "\u200b\u200c\u200d\u200e\u200f\u2060\ufeff"]

    # 5) 可选数字写法(仅在整串做, 命中少; 命中时按字符下标整体跟随)
    if digits:
        text = "".join(c for c, _ in chars)
        conv = _digits_normalize(text)
        if conv != text:
            # 长度可能变化: 用"数字段整体映射到段首下标"的保守策略
            out = []
            pos = 0
            for m in _CN_NUM_RUN.finditer(text):
                v = _cn_num_to_int(m.group(0))
                if v is None:
                    continue
                out.extend(chars[pos:m.start()])
                out.extend((d, chars[m.start()][1]) for d in str(v))
                pos = m.end()
            if out:
                out.extend(chars[pos:])
                chars = out

    # 6) 过滤非内容字符
    keep = [(c, i) for c, i in chars if _CONTENT.match(c)]
    equiv = "".join(c for c, _ in keep)
    to_clean = [i for _, i in keep]
    if raw_of is None:
        to_raw = list(to_clean)
    else:
        n = len(raw_of)
        to_raw = [raw_of[i] if 0 <= i < n else (raw_of[-1] if n else 0)
                  for i in to_clean]
    return equiv, to_clean, to_raw


# -------------------------------------------- 原文定位(修复阶段用) -------
def raw_span_of_equiv(equiv_start, equiv_end, idx_equiv_to_raw):
    """归一下标区间 → 原文下标区间 [start, end)。

    修复阶段拿决策表的 offset(本身就是原文坐标) 时不需要它; 它用于把
    AI/差异比对里产生的归一下标安全地映射回原文。
    """
    n = len(idx_equiv_to_raw)
    if not n:
        return 0, 0
    s = max(0, min(equiv_start, n - 1))
    e = max(0, min(equiv_end, n))
    if e <= s:
        return idx_equiv_to_raw[s], idx_equiv_to_raw[s]
    return idx_equiv_to_raw[s], idx_equiv_to_raw[e - 1] + 1
