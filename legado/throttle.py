# -*- coding: utf-8 -*-
"""throttle —— 按域限流器(下载限流改进 v1.42)。

策略(与前端「进程页·限流策略」一一对应):
  auto   自动·先快后慢(默认): 不限间隔起步, 触发限流立即冷却并降到慢速
         (3.5s/请求), 连续平稳 calm 秒后间隔减半回升, 循环适应;
  gentle 温和 3.5s/请求(接近串行);
  std    标准 1.5s/请求;
  aggr   激进 0.5s/请求。

限流信号: HTTP 429 恒为限流; 403 仅在该域近期有过成功时视为限流
(很多站点的限流表现就是突发量后回 403 封 N 分钟, 见 docs/付费墙与反爬调研.md;
从未成功过的 403 多为 WAF/需登录, 按普通失败走); 503 仅在带 Retry-After 时视为限流。

并发语义: 同域请求经 acquire() 串行化(按最小间隔排队), 冷却期内全部阻塞
等待 —— 对应"并发自动降速"; 冷却结束自然恢复。
"""
import re
import threading
import time
from urllib.parse import urlparse

THROTTLE_CODES = (429,)
RETRY_AFTER_MAX = 300          # Retry-After 上限(秒), 防服务端给天文数字拖死任务
COOLDOWN_CAP = 120             # 自动档冷却上限(秒)
THROTTLE_RETRIES = 3           # 单次 fetch 内的限流重试次数(冷却等待后重发)

POLICIES = {
    "auto":   dict(fast=0.0, slow=3.5, cooldown=30, calm=45.0),
    "gentle": dict(fast=3.5, slow=3.5, cooldown=20, calm=0.0),
    "std":    dict(fast=1.5, slow=3.5, cooldown=30, calm=0.0),
    "aggr":   dict(fast=0.5, slow=3.5, cooldown=45, calm=0.0),
}

DEFAULT_POLICY = "auto"


def host_of(url):
    try:
        return (urlparse(url).hostname or "").lower()
    except Exception:
        return ""


def parse_retry_after(resp):
    """读 Retry-After 响应头: 仅支持"秒数"形态, HTTP 日期形态忽略。"""
    try:
        v = resp.headers.get("Retry-After")
    except Exception:
        return 0
    if not v:
        return 0
    v = str(v).strip()
    if not re.fullmatch(r"\d+", v):
        return 0
    return max(0, min(int(v), RETRY_AFTER_MAX))


class _Host:
    __slots__ = ("lock", "last_start", "interval", "cooldown_until",
                 "last_ok", "last_throttle", "throttles")

    def __init__(self, interval):
        self.lock = threading.Lock()
        self.last_start = 0.0
        self.interval = interval
        self.cooldown_until = 0.0
        self.last_ok = 0.0
        self.last_throttle = 0.0
        self.throttles = 0


class Throttle:
    """全局策略 + 每域状态。线程安全; acquire 可睡眠(串行化即目的)。"""

    def __init__(self, policy=None):
        self._pol = (policy or DEFAULT_POLICY) if (policy or DEFAULT_POLICY) in POLICIES \
            else DEFAULT_POLICY
        self._hosts = {}
        self._glock = threading.Lock()
        self._listeners = []          # fn(host, info_dict) —— 限流事件回调
        self._now = time.monotonic

    # ------------------------------------------------------------- 策略 ----
    def set_policy(self, name):
        if name not in POLICIES:
            return False
        self._pol = name
        return True

    @property
    def policy(self):
        return self._pol

    def params(self):
        return POLICIES[self._pol]

    # ----------------------------------------------------------- 监听器 ----
    def add_listener(self, fn):
        with self._glock:
            self._listeners.append(fn)
        return fn

    def remove_listener(self, fn):
        with self._glock:
            if fn in self._listeners:
                self._listeners.remove(fn)

    def _notify(self, host, **info):
        with self._glock:
            fns = list(self._listeners)
        for fn in fns:
            try:
                fn(host, info)
            except Exception:
                pass

    # ----------------------------------------------------------- 域状态 ----
    def _host(self, h):
        with self._glock:
            st = self._hosts.get(h)
            if st is None:
                st = _Host(self.params()["fast"])
                self._hosts[h] = st
            return st

    # ------------------------------------------------------------- 出闸 ----
    def acquire(self, url):
        """请求前调用: 同域按最小间隔串行; 冷却期内等待到冷却结束。

        实现: 原子地"预约下一个可用槽位"(last_start + interval), 拿到才返回;
        拿不到就在锁外分段睡(≤5s)后重试 —— 不持锁睡眠, 冷却被延长/策略切换
        都能及时跟上。
        """
        h = host_of(url)
        if not h:
            return
        st = self._host(h)
        while True:
            with st.lock:
                now = self._now()
                if now < st.cooldown_until:
                    wait = st.cooldown_until - now
                elif now < st.last_start + st.interval:
                    wait = st.last_start + st.interval - now
                else:
                    st.last_start = now          # 预约本槽
                    return
            time.sleep(min(wait, 5.0))

    # ------------------------------------------------------------- 回报 ----
    def report_ok(self, url):
        h = host_of(url)
        if not h:
            return
        st = self._host(h)
        p = self.params()
        with st.lock:
            st.last_ok = self._now()
            # auto 档回速: 距上次限流平稳超过 calm 秒 → 间隔减半向 fast 回落
            if p["calm"] and st.interval > p["fast"] and \
                    st.last_ok - st.last_throttle >= p["calm"]:
                st.interval = max(p["fast"], round(st.interval / 2, 2))
                st.last_throttle = st.last_ok     # 重置平稳计时锚点

    def report_throttled(self, url, retry_after=0):
        """命中限流: 置冷却 + 降到慢速间隔。返回冷却秒数(供事件上报)。"""
        h = host_of(url)
        if not h:
            return 0
        p = self.params()
        st = self._host(h)
        now = self._now()
        with st.lock:
            cool = max(float(retry_after or 0), p["cooldown"])
            if p["calm"]:                      # auto 档封顶, 手动档尊重 Retry-After
                cool = min(cool, COOLDOWN_CAP)
            st.cooldown_until = now + cool
            st.interval = p["slow"]
            st.last_throttle = now
            st.throttles += 1
            left = cool
            nth = st.throttles
        self._notify(h, action="throttled", cooldown=left, interval=st.interval,
                     retry=nth)
        return left

    def cooldown_left(self, url):
        h = host_of(url)
        if not h:
            return 0.0
        st = self._host(h)
        with st.lock:
            return max(0.0, st.cooldown_until - self._now())

    def is_throttle_status(self, status, url):
        """该状态码对该 URL 是否算限流(403 需该域近期成功过)。"""
        if status == 429:
            return True
        if status == 503:
            return True                          # 仅在带 Retry-After 处再细化
        if status == 403:
            h = host_of(url)
            if not h:
                return False
            st = self._hosts.get(h)
            if st is None:
                return False
            with st.lock:
                return st.last_ok > 0.0
        return False

    def snapshot(self):
        """全部域状态(调试/UI 用)。"""
        out = []
        with self._glock:
            items = list(self._hosts.items())
        for h, st in items:
            with st.lock:
                out.append({"host": h, "interval": st.interval,
                            "cooldown_left": max(0.0, st.cooldown_until - self._now()),
                            "throttles": st.throttles})
        return out


_default = Throttle()


def set_policy(name):
    return _default.set_policy(name)


def policy():
    return _default.policy


def params():
    return POLICIES[_default.policy]


def acquire(url):
    _default.acquire(url)


def report_ok(url):
    _default.report_ok(url)


def report_throttled(url, retry_after=0):
    return _default.report_throttled(url, retry_after)


def is_throttle_status(status, url):
    return _default.is_throttle_status(status, url)


def cooldown_left(url):
    return _default.cooldown_left(url)


def add_listener(fn):
    return _default.add_listener(fn)


def remove_listener(fn):
    _default.remove_listener(fn)


def reset():                                     # 测试用
    global _default
    _default = Throttle()
