# -*- coding: utf-8 -*-
"""core.sitespeed —— 站点速度表持久化(v1.43)。

一个域名对应一个速度档(与可选并发上限),全局默认档兜底;数据落在
<DATA_DIR>/site_speed.json,随数据目录整体迁移。结构:

    {"sites": {"example.com": {"policy": "std", "workers": 10}},
     "default": "auto"}

default 仅存档,运行态默认档由 throttle 全局策略承载(policy.set)。
"""
import json
from pathlib import Path

from . import config as _config


def site_speed_path():
    return Path(_config.DATA_DIR) / "site_speed.json"


def load():
    """读站点速度表;缺失/损坏回空表(默认档由 throttle 全局策略承载)。"""
    try:
        data = json.loads(site_speed_path().read_text(encoding="utf-8"))
    except Exception:
        return {"sites": {}, "default": "auto"}
    if not isinstance(data, dict):
        return {"sites": {}, "default": "auto"}
    sites = data.get("sites")
    if not isinstance(sites, dict):
        sites = {}
    clean = {}
    for host, cfg in sites.items():
        if not isinstance(host, str) or not host.strip() or \
                not isinstance(cfg, dict):
            continue
        entry = {}
        if isinstance(cfg.get("policy"), str):
            entry["policy"] = cfg["policy"]
        if isinstance(cfg.get("workers"), int) and cfg["workers"] > 0:
            entry["workers"] = cfg["workers"]
        if entry:
            clean[host.strip().lower()] = entry
    default = data.get("default")
    return {"sites": clean,
            "default": default if isinstance(default, str) else "auto"}


def save(data):
    """原子写站点速度表;失败静默(下次设置时重写)。"""
    p = site_speed_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass


def apply(throttle, data):
    """把持久化配置应用到限流器(启动/恢复时调用);先清后设,幂等。"""
    throttle.reset_domains()
    for host, cfg in (data.get("sites") or {}).items():
        throttle.set_domain(host, cfg.get("policy"), cfg.get("workers"))
