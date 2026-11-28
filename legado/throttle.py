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

v1.43 站点速度表: 全局默认档(policy.set)之外, 单个域名可经 set_domain()
覆盖速度档与并发上限(inflight 计满时该域排队); remove_domain 回落默认档。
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
                 "last_ok", "last_throttle", "throttles",
                 "inflight", "max_concurrent")

    def __init__(self, interval):
        self.lock = threading.Lock()
        self.last_start = 0.0
        self.interval = interval
        self.cooldown_until = 0.0
        self.last_ok = 0.0
        self.last_throttle = 0.0
        self.throttles = 0
        self.inflight = 0             # v1.43: 当前占用(0 = 未启用并发闸)
        self.max_concurrent = 0       # 0 = 不限, 由站点速度表设置


class Throttle:
    """全局默认档 + 每域覆盖(v1.43 站点速度表) + 每域状态。线程安全。"""

    def __init__(self, policy=None):
        self._pol = (policy or DEFAULT_POLICY) if (policy or DEFAULT_POLICY) in POLICIES \
            else DEFAULT_POLICY
        self._hosts = {}
        self._dom = {}                # v1.43: host -> {"policy","workers"} 覆盖映射
        self._glock = threading.Lock()
        self._listeners = []          # fn(host, info_dict) —— 限流事件回调
        self._now = time.monotonic

    # ------------------------------------------------------------- 策略 ----
    def set_policy(self, name):
        """切换全局默认档并即时作用于**未被站点速度表覆盖**的已有域(间隔重置
        为新策略 fast, 冷却不中断 —— 正在冷却的域冷完再按新间隔跑)。
        有单独覆盖的域保持自己的档。未知策略返回 False。"""
        if name not in POLICIES:
            return False
        fast = POLICIES[name]["fast"]
        with self._glock:
            covered = set(self._dom)             # 有覆盖的域不吃全局档
            hosts = [(h, st) for h, st in self._hosts.items() if h not in covered]
            self._pol = name
        for _, st in hosts:
            with st.lock:
                st.interval = fast
        return True

    @property
    def policy(self):
        return self._pol

    def params(self):
        return POLICIES[self._pol]

    # ------------------------------------------------- 每域覆盖 (v1.43) ----
    def set_domain(self, host, policy=None, workers=None):
        """为单个域名设置速度档(覆盖全局默认)与并发上限(0/None=不限)。"""
        host = (host or "").strip().lower()
        if not host:
            return False
        if policy is not None and policy not in POLICIES:
            return False
        cfg = {}
        if policy:
            cfg["policy"] = policy
        try:
            if workers is not None:
                cfg["workers"] = max(0, int(workers))
        except (TypeError, ValueError):
            pass
        with self._glock:
            self._dom[host] = cfg
            st = self._hosts.get(host)          # 已存在的域立即切档
            if st is not None and cfg.get("policy"):
                st.interval = POLICIES[cfg["policy"]]["fast"]
        return True

    def remove_domain(self, host):
        """移除单域覆盖, 回落全局默认档。"""
        with self._glock:
            self._dom.pop((host or "").strip().lower(), None)

    def reset_domains(self):
        with self._glock:
            self._dom.clear()

    def domains(self):
        with self._glock:
            return {h: dict(c) for h, c in self._dom.items()}

    def params_for(self, host):
        cfg = self._dom.get((host or "").strip().lower())
        if cfg and cfg.get("policy") in POLICIES:
            return POLICIES[cfg["policy"]]
        return POLICIES[self._pol]

    def max_concurrent_for(self, host):
        cfg = self._dom.get((host or "").strip().lower())
        if cfg:
            try:
                return int(cfg.get("workers") or 0)
            except (TypeError, ValueError):
                return 0
        return 0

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
                st = _Host(self.params_for(h)["fast"])
                st.max_concurrent = self.max_concurrent_for(h)
                self._hosts[h] = st
            return st

    # ------------------------------------------------------------- 出闸 ----
    def acquire(self, url, stop=None):
        """请求前调用: 同域按最小间隔串行; 冷却期内等待到冷却结束。

        实现: 原子地"预约下一个可用槽位"(last_start + interval), 拿到才返回
        True; 拿不到就在锁外分段睡(≤5s)后重试 —— 不持锁睡眠, 冷却被延长/
        策略切换都能及时跟上。站点速度表配置的并发上限在该域 inflight 计满
        时排队(wait=0.5s 轮询)。stop 置位时立即放弃等待返回 False(任务被
        取消时不必干等冷却结束, 调用方据此不发请求)。
        """
        h = host_of(url)
        if not h:
            return True
        st = self._host(h)
        while True:
            with st.lock:
                now = self._now()
                if now < st.cooldown_until:
                    wait = st.cooldown_until - now
                elif now < st.last_start + st.interval:
                    wait = st.last_start + st.interval - now
                elif st.max_concurrent and st.inflight >= st.max_concurrent:
                    wait = 0.5                   # v1.43: 该域并发闸已满
                else:
                    st.last_start = now          # 预约本槽
                    st.inflight += 1
                    return True
            if stop is not None:
                if stop.is_set():
                    return False
                stop.wait(min(wait, 5.0))        # 等待可被取消立即唤醒
            else:
                time.sleep(min(wait, 5.0))

    # ------------------------------------------------------------- 回报 ----
    def report_ok(self, url):
        h = host_of(url)
        if not h:
            return
        st = self._host(h)
        p = self.params_for(h)
        with st.lock:
            st.inflight = max(0, st.inflight - 1)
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
        p = self.params_for(h)
        st = self._host(h)
        now = self._now()
        with st.lock:
            st.inflight = max(0, st.inflight - 1)   # 重试会重新 acquire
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
        """该状态码对该 URL 是否算限流(403 需该域近期成功过)。

        只裁 429/403 —— 503 的判定依赖 Retry-After 头, 在
        fetcher._throttle_hit 里做(本接口不带响应对象, 无法判)。
        """
        if status == 429:
            return True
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


def set_domain(host, policy=None, workers=None):
    return _default.set_domain(host, policy, workers)


def remove_domain(host):
    _default.remove_domain(host)


def reset_domains():
    _default.reset_domains()


def domains():
    return _default.domains()


def params_for(host):
    return _default.params_for(host)


def max_concurrent_for(host):
    return _default.max_concurrent_for(host)


def acquire(url, stop=None):
    return _default.acquire(url, stop=stop)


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
