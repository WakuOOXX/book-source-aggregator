# 代码审计报告：对标报告与当前工作区现状核验

## 0. 元信息

- 审计对象：`docs/legado-E-technical-benchmark.md`（下称“对标报告”，初版 52,333 字节；2026-12-17 按用户授权修订第一/二层事实与补充能力，8.1 哈希表保持未改动）。本报告表格中标注的“报告 Lxx”行号均指 2026-12-16 初版对标报告；修订版行号已变化，定位以章节/符号为准。
- 核验仓库：当前工作区 `bookdl` 仓库；当前 HEAD `9e478abd8c6de97cc0899d095f3d6893f91b6de0`（2026-12-12 00:39:59 +0800，`test(v1.45.0): 洪峰通知次数守卫 — 1000 hit / 4000 log 各只发 1 次, 500 arhit 合流成 1 行`）。
- 审计时间：2026-12-16 初版；2026-12-17 补充审计。初版全程只读；补充审计按用户授权修订对标报告、定向读取 legado-E raw/API 文件、在工作区内临时 `.audit-baseline` worktree 运行 pytest（结束后已移除 worktree 与临时文件），未修改业务代码、未 commit/push、未安装依赖。
- 前置状态：[git 状态] 初版生成前 `git status --short` 共 25 行 = 19 个已跟踪文件修改 + 6 个未跟踪项（`core/data/`、`docs/legado-E-technical-benchmark.md`、`docs/词库来源与许可.md`、`tests/test_cross_prefilter.py`、`tests/test_typo_layers.py`、`tools/`）。本审计报告新增后为 26 行 = 19 修改 + 7 未跟踪（多出 `docs/legado-E-benchmark-code-audit.md`）。对标报告 L6 写“分析时 24 个未提交修改”，差值为对标报告自身这个未跟踪文件，**不构成代码漂移**；HEAD 与报告 L6 完全一致。
- 哈希复核：[代码实证] 对报告 8.1 的 14 个文件逐一计算 SHA256 前 16 位，**14/14 命中**，包括 `legado/engine.py 09a99954a6a01a7d`、`legado/rules.py a35861dae62c91f3`、`legado/jsengine.py 92f8806616f1d9b1`、`legado/fetcher.py 216709d4a3c66166`、`legado/throttle.py db1cbd919e1f74c8`、`core/config.py 5d4ede1caade63c8`、`server.py 502cfa1e09e897ae`，以及 `_ref/legado-fork` 7 个文件。无文件进入“已变更文件清单”；报告正文引用但 8.1 未列的 11 个文件另见 §12。
- 证据标记：`[报告]` 仅转述对标报告；`[代码实证]` 本轮实际读取源码；`[git 状态]` 来自 git 命令；`[冲突]` 表示两处证据不一致；`[需核实]` 表示本轮无法证实；`[在线实证]` 表示 2026-12-17 对 legado-E 固定 commit 的 raw/API 定向读取。对标报告中的“公开信息”“推断”“需核实”标记保持原样，不升格为代码事实，除非有明确路径与读取证据。
- 范围限制：[报告] 参考源码 `_ref/legado-fork` 与 legado-E 公开信息在初版只做哈希/存在性核对，不重新核验其语义；补充审计仅对 legado-E commit `8b87c5aba4df91c39a3a0939a68a1180b9f2ee1c` 作定向 raw/API 核实（见 §13），未 clone 全仓、未读取 Gitee 发布分支；本轮重点仍是主项目代码与对标报告的一致性。

## 1. 结论摘要

1. **基础事实与漂移结论可信**：HEAD 未变、14 个证据文件哈希全部一致，未提交修改属于报告采集时的当前工作树快照；无“可能过时”文件。[git 状态][代码实证]
2. **并发口径存在系统性偏差**：报告把主项目并发写成“搜索 24、正文 8”，但 24/8 只是 `engine.search_sources`/`engine.load_book` 的函数默认参数；`core/config.py` 定义 `SEARCH_WORKERS=384`、`DOWNLOAD_WORKERS=10`，`server.py`/`core/search.py`/`core/download.py` 实际按 384/10 运行。报告蓝图与 5.2 的对比结论需按“函数默认值 vs 应用运行时配置”改写。[冲突][代码实证]
3. **规则/JS 判断大体准确但内部矛盾**：4.2 正确指出 `java.get/post` 等已实现，但同节 P0 建议与 T3 又写“优先补 get/head/post”，属部分误判；真正缺失的是 `head`、`getCookie`、`htmlFormat`、`t2s/s2t` 等，且 `getVerification/startBrowser` 仍静默归空。[冲突][代码实证]
4. **T1–T10 没有一项已完整实现**：T3/T4 有部分基础，其余均未开始；T4 写“旧 `tests/` 69 个文件”不属实——当前是 28 个 `.py`，69 是含 `__pycache__` 41 个 `.pyc` 在内的全部文件数。[代码实证]
5. **报告未覆盖一批当前工作树新增能力**：`core/review.py` 未提交改动引入交叉校验三阶过滤（阈值 `CROSS_MINOR_CHARS=20`、`CROSS_SUPER_CHARS=500`、`CROSS_SIM_MIN=0.30`、`DUP_PARA_CHARS=200`）、错字词库分层（`core/data/typo_*.json` + `tools/build_typo_pairs.py`）、Review 页面与测试扩展；另有 `core/sitespeed.py` 站点速度表等未写入报告。[代码实证]
6. **legado-E 定向核实取得确定证据**：`8b87c5a` 的视频弹幕由 `ContentRule.subContent` 取得副文，`BookContent.kt` 对视频调用 `BookChapter.putDanmaku`、音频调用 `putLyric`，分别存入章节变量 `danmaku`/`lyric`；`VideoPlay.kt` 读取后交 `VideoPlayer.kt::createParser`（`DanmakuLoaderFactory.TAG_BILI` + `BiliDanmukuParser`）。公开 `main` 的 `app/build.gradle` 仅 `app` flavor、`release.yml` 仅 `app/google`，beta/plus 共存包仍未核实。[在线实证]
7. **测试与环境**：README 标注 Python 3.12，但本机 PATH 无可用 `python`，实际用 `py -0p` 默认的 Python 3.14.7 运行测试；当前工作树 28 个 `.py` 共 508 项通过（54 subtests passed，0 skipped），干净 HEAD 基线 26 个 `.py` 共 465 项通过（54 subtests passed）；`py_mini_racer` 已安装，`HAS_JS=True`。3.12.12 存在但未装依赖、未复测，列为仍需补充信息。[代码实证]

## 2. 事实核验表

| 编号 | 报告位置/原陈述 | 核验结果 | 代码证据 | 说明 |
|---|---|---|---|---|
| F01 | L6：HEAD `9e478ab…`，分析时 24 个未提交修改 | 部分属实（已解释） | `git rev-parse HEAD`；`git status --short` 25 行 | HEAD 一致；25 行 = 19 修改 + 6 未跟踪，多出的是对标报告本身，不是代码漂移 |
| F02 | 8.1：14 个证据文件 SHA256 前 16 位 | 属实 | 14 个文件逐一计算 | 14/14 匹配，含主项目 7 个与 fork 7 个 |
| F03 | L58/L192：curl_cffi `chrome124`、系统代理、512 会话 LRU、Cookie 库 | 属实 | `legado/fetcher.py` L28 `IMPERSONATE`、L49 `SESSION_CAP=512`、L51–52 `_sessions/_lock`、L31–37 `_system_proxies`；`legado/cookie_store.py` sqlite `cookies.db` + 后台 flush | 表述与代码一致 |
| F04 | L59/L193：按 host 限流，auto 冷却 30s/上限 120s/重试 3 次，403 需近期成功，503 仅带 Retry-After | 属实 | `legado/throttle.py` L26–29 `THROTTLE_CODES=(429,)`、`RETRY_AFTER_MAX=300`、`COOLDOWN_CAP=120`、`THROTTLE_RETRIES=3`；L31–36 `POLICIES`（auto `cooldown=30`）；L277–294 403 判定 | 另确认 `BookHostGate` 默认 `PER_DOMAIN_BOOKS=2`（`core/config.py` L90、`core/download.py` L47–118） |
| F05 | L42/L62/L169–170/L179/L189：搜索 24 线程、正文 8 线程 | 部分属实（口径误导） | `legado/engine.py` L346 `workers=24`、L668 `workers=8` 为函数默认参数；`core/config.py` L72 `SEARCH_WORKERS=384`、L85 `DOWNLOAD_WORKERS=10`；`core/search.py` L108–109、`core/download.py` L47–118 | 实际应用入口落到 384/10；报告在多处把默认参数当作运行时并发 |
| F06 | L49/L63/L189：384 并发体检/搜索，`PRUNE_MASS_FAIL_RATIO=0.5`，`*.good/error/deep.json` | 属实 | `core/config.py` L72–73、L4–10 实测注释；`core/verify.py` L27、L91、L357；`core/artifacts.py` L21–33 | 384 是应用默认并发；`server.py::_clamp_workers` 缺省为 `None` 再落到配置 |
| F07 | L62/L179：目录最多 400 页、正文最多 20 页、单章重试 3 次/1s、stop 返回部分结果、`_clamp_timeout` 夹 4–12s、请求头优先级 | 属实（重试措辞需精确） | `legado/engine.py` L97–103 `_clamp_timeout`、L514/537 `TOC_MAX_PAGES`、L630/640 `while guard < 20`、L699 `range(CHAPTER_RETRIES)`、L725–733 stop 返回、L43–60 `source_headers`；`CHAPTER_RETRIES=3`/`CHAPTER_RETRY_DELAY=1.0` | `range(3)` 是总尝试 3 次（首次 + 2 次重试），报告“重试 3 次”有歧义 |
| F08 | L51/L179：搜索相关性评分、模糊变体、增量 emit、合并去重 | 属实（引用位置需修正） | `core/search.py` L15–90 `rel_terms/relevant/score_hit`、L90–139 `search_run`（`emit(("hit", h))`、`_final_order`）；`make_key_variants` 在 `legado/engine.py`；`merge_hits/dedupe_hits` 在 `legado/normalize.py` | 功能属实；报告把 `merge_hits/dedupe_hits` 归到 `core/search.py`，实际由该文件导入 `legado.normalize` |

| F09 | L61/L89/L191：JS 池 32、300 次回收、5s/20s/64 轮，`get/post` 等 API 已实现 | 属实（个别措辞需精确） | `legado/jsengine.py` L56–60 `EVAL_TIMEOUT=5.0/TOTAL_TIMEOUT=20.0/MAX_ROUNDS=64/POOL_SIZE=32/RECYCLE_AFTER=300`、L118–152 `_Lease/BoundedSemaphore/LifoQueue`、L76–96 JS glue、L333–349 `_OPS` | `connect` 在胶水中转调 `ajax`，`log` 是空函数；`base64Encode` 等在胶水层映射为 `b64e/b64d/md5/md5_16`；`getVerification/startBrowser` 仅标记 `__unsup__`，L352–365 返回 `None` 并仅 debug 日志 |
| F10 | L89/L191：`@put/@get` 变量“线程隔离并加锁”/“按 `src_id` 隔离并加锁” | 部分不属实（L89） | `legado/rules.py` L888–889 `_VARS = {}`、`_VARS_LOCK = threading.Lock()`；L761 `_TL = threading.local()`；`_apply_put` L981、`_fill_gets` L1003 | 变量表是**跨线程共享**、按 `src_id=(书源名, bookSourceUrl)` 分键并加锁，不是线程隔离；只有页面上下文 `_TL` 是线程本地。L191 的“按 src_id 隔离并加锁”准确，L89 的“线程隔离”不准确。测试 `test_rules_vars_css.py::test_scope_shared_across_threads` 也证明跨线程共享 |
| F11 | L49/L128：校验、深度校验产物、等级、WinUI SourcesPage 无规则编辑 | 属实（等级名有冲突） | `core/verify.py`；`core/artifacts.py` L36–88 `deep_classify`；`frontends/winui/.../Views/SourcesPage.xaml` L27–67 仅清除校验/深度校验/校验书源，列表操作无规则编辑器；`SourcesViewModel.cs` | 代码等级为 `正文可用/目录失效/正文失效/可搜/搜索空转/试搜失败/无法试搜`，README 与报告写“完整可用 > …”，见冲突 C5 |
| F12 | L62/L243：WinUI 3 + Python 3.12、PyInstaller、数据目录、`BOOKDL_DATA_DIR`、未签名 | 构建部分属实；Python 版本口径待确认 | `frontends/winui/.../NovelDownloader.csproj` `net8.0-windows10.0.19041.0`、`Version 1.46.1`；`README.md` L9 徽章写 `python-3.12`；`core/config.py` L22–43；`installer/backend.spec`、`installer/setup.iss` 无 SignTool；`server.py` L74 `VERSION="1.46.1"`；本次测试解释器为 Python 3.14.7，uv 的 3.12.12 未装 pytest/curl_cffi/lxml/py_mini_racer | 构建分发表述与代码/README一致；但“Python 3.12 后端”只是 README 声明，本次在 3.14.7 跑通、未在 3.12 复测，需列入“仍需补充信息” |
| F13 | T4（L223）：旧 `tests/` 69 个文件 | 不属实 | `tests/` 下 `.py` 28 个；递归全部文件 69 个 = 28 个 `.py` + 41 个 `__pycache__/*.pyc` | 报告误把缓存文件计入测试文件数；应写 28 个 `.py` 测试文件 |
| F14 | L73–81：书源字段消费现状与缺失字段 | 属实 | 在 `legado/*.py`、`core/*.py`、`server.py` 检索 `concurrentRate/subContent/lrcRule/webJs/sourceRegex/musicCover/imageDecode/payAction/hasMoreRule/checkKeyWord/wordCount/canReName/downloadUrls/bookSourceType/preUpdateJs/formatJs/isVolume/isVip/isPay/ReviewRule/init/enabledCookieJar` 等均为 0 命中；`tocUrl/nextTocUrl/replaceRegex/nextContentUrl` 有命中 | 报告“缺失/不适用”清单成立；`init` 未发现作为规则字段执行，详见第 5 章 |
| F15 | L128/L179：WinUI 无可视化书源编辑/规则级校验 | 属实 | 同 F11；WinUI 全仓检索 `MediaPlayer/AudioPlayer/VideoPlayer/Danmaku/Lyric/RuleEditor/SourceEditor/validate_source` 0 命中 | 与“无音频/视频/弹幕/可视化编辑”结论一致 |

## 3. 证据引用表

| 报告引用位置 | 报告引用内容 | 本轮核验到的代码位置/符号 | 状态 |
|---|---|---|---|
| L42/L62/L179 | 搜索 24 / 正文 8 线程 | `legado/engine.py:346 search_sources(workers=24)`、`:668 load_book(workers=8)`；`core/config.py:72 SEARCH_WORKERS=384`、`:85 DOWNLOAD_WORKERS=10`；`core/search.py:108-109`；`server.py::_clamp_workers` | 默认值属实，运行时口径需修正 |
| L62/L179 | 目录 400 页、正文 20 页、单章 3 次重试/1s、stop 返回部分结果 | `legado/engine.py:` `TOC_MAX_PAGES=400`、`CHAPTER_RETRIES=3`、`CHAPTER_RETRY_DELAY=1.0`、L537、L630/640、L699/710、L725–733 | 属实 |
| L179 | `_clamp_timeout` 夹取 4–12 秒；请求头优先级 | `legado/engine.py:97-103`、`:43-60 source_headers` | 属实 |
| L59/L193 | host 限流策略与 403/503/429 判定 | `legado/throttle.py:26-36 POLICIES`、`:197-228 acquire(stop=)`、`:277-294` | 属实 |
| L58/L192 | `chrome124`、512 会话 LRU、系统代理、Cookie 持久化 | `legado/fetcher.py:28/31-37/49/51-52`、`:189-235`、`:250-277`；`legado/cookie_store.py` | 属实 |
| L89/L191 | V8 池 32、300 回收、5/20/64 参数、挂起-重跑 | `legado/jsengine.py:56-60`、`:68-109 _JS_GLUE`、`:118-152`、`:333-349 _OPS`、`:352-365 _dispatch` | 属实 |
| L89/L191 | `@put/@get` 隔离与 CSS/JS 规则子集 | `legado/rules.py:573-627`、`:761 _TL`、`:888-889 _VARS/_VARS_LOCK`、`:981 _apply_put`、`:1003 _fill_gets`、`:1023-1355 CSS 子集` | 功能属实，“线程隔离”表述不准确 |
| L49/L63/L128 | 深度校验、剪枝、产物表、等级 | `core/verify.py:27/91/130-328/357-530`；`core/artifacts.py:21-88` | 属实；等级名与文档有冲突 |
| L51/L179 | 搜索评分/模糊变体/增量 emit/合并去重 | `core/search.py:15-90/90-151`；`legado/engine.py::make_key_variants`；`legado/normalize.py::merge_hits/dedupe_hits` | 功能属实；位置引用需微调 |
| L128 | WinUI `SourcesPage` 仅列表/校验/导入删除 | `frontends/winui/.../Views/SourcesPage.xaml`、`ViewModels/SourcesViewModel.cs`；全前端无规则编辑器/媒体/校验命令 | 属实 |
| L223 | `tests/test_source_model_compat.py`、旧 `tests/` 69 个文件 | `tests/` 当前 28 个 `.py`；无 `test_source_model_compat.py`；另有 `test_jsengine.py`(11)、`test_rules_vars_css.py`(21) 等 | 任务测试尚未创建；69 文件说法不实 |
| L243/L260 | 数据目录、Python 3.12、未签名、`rules.py` 超 1366 行 | `core/config.py:22-43`；`README.md:9`；`installer/setup.iss`；`legado/rules.py` 共 1407 行 | 属实（`rules.py` 已 1407 行） |

## 4. 优势项

| 报告中的优势项 | 核验结果 | 代码实证与补充 |
|---|---|---|
| 按主机自适应限流（auto/gentle/std/aggr、冷却上限 120s、`THROTTLE_RETRIES=3`） | 属实 | `legado/throttle.py:26-36/197-228/277-294`；另外确认 `core/sitespeed.py` 提供按域名持久化速度档与可选 workers（`site_speed.json`，`server.py` 有 `site.list/site.set`）——报告未覆盖 |
| 批量体检与分层产物（384 并发、深度试搜/分类/正文、剪枝 0.5、`*.good/error/deep.json`） | 属实 | `core/verify.py:60-328/357-530`、`core/artifacts.py:21-88`；等级实现为 `正文可用/目录失效/正文失效/可搜/搜索空转/试搜失败/无法试搜`（与 README“完整可用”不一致） |
| JS 线程隔离与同步宿主调用（V8 池 32、300 次回收、挂起-重跑） | 属实 | `legado/jsengine.py:56-109/118-152/333-365`；`java.get/post/connect/ajax/ajaxAll` 等已接通；未支持 API 仍静默返回空（报告已列为缺口） |
| 搜索与下载稳定性（相关性评分/模糊变体/增量 emit、正文多页重试、stop 部分结果、同站 2 本、TXT/EPUB） | 属实 | `core/search.py:15-151`、`legado/engine.py:601-733`、`core/download.py:47-118/188-227`、`legado/export.py:17/38`；`core/download.py` 的整本 `BOOK_DEADLINE=240` 超时与 `core/config.py:95` 对应 |
| HTTP 指纹与会话（`chrome124`、系统代理、512 会话 LRU、编码回退） | 属实 | `legado/fetcher.py:28/31-37/49-52`、`:250-277` |
| 报告未列出的当前优势/新增（未提交工作树） | 新增事实 | ①交叉校验三阶过滤与超长差异防御：`core/config.py:112-122` 四常量，`core/review.py` 的 `_prefilter_indexed`/`_ad_surgery`/`_detect_systemic_water`/`cross_scan`/`review_run`；②三层错字词库：`core/data/typo_pairs.json`、`typo_deny.json`、`typo_suspect.json` 与 `tools/build_typo_pairs.py`，`core/review.py` 读取函数 `builtin_typo_pairs/typo_suspect_pairs/typo_deny_set`；③测试增量：`tests/test_cross_prefilter.py`（23 测试）、`tests/test_typo_layers.py`（12 测试）；④WinUI `ReviewPage.xaml`/`ReviewViewModel.cs` 增补 `manual/duplicate` 路径（diff 可见） |

## 5. 缺口项

| 编号 | 报告缺口项 | 核验结果 | 证据 |
|---|---|---|---|
| G01 | JS API 缺失：`head/getCookie/htmlFormat/t2s/s2t` 等；`getVerification/startBrowser` 未支持 | 属实（`get/post` 不缺） | `legado/jsengine.py` JS glue L76–96 只有 `ajax/ajaxAll/connect/get/post/base64Encode/base64Decode/md5Encode/md5Encode16/urlEncode/urlDecode/utf8Decode/gbkDecode/gbkEncode/timeFormat/getString/log/getVerification/startBrowser`；检索 `head/getCookie/htmlFormat/t2s/s2t/webView` 无实现；`_dispatch` L352–365 对 `__unsup__`/未知 API 仅 debug 日志并返回 `None`，结果静默为空 |
| G02 | 规则语义与字段缺失：`concurrentRate`、`subContent/lrcRule`、`webJs`、`sourceRegex`、`musicCover`、`imageDecode`、`payAction`、`hasMoreRule`、`checkKeyWord`、`wordCount`、`canReName`、`downloadUrls`、`bookSourceType`、`preUpdateJs/formatJs`、`isVolume/isVip/isPay`、`ReviewRule` | 属实 | 在 `legado/*.py`、`core/*.py`、`server.py` 全量检索均 0 命中；已命中字段为 `tocUrl/nextTocUrl/replaceRegex/nextContentUrl/searchUrl/ruleSearch/ruleBookInfo/ruleToc/ruleContent` 等 |
| G03 | 缺少源级并发率第二层限流 | 属实 | `legado/throttle.py` 只有 host 级串行/冷却与 `max_concurrent`；`legado/fetcher.py` 不读取 `concurrentRate`；`core/sitespeed.py` 是域名档位配置，不是书源字段限流 |
| G04 | 缺少书源数据模型归一化（`SourceSchema`、`normalize_source`、`source_model.py`） | 属实 | 仓库中检索 `source_model/SourceSchema/normalize_source` 0 命中；`legado/engine.py::load_sources` 仅 `json.load` 后过滤 dict |
| G05 | 缺少结构化校验报告（`SourceCheckReport/CheckItem/CheckError`） | 属实 | `core/verify.py` 只有过程函数与旧产物写法；检索上述类名 0 命中 |
| G06 | 缺少统一缓存层 | 属实 | 仅有 `legado/fetcher.py` 512 会话 LRU、`core/review.py` 错字表缓存、`core/textnorm.py` `_NFKC_CACHE` 等局部缓存；无 `core/source_cache.py` 或统一缓存 API |
| G07 | 缺少书源编辑校验闭环（`validate_source`、`Issue`、WinUI 规则编辑器） | 属实 | `server.py` 命令表中无 `validate_source`；WinUI 全仓检索 `RuleEditor/SourceEditor/validate_source/Issue` 0 命中；`SourcesPage.xaml` 仅文件列表/校验/深度校验/清除/添加/恢复移出 |
| G08 | 无音频/歌词/视频/弹幕能力 | 属实 | 后端检索 `lrcRule/LyricTrack/LyricSink/LrcLine/danmaku/danmu/歌词/弹幕` 0 命中；WinUI 检索 `MediaPlayer/AudioPlayer/VideoPlayer/Danmaku/Lyric` 0 命中；仅 `legado/export.py` 有 TXT/EPUB |
| G09 | 报告未单列的缺口：`init` 规则未执行；无书源级预检阶段耗时/规则追踪（`SourceDebug` 未接入） | 新增事实 | 检索 `ruleBookInfo` 消费处未出现 `init` 执行；`core/verify.py` 无阶段耗时结构（T5）；`core/artifacts.py` 仅 verdict/level |

## 6. 任务状态表

| 编号 | 优先级/复杂度（报告） | 任务摘要 | 当前状态 | 已有基础 | 缺失/证据 |
|---|---|---|---|---|---|
| T1 | P0 / M | 书源数据模型补齐与兼容归一化 | **未实现** | `legado/engine.py::load_sources` 仅基础加载；规则消费集中在 `legado/rules.py`、`engine.py` | 无 `legado/source_model.py`、无 `SourceSchema/normalize_source`、无 `tests/test_source_model_compat.py`；所有新增字段 0 命中 |
| T2 | P0 / M | 接入书源级 `concurrentRate` 第二层限流 | **未实现** | host 级限流、`BookHostGate`、`core/sitespeed.py` | `concurrentRate` 0 命中；`legado/fetcher.py`/`throttle.py` 无源级窗口/间隔实现与解析函数 |
| T3 | P0 / M | JS API 补齐与显式错误 | **部分实现 / 报告部分误判** | `java.get/post` 已实现（`jsengine.py:80-81`、`:213-235`，`_OPS` L336–337）；`ajax/ajaxAll/connect/base64/md5/url/timeFormat/getString` 已有；`test_jsengine.py` 11 测试 | 缺 `head/getCookie/htmlFormat/t2s/s2t`；`getVerification/startBrowser` 不是“显式错误”而是 `__unsup__` + debug 日志返回 `None`；T3 与 4.2 正文对 `get/post` 的表述矛盾 |
| T4 | P0 / L | 规则语义回归基准 | **部分实现** | 已有 `tests/test_rules_vars_css.py`（21 测试，覆盖 `@put/@get`、CSS 子集、跨线程共享）与 `test_jsengine.py`；`rules.py` 已含 JSONPath/XPath/CSS/`##`/JS 接入 | 无 `sourceRegex/webJs` 接入点；无平衡组/规则诊断 fixture；当前 `tests/` 28 个 `.py`（报告“69 个文件”为误计数） |
| T5 | P1 / S | 校验报告结构化（保持旧产物） | **未实现** | `core/verify.py` 已有 `check_one/deep_stage/verify_run` 与旧产物；`core/artifacts.py` 写 `*.good/error/deep.json` | 无 `SourceCheckReport/CheckItem/CheckError`；无阶段耗时字段；无对应测试 |
| T6 | P1 / M | 统一缓存层与清理入口 | **未实现** | 局部缓存：`fetcher.py` 会话 LRU 512、`review.py` 词表缓存、`textnorm.py` `_NFKC_CACHE`、`cookie_store.py` | 无 `core/source_cache.py`、无 `(source_key, stage, url_or_rule_hash)` 缓存键/按源失效/TTL 机制；`server.py::_cmd_cache_clear` 仅清校验产物与记忆 |
| T7 | P1 / M | 书源编辑校验闭环（轻量） | **未实现** | WinUI 书源页列表/校验；`server.py` 批量校验命令 | 无 `validate_source(raw)`/`Issue`/字段级校验命令/WinUI 编辑页；仅有 `SourcesPage` 文件级操作 |
| T8 | P2 / M | 音频歌词数据层与播放器接口 | **未实现** | 仅模型层无相关字段；`legado/export.py` 文本导出 | `bookSourceType/subContent/musicCover/lrcRule` 0 命中；无 `LyricTrack/LyricSink/Lrc` 实现；无 LRC 测试 |
| T9 | P2 / L | 视频与弹幕能力（已取得核实证据，待排期） | **未实现（核实已有进展）** | 项目无视频/弹幕代码；本轮已定向核实 legado-E `subContent`→章节变量 `danmaku`/`lyric`→`BiliDanmukuParser` 主链，见 §13 | 仍未开始实现；真实书源样例 `subContent` 写法、异常降级与 plus 发布分支仍未核实 |
| T10 | P2 / M | 可视化书源编辑器增强 | **未实现** | `SourcesPage.xaml` 仅导入/校验/深度校验/清除/恢复等列表操作 | 无新建/粘贴/编辑/保存/清 Cookie 编辑器；无 `validate_source` 与字段定位；WinUI 全仓无相关实现 |

## 7. 报告未覆盖的代码事实

| 编号 | 事实 | 证据 | 与报告关系 |
|---|---|---|---|
| U01 | 交叉校验三阶过滤与超长差异防御（v1.46.0，未提交改动）：`CROSS_MINOR_CHARS=20`、`CROSS_SUPER_CHARS=500`、`CROSS_SIM_MIN=0.30`、`DUP_PARA_CHARS=200`；章节错位只报 `manual` 不产 diff/不送 AI；复读机段落删除后一次出现（`"duplicate": "replace"`）；`_ad_surgery`/`_detect_systemic_water` 降级人工处置 | `core/config.py:112-122`；`core/review.py:910 _ad_surgery`、`:998 _detect_systemic_water`、`:1376 _prefilter_indexed`、`:1422 cross_scan`、`:2429 review_run`；`git diff` 显示 `core/review.py` +936 行 | 报告第 3 章缓存/校验映射与第 7 章技术债均未提及；属于当前工作树已有能力 |
| U02 | 错字词库分层：`core/data/typo_pairs.json`（10,252B）、`typo_deny.json`（88,197B）、`typo_suspect.json`（8,047B）与生成工具 `tools/build_typo_pairs.py`（11,271B）、说明 `docs/词库来源与许可.md`；`review.py` 的 `builtin_typo_pairs/typo_suspect_pairs/typo_deny_set` 带缓存读取 | `core/review.py:439-563/454/480/492`；未跟踪文件清单；对应测试 `test_typo_dict.py`、`test_typo_layers.py` | 报告只提到 `review.py` 错字表局部缓存，未覆盖分层词库与许可文档 |
| U03 | WinUI 审校页新增手动/重复决策路径与测试扩展（未提交改动） | `git diff -- frontends/winui/...`：`ReviewViewModel.cs`、`ReviewPage.xaml`、`ReviewPage.xaml.cs`、`ReviewViewModelTests.cs`；`core/review.py` 新增 `manual`/`duplicate` 决策 | 报告未覆盖；与“无多媒体/编辑器”不冲突 |
| U04 | 站点速度表持久化与命令：`site_speed.json`，`core/sitespeed.py`（policy + 可选 workers），`server.py` `site.list`/`site.set`，`throttle.set_domain` | `core/sitespeed.py:1-30+`；`server.py:2070-2093` | 报告限流章节只写了 throttle host 策略，未覆盖按域名持久化档位 |
| U05 | 深度校验的“正文探测”等级名称：代码为 `正文可用/目录失效/正文失效`，而 README 与报告写“完整可用 > 可搜 > 搜索空转 > 试搜失败” | `core/artifacts.py:36-88`；`SourcesViewModel.cs:254-255`；`README.md:58` | 报告转述 README，未指出代码与 README 文案不一致（冲突 C5） |
| U06 | 未提交的构建/文档变更：`installer/backend.spec`、`docs/技术文档.md`、`core/textnorm.py`、`core/repair.py`、`server.py`、多项测试文件 | `git status --short`：19 个修改文件；`git diff --stat` 19 files changed, 1251 insertions, 164 deletions | 报告未记录未提交改动的具体范围，但哈希表证明报告采集的是此快照 |

## 8. 冲突表

| 编号 | 冲突双方 | 证据 | 裁决与影响 |
|---|---|---|---|
| C1 | 报告 L42/L62/L169–170/L179/L189：主项目搜索 24、正文 8 线程；代码 `core/config.py:72/85`：`SEARCH_WORKERS=384`、`DOWNLOAD_WORKERS=10` | `legado/engine.py:346/668` 仅是默认参数；`core/search.py:108-109`、`server.py::_clamp_workers` 默认落到配置常量；`README.md:26` 写 384 并发 | 以运行时配置 384/10 为准，报告需加注“函数默认值 24/8，应用路径 384/10”；影响第 2 章结论 3、5.1 图与 5.2 表 |
| C2 | 报告 4.2 正文：`java.get/post` 已实现；报告 4.2 建议与 T3：优先补 `get/head/post` | `legado/jsengine.py:80-81` 已绑定 `get/post`，`:213-235` `_op_get/_op_post`，`:336-337` `_OPS` 注册 | 判定 T3 部分误判：`get/post` 已有，应改为补 `head` 与其余缺失 API；4.2 建议与 T3 需同步修订 |
| C3 | 报告 L89：`@put/@get` “按 src_id 线程隔离并加锁”；代码 `rules.py:888-889` `_VARS` 为模块级跨线程共享 dict + 锁 | 测试 `test_rules_vars_css.py:92 test_scope_shared_across_threads` | 以代码为准：按 `(书源名, bookSourceUrl)` 隔离、按源加锁，跨线程可见；只有 `_TL` 页面上下文是线程本地。L191 的表述可保留，L89 需更正 |
| C4 | 报告 T4：旧 `tests/` 69 个文件；实际 28 个 `.py` | `Get-ChildItem tests -Recurse -File` 共 69 项，其中 41 个为 `__pycache__/*.pyc`；无 `test_source_model_compat.py` | 以 28 个 `.py` 为准；T4 验收基线改为 28 个测试文件（含新增 `test_cross_prefilter.py`、`test_typo_layers.py`） |
| C5 | README L58/报告 L128：等级“完整可用 > 可搜 > 搜索空转 > 试搜失败”；代码 `core/artifacts.py:48-88` 输出 `正文可用/目录失效/正文失效/可搜/搜索空转/试搜失败/无法试搜` | `core/artifacts.py:75/79`；`SourcesViewModel.cs:254-255` 映射 `content_ok→正文可用`、`content_fail→正文失效` | 代码是实际产物口径；若产品要“完整可用”，需同步改 `artifacts.py`/WinUI/README，报告应标注当前名称差异 |
| C6 | 报告 L179：`core/search.py` 的 `merge_hits/dedupe_hits`；代码在 `legado/normalize.py` | `core/search.py:145 from legado.normalize import merge_hits, dedupe_hits` | 以代码模块归属为准，仅引用位置修正，结论不变 |
| C7 | 报告 L6：分析时 24 个未提交修改；当前 `git status --short` 25 行 | 25 行 = 19 修改 + 6 未跟踪；多出的未跟踪项为 `docs/legado-E-technical-benchmark.md` 本身 | 非代码漂移；报告生成后代码树未变，14 哈希全部一致可证 |

## 9. 漂移影响

- **HEAD 与提交**：[git 状态] 当前 HEAD `9e478abd8c6de97cc0899d095f3d6893f91b6de0`、提交时间 `2026-12-12 00:39:59 +0800` 与报告 L6 完全一致；无重大漂移，不触发“按 HEAD 变化作废报告”的处理。
- **文件哈希**：[代码实证] 报告 8.1 的 14 个文件 SHA256 前 16 位全部与当前文件一致；**已变更文件清单为空**，不存在“可能过时，需重新取证”的主项目文件。
- **未提交工作树**：[git 状态] 当前 `git status --short` 为 19 个已跟踪文件修改 + 7 个未跟踪项（`core/data/`、`docs/legado-E-technical-benchmark.md`、`docs/legado-E-benchmark-code-audit.md`、`docs/词库来源与许可.md`、`tests/test_cross_prefilter.py`、`tests/test_typo_layers.py`、`tools/`）。报告采集时这些未提交改动已存在（哈希匹配当前工作树而非 HEAD 版本），属报告快照的一部分；`git diff --stat` 为 19 files changed, 1251 insertions, 164 deletions，改动集中在 `core/review.py`（+936 行）及 WinUI Review 页面/测试、词库与交叉校验。相较报告 L6 的 24 个计数，差值依次来自对标报告与审计报告这两个未跟踪文件，不构成代码漂移。
- **参考源码**：`_ref/legado-fork` 7 个哈希匹配，本轮未重新核验其语义；初版未访问 GitHub，补充审计已按用户授权对 legado-E `8b87c5a` 做定向 raw/API 读取（见 §13），弹幕/歌词/书源编辑主链已升级为 `[在线实证]`；未读取的 plus 发布分支/全仓实现仍保持 `[需核实]`，未 clone 全仓。
- **对结论的影响**：漂移影响为零；报告的事实偏差来自其内部口径（见第 8 章），而非报告之后代码改动。若用户后续提交当前工作树，哈希不变；提交后再修改相关文件则需重新比对 8.1。

## 10. 报告缺口影响

- 用户此前指出的报告自身缺口已在上轮修订中补齐，本轮确认存在，不再妨碍核验：
  - 优势项集中汇总：§2 末“我的项目优势项汇总”；
  - `RuleContext` 定义：§4.2 代码块；`Issue` 定义：§4.3 代码块；
  - 5.1 Mermaid 数据流图：§5.1；
  - 6.1/6.2 任务表复杂度列与测试用例列：§6；
  - 第 7 章风险表含“触发条件/需核实”列：§7；
  - 报告无残留追加锚点标记（检索锚点字符串 0 命中）。
- 仍然存在的报告自身缺口及对本次核验的影响：
  1. **并发口径混用**（C1）：影响对主项目运行时并发能力的判断，已按函数默认值与运行时常量分别裁决。
  2. **T3/4.2 内部矛盾**（C2）与 **T4 测试计数错误**（C4）：影响任务状态与验收基线，已在第 6 章纠正。
  3. **校验等级名称与代码不一致**（C5）：报告转述 README 而非 `core/artifacts.py`，可能误导 UI/测试验收口径。
  4. **证据哈希仅覆盖 14 个文件**：`core/search.py`、`core/download.py`、`core/verify.py`、`core/artifacts.py`、`legado/normalize.py`、`legado/cookie_store.py`、`legado/export.py`、`core/review.py`、`core/textnorm.py`、`frontends/.../SourcesPage.xaml`、`README.md` 等报告正文引用文件未在 8.1 哈希表内；已在 §12 按审计时工作树补算并对比，未改动 8.1。
  5. **未记录验证命令与环境版本**：报告未给出测试运行结果/环境版本；补充审计已按用户授权运行 `pytest --collect-only`、当前工作树全套与干净 HEAD worktree 基线全套，结果见 §14；同时发现 README 标注 Python 3.12 与本次实际解释器 3.14.7 不一致，3.12.12 环境缺依赖未复测，列入 §15 仍需补充信息。
  6. **参考源码与 legado-E 证据强度弱于主项目**：报告已诚实标注 `[需进一步核实]`；补充审计已核实 legado-E 弹幕/歌词/书源编辑主链与发布工作流现状（见 §13），但未 clone 全仓、plus 发布分支仍未核实，相关结论保持边界。
- 结论：报告自身缺口不导致本次核验无法进行；所有主项目关键结论均可由当前源码独立复核；补充哈希、在线核实与测试结果已分别记录于 §12–§15。

## 11. 建议动作表

> 状态说明：2026-12-17 已完成对标报告第一层事实修订、第二层能力补充、§12 审计期补充哈希、§13 legado-E 定向核实与 §14 测试记录。下表前 5 项报告修订动作已闭环，P2 补充哈希已完成；T1–T10 第三层实施与仍未核实项的跟进尚未开始/待用户确认，以下保留为后续建议与验收口径。

| 优先级 | 建议动作 | 涉及文件/位置 | 理由 | 验证方式 |
|---|---|---|---|---|
| P0 | 修正对标报告的并发口径：区分 `engine.search_sources/load_book` 默认参数 24/8 与运行时 `SEARCH_WORKERS=384`/`DOWNLOAD_WORKERS=10`，同步修订摘要、3 章映射、5.1 图、5.2 表与 L179 | `docs/legado-E-technical-benchmark.md` L42、L62、L169–170、L179、L189–190 | 消除运行时能力误判（C1） | 对照 `core/config.py:72/85` 与 `core/search.py:108-109`、`core/download.py` 复核文案 |
| P0 | 修订 T3/4.2：注明 `java.get/post` 已实现，T3 改为补 `head/getCookie/htmlFormat/t2s/s2t` 与 `__unsup__` 显式错误；补 `connect/log` 映射说明 | 对标报告 L89、L121、L222；`legado/jsengine.py` L76–96、L213–235、L352–365 | 消除报告内部矛盾与部分误判（C2） | 代码检索 `_OPS` 与 glue；新增用例断言未支持 API 不再静默空 |
| P0 | 修订 T4 验收基线：将“旧 tests/ 69 个文件”改为 28 个 `.py` 文件（注明 69 含 41 个 `__pycache__/*.pyc`），并纳入当前已有测试清单 | 对标报告 L223；`tests/` | 避免错误计数污染回归基线（C4） | `Get-ChildItem tests -File -Filter '*.py'`（28）与递归计数（69）对照 |
| P1 | 统一深度校验等级文案：明确代码实现为 `正文可用/目录失效/正文失效/可搜/搜索空转/试搜失败/无法试搜`；若保留“完整可用”则同步改 `artifacts.py`、WinUI 映射与 README | 对标报告 L128；`core/artifacts.py:48-88`；`SourcesViewModel.cs:254-255`；`README.md:58` | 消除报告/文档与产物口径冲突（C5） | 检索等级字面量并跑现有 verify/deep 测试（用户授权后） |
| P1 | 修正 `@put/@get` 描述为“跨线程共享、按 `src_id` 分键并加锁”，`merge_hits/dedupe_hits` 标注在 `legado/normalize.py` | 对标报告 L89、L179 | 精确表达线程边界与模块归属（C3/C6） | `legado/rules.py:888-889`、`core/search.py:145` 对照 |
| P1 | 按 T1–T10 顺序落实缺口：先 T1 模型归一化与 `tests/test_source_model_compat.py`，再 T2 源级限流、T3/T4 规则 JS 补齐；保留现有旧产物与测试 | `legado/source_model.py`（待建）、`legado/fetcher.py`、`throttle.py`、`jsengine.py`、`core/verify.py` 等 | 报告任务表经核验总体合理，但需按本轮状态更新起点 | 每项单测 + 现有 28 个测试文件回归（需用户授权运行） |
| P2 | 已在审计报告 §12 增补审计期补算的 11 个文件哈希（不改对标报告 8.1）；运行环境/版本、通过/失败/skip 与干净 HEAD 基线对比记录在 §14 | 本审计报告 §12/§14；对标报告 8.1 保持未动 | 提升后续复核的时点一致性并保留原报告采集期哈希（第 10 章缺口） | 重算 SHA256 前 16 位并比对；保留 `pytest` 输出摘要 |
| P2 | 保留未核实项的取证边界：弹幕/歌词/书源编辑主链已定向核实，plus 共存包/发布分支与真实书源样例仍需核实；T9/T10 实施待用户排期 | 本审计报告 §13/§15；对标报告 4.3、6.2/7、8.4 | 不把近似 fork 结论误当 legado-E 实现，也不把定向核实外推为全仓事实 | 核对 §13 证据表；取得发布分支/Gitee 或真实样例后再更新 |

## 12. 审计期补充哈希

说明：下表为 **2026-12-17 审计时按当前工作树补算**，不是对标报告采集期（2026-12-16）数据，也未改动对标报告 8.1 原表。采集对象为初版报告正文明确引用但 8.1 未列的 11 个文件（第二层新增能力的模块见本报告第 7 章 U01–U04，不在此补算表）；当前 HEAD 仍为 `9e478abd8c6de97cc0899d095f3d6893f91b6de0`，8.1 的 14 个文件复算仍 14/14 匹配。表中哈希为工作树快照（含未提交改动），不是 HEAD blob 哈希；后续提交不会改变未再编辑文件的值。

| 文件 | 审计期 SHA256 前 16 位 | 与报告 8.1 对比 | 备注 |
|---|---|---|---|
| `core/search.py` | `a5fbd160e482ad4f` | 8.1 未列，审计时补算 | 报告 L51/L62/L179 引用；运行时取 `SEARCH_WORKERS=384`，并导入 `legado.normalize` |
| `core/download.py` | `f0a3a7851b583674` | 8.1 未列，审计时补算 | 报告 L51/L62/L179 引用；运行时取 `DOWNLOAD_WORKERS=10`，含 `BookHostGate` |
| `core/verify.py` | `9865b8b508279629` | 8.1 未列，审计时补算 | 报告 L49/L63/L128/L179 引用；深度校验/剪枝/旧产物 |
| `core/artifacts.py` | `4c1f71aa6bcefef2` | 8.1 未列，审计时补算 | 报告 L49/L65/L128 引用；实际等级字面量在此 |
| `legado/normalize.py` | `ae625821d4ef2499` | 8.1 未列，审计时补算 | 报告 L179 的 `merge_hits/dedupe_hits` 实际所在模块 |
| `legado/cookie_store.py` | `9c3e0a1a4f15c111` | 8.1 未列，审计时补算 | 报告 L58/L65/L192 引用；`cookies.db` 持久化 |
| `legado/export.py` | `bf4a7ddb91264114` | 8.1 未列，审计时补算 | 报告 L51/L65/L179 引用；TXT/EPUB 导出 |
| `core/review.py` | `f6b72f882f6a62d1` | 8.1 未列，审计时补算 | 报告 L65/L183 引用；含 v1.46.0 未提交审校/三阶过滤改动 |
| `core/textnorm.py` | `af3514b6f293026e` | 8.1 未列，审计时补算 | 报告 L183 引用；字符归一化缓存与 `_NFKC_CACHE` |
| `frontends/winui/src/NovelDownloader/Views/SourcesPage.xaml` | `245c8d1ab2ac37b5` | 8.1 未列，审计时补算 | 报告 L64/L128 引用；无规则级编辑器 |
| `README.md` | `738aa3e4dc55e0f1` | 8.1 未列，审计时补算 | 报告 L128/L179/L242/L260 引用；含 Python 3.12 徽章与“完整可用”等级文案 |

补算结论：11 个文件均可在当前工作树复核，未发现与报告正文描述冲突的新增漂移；报告 8.1 的 14 个采集期哈希保持不变，仍可作为采集时点证据。[代码实证][git 状态]

## 13. legado-E 定向在线核实（需核实项回写）

采集元信息：仓库 `Luoyacheng/legado-E`，固定 commit `8b87c5aba4df91c39a3a0939a68a1180b9f2ee1c`（`main`，2026-08-01），核实时间 2026-12-17。仅按 GitHub raw/API 定向读取，不 clone 全仓；raw 基址为 `https://raw.githubusercontent.com/Luoyacheng/legado-E/8b87c5aba4df91c39a3a0939a68a1180b9f2ee1c/{path}`，目录树来自 `https://api.github.com/repos/Luoyacheng/legado-E/git/trees/8b87c5aba4df91c39a3a0939a68a1180b9f2ee1c?recursive=1`（2236 项）。读取时临时副本保存在系统临时目录下自建 `legado-e-audit` 子目录，核对后已删除。

| 核实项 | 读取路径/位置 | 关键结论 | 对报告的影响 |
|---|---|---|---|
| README 声明 | `README.md` L10–11、L36–38 | 称 beta 与原版同包名可覆盖更新，plus 为共存包名独立软件；延续功能列出带歌词音频、带弹幕视频、更方便的书源编辑 | 声明属实；不能等同于公开 `main` 已实现全部发布形态 |
| 发布工作流与共存包 | `.github/workflows/release.yml`、`app/build.gradle` | 工作流仅 `workflow_dispatch`，`prepare` 条件 `github.ref == 'refs/heads/master'`，版本 `3.%y.%m%d%H`，依赖 `RELEASE_KEY_STORE` 等 secrets；矩阵仅 `product: [app, google]`，构建 `assemble${product}release`，Google Play 包名 `io.legado.play`；`app/build.gradle` 的 `applicationId` 为 `io.legado.app`、release 后缀 `.release`、`productFlavors` 仅 `app`；未见 beta/plus flavor 或共存包名 | 公开 `main` 未证实 plus 共存包；该点继续保持 `[需进一步核实]`，需查发布分支或 Gitee |
| 弹幕规则字段 | `app/src/main/java/io/legado/app/data/entities/rule/ContentRule.kt`、`.../model/webBook/BookContent.kt` | `ContentRule` 无独立 `danmaku` 字段，定义 `subContent`（副文规则，可获取歌词/弹幕等）；`BookContent.kt` 读取 `contentRule.subContent`，若以 `http` 开头先 `AnalyzeUrl` 抓正文；`book.isAudio` 调 `bookChapter.putLyric(subContent)`，`book.isVideo` 调 `bookChapter.putDanmaku(subContent)` | 原“弹幕字段名未核实”已解决：入口是 `ruleContent.subContent` |
| 章节变量与落盘 | `.../data/entities/BookChapter.kt`、`.../help/book/BookChapterExtensions.kt`、`.../help/RuleBigDataHelp.kt` | `BookChapter.putLyric/putDanmaku` 将 `lyric`/`danmaku` 写入 `variableMap` 并序列化到 `variable` JSON；`getDanmaku()` 优先取 `variableMap["danmaku"]`，缺省回退 `RuleBigDataHelp.getDanmakuFile(bookUrl, url)`，路径按 `md5(bookUrl)/md5(chapterUrl)/md5("danmaku").txt` 定位 | 弹幕既可随章节变量传递，也可落文件；音频/视频共用 `subContent` 机制 |
| 视频播放与弹幕解析 | `.../model/VideoPlay.kt`、`.../help/gsyVideo/VideoPlayer.kt`、`BiliDanmukuParser.kt`、`DanmakuAdapter.kt` | `VideoPlay` 在取得正文/视频 URL 后执行 `chapter.getDanmaku()`，按 String/File 写入 `danmakuStr`/`danmakuFile`；`VideoPlayer.createParser` 用 `DanmakuLoaderFactory.TAG_BILI` 加载文件输入流、`http` URL 或字符串字节流，再交 `BiliDanmukuParser` 解析 B 站 XML 弹幕；`DanmakuView` 支持开关、倍速、seek、全屏状态同步，`DanmakuAdapter` 用 `SpannedCacheStuffer` 处理富文本/图片弹幕 | 弹幕解析链已核实到文件和符号；未验证真实书源样例与运行时兼容性 |
| `help/gsyVideo/` 与 `ui/video/` 范围 | `.../help/gsyVideo/` 10 个文件：`BiliDanmukuParser.kt`、`ChoiceEpisodeDialog.kt`、`ChoiceSpeedDialog.kt`、`DanmakuAdapter.kt`、`Exo2MediaPlayer.kt`、`ExoPlayerManager.kt`、`ExoVideoManager.kt`、`FloatingPlayer.kt`、`SwitchVideoAdapter.kt`、`VideoPlayer.kt`；`.../ui/video/`：`VideoPlayerActivity.kt`、`VideoPlayerViewModel.kt`、`ChapterAdapter.kt`、`config/SettingsDialog.kt` | 播放器基于 GSYVideoPlayer + Media3/ExoPlayer + DanmakuFlameMaster；`VideoPlayerActivity` 管选集/音量/倍速/全屏/书源编辑入口，`VideoPlayerViewModel` 负责收藏/JS 按钮/刷新源 | 路径级证据已落到具体文件；`ui/video` 已核实 4 个 Kotlin 文件 |
| 音频歌词 | `ContentRule.kt`、`BookContent.kt`、`BookChapter.kt`、`.../model/AudioPlay.kt` | 音频源 `subContent` 经 `putLyric` 写入章节变量 `lyric`；`AudioPlay.kt` 在正文加载成功后取 `durLyric = chapter.getVariable("lyric")` 并回调 `upLyric` | 核实了 legado-E 歌词主链与 `subContent` 关系 |
| 书源编辑 | `.../ui/book/source/edit/BookSourceEditActivity.kt`、`BookSourceEditViewModel.kt`、`modules/web/src/config/bookSourceEditConfig.ts` | 编辑页按字段列出书源/搜索/发现/详情/目录/正文规则，含 `subContent`、`concurrentRate`、`jsLib`、`header`、`loginUrl` 等，并提供调试源、登录、清 Cookie、粘贴/分享/二维码等菜单；`ReviewRule` 相关字段在编辑页被注释，`BookSource.kt` 的 `stringToReviewRule` 返回 null、`reviewRuleToString` 返回 `"null"`，该快照未启用审校规则编辑 | 核实了 legado-E 编辑增强；不把 `ReviewRule` 名义字段误判为可用审校实现 |
| 仍未核实 | 发布分支/Gitee 发布物、未读取的全仓实现、真实视频书源 `subContent` 样例 | 本轮未 clone 全仓、未访问 Gitee；公开 `main` 未见 plus flavor；没有真实书源 `subContent` 抽检数据 | 这些点继续保留 `[需进一步核实]`，不升格为事实 |

## 14. 测试与运行环境

- **环境**：2026-12-17，Windows；PATH 中直接调用 `python`/`py` 为 WindowsApps 占位，实际通过 `py -0p` 定位到本机默认 Python **3.14.7**。该环境可用：`pytest`、`curl_cffi`、`lxml`、`requests`、`py_mini_racer`；`legado.jsengine.HAS_JS=True`。uv 另存在 Python 3.12.12 与 3.11.15，但均未安装 pytest/上述依赖，未在其中复测。
- **版本差异**：`README.md` L9 徽章标注 Python 3.12；本次实际测试解释器为 3.14.7，二者不一致，且尚未在 3.12 依赖齐全环境验证，已列入 §15“仍需补充信息”，不假设测试覆盖 3.12。
- **测试文件计数**：当前工作树 `tests/` 下 `.py` 28 个；递归全部 69 个文件 = 28 个 `.py` + 41 个 `__pycache__/*.pyc`。干净 HEAD `9e478ab` 有 26 个 `.py`，另 2 个为当前未跟踪的 `tests/test_cross_prefilter.py`、`tests/test_typo_layers.py`。
- **命令与结果**（均设 `PYTHONDONTWRITEBYTECODE=1`，并加 `-p no:cacheprovider` 避免写缓存）：

| 范围 | 收集 | 全套结果 | skip | 说明 |
|---|---|---|---|---|
| 当前工作树（HEAD `9e478ab` + 19 修改 + 7 未跟踪，含本报告） | 508 tests collected | **508 passed, 54 subtests passed in 20.28s**（`pytest -q -p no:cacheprovider --tb=short -rs`） | 0 | 含新增 35 个测试（`test_cross_prefilter.py` 23 + `test_typo_layers.py` 12）及既有测试扩展；`test_jsengine.py` 11 passed（`py_mini_racer` 可用） |
| 干净 HEAD 基线（临时 `git worktree --detach .audit-baseline 9e478ab`，不含未提交改动/未跟踪文件） | 465 tests collected | **465 passed, 54 subtests passed in 16.82s** | 0 | 用于对比基线；worktree 已移除，未修改用户工作树 |
| 差分 | +43 项 | 当前与基线均全绿 | 0 / 0 | 新增/扩展的 43 项未引入回归；用户未提交代码未被 stash、丢弃或覆盖 |

- **未运行/限制**：未运行 WinUI `dotnet test`、未构建 PyInstaller/安装包、未做真实网络书源端到端测试；`pytest` 全套依赖本地 mock/临时目录，不等同于真机联网下载验证。测试后 `git status --short` 仍为 19 个已跟踪修改 + 7 个未跟踪（业务代码无新增改动；本报告与对标报告为未跟踪文档）。

## 15. 仍需补充信息

1. **Python 版本基线**：README 标注 3.12，当前本机测试实际使用 3.14.7；3.12.12 环境缺少 pytest/curl_cffi/lxml/requests/py_mini_racer，尚未复测。需确认目标运行时版本，或在 3.12 依赖齐全环境重跑全套并比对。
2. **legado-E 发布分支/共存包**：公开 `main` 的 `release.yml` 仅 `app/google`、`app/build.gradle` 仅 `app` flavor，README 所称 beta/plus 共存包需查发布分支或 Gitee 发布物；`release.yml` 的 `prepare` 条件为 `refs/heads/master`，与当前默认分支 `main` 的触发关系也待确认。
3. **真实书源样例**：legado-E 弹幕链已核实为 `ruleContent.subContent` → 章节变量 `danmaku`/文件 → `BiliDanmukuParser`，但未抽检真实视频书源 `subContent` 写法、跨域/鉴权/异常降级和弹幕格式覆盖。
4. **未提交改动的归属与提交计划**：当前工作树 v1.46.0 审校/三阶过滤、分层错字词库、Review 页面与测试等仍未提交（`core/review.py` 相对 HEAD +936 行等）；需用户确认是否先提交为回滚点，再开始 T1–T10。
5. **T1–T10 排期**：第三层任务均未开始实施；需确认优先级（T1–T4 规则/JS/限流/模型，还是 T5/T7 校验/编辑、T8/T9 歌词/视频弹幕）以及 Windows 代码签名/测试通道策略。
