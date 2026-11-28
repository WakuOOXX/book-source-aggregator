# -*- coding: utf-8 -*-
"""core.repair —— 校验报告的修复执行(v1.43)。

按"分类型人工处理"确认后的清单真实写回下载文件:
  replace (typo/watermark/garbled): 对目标章文本执行确定性替换/清除;
  refetch  (gap/empty):             从同组其它版本**复制**该章正文补入
                                    (兄弟版本文件里已有该章, 无需联网重抓);
写回 = 修复后的内存模型重新导出覆盖原文件 (TXT 按 export_txt 格式拼接;
EPUB 经 export_epub 生成后移动覆盖) —— 完全绕开 zip 就地修改。
"""
import re
import shutil
from pathlib import Path

from .review import (AD_PATTERNS, TYPO_PAIRS, read_book, norm_title,
                     norm_text, chap_no)
from .export import export_epub


def apply_fixes(target_path, group_paths, fixes, emit=None, stop=None):
    """执行修复清单并写回 target_path。

    group_paths: 同名组的全部版本文件路径 (refetch 的复制来源)。
    fixes: [{"kind","ch","action"}...] (来自校验报告的人工勾选)。
    返回 (applied, failed): 每项 {"ch","kind","result"}。
    """
    def log(msg):
        if emit:
            emit(("log", msg))

    applied, failed = [], []
    book = read_book(target_path)
    chapter_names = [n for n, _ in book["chapters"]]

    for fx in fixes:
        kind = fx.get("kind", "")
        ch = fx.get("ch", "")
        action = fx.get("action", "manual")
        if action == "manual":
            failed.append({"ch": ch, "kind": kind,
                           "result": "人工定夺项, 不自动修改"})
            continue

        try:
            if action == "replace":
                n = _apply_replace(book["chapters"], ch, kind)
                if n:
                    applied.append({"ch": ch, "kind": kind,
                                    "result": "已替换 %d 处" % n})
                else:
                    failed.append({"ch": ch, "kind": kind,
                                   "result": "未找到可替换内容"})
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
        _write_back(book, target_path)
        log("[完成] 修复已写回 %s" % Path(target_path).name)

    return applied, failed


# ------------------------------------------------------------- replace ----
def _apply_replace(chapters, ch, kind):
    """对 ch 指定的章 (None/"全书" = 全部) 执行确定性替换, 返回修改章数。"""
    targets = _select_chapters(chapters, ch)
    changed = 0
    for name, text in targets:
        new_text = _replace_text(text, kind)
        if new_text != text:
            _set_chapter_text(chapters, name, new_text)
            changed += 1
    return changed


def _select_chapters(chapters, ch):
    """按章节名/编号筛选章节; "全书" 或匹配不到时返回全部。"""
    if ch and ch != "全书":
        exact = [(n, t) for n, t in chapters if n == ch or n.startswith(ch)]
        if exact:
            return exact
        no = chap_no(ch)
        if no is not None:
            matched = [(n, t) for n, t in chapters if chap_no(n) == no]
            if matched:
                return matched
    return list(chapters)


def _replace_text(text, kind):
    if kind == "watermark":
        # 水印/推广: 删除匹配行 (AD_PATTERNS 行级清除)。
        lines = text.split("\n")
        kept = [ln for ln in lines
                if not any(pat.search(ln) for pat in AD_PATTERNS)]
        return "\n".join(kept)
    if kind == "garbled":
        return re.sub("�{3,}", "", text)
    if kind == "typo":
        for wrong, right in TYPO_PAIRS:
            text = text.replace(wrong, right)
        return text
    return text


def _set_chapter_text(chapters, name, new_text):
    for i, (n, _) in enumerate(chapters):
        if n == name:
            chapters[i] = (n, new_text)
            return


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
    book["total"] = len(chapters)
    book["ok"] = book.get("ok", 0) + 1


# ------------------------------------------------------------- 写回 -------
def _write_back(book, target_path):
    """修复后的内存模型重新导出覆盖原文件 (保持原文件名与格式)。"""
    p = Path(target_path)
    tmp_dir = p.parent
    if p.suffix.lower() == ".epub":
        gen = Path(str(p.with_suffix("")))          # export_epub 生成 <书名>.epub
        export_epub(book, str(tmp_dir))
        produced = tmp_dir / ("%s.epub" % _safe_title(book["title"]))
        shutil.move(str(produced), str(p))
    else:
        data = _txt_content(book)
        p.write_text(data, encoding="utf-8-sig")


def _safe_title(title):
    from .export import safe_name
    return safe_name(title)


def _txt_content(book):
    """与 export_txt 同格式拼接 (重写覆盖用)。"""
    ok = sum(1 for _, t in book["chapters"] if t)
    parts = ["%s\n作者:%s\n来源书源:%s\n共 %d 章,成功 %d 章\n" % (
        book["title"], book.get("author", ""), book.get("source", ""),
        book["total"], ok)]
    for name, text in book["chapters"]:
        parts.append("\n" + "=" * 40 + "\n%s\n\n%s\n" % (name, text))
    return "\n".join(parts)
