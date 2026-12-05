# -*- coding: utf-8 -*-
"""core —— 业务逻辑层(零 UI 依赖, 供 server.py / cli.py 调用)。

模块:
  config        业务常量与数据目录
  artifacts     校验产物路径/深度判定/登录头存储/缓存清理/登录扫纯函数
  mem           运行记忆 sel_state.json 读写
  verify        书源校验/深度校验编排(verify_run)
  search        搜索编排与相关性判定(search_run)
  download      正文下载/导出编排(download_run)
  review        成品正文校验(本地规则/多源交叉/AI)
  repair        校验报告修复写回
  merge         多版本合并成校对版(merge_run)
  auth_manager  登录头批量抓取状态机
  cdp_cookie    浏览器登录抓取的 CDP 封装
  sitespeed     站点速度表持久化

事件契约:core → UI 一律 emit((kind, payload)) 单元组,kind/payload 结构
见 tests/test_event_contract.py。
引擎注入:engine 的 auth/deep 状态经 set_auth/set_deep 显式注入,
由 server.py / cli.py 启动时调用,core 不依赖任何界面层。
"""
from legado import engine


def set_auth(auth):
    """注入每源登录头(校验/搜索/详情/目录/正文全链路生效)。"""
    engine.set_auth(auth)


def set_deep(table):
    """注入深度校验判定表(搜索预筛过滤用)。"""
    engine.set_deep(table)
