# -*- coding: utf-8 -*-
"""core.repair / 交叉校验修复写回(v1.44.4)。

此前修复会改错书或改不成:
  · 交叉校验 pair 方向反(基准版写法→出错版写法), 照着改等于把对的改成错的;
  · 前端固定把修复发给组里第一个文件, 出错版本排后面时改的是别的书;
  · 单章定位不到就落到全书, 一条单章修复被应用到整本;
  · EPUB 写回把章节元组直接传 export_epub(从未成功), 成功后还会先覆盖同名
    的兄弟版本; TXT 写回丢作者/来源行, 并往每章正文前塞一行 '===='。

不联网: 成品用 legado.export 现做, 全程落临时目录。
"""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server
from core import config as cfg_mod
from core import repair, review
from legado.export import export_epub, export_txt

FILL = "夜色沉了下来，风从窗缝里钻进来，烛火晃了两晃。"
GOOD = "他推开门走了进去。她笑了笑，没有说话。" + FILL * 12
BAD = GOOD.replace("他推开门", "她推开门", 1)       # 只有开头那个"他"不同


def _model(title, chapters, author="某人", source="源X"):
    return {"title": title, "author": author, "source": source,
            "total": len(chapters), "ok": len(chapters),
            "chapters": [{"name": n, "text": t} for n, t in chapters]}


def _logs(objs):
    return [o["payload"] for o in objs if o.get("kind") == "log"]


class CrossRepairRouting(unittest.TestCase):
    """三版本多数表决: 修复只改出错的那一版、只改对的那一处。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_repair_")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.paths = {}
        for src, body in (("源A", GOOD), ("源B", BAD), ("源C", GOOD)):
            self.paths[src] = export_txt(
                _model("测试书", [("第一章 起", FILL * 6), ("第二章 承", body)]),
                self.dir, suffix="_" + src)

    def _review(self):
        """走真实编排 review_run, 取交叉校验给出的问题条目。"""
        hits = []
        review.review_run(
            list(self.paths.values()), "cross",
            lambda ev: hits.append(ev) if ev[0] == "arhit" else None,
            report_dir=self.dir / "reports")
        return [it for _, (_, it) in hits if it["engine"] == "cross"]

    def _apply(self, fixes, default="源A"):
        """模拟前端: path = 组里第一个版本, 其余作 group_paths。"""
        buf = io.StringIO()
        with patch.object(cfg_mod, "DEFAULT_OUT", self.dir):
            srv = server.Server(out=buf, source_dir=self.dir, state_file=False)
            order = [self.paths[default]] + [p for k, p in self.paths.items()
                                             if k != default]
            srv._cmd_repair_apply({"path": order[0], "group_paths": order[1:],
                                   "fixes": fixes})
            srv._tasks[srv._task_seq]["_thread"].join(10)
        return [json.loads(l) for l in buf.getvalue().splitlines() if l.strip()]

    def _typo(self):
        typo = [i for i in self._review() if i["kind"] == "typo"]
        self.assertEqual(len(typo), 1)
        return typo[0]

    def test_issue_points_at_deviant_with_base_spelling(self):
        it = self._typo()
        norm = review.norm_text(BAD)
        self.assertEqual(it["file"], [Path(self.paths["源B"]).name])
        self.assertEqual(it["pair"], ["她", "他"])          # 错写 → 正写
        self.assertEqual(it["ctx"], ["", norm[1:13]])      # 取自出错版正文
        self.assertEqual(it["fix"], "采用基准版")
        self.assertEqual(it["action"], "replace")
        self.assertIn("「她」→「他」", it["text"])

    def test_fix_changes_deviant_only_and_only_that_spot(self):
        before = {k: Path(p).read_bytes() for k, p in self.paths.items()}
        objs = self._apply([self._typo()])
        text = review.read_book(self.paths["源B"])["chapters"][1][1]
        self.assertIn("他推开门走了进去。她笑了笑", text)   # 后面那个"她"不动
        self.assertEqual(Path(self.paths["源A"]).read_bytes(), before["源A"])
        self.assertEqual(Path(self.paths["源C"]).read_bytes(), before["源C"])
        self.assertNotEqual(Path(self.paths["源B"]).read_bytes(), before["源B"])
        msgs = _logs(objs)
        self.assertTrue(any("测试书_源B.txt: 已写回 1 项, 未执行 0 项" in m
                            for m in msgs), msgs)

    def test_routing_works_whichever_version_is_first(self):
        # 出错版正好是 paths[0] 时也要改对位置(此前方向反, 会把对的改成错的)
        self._apply([self._typo()], default="源B")
        self.assertIn("他推开门走了进去。她笑了笑",
                      review.read_book(self.paths["源B"])["chapters"][1][1])
        self.assertNotIn("她推开门",
                         review.read_book(self.paths["源A"])["chapters"][1][1])

    def test_typo_without_context_is_rejected(self):
        """旧报告(pair 方向反、没有上下文)不能照着改。"""
        before = Path(self.paths["源B"]).read_bytes()
        objs = self._apply([{"kind": "typo", "ch": "第二章 承", "action": "replace",
                             "pair": ["她", "他"],
                             "file": [Path(self.paths["源B"]).name]}])
        self.assertEqual(Path(self.paths["源B"]).read_bytes(), before)
        self.assertTrue(any("缺少定位上下文" in m for m in _logs(objs)), _logs(objs))

    def test_file_outside_group_is_refused(self):
        before = {k: Path(p).read_bytes() for k, p in self.paths.items()}
        objs = self._apply([{"kind": "typo", "ch": "第二章 承", "action": "replace",
                             "pair": ["帐号", "账号"], "file": ["别的书.txt"]}])
        self.assertTrue(any("不在本组文件里" in m for m in _logs(objs)), _logs(objs))
        self.assertEqual({k: Path(p).read_bytes() for k, p in self.paths.items()},
                         before)


class GapFanOut(unittest.TestCase):
    """一条缺章问题可能同时命中多个版本, 修复要分发到每个缺章文件。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_repair_")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        # 章头不带标题时交叉校验才会按章号报缺章
        self.paths = {
            src: export_txt(_model("缺章书", [("第%d章" % i, FILL * 5) for i in nos]),
                            self.dir, suffix="_" + src)
            for src, nos in (("甲", (1, 2, 3, 4)), ("乙", (1, 2, 4)), ("丙", (1, 2, 4)))}
        hits = []
        review.review_run(list(self.paths.values()), "cross",
                          lambda ev: hits.append(ev) if ev[0] == "arhit" else None,
                          report_dir=self.dir / "reports")
        self.issues = [it for _, (_, it) in hits if it["engine"] == "cross"]

    def test_one_gap_issue_covers_both_lacking_versions(self):
        gaps = [i for i in self.issues if i["kind"] == "gap"]
        self.assertEqual(len(gaps), 1, gaps)
        self.assertEqual(sorted(gaps[0]["file"]),
                         sorted(Path(self.paths[s]).name for s in ("乙", "丙")))
        buf = io.StringIO()
        with patch.object(cfg_mod, "DEFAULT_OUT", self.dir):
            srv = server.Server(out=buf, source_dir=self.dir, state_file=False)
            srv._cmd_repair_apply({
                "path": self.paths["甲"],
                "group_paths": [self.paths["乙"], self.paths["丙"]],
                "fixes": gaps})
            srv._tasks[srv._task_seq]["_thread"].join(10)
        for src in ("乙", "丙"):
            self.assertEqual([n for n, _ in review.read_book(self.paths[src])["chapters"]],
                             ["第1章", "第2章", "第3章", "第4章"])


class ChapterSelection(unittest.TestCase):
    """定位不到或有多章同名时不猜, 更不能落到全书。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_repair_")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.chapters = [("第一章 起", "他从帐号里退了出来。"), ("第二章 承", FILL)]

    def _txt(self, chapters, name="分卷书"):
        return export_txt(_model("分卷书", chapters), self.dir, suffix="_" + name)

    def test_rules(self):
        sel = repair._select_chapters
        chs = [("第一章 甲", ""), ("第一章 乙", ""), ("第二章 甲", "")]
        self.assertEqual(sel(chs, ""), ([0, 1, 2], None))       # 空 = 全书
        self.assertEqual(sel(chs, "全书"), ([0, 1, 2], None))
        self.assertEqual(sel(chs, "第一章 甲 等 2 章"), ([0, 1, 2], None))  # 本地规则聚合写法
        self.assertEqual(sel(chs, "第二章 甲"), ([2], None))     # 精确
        self.assertEqual(sel([("第2章 很长很长的章名", "")], "第2章 很长很长的"),
                         ([0], None))                            # 前缀
        self.assertEqual(sel([("第二章 乙", ""), ("第一章 甲", "")], "第2章"),
                         ([0], None))                            # 章号唯一
        idx, why = sel(chs, "第一章")
        self.assertEqual((idx, why), ([], "章名前缀相同的有 2 章, 无法确定是哪一章"))
        idx, why = sel([("第一章 甲", ""), ("第一章 甲", "")], "第一章 甲")
        self.assertEqual((idx, why), ([], "同名章节的有 2 章, 无法确定是哪一章"))
        idx, why = sel(chs, "第九章 不存在")
        self.assertEqual((idx, why), ([], "没有找到这一章"))

    def test_unknown_chapter_leaves_file_untouched(self):
        p = self._txt(self.chapters + [("第3章 丙", "请访问 www.spam.com")])
        before = Path(p).read_bytes()
        done, failed = repair.apply_fixes(p, [], [
            {"kind": "watermark", "ch": "第九章 不存在", "action": "replace"}])
        self.assertEqual(done, [])
        self.assertEqual(failed[0]["result"], "没有找到这一章")
        self.assertEqual(Path(p).read_bytes(), before)

    def test_safe_pair_without_context_applies(self):
        """本地规则的错字表("错写一定不对")仍按聚合写法全书替换。"""
        p = self._txt(self.chapters)
        done, failed = repair.apply_fixes(p, [], [
            {"kind": "typo", "ch": "第一章 起 等 1 章", "action": "replace",
             "pair": ["帐号", "账号"]}])
        self.assertEqual(len(done), 1, failed)
        self.assertIn("账号", review.read_book(p)["chapters"][0][1])


class ReplaceAtContext(unittest.TestCase):
    def test_norm_text_indexed_matches_norm_text(self):
        samples = [None, "", " plain 文本 ", "他&#183;说 &amp; &quot;x&quot;",
                   "&amp;amp; 甲 &#183; 乙 &#999; 丙&nbsp;丁", "&&amp;",
                   "A&lt;B&gt;C&apos;D &nbsp;E&#183F"]
        for s in samples:
            norm, idx = review.norm_text_indexed(s)
            self.assertEqual(norm, review.norm_text(s), s)
            self.assertEqual(len(idx), len(norm), s)
            self.assertEqual("".join((s or "")[i] for i in idx), norm, s)

    def test_changes_only_the_context_spot(self):
        text = '他，她说：“他来了。”\n她还笑着。'
        # 归一正文 = 他说他来了她还笑着: 只改第 2 个字, 后面那个她不动
        out, why = repair._replace_at_context(text, '她', '他', ('他', '说他来了她还笑着'))
        self.assertIsNone(why)
        self.assertEqual(out, '他，他说：“他来了。”\n她还笑着。')

    def test_keeps_entities_around_the_spot(self):
        # 归一正文 = 甲乙兵说丁, 定位到兵; 原文里的 &#183; 原样保留
        text = '甲乙&#183;兵&#183;说丁'
        out, why = repair._replace_at_context(text, '兵', '丙', ('甲乙', '说丁'))
        self.assertIsNone(why)
        self.assertEqual(out, '甲乙&#183;丙&#183;说丁')

    def test_shrinks_context_after_nearby_edit(self):
        # 报告生成后同一章前面被清过水印(XX 没了): 全长上下文找不到, 缩短后
        # 仍能唯一定位; 目标词近处有改动的不迁就, 直接报重新校验
        text = '一二三四五六七八九十甲乙丙丁戊己庚辛壬癸'
        out, why = repair._replace_at_context(
            text, '丙', '某', ('二三四五六七XX九十甲乙', '丁戊己庚辛壬癸'))
        self.assertIsNone(why)
        self.assertEqual(out, '一二三四五六七八九十甲乙某丁戊己庚辛壬癸')
        out, why = repair._replace_at_context(text, '丙', '某', ('九十XX', ''))
        self.assertIsNone(out)
        self.assertIn('请重新校验', why)

    def test_rejects_ambiguous_or_missing_spot(self):
        text = "她说好。她说好。"
        out, why = repair._replace_at_context(text, "她", "他", ("", "说好"))
        self.assertIsNone(out)
        self.assertIn("没找到唯一一处", why)
        out, why = repair._replace_at_context(text, "她", "他", ("不存在的前文", "说好"))
        self.assertIsNone(out)
        self.assertIn("请重新校验", why)

    def test_inserts_missing_text(self):
        # 基准版 "甲乙丙丁", 这一版缺 "丙": 在乙和丁之间补回
        out, why = repair._replace_at_context("甲，乙丁。", "", "丙", ("甲乙", "丁"))
        self.assertIsNone(why)
        self.assertEqual(out, "甲，乙丙丁。")
        # 缺字处夹着标点: 插在标点前还是后无从判断, 交给人工
        out, why = repair._replace_at_context("甲。丁", "", "丙", ("甲", "丁"))
        self.assertIsNone(out)
        self.assertIn("紧挨标点", why)

    def test_removes_extra_text(self):
        # 这一版多出一段(基准版没有): wrong = 多出来的字, right = 空
        out, why = repair._replace_at_context("甲乙垃圾丙丁", "垃圾", "", ("甲乙", "丙丁"))
        self.assertIsNone(why)
        self.assertEqual(out, "甲乙丙丁")


class WriteBack(unittest.TestCase):
    """写回保持原文件名/格式, 不碰同目录的兄弟版本, 不丢头部信息。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bdl_repair_")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def test_epub_fix_keeps_name_author_and_sibling(self):
        victim = export_epub(_model("书名", [
            ("第1章 开端", "他登录了帐号。请访问 www.spam.com 阅读最新网址"),
            ("第2章 发展", FILL)]), self.dir, suffix="_源A")
        # 文件名恰好等于书名的兄弟版本: 写回时不能被它顶掉
        sibling = export_epub(_model("书名", [("第1章 开端", FILL * 3)],
                                     author="另一个人"), self.dir)
        sib_before = Path(sibling).read_bytes()
        done, failed = repair.apply_fixes(victim, [sibling], [
            {"kind": "typo", "ch": "第1章 开端", "action": "replace",
             "pair": ["帐号", "账号"]},
            {"kind": "watermark", "ch": "第1章 开端", "action": "replace"}])
        self.assertEqual(len(done), 2, failed)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()),
                         ["书名.epub", "书名_源A.epub"])
        self.assertEqual(Path(sibling).read_bytes(), sib_before)
        book = review.read_book(victim)
        self.assertEqual([n for n, _ in book["chapters"]], ["第1章 开端", "第2章 发展"])
        self.assertIn("账号", book["chapters"][0][1])
        self.assertNotIn("spam", book["chapters"][0][1])
        self.assertEqual(review._epub_author(victim), "某人")

    def test_txt_write_back_keeps_header(self):
        p = export_txt(_model("书名", [("第1章 开端", "他从帐号里退了出来。"),
                                       ("第2章 发展", FILL)],
                              author="某人", source="源X"), self.dir, suffix="_源A")
        head = Path(p).read_text(encoding="utf-8-sig").splitlines()[:4]
        done, failed = repair.apply_fixes(p, [], [
            {"kind": "typo", "ch": "第1章 开端", "action": "replace",
             "pair": ["帐号", "账号"]}])
        self.assertEqual(len(done), 1, failed)
        lines = Path(p).read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(lines[:4], head)
        self.assertEqual(head, ["书名", "作者:某人", "来源书源:源X", "共 2 章,成功 2 章"])
        self.assertEqual(sum(1 for ln in lines if ln == "=" * 40), 1)
        book = review.read_book(p)
        self.assertEqual(len(book["chapters"]), 2)
        self.assertIn("账号", book["chapters"][0][1])
        self.assertNotIn("====", book["chapters"][0][1])
        self.assertEqual((book["author"], book["source"]), ("某人", "源X"))

    def test_txt_count_line_follows_inserted_chapter(self):
        p = export_txt(_model("书名", [("第1章 甲", FILL), ("第3章 丙", FILL)]),
                       self.dir)
        done, failed = repair.apply_fixes(p, [], [
            {"kind": "gap", "ch": "全书", "action": "refetch"}])
        self.assertEqual(done, [], failed)            # 没有兄弟版本可补
        other = export_txt(_model("书名", [("第1章 甲", FILL), ("第2章 乙", FILL * 4),
                                           ("第3章 丙", FILL)]), self.dir, suffix="_源B")
        done, failed = repair.apply_fixes(p, [other], [
            {"kind": "gap", "ch": "全书", "action": "refetch"}])
        self.assertEqual(len(done), 1, failed)
        lines = Path(p).read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(lines[3], "共 3 章,成功 3 章")
        self.assertEqual([n for n, _ in review.read_book(p)["chapters"]],
                         ["第1章 甲", "第2章 乙", "第3章 丙"])

    def test_third_party_txt_header_survives(self):
        text = ("《某书》 作者:某人\n简介：这是一个测试。\n\n"
                "第一章，开篇\n\n    他做了其它安排。\n\n"
                "第二章，继续\n\n    正文二。\n")
        p = self.dir / "某书.txt"
        p.write_text(text, encoding="utf-8")
        done, failed = repair.apply_fixes(str(p), [], [
            {"kind": "typo", "ch": "第一章，开篇", "action": "replace",
             "pair": ["其它", "其他"]}])
        self.assertEqual(len(done), 1, failed)
        out = Path(p).read_text(encoding="utf-8-sig")
        self.assertTrue(out.startswith(
            "《某书》 作者:某人\n简介：这是一个测试。\n\n" + "=" * 40
            + "\n\n第一章，开篇"), out[:120])
        self.assertIn("其他安排", out)


if __name__ == "__main__":
    unittest.main()
