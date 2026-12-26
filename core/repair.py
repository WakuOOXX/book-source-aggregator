# -*- coding: utf-8 -*-
"""core.repair —— 校验报告的修复执行(v1.43)。

按"分类型人工处理"确认后的清单真实写回下载文件:
  replace (typo/watermark/garbled): 对目标章文本执行确定性替换/清除;
  refetch  (gap/empty):             从同组其它版本**复制**该章正文补入
                                    (兄弟版本文件里已有该章, 无需联网重抓);
写回 = 修复后的内存模型重新导出覆盖原文件 (TXT 按 export_txt 格式拼接;
EPUB 经 export_epub 生成后替换) —— 完全绕开 zip 就地修改。
"""
import os
import re
import shutil
import tempfile
from pathlib import Path

from .review import (active_ad_patterns, TYPO_PAIRS, read_book,
                     norm_text, norm_text_indexed, chap_no, strip_ad_lines,
                     load_typo_dict)
from legado.export import export_epub

# 定位上下文逐级缩短的长度(前/后各取多少个归一字符)。
_CTX_STEPS = (12, 8, 4)
# 本地规则聚合写法: "第3章 等 12 章" = 这个词出现在 12 章, 按全书替换。
_AGGREGATE = re.compile(r" 等 \d+ 章$")
_COUNT_LINE = re.compile(r"^\s*共\s*\d+\s*章\s*[，,]\s*成功\s*\d+\s*章\s*$")


def apply_fixes(target_path, group_paths, fixes, emit=None, stop=None):
    """执行修复清单并写回 target_path。

    group_paths: 同名组的全部版本文件路径 (refetch 的复制来源)。
    fixes: [{"kind","ch","action"[,"pair"[,"ctx"]]}...] (来自校验报告的人工勾选)。
    返回 (applied, failed): 每项 {"ch","kind","result"}。
    """

    def log(msg):
        if emit:
            emit(("log", msg))

    applied, failed = [], []
    book = read_book(target_path)

    for fx in fixes:
        kind = fx.get("kind", "")
        ch = fx.get("ch", "")
        action = fx.get("action", "manual")
        pair = _str_pair(fx.get("pair"))
        ctx = _str_pair(fx.get("ctx"))
        if action == "manual":
            failed.append({"ch": ch, "kind": kind,
                           "result": "人工定夺项, 不自动修改"})
            continue

        try:
            if action == "replace":
                if kind == "typo" and not pair:
                    # 没有目标词就不敢动全文: 整表替换会误伤 "在次强拍"
                    # "没有分辩" "必需的脂肪" 等正确用法。
                    failed.append({"ch": ch, "kind": kind,
                                   "result": "缺少目标词, 跳过(需报告带 pair)"})
                    continue
                if kind == "typo" and not ctx and tuple(pair) not in TYPO_PAIRS:
                    # 没有上下文的 typo 只放行"错写一定不对"的安全词表(本地规则
                    # 的全书替换)。交叉校验的单字差异(他/她、的/地)必须带上下文
                    # 定位, 否则一处修复会把整章里所有同字都改掉; 旧报告的
                    # pair 方向还是反的, 更不能照着改。
                    failed.append({"ch": ch, "kind": kind,
                                   "result": "报告缺少定位上下文, "
                                             "跳过(请重新校验后再应用)"})
                    continue
                n, why = _apply_replace(book["chapters"], ch, kind, pair, ctx)
                if n:
                    label = ("「%s」→「%s」" % (pair[0], pair[1])) if pair else ""
                    applied.append({"ch": ch, "kind": kind,
                                    "result": "已替换 %d 章 %s" % (n, label)})
                else:
                    failed.append({"ch": ch, "kind": kind,
                                   "result": why or "未找到可替换内容"})
            elif action == "refetch":
                r = _apply_refetch(book, group_paths, ch)
                if r:
                    applied.append({"ch": ch, "kind": kind,
                                    "result": "已从「%s」补入第 %d 章" % (r[0], r[1])})
                else:
                    failed.append({"ch": ch, "kind": kind,
                                   "result": "来源版本中没有该章正文"})
            else:
                failed.append({"ch": ch, "kind": kind,
                               "result": "未知动作: %s" % action})
        except Exception as e:
            failed.append({"ch": ch, "kind": kind, "result": "修复失败: %s" % e})

    if any(a["kind"] for a in applied):
        try:
            _write_back(book, target_path)
        except Exception as e:
            # 写回是"先写临时文件再替换", 失败时原文件没动。上面记的"已替换"
            # 并没有落盘, 必须全部转成失败 —— 不能让界面显示已修复而文件还是旧的。
            msg = "写回失败(文件可能正被占用), 本次未修改: %s" % e
            log("[失败] " + msg)
            for a in applied:
                failed.append({"ch": a["ch"], "kind": a["kind"], "result": msg})
            applied = []
        else:
            log("[完成] 修复已写回 %s" % Path(target_path).name)

    return applied, failed


def _str_pair(v):
    """[a, b] → (a, b); 形状不对返回 None。空串是合法值(缺字/多字类差异)。"""
    if (isinstance(v, (list, tuple)) and len(v) == 2
            and all(isinstance(x, str) for x in v)):
        return (v[0], v[1])
    return None


# ------------------------------------------------------------- replace ----
def _apply_replace(chapters, ch, kind, pair=None, ctx=None):
    """对 ch 指定的章节执行确定性替换, 返回 (修改章数, 没改成时的原因)。

    pair: (错误写法, 正确写法)。typo 必须有 pair, 否则会退化成整表替换 ——
    用户只勾「其它→其他」却连带改掉全书其它词, 属不可逆损坏。
    """
    targets, why = _select_chapters(chapters, ch)
    changed = 0
    for i in targets:
        name, text = chapters[i]
        new_text, why = _replace_text(text, kind, pair, ctx)
        if new_text is not None and new_text != text:
            chapters[i] = (name, new_text)
            changed += 1
    return changed, why


def _select_chapters(chapters, ch):
    """按章节名/编号筛选章节, 返回 (章节下标列表, 定位失败的原因)。

    只有三种情况落到全书: ch 为空 / "全书" / 本地规则的聚合写法
    ("第X章 等 N 章")。其余匹配不到或命中多章时返回**空**: 此前匹配不到
    就返回全部, 一条针对单章的修复会被应用到全书; 分卷重启章号的书里
    "第一章"有 8 个, 按章号匹配同样会整卷误伤。定位不了就报原因, 不猜。
    """
    if not ch or ch == "全书" or _AGGREGATE.search(ch):
        return list(range(len(chapters))), None

    def pick(pred, what):
        hits = [i for i, (n, _) in enumerate(chapters) if pred(n)]
        if len(hits) > 1:
            return None, "%s的有 %d 章, 无法确定是哪一章" % (what, len(hits))
        return hits or None, None

    no = chap_no(ch)
    for pred, what in ((lambda n: n == ch, "同名章节"),
                       (lambda n: n.startswith(ch), "章名前缀相同"),
                       (lambda n: no is not None and chap_no(n) == no, "同一章号")):
        hits, why = pick(pred, what)
        if hits:
            return hits, None
        if why:
            return [], why
    return [], "没有找到这一章"


def _replace_text(text, kind, pair=None, ctx=None):
    """单章替换, 返回 (新文本, 没改时的原因)。"""
    if kind == "watermark":
        # 水印/推广: 先按**片段**删行内插入(盗版站会把 "(本章未完！)" 塞进
        # 句子中间, "楼(本章未完！)梯" 删整行会把正文一起删掉), 再删整行广告。
        # v1.45.0: 整行删改为 strip_ad_lines 二次校验 —— 删完还剩正文的行
        # 不删, 空行结构保留。"为您提供大神之作并不容易。" 这类正文句不再被误删。
        patterns = active_ad_patterns()
        for pat in patterns[0]:
            text = pat.sub("", text)
        return strip_ad_lines(text, patterns), None
    if kind == "garbled":
        return re.sub("\ufffd{3,}", "", text), None
    if kind == "typo":
        # v1.45.0: 上下文规则优先于无条件替换 —— 先把命中上下文规则的位置
        # 摘出来(那几处交人工定夺), 再对剩余文本做 pairs 替换, 避免把
        # "做为所欲为" 这类需要整词判断的地方改错。
        pairs, ctx_rules = load_typo_dict()
        if pair:
            wrong, right = pair
            if ctx:
                return _replace_at_context(text, wrong, right, ctx)
            return (text.replace(wrong, right), None) if wrong else (text, None)
        # 无 pair(旧报告/外部调用): 先保护上下文规则命中的片段, 再按表替换。
        guards = []
        for pat, _rep in ctx_rules:
            for m in pat.finditer(text):
                guards.append((m.start(), m.end()))
        if guards:
            # 有上下文待人工判定的位置, 不做任何整表替换(宁可不动)。
            return text, "含需人工判断的上下文错字, 未自动替换"
        for wrong, right in pairs:
            if len(wrong) > 1:            # 单字只报不改
                text = text.replace(wrong, right)
        return text, None
    return text, None


def _replace_at_context(text, wrong, right, ctx):
    """把 text 中「前文 + wrong + 后文」唯一的一处 wrong 换成 right。

    定位在归一正文上做(交叉校验的 ctx 取自归一正文), 再经 norm_text_indexed
    映射回原文下标, 原文的标点/换行原样保留。命中必须唯一; 全长找不到时逐级
    缩短上下文重试(同一章刚被别的修复改过, 上下文边缘会变), 最短一级仍找不到
    或不唯一就不改 —— 宁可报"未找到", 不改错位置。
    wrong 为空 = 这一版缺了基准版有的字: 在前文与后文之间插入 right。
    返回 (新文本, None) 或 (None, 原因)。
    """
    before, after = ctx
    norm, idx = norm_text_indexed(text)
    hit = None
    for step in _CTX_STEPS:
        b = before[-step:]
        key = b + wrong + after[:step]
        pos = norm.find(key)
        if pos >= 0 and norm.find(key, pos + 1) < 0:
            hit = pos + len(b)
            break
    if hit is None:
        return None, ("按报告的上下文没找到唯一一处"
                      "(文件在校验后被改动过?), 请重新校验")
    s, e = hit, hit + len(wrong)
    if e > s:
        rs, re_ = idx[s], idx[e - 1] + 1
        if text[rs:re_] != wrong:
            return None, ("按报告的上下文没找到唯一一处"
                          "(文件在校验后被改动过?), 请重新校验")
        return text[:rs] + right + text[re_:], None
    # 缺字: 插在前一个内容字符之后。前后内容字符之间夹着标点时, 插在标点前
    # 还是后无从判断(归一正文里看不到标点), 交给人工。
    if s == 0:
        rs = 0
    elif s == len(idx):
        rs = idx[-1] + 1
    elif idx[s - 1] + 1 == idx[s]:
        rs = idx[s]
    else:
        return None, "缺字的位置紧挨标点, 无法确定插在前还是后, 请人工处理"
    return text[:rs] + right + text[rs:], None


# ------------------------------------------------------------- refetch ----
def _apply_refetch(book, group_paths, ch):
    """从同组其它版本复制缺失章正文, 插入目标书章节序列。

    返回 (来源文件名, 章号) 或 None。兄弟版本文件里已有该章正文,
    直接复制, 无需联网重抓。
    """
    missing_nos = _missing_numbers(book)
    if not missing_nos:
        return None

    target = ch or "第%d章" % missing_nos[0]
    want = None
    for n in missing_nos:                    # ch 里指定了具体号则优先
        if str(n) in ch or ("第%d章" % n) in ch:
            want = n
            break
    if want is None:
        want = missing_nos[0]

    for gp in group_paths:
        if Path(gp).resolve() == Path(book["path"]).resolve():
            continue                         # 跳过目标自身
        try:
            sibling = read_book(gp)
        except Exception:
            continue
        for name, text in sibling["chapters"]:
            if chap_no(name) == want and norm_ok(text):
                _insert_chapter(book, want, name, text)
                return Path(gp).name, want
    return None


def norm_ok(text):
    return len(norm_text(text)) >= 50


def _missing_numbers(book):
    """目标书的章号缺口列表 (与 review 的断档检测同口径)。"""
    nums = sorted(n for n in (chap_no(t) for t, _ in book["chapters"])
                  if n is not None)
    missing = []
    if len(nums) >= 2:
        prev = nums[0]
        for x in nums[1:]:
            if x > prev + 1:
                missing.extend(range(prev + 1, x))
            prev = x
    return missing


def _insert_chapter(book, num, name, text):
    """按章号升序把补来的章插入章节序列。"""
    chapters = book["chapters"]
    idx = len(chapters)
    for i, (n, _) in enumerate(chapters):
        cur = chap_no(n)
        if cur is not None and cur > num:
            idx = i
            break
    chapters.insert(idx, (name, text))


# ------------------------------------------------------------- 写回 -------
def _write_back(book, target_path):
    """修复后的内存模型重新导出覆盖原文件 (保持原文件名与格式)。

    先写同目录临时文件再替换: 导出中途失败不会留下半个成品。
    """
    p = Path(target_path)
    tmp = p.with_name(p.name + ".part")
    try:
        if p.suffix.lower() == ".epub":
            # export_epub 固定按 <书名>.epub 落盘。直接导出到成品目录的话,
            # 目录里恰好有一份文件名 = 书名的兄弟版本时, 会先把它覆盖掉再
            # move 走 —— 修一本书毁掉另一本。所以一律导出到私有临时目录,
            # 再拷回替换目标。
            with tempfile.TemporaryDirectory(prefix="bookdl_repair_") as td:
                shutil.copyfile(export_epub(_export_model(book), td), tmp)
        else:
            tmp.write_text(_txt_content(book), encoding="utf-8-sig")
        os.replace(tmp, p)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _export_model(book):
    """read_book 的章节元组 → export_epub 要的字典模型。

    v1.43 写回时把元组直接传给 export_epub, 取 ch["name"] 处 TypeError,
    EPUB 的修复从未成功写回过。
    """
    return {"title": book["title"], "author": book.get("author", ""),
            "source": book.get("source", ""),
            "total": len(book["chapters"]),
            "ok": sum(1 for _, t in book["chapters"] if t),
            "chapters": [{"name": n, "text": t} for n, t in book["chapters"]]}


def _txt_content(book):
    """修复写回用的 TXT 全文 (章节排版与 export_txt 一致)。

    头部原样保留(read_book 的 book["header"]), 只刷新"共 N 章,成功 M 章"
    这一行 —— 此前头部按 title/author/source 重新拼, 而这三个字段读 TXT 时
    根本读不出来, 写回一次作者和来源就变成空白。
    """
    chapters = book["chapters"]
    ok = sum(1 for _, t in chapters if t)
    header = list(book.get("header") or [])
    for i, ln in enumerate(header):
        if _COUNT_LINE.match(ln):
            header[i] = "共 %d 章,成功 %d 章" % (len(chapters), ok)
    out = header + (["", "=" * 40, ""] if header else [])
    for i, (name, text) in enumerate(chapters):
        if i:
            out.append("")
        out += [name, "", text]
    return "\n".join(out) + "\n"


# ===================================================== 修复版产物(v1.45.0) ==
# 与上面的 apply_fixes(原地覆盖)不同, 这里**只产新文件**:
#   downloads/repaired/<前缀>_修复版[_时间戳].(txt|epub)
#   downloads/repaired/<同前缀>_修复版[_时间戳].notes.json
# 原文件只读, 一个字节都不动。旁注永不进正文。

REPAIRED_DIRNAME = "repaired"
_MARK = "_修复版"


def repaired_root(downloads_root):
    """修复版目录(downloads/repaired)。"""
    return Path(downloads_root) / REPAIRED_DIRNAME


def _common_prefix(names):
    """取名文件的公共前缀(按 '_' 边界比)。

    单文件或无 '_' → 去扩展名; 无公共前缀 → 第一个文件名去扩展名。
    """
    stems = [Path(n).stem for n in names]
    if not stems:
        return "修复版"
    if len(stems) == 1:
        return stems[0]
    parts = [s.split("_") for s in stems]
    common = []
    for segs in zip(*parts):
        if len(set(segs)) == 1:
            common.append(segs[0])
        else:
            break
    return "_".join(common) if common else stems[0]


def _has_repair_mark(path):
    return _MARK in Path(path).stem


def pick_output_format(paths):
    """产物格式: TXT 数 >= EPUB 数 → txt, 否则 epub。"""
    txt = sum(1 for p in paths if Path(p).suffix.lower() == ".txt")
    epub = sum(1 for p in paths if Path(p).suffix.lower() == ".epub")
    return "epub" if epub > txt else "txt"


def _skeleton_of(d):
    """决策条目里标 is_skeleton 的版本项 → (文件名, 原文切片); 没有回 (None, "")。

    切片守卫只认这里的原文 —— decision["text"] 会被 AI 裁决覆盖成**替换后**
    的文本(review.ai_decide), 拿它比对会把所有已裁决项误拒。
    """
    for v in d.get("versions") or []:
        if v.get("is_skeleton"):
            return v.get("file"), v.get("text") or ""
    return None, ""


def _locate_chapter(chapters, by_name, d):
    """决策 → 全局骨架里的章下标。

    by_name.setdefault 恒取第一个同名章, 而决策表的 ch 只留了章名字符串 ——
    只按名定位会落到错的章上。ch_occ(同名第几次出现)才是跨文件可移植的键,
    取不到才回退按名定位。
    """
    ch = d.get("ch") or ""
    occ = d.get("ch_occ")
    if isinstance(occ, int) and occ >= 0:
        seen = 0
        for i, (n, _t) in enumerate(chapters):
            if n != ch:
                continue
            if seen == occ:
                return i
            seen += 1
    return by_name.get(ch)


def _resolve_base_text(d, skeleton_text, books, by_basename):
    """该章决策的基准文本: 服从报告标出的 is_skeleton 版本, 取不到回全局骨架。

    cross_scan 是**逐章**选骨架(该章归一字数最多的可信版本), 而这里原先按
    全书长度选一个骨架 —— 同一份决策表里 offset 可分属多个文件, 就会切到
    别的文件的同名章上。返回 (基准文本, 降级原因或 None)。
    """
    skel_file, _ = _skeleton_of(d)
    if not skel_file:
        return skeleton_text, None
    p = by_basename.get(skel_file)
    if p is None:
        return skeleton_text, "骨架文件 %s 不在修复组里" % skel_file
    chs = books[p]["chapters"]
    ch = d.get("ch") or ""
    occ = d.get("ch_occ")
    if isinstance(occ, int) and occ >= 0:
        seen = 0
        for n, t in chs:
            if n != ch:
                continue
            if seen == occ:
                return t, None
            seen += 1
    for n, t in chs:
        if n == ch:
            return t, None
    return skeleton_text, "骨架文件 %s 里找不到章 %s" % (skel_file, ch)


def build_repair_variant(paths, decisions, out_dir=None, refetch=None,
                         emit=None, norm=None):
    """按决策表组装修复版。原文件只读, 产物落 downloads/repaired/。

    paths:    参与修复的版本文件路径(至少 1 个)。
    decisions:决策表条目 [{id,ch,ch_occ,scope,action,source,text,offset,
              offset_end,context,versions,note}...]。
    refetch:  [{ch, from_file}] 补章指令(单独路径, 不进决策表)。
    norm:     生成决策表时的归一化口径(enabled/digits), 写入旁注以便复现。

    offset 语义: **原始骨架文本坐标**。S6 已把清洗/归一下标映射回原文,
    这里直接切片, 不再做任何归一。基准文本按决策里 versions[is_skeleton]
    指定的版本**逐章**取(与 cross_scan 的逐章骨架一致); 应用前用该版本
    记录的原文切片校验一次, 对不上就拒绝该条 —— 宁可不改, 不改错位置。

    返回 {"book","notes","format","title","applied","rejected","warnings"}。
    """
    def log(msg):
        if emit:
            emit(("log", msg))

    paths = [str(p) for p in paths if p]
    if not paths:
        raise ValueError("没有可修复的版本文件")
    for p in paths:
        if _has_repair_mark(p):
            raise ValueError("输入文件已是修复版(%s), 拒绝二次修复"
                             % Path(p).name)

    choices = (norm or {}).get("chapter_rules") or {}
    books = {p: read_book(p, chapter_rule=choices.get(Path(p).name)) for p in paths}
    by_basename = {Path(p).name: p for p in paths}

    def book_len(p):
        return sum(len(norm_text(t)) for _n, t in books[p]["chapters"])
    skel_path = max(paths, key=book_len)
    skel = books[skel_path]

    chapters = [(n, t) for n, t in skel["chapters"]]
    by_name = {}
    for i, (n, _t) in enumerate(chapters):
        by_name.setdefault(n, i)

    warnings = list(skel.get("warnings", []))
    applied, rejected = 0, 0

    # refetch: 从其它版本补章(组装前并入章节序, 不进决策表)
    refetched = set()
    for rf in (refetch or []):
        ch = rf.get("ch") or ""
        src = rf.get("from_file")
        if not src or src not in books:
            warnings.append("补章 %s: 来源版本不在组里" % ch)
            continue
        got = next((t for n, t in books[src]["chapters"] if n == ch), None)
        if not got:
            warnings.append("补章 %s: 来源版本没有这一章" % ch)
            continue
        if ch in by_name:
            cur = chapters[by_name[ch]][1]
            # 骨架该章已有正文且不比来源短 → 不覆盖。覆盖会用更短的来源章顶掉
            # 更完整的骨架章, 且该章决策的 offset 全部失效。
            if len(norm_text(cur)) >= len(norm_text(got)):
                warnings.append("补章 %s: 骨架该章已有正文且不比来源短, 不覆盖" % ch)
                continue
            chapters[by_name[ch]] = (ch, got)
            refetched.add(ch)
        else:
            _insert_chapter_keep_order(chapters, ch, got)
        applied += 1
    # 插入会移动下标, 补章后整体重建一次章名索引
    by_name = {}
    for i, (n, _t) in enumerate(chapters):
        by_name.setdefault(n, i)

    # 按决策表逐处应用(offset = 原始骨架文本坐标, 直接切片)
    notes_rows = []
    by_ch = {}
    for d in decisions or []:
        by_ch.setdefault(d.get("ch") or "", []).append(d)
    for ch, items in by_ch.items():
        if ch in refetched:
            warnings.append("%s: 该章已由补章整章替换, 跳过 %d 条决策"
                            "(offset 已失效)" % (ch, len(items)))
            continue
        idx = _locate_chapter(chapters, by_name, items[0])
        if idx is None:
            warnings.append("决策表引用了骨架里没有的章: %s" % ch)
            continue
        name, skel_text = chapters[idx]
        base, why = _resolve_base_text(items[0], skel_text, books, by_basename)
        if why:
            warnings.append("%s: %s, 回落全局骨架" % (ch, why))
        text = base
        orig = base
        # 同一章按 offset 从后往前应用, 避免前面的替换位移影响后面的坐标
        for d in sorted(items, key=lambda x: x.get("offset") or 0,
                        reverse=True):
            act = d.get("action") or "keep"
            src = d.get("source") or "本地"
            note = d.get("note") or ""
            off = d.get("offset")
            if off is None or off < 0 or off > len(text):
                warnings.append("%s: 决策 %s 的 offset 越界或缺失, 跳过"
                                % (ch, d.get("id") or "?"))
                continue
            _f, expect = _skeleton_of(d)
            end = d.get("offset_end")
            if end is None or end < off:
                # 缺 offset_end 时按**原文**长度推算(decision["text"] 是替换后
                # 的文本, 拿它算原区间长度是错的)。
                end = min(len(text), off + (len(expect) if expect
                                            else len(d.get("text") or "")))
            if expect and text[off:end] != expect:
                warnings.append("%s: 决策 %s 的切片与决策表原文不符, 拒绝"
                                % (ch, d.get("id") or "?"))
                continue
            if act == "keep":
                if note.startswith("未采纳"):
                    rejected += 1
                    notes_rows.append({"ch": ch, "id": d.get("id"),
                                       "action": "keep", "source": src,
                                       "note": note})
                continue                 # 保留骨架, 不动文本
            if act == "manual":
                # v1.46.0: AI 裁决被本地安全校验拒收 / 未开 AI 的大段差异
                # 一律降级 manual —— 转人工, 绝不自动改正文, 也不能落进下面
                # 的"未知动作"警告(那样会掩盖真实待办)。
                rejected += 1
                notes_rows.append({"ch": ch, "id": d.get("id"),
                                   "action": "manual", "source": src,
                                   "note": note or "需人工裁决"})
                warnings.append("%s: 决策 %s 需人工裁决, 未自动修改"
                                % (ch, d.get("id") or "?"))
                continue
            if act in ("No", "replace", "merge"):
                new = d.get("text") or ""
                text = text[:off] + new + text[end:]
                applied += 1
                notes_rows.append({"ch": ch, "id": d.get("id"),
                                   "action": act, "source": src,
                                   "note": note})
            else:
                warnings.append("%s: 未知决策动作 %r" % (ch, act))
        if text != orig:
            chapters[idx] = (name, text)
            warnings.extend(_consistency_check(name, orig, text))

    fmt = pick_output_format(paths)
    out_root = Path(out_dir) if out_dir else (
        Path(paths[0]).parent / REPAIRED_DIRNAME)
    out_root.mkdir(parents=True, exist_ok=True)
    prefix = _common_prefix([Path(p).name for p in paths])
    book_path = _unique_path(out_root, "%s%s" % (prefix, _MARK), ".%s" % fmt)
    notes_path = book_path.with_suffix(".notes.json")

    model = {"title": prefix, "author": skel.get("author", ""),
             "source": skel.get("source", ""),
             "total": len(chapters),
             "ok": sum(1 for _n, t in chapters if t),
             "chapters": [{"name": n, "text": t} for n, t in chapters]}
    suffix = _MARK + book_path.stem[len(prefix) + len(_MARK):]
    if fmt == "epub":
        from legado.export import export_epub
        written = export_epub(model, str(out_root), suffix=suffix)
    else:
        if "header" in skel:
            book_path.write_text(_txt_content({**skel, "chapters": chapters}),
                                 encoding="utf-8-sig")
            written = book_path
        else:
            from legado.export import export_txt
            written = export_txt(model, str(out_root), suffix=suffix)
    book_path = Path(written)
    notes_path = book_path.with_suffix(".notes.json")

    payload = {
        "version": 1,
        "book": prefix,
        "generated": _now_str(),
        "source_versions": [Path(p).name for p in paths],
        "skeleton_version": Path(skel_path).name,
        "format": fmt,
        "norm": norm or {"enabled": True, "digits": False},
        "applied": applied,
        "rejected": rejected,
        "warnings": warnings,
        "notes": notes_rows,
    }
    _write_notes(notes_path, payload)
    log("[完成] 已生成 %s，原文件未改动" % book_path.name)
    return {"book": str(book_path), "notes": str(notes_path), "format": fmt,
            "title": prefix, "applied": applied, "rejected": rejected,
            "warnings": warnings}


def _insert_chapter_keep_order(chapters, ch, text):
    """按章号顺序插入一章(不整表重排 —— 分卷重启章号重排会交错)。"""
    no = chap_no(ch)
    idx = len(chapters)
    if no is not None:
        for i, (n, _t) in enumerate(chapters):
            cn = chap_no(n)
            if cn is not None and cn > no:
                idx = i
                break
    chapters.insert(idx, (ch, text))


def _consistency_check(name, before, after):
    """全文一致性检查(章节级): 长度突变 / 重复段落。只产 warning, 不阻断。"""
    out = []
    nb, na = len(norm_text(before)), len(norm_text(after))
    if nb and na < nb * 0.1:
        out.append("%s: 修复后正文不足原文 10%%(%d → %d 字)"
                   % (name, nb, na))
    if nb and na > nb * 3:
        out.append("%s: 修复后正文超过原文 3 倍(%d → %d 字)"
                   % (name, nb, na))
    paras = [p.strip() for p in re.split(r"\n\s*\n", after or "") if p.strip()]
    for i in range(1, len(paras)):
        if paras[i] == paras[i - 1] and len(paras[i]) > 30:
            out.append("%s: 出现重复段落(第 %d/%d 段相同)" % (name, i, i + 1))
            break
    return out


def _now_str():
    import time
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _unique_path(root, base, ext):
    """重名时加时间戳: <base>_yyyyMMdd_HHmm<ext>。"""
    import time
    p = Path(root) / ("%s%s" % (base, ext))
    if not p.exists():
        return p
    return Path(root) / ("%s_%s%s" % (base, time.strftime("%Y%m%d_%H%M"), ext))


def _write_notes(path, payload):
    import json
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, path)
