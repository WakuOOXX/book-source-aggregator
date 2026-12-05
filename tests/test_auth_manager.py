# -*- coding: utf-8 -*-
"""core.auth_manager(登录头管理业务核)单元测试。

覆盖:
① 纯逻辑:parse_header / filter_sources(过滤 + ●标记) / collect_targets(
   主机去重 + 跳过已配) / build_login_map / apply_to_urls / remove_urls / persist;
② AuthManager 全自动三段式:Phase0 秒过直存 → auto_done 汇总(CDP 全打桩);
③ Phase1 并行扫:标签开/关、按域抓 Cookie、para_done 计数与 pprog 事件;
④ Phase2 并行登录扫状态机:到站静默满抓取、暂停冻结倒计时(暂停时长顺延)、
   stop_req 收尾、浏览器死亡全跳过 —— 用可控虚拟时钟驱动,不真等;
⑤ 手动逐站:grab_current 抓到即合并保存并跳下一站 / 批量结束的 batch_done;
   skip_site 并行阶段守卫;toggle_pause 语义;finish 复位。
"""
import sys
import time as _realtime
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import auth_manager as am


def evkinds(evs):
    return [k for k, _ in evs]


def wait_event(evs, kind, timeout=5.0):
    deadline = _realtime.time() + timeout
    while _realtime.time() < deadline:
        if any(k == kind for k, _ in evs):
            return True
        _realtime.sleep(0.01)
    return False


# --------------------------------------------------------------- ① 纯逻辑 ----


class TestParseHeader(unittest.TestCase):
    def test_json(self):
        self.assertEqual(am.parse_header('{"Referer": "https://x.com/"}'),
                         {"Referer": "https://x.com/"})
        self.assertEqual(am.parse_header(""), {})

    def test_ast_fallback(self):
        # 容错单引号写法(JSON 失败 → ast)
        self.assertEqual(am.parse_header("{'A': 'b'}"), {"A": "b"})

    def test_invalid_returns_none(self):
        self.assertIsNone(am.parse_header("不是 JSON"))
        self.assertIsNone(am.parse_header("[1, 2]"))   # 非 dict


class TestFilterSources(unittest.TestCase):
    SOURCES = [
        {"bookSourceName": "起点", "bookSourceUrl": "https://qidian.com"},
        {"bookSourceName": "番茄", "bookSourceUrl": "https://fanqienovel.com"},
    ]

    def test_filter_and_mark(self):
        auth = {"https://qidian.com": {"cookie": "k=v"}}
        rows = am.filter_sources(self.SOURCES, auth, "")
        self.assertEqual(rows, [("● 起点", "https://qidian.com"),
                                ("番茄", "https://fanqienovel.com")])

    def test_kw_matches_name_and_url_case_insensitive(self):
        self.assertEqual([r[1] for r in am.filter_sources(
            self.SOURCES, {}, "番茄")], ["https://fanqienovel.com"])
        self.assertEqual([r[1] for r in am.filter_sources(
            self.SOURCES, {}, "FANQIE")], ["https://fanqienovel.com"])
        self.assertEqual(am.filter_sources(self.SOURCES, {}, "不存在"), [])


class TestCollectTargets(unittest.TestCase):
    def test_host_dedupe_and_scheme_fill(self):
        urls = {"http://a.com/x", "a.com/y", "https://b.com/"}
        targets, skipped, n_all = am.collect_targets(urls, {}, False)
        self.assertEqual(n_all, 2)
        self.assertEqual(skipped, 0)
        self.assertEqual(targets["a.com"], {"http://a.com/x", "http://a.com/y"})
        self.assertEqual(set(targets), {"a.com", "b.com"})

    def test_skip_configured(self):
        urls = {"http://a.com/", "http://b.com/"}
        auth = {"http://a.com/": {"cookie": "k=v"}}
        targets, skipped, n_all = am.collect_targets(urls, auth, True)
        self.assertEqual(set(targets), {"b.com"})
        self.assertEqual((skipped, n_all), (1, 2))
        # 不跳过时全部保留
        targets2, skipped2, _ = am.collect_targets(urls, auth, False)
        self.assertEqual((set(targets2), skipped2), ({"a.com", "b.com"}, 0))


class TestBuildLoginMap(unittest.TestCase):
    def test_prefers_plain_login_url_and_skips_js(self):
        sources = [
            {"bookSourceUrl": "qidian.com",           # 无协议也能取主机
             "loginUrl": "https://passport.qidian.com/login"},
            {"bookSourceUrl": "https://b.com", "loginUrl": "<js>1</js>"},
            {"bookSourceUrl": "https://b.com", "loginUrl": "javascript:x"},
        ]
        lm = am.build_login_map(sources)
        self.assertEqual(lm, {"qidian.com": "https://passport.qidian.com/login"})


class TestApplyAndRemove(unittest.TestCase):
    def test_apply_both(self):
        auth = {}
        am.apply_to_urls(auth, {"u1", "u2"}, "a=b", {"Referer": "x"})
        self.assertEqual(auth["u1"], {"cookie": "a=b", "header": {"Referer": "x"}})
        self.assertEqual(auth["u2"], auth["u1"])

    def test_apply_empty_removes(self):
        auth = {"u1": {"cookie": "old"}}
        am.apply_to_urls(auth, {"u1"}, "", {})
        self.assertNotIn("u1", auth)

    def test_remove_urls(self):
        auth = {"u1": {"cookie": "a"}, "u2": {"cookie": "b"}}
        removed = am.remove_urls(auth, {"u1", "u3"})
        self.assertEqual(removed, ["u1"])
        self.assertEqual(set(auth), {"u2"})

    def test_persist_saves_and_injects_engine(self):
        auth = {"u": {"cookie": "k=v"}}
        with patch.object(am, "save_auth_state") as psave, \
                patch.object(am.engine, "set_auth") as pset:
            am.persist(auth)
        psave.assert_called_once_with(auth)
        pset.assert_called_once_with(auth)


# ----------------------------------------------- ② 三段式 + ③ 并行扫 --------


class ManagerCase(unittest.TestCase):
    """AuthManager 公共底座:CDP 全打桩,事件收进列表,persist 不落盘。"""

    def setUp(self):
        self.evs = []
        self.auth = {}
        self.mgr = am.AuthManager(self.auth, self.evs.append,
                                  profile_dir=Path("_t_profile"))
        for p in (patch.object(am, "save_auth_state"),
                  patch.object(am.engine, "set_auth")):
            p.start()
            self.addCleanup(p.stop)

    def stub(self, **kw):
        for name, val in kw.items():
            p = patch.object(am.cdp_cookie, name, val)
            p.start()
            self.addCleanup(p.stop)


class TestAutoInstant(ManagerCase):
    def test_phase0_instant_saves_and_summarizes(self):
        """浏览器已有全部站点 Cookie → Phase0 秒过直存,无并行/登录扫。"""
        self.mgr.begin(["a.com"], {"a.com": {"http://a.com/"}}, {}, 4, auto=True)
        self.stub(launch_for_auth=lambda url, prof, timeout=30: "H",
                  all_cookies=lambda h: [{"name": "ck", "value": "v",
                                          "domain": ".a.com"}])
        self.mgr._run_auto()
        done = self.evs[-1]
        self.assertEqual(done[0], "auto_done")
        self.assertEqual(done[1], {"n_instant": 1, "n_para": 0, "n_login": 0,
                                   "n_login_got": 0, "stopped": False})
        self.assertEqual(self.auth["http://a.com/"]["cookie"], "ck=v")
        self.assertNotIn("lprog", evkinds(self.evs))

    def test_error_path_emits_error_then_auto_done(self):
        """启动失败也必须发 auto_done 收尾: 否则批量状态机永不释放, 之后每次
        批量抓取都被「已有批量抓取在进行」拒绝(v1.44.4 修复)。"""
        self.mgr.begin(["a.com"], {"a.com": {"http://a.com/"}}, {}, 4, auto=True)
        def _boom(*a, **k):
            raise RuntimeError("boom")
        self.stub(launch_for_auth=_boom)
        closed = []
        self.stub(close=lambda h: closed.append(h))
        self.mgr._run_auto()
        self.assertIn(("error", "批量抓取中断: boom"), self.evs)
        done = self.evs[-1]
        self.assertEqual(done[0], "auto_done")
        self.assertEqual(done[1]["error"], "boom")
        self.assertTrue(done[1]["stopped"])
        self.assertFalse(self.mgr.active)         # 状态机已复位
        self.assertIsNone(self.mgr.handle)


class TestParaSweep(ManagerCase):
    def test_parallel_grab_per_domain(self):
        hosts = ["a.com", "b.com"]
        self.mgr.begin(hosts, {"a.com": {"http://a.com/"},
                               "b.com": {"http://b.com/"}}, {}, 2, auto=True)
        self.stub(open_tab=lambda h, url: "t-%s" % url,
                  tab_url=lambda h, tid: tid.split("-", 1)[1],  # 直接命中目标
                  all_cookies=lambda h: [{"name": "ck", "value": "v",
                                          "domain": ".a.com"}],
                  close_tab=lambda h, tid: None)
        with patch("time.sleep"):                 # settle 8s 不真等
            results = self.mgr._para_sweep(hosts)
        self.assertEqual(results, {"a.com": "ck=v", "b.com": ""})
        self.assertEqual(self.mgr.para_done, 2)
        # 每站完成各一条 pprog(done, total)
        pprogs = [p for k, p in self.evs if k == "pprog"]
        self.assertEqual([(p[0], p[1]) for p in pprogs], [(1, 2), (2, 2)])


# ----------------------------------------------- ④ 并行登录扫状态机 ----------

class FakeTime:
    """可控虚拟时钟:sleep(s) 即刻推进虚拟时间,钩子可观察/干预状态机。"""

    def __init__(self, t0=1000.0):
        self.now = t0
        self.hook = None

    def time(self):
        return self.now

    def sleep(self, s):
        self.now += s
        if self.hook:
            self.hook(s)


class TestLoginSweep(ManagerCase):
    def _arm(self, hosts):
        """置为自动登录扫运行态,并给每个 host 备好 targets。"""
        self.mgr.active = True
        self.mgr.auto = True
        self.mgr.k = 3
        self.mgr.targets = {h: {"http://%s/" % h} for h in hosts}
        self.mgr.login_map = {}

    def test_grab_after_idle_and_merge(self):
        """到站 + 静默满 5s(全新站)→ 抓取合并到该站全部源并落盘。"""
        self._arm(["b.com"])
        ft = FakeTime()
        self.stub(open_tab=lambda h, url: "t1",
                  tab_urls=lambda h: {"t1": "http://b.com/login"},   # 已到站
                  page_activity=lambda h, tid=None: 0,               # 无操作
                  all_cookies=lambda h: [{"name": "ck", "value": "v",
                                          "domain": ".b.com"}],
                  close_tab=lambda h, tid: None)
        with patch.object(am, "time", ft):
            results = self.mgr._login_sweep("H", ["b.com"])
        self.assertEqual(results, {"b.com": "ck=v"})
        self.assertEqual(self.auth["http://b.com/"]["cookie"], "ck=v")
        self.assertEqual((self.mgr.login_done, self.mgr.login_got,
                          self.mgr.login_skip), (1, 1, 0))
        self.assertIn(("log", "并行登录: 已保存 b.com 的 Cookie(1 个源)"),
                      self.evs)
        lprogs = [p for k, p in self.evs if k == "lprog"]
        self.assertTrue(lprogs)                       # 扫描期间有进度事件
        self.assertEqual(lprogs[0][1:3], (1, 3))      # (total, k);done 为拍间值

    def test_pause_freezes_countdown(self):
        """暂停期间倒计时冻结;恢复时暂停时长顺延 —— 虚拟静默已满 5s 也不抢抓。"""
        self._arm(["b.com"])
        ft = FakeTime()
        mgr = self.mgr
        state = {"paused_n": 0, "resume_t": None, "done_at_resume": None}

        def hook(s):
            if mgr.paused:
                state["paused_n"] += 1
                if state["paused_n"] >= 10:           # 暂停 10×0.3 = 3.0s 后恢复
                    mgr.paused = False
                    state["resume_t"] = ft.now
                    state["done_at_resume"] = mgr.login_done
            elif abs(s - 0.5) < 1e-9 and state["resume_t"] is None \
                    and ft.now - 1000.0 >= 2.0:
                mgr.paused = True                     # 4 拍(2s)后暂停

        ft.hook = hook
        self.stub(open_tab=lambda h, url: "t1",
                  tab_urls=lambda h: {"t1": "http://b.com/"},
                  page_activity=lambda h, tid=None: 0,
                  all_cookies=lambda h: [{"name": "ck", "value": "v",
                                          "domain": ".b.com"}],
                  close_tab=lambda h, tid: None)
        with patch.object(am, "time", ft):
            results = self.mgr._login_sweep("H", ["b.com"])
        # 恢复时刻:虚拟时钟已走过 2s 静默 + 3s 暂停 = 5s,但暂停时长顺延,
        # 静默只算 2s → 尚未抓取(冻结生效)
        self.assertAlmostEqual(state["resume_t"], 1005.0, places=6)
        self.assertEqual(state["done_at_resume"], 0)
        # 之后继续静默满 5s 才抓走
        self.assertEqual(results, {"b.com": "ck=v"})
        self.assertGreaterEqual(ft.now - 1000.0, 8.0 - 1e-6)

    def test_stop_req_finishes_quickly(self):
        self._arm(["b.com", "c.com"])
        self.mgr.stop_req = True
        results = self.mgr._login_sweep("H", ["b.com", "c.com"])
        self.assertEqual(results, {})
        self.assertEqual(self.mgr.login_total, 2)

    def test_dead_browser_skips_all(self):
        self._arm(["a.com", "b.com"])
        ft = FakeTime()
        self.stub(open_tab=lambda h, url: "t1",
                  tab_urls=lambda h: {},
                  is_alive=lambda h: False)
        with patch.object(am, "time", ft):
            results = self.mgr._login_sweep("H", ["a.com", "b.com"])
        self.assertEqual(results, {"a.com": "", "b.com": ""})
        self.assertEqual((self.mgr.login_done, self.mgr.login_skip), (2, 2))
        self.assertIn(("log", "[注意] 并行登录: 抓取浏览器已关闭,剩余站点跳过。"),
                      self.evs)


# ------------------------------------------------------- ⑤ 手动逐站 --------


class TestSerialBatch(ManagerCase):
    def test_grab_current_saves_and_advances(self):
        """抓到 Cookie → 合并保存到该站全部源 → 自动跳下一站;单站批量即结束。"""
        self.mgr.begin(["a.com"], {"a.com": {"http://a.com/"}}, {}, 2,
                       auto=False)
        self.mgr.idx = 0                              # 已打开第 1 站(可抓状态)
        self.mgr.handle = "H"
        self.stub(is_alive=lambda h: True,
                  fetch_cookies=lambda h, host: "a=b")
        self.mgr.grab_current()
        self.assertTrue(wait_event(self.evs, "batch_done"))
        self.assertEqual(self.auth["http://a.com/"]["cookie"], "a=b")
        self.assertIn(("log", "批量: 已保存 a.com 的 Cookie(1 个源)"), self.evs)

    def test_grab_current_empty_cookie_skips_site(self):
        self.mgr.begin(["a.com", "b.com"],
                       {"a.com": {"http://a.com/"}, "b.com": {"http://b.com/"}},
                       {}, 2, auto=False)
        self.mgr.idx = 0                              # 已打开第 1 站(可抓状态)
        self.mgr.handle = "H"
        self.stub(is_alive=lambda h: True, fetch_cookies=lambda h, host: "",
                  navigate=lambda h, url: None, page_mismatch=lambda h, url: "")
        self.mgr.grab_current()
        self.assertTrue(wait_event(self.evs, "batch_opening"))
        opening = [p for k, p in self.evs if k == "batch_opening"][-1]
        self.assertEqual(opening, (2, 2, "b.com"))    # 跳到第 2 站
        self.assertIn(("log",
                       "批量: a.com 未抓到 Cookie(可能打不开/不是目标站),已跳过"),
                      self.evs)

    def test_skip_site_blocked_in_parallel_stage(self):
        self.mgr.stage = "para"
        self.mgr.skip_site()
        self.assertEqual(evkinds(self.evs), ["stat"])
        self.assertIn("不支持单站跳过", self.evs[0][1][0])

    def test_next_site_done_message(self):
        self.mgr.begin(["a.com"], {"a.com": {"http://a.com/"}}, {}, 2,
                       auto=False)
        self.mgr.idx = 0                              # 最后一站之后
        self.mgr.next_site()
        done = [p for k, p in self.evs if k == "batch_done"][0]
        self.assertEqual(done, "批量抓取结束: 共处理 1 个站点,Cookie 已全部注入。")

    def test_toggle_pause_semantics(self):
        self.assertFalse(self.mgr.paused)
        self.assertTrue(self.mgr.toggle_pause())
        self.assertTrue(self.mgr.paused)
        self.assertFalse(self.mgr.toggle_pause())
        self.assertFalse(self.mgr.paused)

    def test_finish_resets_state_and_closes_browser(self):
        self.mgr.begin(["a.com"], {"a.com": {"http://a.com/"}}, {}, 2, auto=True)
        closed = []
        self.mgr.handle = "H"
        self.stub(close=lambda h: closed.append(h))
        self.mgr.finish()
        self.assertFalse(self.mgr.active)
        self.assertEqual(self.mgr.stage, "idle")
        self.assertFalse(self.mgr.stop_req)
        self.assertEqual(closed, ["H"])
        self.assertIsNone(self.mgr.handle)


if __name__ == "__main__":
    unittest.main()
