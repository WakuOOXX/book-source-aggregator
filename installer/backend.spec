# -*- coding: utf-8 -*-
# 把 server.py 冻结为 onedir 目录形态的后端 bookdl-backend.exe (+ _internal\)。
# BackendClient 优先探测 exe 同目录的 bookdl-backend.exe (安装包形态), 找到即用, 无需 Python。
#
# 构建 (仓库根, Python 3.12 venv — 3.14 与 py_mini_racer/PyInstaller 兼容风险):
#   .build-venv\Scripts\pyinstaller.exe installer\backend.spec --noconfirm ^
#       --distpath installer\dist --workpath installer\build
# 产物: installer\dist\bookdl-backend\  (bookdl-backend.exe + _internal\)
#
# 为什么 onedir 不用 onefile: onefile 启动时向 %TEMP%\_MEIxxxx 自解压再执行,
# 这正是杀软启发式最敏感的 dropper 行为, 是误报主诱因。勿改回 onefile。
#
# py_mini_racer 必须 collect_all: 它携带 V8 平台 DLL 资源, 靠静态分析会漏,
# 漏了不报错、只在运行时静默降级 (JS 规则引擎不可用, hello 的 js=false)。
# 注意 pip 包名是 mini-racer (bpcreech/PyMiniRacer 0.9+, 模块名 py_mini_racer);
# 老的 py-mini-racer 0.6.0 缺 JSEvalException/timeout_sec, 探测不通过。
import os

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir))

mr_datas, mr_binaries, mr_hidden = collect_all("py_mini_racer")

# v1.46.0: 错别字词典随包分发。core/review.py 用 Path(__file__).parent/"data"
# 定位, onedir 形态下 __file__ 在 _internal/core/review.py, 所以数据要落到
# _internal/core/data/。缺失时 review 会退回内置 TYPO_PAIRS(不抛), 但那样
# 词库就只剩 4 条 —— 必须打进包。
typo_datas = [(os.path.join(ROOT, "core", "data"), os.path.join("core", "data"))]

hiddenimports = [
    # 仓库内模块: server.py 静态 import 大多能被分析到, 列全是为了防 try/except 守卫式导入被漏。
    "core.artifacts",
    "core.auth_manager",
    "core.cdp_cookie",
    "core.config",
    "core.download",
    "core.mem",
    "core.search",
    "core.verify",
    "legado.cookie_store",
    "legado.engine",
    "legado.export",
    "legado.fetcher",
    "legado.jsengine",
    "legado.normalize",
    "legado.rules",
    # 第三方守卫式依赖 (缺了会静默降级, 打包环境必须带全):
    "requests",
    "curl_cffi",
    "websocket",
    "bs4",
    # 纯 Python 库(无 C 扩展, 静态分析能扫到, 列全防守卫式导入被漏):
    # charset_normalizer 随 requests, ftfy 需显式列出。
    # diff-match-patch 随 v1.45.0 删除合并链路一同移除(cross_scan 用标准库 difflib)。
    # opencc(v1.45.0) 是懒加载的可选依赖, 代码里 try/except 导入 —— 静态分析会漏。
    "charset_normalizer",
    "ftfy",
    "opencc",
] + mr_hidden

a = Analysis(
    [os.path.join(ROOT, "server.py")],
    pathex=[ROOT],
    binaries=mr_binaries,
    datas=mr_datas + typo_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "PyQt5", "PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)

# onedir: EXE 只含解释器壳, 依赖全部交给 COLLECT 落进 _internal\。
exe = EXE(
    pyz,
    a.scripts,
    [],
    name="bookdl-backend",
    debug=False,
    strip=False,
    upx=False,  # UPX 压缩是杀软误报重灾区, 宁可大一点。
    console=True,  # 前端用 CreateNoWindow 拉起, 用户看不到窗口。
    exclude_binaries=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name="bookdl-backend",
    upx=False,
    strip=False,
)
