# 技术对标分析报告：我的项目 vs legado-E

## 0. 元信息

- 分析时间：2026-12-16（2026-12-17 按用户授权修订第一层事实偏差、补充第二层能力并回写 legado-E 定向核实结果）。
- 我的项目：当前工作区 `bookdl` 仓库（`main` @ `9e478abd8c6de97cc0899d095f3d6893f91b6de0`，2026-12-12）。分析时工作区已有 24 个未提交修改（19 个已跟踪文件修改 + 5 个未跟踪项，不含本报告自身这个未跟踪文件），本次修订未改动这些代码文件。
- 参考源码：`_ref/legado-fork`，remote `https://github.com/huajideshutiao/legado`（GitHub 确认 `fork=true`，父仓库 `gedoor/legado`），本地 `master` 浅克隆单提交 `f49687dda3bd039d28d7b9c0698b57f8b7015b41`（2026-09-12）。**这是本地近似参考源码，不是 `Luoyacheng/legado-E` 的精确副本。**
- legado-E（阅读 Sigma）：`https://github.com/Luoyacheng/legado-E`，`main` 当前 `8b87c5aba4df91c39a3a0939a68a1180b9f2ee1c`（2026-08-01）。2026-12-16 初版及 2026-12-17 补充审计均**未执行 `git clone`**，只在线读取 GitHub 公开元数据、README、递归目录树及定向原始文件，作为公开信息补充。
- 占位符处理：模板中的 `<MY_PROJECT_REPO_PATH>`、`<SEARCH_ROOT>`、`<OUTPUT_MD_PATH>`、`<TMP_DIR>`、`<ONE_SENTENCE_TECH_QUESTION>` 未被替换，本报告按会话上下文取默认值：项目为当前工作区；搜索范围为项目根、`_ref/`、父目录及常见工作区目录；输出为本文件 `docs/legado-E-technical-benchmark.md`；未克隆源码、未使用 `<TMP_DIR>`（补充审计仅把少量 raw 文件放系统临时目录核对后删除）；核心技术问题归纳为“在保持 Legado 书源兼容的前提下，如何补齐规则/JS 语义、书源编辑校验、音频歌词/视频弹幕，并控制并发与稳定性”。如与原意不同，可按用户补充修订。
- 证据标记图例：`[我的项目源码]`、`[本地近似参考源码]`、`[legado-E 公开信息]`、`[公开信息推断]`、`[需进一步核实]`。
- 证据边界：legado-fork 与 legado-E 同源于 `gedoor/legado`，但属于不同下游；fork 的代码结论不自动等同于 legado-E 的实现。两者完整源码差异未逐文件核验，legado-E 仅作路径级/定向文件级核实（弹幕、歌词、书源编辑与发布工作流见 4.3、审计报告 §13）。

## 1. 源码发现记录

### 1.1 搜索范围与关键词

先搜索本地候选再决定是否下载。范围：项目根、`_ref/`、父目录，以及本机常见工作区目录（`dev`、`app`、`Android`、`tmp`、`zip`、`Desktop`、`Documents`）。关键词：目录名含 `legado`、`阅读`、`sigma`、`book`、`小说`；对候选核对 git remote、branch、HEAD、tracked 文件数。父目录 `AGENTS.md` 说明 `bookdl` 为主项目、`_ref/` 为外部参考代码只读。

### 1.2 候选清单

| 候选 | 位置 | 核实信息 | 采用判断 | 证据类型 |
|---|---|---|---|---|
| legado-fork | `_ref/legado-fork` | remote `huajideshutiao/legado`，fork of `gedoor/legado`；`master` @ `f49687d`（2026-09-12）；KMP 多模块；约 2563 个跟踪文件 | **采用：本地近似参考源码** | 本地源码实证 |
| legado-upstream | `_ref/legado-upstream` | `gedoor/legado`，`main` @ `9bb0569`（2026-05-27）；仅 2 个文件（README/公告） | 不采用：明显不完整 | 本地源码实证 |
| 阅读 Sigma | GitHub `Luoyacheng/legado-E` | `main` @ `8b87c5a`（2026-08-01）；README 标题“阅读Sigma”；递归 tree 2236 项；非 fork，历史被压平 | 仅在线公开信息参考，未 clone | legado-E 公开信息 |
| bookdl-android | `../bookdl-android` | 用户另一仓库 `WakuOOXX/bookdl-android`，Compose + Chaquopy，包名 `com.waku.bookdl` | 不采用：是主项目 Android 旁支，不是参考源码 | 本地源码实证 |

### 1.3 最终采用与关系判断

最终采用 `_ref/legado-fork` 作为**本地近似参考源码**；因已有本地候选，按规则**不执行** `git clone https://github.com/Luoyacheng/legado-E`。两者同源于 `gedoor/legado`：fork 的 remote/GitHub API 确认父子关系；legado-E GitHub 仓库 description 为“阅读Sigma是legado的继承，保持开源免费，延续开源精神”，其 README 标题为“阅读Sigma”并写明“阅读Sigma继承自Legado，延续开源阅读项目，在其基础上新增更多功能”。

### 1.4 已知差异与无法核实项

- 形态差异：fork 已重构为 KMP 多模块（`:shared`、`:app`、`:modules:quickjs`、`:modules:rhino`、`:desktop`、`:headless` 等），Kotlin DSL；legado-E 公开 tree 是传统 Android `app` + `modules`（rhino、book、web 等），Groovy `build.gradle` / `settings.gradle` [本地近似参考源码][legado-E 公开信息]。
- 能力差异：fork 源码中未发现弹幕/danmaku 实现（全仓检索 0 命中），视频只到共享播放状态与桌面 provider 层；legado-E 公开路径含 `help/gsyVideo/`（`BiliDanmukuParser.kt`、`DanmakuAdapter.kt`、`ExoPlayerManager.kt` 等）及音频/视频播放、书源编辑增强文件，README 宣称具备带歌词音频、带弹幕视频、更方便的书源编辑。2026-12-17 已对 legado-E `8b87c5a` 定向读取关键文件，核实到 `ContentRule.subContent` → `BookChapter.putLyric/putDanmaku` → `AudioPlay` 歌词 / `VideoPlay`+`BiliDanmukuParser` 弹幕主链（详见 4.3）[本地近似参考源码][legado-E 公开信息]。
- 仍无法核实：legado-E plus 共存包的 Gradle flavor/applicationId/发布分支（公开 `main` 的 `app/build.gradle` 仅 `app` flavor，`release.yml` 仅 `app/google` 矩阵）；legado-fork 为单提交浅克隆，无法核对其与上游提交历史。

## 2. 技术结论摘要

1. **最大差距是 Legado 规则/JS 语义完整度，不是抓取调度框架。** 我的项目以 `legado/rules.py` 的纯 Python 规则子集 + `legado/jsengine.py` 的挂起-重跑 V8 桥为主体；参考源码把规则拆成 `AnalyzeRuleCore`/`AnalyzeByJSoup`/`AnalyzeByXPath`/`AnalyzeByJSonPath`/`AnalyzeByRegex`，JS 侧提供 `JsEngine`、`JsExtensionsCommon` 和 `@JsApi` 编译期分派 [我的项目源码][本地近似参考源码]。影响：优先补规则字段与 JS `java.*` API 契约（4.2，P0），而不是重写搜索流程。
2. **我的项目在批量校验、抗封控与桌面导出上更成熟。** 已有按主机 `throttle.py` 自适应冷却、会话 LRU、V8 隔离池回收、挂起-重跑桥、384 并发体检/深度校验、模糊匹配与 `export_txt`/`export_epub`；参考源码虽有 `ConcurrentRateLimiter(source.concurrentRate)` 与缓存/协程，但没有同等的按主机自适应限流与多级体检产物 [我的项目源码][本地近似参考源码]。影响：保留这些优势，仅补充“书源级并发率”作为第二层约束。
3. **两侧并发模型不同，需要显式统一限流点与取消语义。** 我的项目是线程池（`engine.search_sources`/`load_book` 函数默认 24/8；应用运行时 `core/config.py` 为 `SEARCH_WORKERS=384`、`DOWNLOAD_WORKERS=10`）+ 按 host 串行/冷却；参考源码是协程 `flow.mapAsync(threadCount)` + `ConcurrentRateLimiter` 按 `source.concurrentRate`（支持“毫秒间隔”和“次数/毫秒”双模式） [我的项目源码][本地近似参考源码]。影响：在 5.2 明确线程边界与锁，改造时避免源级限流与主机限流相互阻塞或重复计数。
4. **数据模型缺口明确且可渐进补齐。** 参考源码的 `BookSource` 及 `SearchRule`/`ExploreRule`/`BookInfoRule`/`TocRule`/`ContentRule` 覆盖更完整字段（如 `subContent` 兼 `lrcRule`、`coverUrl`、`wordCount`、`canReName`、`downloadUrls`、`imageDecode`、`sourceRegex`、`nextTocUrl` 等）；我的项目当前只消费其中一部分 [我的项目源码][本地近似参考源码]。影响：先扩展反序列化默认值（缺失字段写 `null`/空集合），确保旧书源行为不变，再逐项接实现（4.1、6.1）。
5. **多媒体、书源编辑校验和构建分发是功能缺口；legado-E 的弹幕/歌词主链已定向核实，plus 共存仍未核实。** 我的项目无音频/视频/弹幕/可视化书源编辑；fork 已有 `LyricPublisher`/`LrcParser`、播放控制抽象但**没有弹幕**；legado-E README 与路径树显示其有 gsyVideo 弹幕、音频播放与编辑增强，2026-12-17 对 `8b87c5a` 定向读取已核实 `ContentRule.subContent`、`BookChapter.putLyric/putDanmaku`、`AudioPlay` 与 `BiliDanmukuParser` 主链，但未 clone 全仓、plus 发布分支仍未核实 [我的项目源码][本地近似参考源码][legado-E 公开信息]。影响：歌词/播放器可参考 fork 源码，视频弹幕按已核实主链定 P2 接口；构建上 fork 的 `coexistBuild` 是代码实证，legado-E 的 beta 覆盖/plus 共存目前只是公开声明（6.2、7）。

**我的项目优势项汇总**（相对本地近似参考源码）：

- **按主机自适应限流**：`throttle.py` 支持 auto/gentle/std/aggr 四档、429/403/503 判定、冷却上限 120s 与 `THROTTLE_RETRIES=3`；参考源码的 `ConcurrentRateLimiter` 只按 `source.concurrentRate` 做源级限流 [我的项目源码][本地近似参考源码]。
- **批量体检与分层产物**：`core/verify.py` 支持 384 并发体检、深度试搜/分类/正文、`PRUNE_MASS_FAIL_RATIO=0.5` 剪枝及 `*.good/error/deep.json` 产物；参考源码的 `CheckSourceShared` 偏配置化逐项校验 [我的项目源码][本地近似参考源码]。
- **审校三阶过滤与分层错字词库（当前工作树 v1.46.0 未提交改动）**：`core/review.py` 提供 `_prefilter_indexed`/`_ad_surgery`/`_detect_systemic_water`/`cross_scan`/`review_run`，配合 `CROSS_MINOR_CHARS=20`、`CROSS_SUPER_CHARS=500`、`CROSS_SIM_MIN=0.30`、`DUP_PARA_CHARS=200` 做章节错位/超长差异/复读机段落与系统性水印过滤；`core/data/typo_pairs.json`、`typo_deny.json`、`typo_suspect.json` 与 `tools/build_typo_pairs.py` 构成自动/存疑/禁用三层词库；WinUI `ReviewPage.xaml` 增补 `manual`/`duplicate` 决策路径。参考源码未见同等组合 [我的项目源码]。
- **站点速度表持久化**：`core/sitespeed.py` 将域名级 `policy` 与可选 `workers` 持久化到 `site_speed.json`，`server.py` 提供 `site.list`/`site.set`/`site.remove`，启动时应用到 `throttle`；参考源码未见同等的按域名持久化档位 [我的项目源码]。
- **JS 线程隔离与同步宿主调用**：`jsengine.py` 用 32 容量 V8 池、300 次回收与挂起-重跑 memo 桥模拟 Rhino 同步调用；参考源码切到 QuickJS 后虽 API 更全，但不再提供 Rhino 运行时 [我的项目源码][本地近似参考源码]。
- **搜索与下载稳定性**：`core/search.py` 的相关性评分/模糊变体/增量 emit，以及 `engine.py` 的正文多页、单章总尝试 3 次（首次 + 2 次重试）/间隔 1s、stop 返回部分结果、`core/download.py` 的 `BookHostGate`（同站 2 本）和 `export.py` 的 TXT/EPUB 导出，均为参考源码未见同等组合的能力 [我的项目源码][本地近似参考源码]。
- **HTTP 指纹与会话**：`fetcher.py` 使用 curl_cffi `chrome124`、系统代理探测、512 会话 LRU 与编码回退；参考源码走 OkHttp/KMP 抽象，TLS 指纹策略不同 [我的项目源码][本地近似参考源码]。

## 3. 模块映射表

| 维度 | 我的项目（Python/WinUI） | 参考源码（本地 fork 近似） | 对标结论 / 证据 |
|---|---|---|---|
| 抓取与 Cookie | `legado/fetcher.py`、`legado/cookie_store.py` | `help/http/OkHttpUtils.kt`、`OkHttpClientProvider.kt`、`CookieStoreProviderShared.kt` | 主项目以 curl_cffi `chrome124` TLS 指纹 + 系统代理探测 + 会话 LRU(512) + 编码回退见长；参考走 OkHttp/KMP 多端抽象 [我的项目源码][本地近似参考源码] |
| 限流 | `legado/throttle.py`（按 host 自动/温和/标准/激进，429/403/503 判定、冷却上限 120s）；`core/sitespeed.py` 将按域名 `policy`+可选 `workers` 持久化到 `site_speed.json`（`site.list/site.set/site.remove`） | `help/coroutine/ConcurrentRateLimiter.kt`（按 `source.concurrentRate`，支持间隔 ms 与次数/毫秒双模式） | 主项目更擅长全局主机自适应与持久化域名档位；**缺口：未消费书源级 `concurrentRate`** [我的项目源码][本地近似参考源码] |
| 规则解析 | `legado/rules.py`（BeautifulSoup/lxml、XPath/CSS/JSONPath 子集、`@put/@get`、`##` 替换、JS 接入） | `model/analyzeRule/AnalyzeRuleCore.kt`、`AnalyzeByJSoup/XPath/JSonPath/Regex.kt`、`RuleAnalyzer.kt` | 主项目纯 Python 子集轻量无 JVM；参考规则分派/平衡组切分与 Legado 语义更完整 [我的项目源码][本地近似参考源码] |
| JS 引擎 | `legado/jsengine.py`（mini-racer/V8 可选；池 32、回收 300 次、挂起-重跑桥、约 20 个 java API） | `model/script/JsEngine.kt`、`modules/quickjs`、`modules/js-api`、`help/JsExtensionsCommon.kt` | 主项目以“挂起-重跑”在有限 API 下模拟同步宿主调用，线程隔离明确；参考 QuickJS 硬编码 + KSP `@JsApi` 静态分派、JS API 更全（webView/登录/文件/TTF 等） [我的项目源码][本地近似参考源码] |
| 搜索/目录/正文编排 | `legado/engine.py`、`core/search.py`、`core/download.py` | `model/webBook/SearchModel.kt`、`BookChapterList.kt`、`BookContent.kt`、`WebBook.kt` | 主项目 `search_sources`/`load_book` 函数默认 24/8，应用运行时 `core/config.py` 为 384/10；正文最多 20 页、单章总尝试 3 次（首次 + 2 次重试）/间隔 1s、stop 返回部分结果；参考协程 `mapAsync(threadCount)`，目录多 next 并发 [我的项目源码][本地近似参考源码] |
| 校验 | `core/verify.py`（连通性、深度试搜/分类/正文、`PRUNE_MASS_FAIL_RATIO=0.5`、产物表 `*.good/error/deep.json`） | `model/CheckSourceShared.kt`、`help/source/SourceVerificationHelpShared.kt`、`CheckSourceService.kt` | 主项目 384 并发批量体检与产物分层更强；参考校验项配置化（搜索/发现/详情/分类/正文）可借鉴 [我的项目源码][本地近似参考源码] |
| 审校/交叉校验 | `core/review.py`（三阶过滤、`cross_scan`、`review_run`、分层错字词库）、`core/data/typo_*.json`、`tools/build_typo_pairs.py`、WinUI `ReviewPage.xaml` | 参考源码未见同等交叉校验/分层词库/审校页组合（粗略检索，未逐文件核对审校实现） | 主项目当前工作树 v1.46.0 新增能力，报告原未覆盖；精确阈值与词库读法见审计报告第 7 章 U01–U03 [我的项目源码] |
| 书源编辑 | `frontends/winui/.../SourcesPage.xaml` + `server.py`（导入/校验/登录抓取，无可视化规则编辑器） | `ui/book/source/edit/BookSourceEditViewModelShared.kt`、`BookSourceEditScreenModel.kt`、`modules/web/src/config/bookSourceEditConfig.ts`；legado-E `ui/book/source/edit/BookSourceEditActivity.kt`、`BookSourceEditViewModel.kt`、`modules/web/src/config/bookSourceEditConfig.ts` | 主项目以 WinUI 列表+校验为主；参考把编辑 VM 下沉 commonMain 并配 Web 配置；legado-E 已定向核实有字段级编辑（含 `subContent`、`concurrentRate`、`jsLib`、调试/登录/清 Cookie 等） [我的项目源码][本地近似参考源码][legado-E 公开信息] |
| 缓存/存储 | `legado/cookie_store.py`、`core/artifacts.py`、`core/config.py`；局部内存缓存（如 `review.py` 错字表） | `help/CacheManager.kt`、`SourceCacheProvider.kt`、`CommonLruCache.kt`、`data/AppDatabase.kt`（Room/KMP） | 主项目缺少统一书源/正文缓存层；参考有内存 LRU + Room/文件缓存抽象。**缺口**：可移植缓存键与淘汰策略 [我的项目源码][本地近似参考源码] |
| 多媒体/导出 | `legado/export.py`（TXT/EPUB）；无音频/视频/弹幕 | `model/audio/AudioPlayController.kt`、`AudioPlayManager.kt`、`LyricPublisher.kt`、`model/LrcParser.kt`、`VideoPlayViewModelShared.kt`；**无弹幕**；legado-E 已核实 `AudioPlay` 歌词与 `help/gsyVideo/`+`ui/video/` 弹幕播放链 | 主项目导出实用但无播放；fork 有歌词发布/解析与播放控制抽象、无弹幕；legado-E 弹幕链路与 `ContentRule.subContent` 已由 `8b87c5a` 定向核实 [我的项目源码][本地近似参考源码][legado-E 公开信息] |
| 构建分发 | PyInstaller EXE + WinUI 3 (.NET 8)；未签名，README 提示杀软误报 | fork：KMP + Gradle Kotlin DSL，`applicationId=shutiao.reader`，`-PcoexistBuild`；legado-E：Groovy Gradle，README 称 beta 覆盖原版/plus 共存；公开 `main` 的 `release.yml` 仅 `app/google`、`app/build.gradle` 仅 `app` flavor | 平台不同不能照搬；6.2 只移植包名/升级/签名思路。legado-E plus 发布分支/共存包尚未核实 [本地近似参考源码][legado-E 公开信息] |

## 4. 接口与数据模型设计

### 4.1 书源与规则数据模型及兼容策略

参考模型以 `BookSource.kt` 为准：`bookSourceUrl` 为主键，`bookSourceType` 取值 0 文本 / 1 音频 / 2 图片 / 3 文件 / 4 视频（legado-E 公开 `BookSourceType.kt` 未列出 RSS；fork 注释提到 5.rss，存在分支差异）；`respondTime` 默认 180000L；`enabledCookieJar` 字段默认 true 但 Room 列默认 0（代码注释已提示）；`concurrentRate`、`header`、`loginUrl/loginUi/loginCheckJs`、`coverDecodeJs`、`jsLib`、`enableDangerousApi`、`exploreUrl/exploreScreen/exploreStyle`、`weight`、`lastUpdateTime` 等均纳入实体 [本地近似参考源码]。

| 规则实体 | 参考源码字段（默认/别名为空即 null） | 我的项目现状 | 处理建议 |
|---|---|---|---|
| `SearchRule` / `ExploreRule` | `checkKeyWord`、`hasMoreRule`、`bookList`、`name`、`author`、`intro`、`kind`、`lastChapter`、`updateTime`、`bookUrl`、`coverUrl`、`wordCount` | 已消费 `bookList`、`name`、`author`、`kind`、`lastChapter`、`bookUrl` 等核心字段；`checkKeyWord`、`hasMoreRule`、`wordCount` 等为**缺失/不适用**（当前未解析） | 先补字段反序列化，不立即改变搜索逻辑；`hasMoreRule` 待分页实现时接入 |
| `BookInfoRule` | `init`、`name`、`author`、`intro`、`kind`、`lastChapter`、`updateTime`、`coverUrl`、`tocUrl`、`wordCount`、`canReName`、`downloadUrls` | 已消费详情与目录入口相关字段；`init`、`coverUrl`、`wordCount`、`canReName`、`downloadUrls` 等为**缺失/不适用** | 新增字段一律可空；`init` 在详情前执行作为 P1 扩展点 |
| `TocRule` | fork：`preUpdateJs`、`chapterList`、`chapterName`、`chapterUrl`、`isVolume`、`isVip`、`isPay`、`updateTime`、`nextTocUrl`；legado-E 公开文件为 `formatJs` 而非 `preUpdateJs` [legado-E 公开信息] | 已消费 `chapterList`、`chapterName`、`chapterUrl`、`nextTocUrl` 等；`preUpdateJs/formatJs`、`isVolume/isVip/isPay`、`updateTime` 为**缺失/不适用** | `preUpdateJs` 与 `formatJs` 分开存字段，避免把分支差异硬合并；`isVip/isPay` 仅作元数据不阻断下载 |
| `ContentRule` | `content`、`title`、`nextContentUrl`、`webJs`、`sourceRegex`、`replaceRegex`、`imageStyle`、`imageDecode`、`payAction`、`subContent`（`@SerialName("subContent") @JsonNames("lrcRule")`）、`musicCover`、`shouldOverrideUrlLoading` [本地近似参考源码] | 已消费 `content`、`title`、`nextContentUrl`、`replaceRegex` 等；`webJs`、`sourceRegex`、`subContent/lrcRule`、`musicCover`、`imageDecode`、`payAction` 等为**缺失/不适用** | `subContent` 读取时兼容旧名 `lrcRule`；缺失时按纯文本正文处理，不触发音频歌词链路 |
| `ReviewRule` | 存在 | 未作为规则实体解析，**缺失/不适用** | 保留透传；等章节审核能力立项再启用 |

**接口/字段设计与兼容策略**：在书源加载层增加 `SourceSchema` 归一化函数 `normalize_source(raw: dict) -> BookSourceModel`；所有新增字段反序列化默认值取 `None`、列表取空集合、布尔取旧行为等价默认（不得把“未配置 `enabledCookieJar`”误判为关闭）。旧书源 JSON 中不存在的字段不得报错；导入导出时**保留未知字段原样回传**，避免二次导入丢配置。验证用例：`tests/test_source_model_compat.py` ①加载无新字段的旧书源，搜索/目录/正文结果与改造前快照一致；②新字段为 `null`/空集合时与旧行为一致；③同时含 `subContent` 与 `lrcRule` 时优先 `subContent`；④导入→导出→再导入后未知字段不丢失 [我的项目源码][本地近似参考源码]。

### 4.2 规则解析与 JS 接口契约

**参考源码的接口轮廓** [本地近似参考源码]：`AnalyzeRuleCore`（889 行）以 `ruleData/source/preUpdateJs/chapter/nextChapterUrl/content/baseUrl/redirectUrl/isJSON/isRegex/variables` 为状态，延迟创建 `AnalyzeByXPath`/`AnalyzeByJSoup`/`AnalyzeByJSonPath`/`AnalyzeByRegex`，按 `Mode.Js/Json/XPath/Default` 分派；缓存 `stringRuleCache`/`regexCache`/`scriptCache`；规则切分由 `RuleAnalyzer.splitRule`/`chompBalanced` 手工平衡引号、括号。`AnalyzeUrlCore`（630 行）字段含 `rawUrl/baseUrl/source/ruleData/chapter/readTimeout/callTimeout/headerMapF/hasLoginHeader/selectedOptions/variables`，流程为 `initUrl() -> analyzeJs() -> replaceKeyPageJs(replaceDynamicOptions) -> analyzeUrl()`，`urlAfterJs` 后再发请求；请求头合并顺序为 URL 级不被 source 级覆盖，并按 `source.concurrentRate` 构造 `ConcurrentRateLimiter`。JS 侧 `JsEngine` 定义 `eval`、`bindings`、`getRuntimeScope`、`createStandaloneScope`、`compile`、`wrapJsForEval`、`evalInSubScope`、`injectBindings`、`isJsObject`、`asJsObject`、`runScriptWithContext` 等；`JsEngineType` 虽保留 `RHINO/QUICKJS`，当前**硬编码 QUICKJS**，Rhino 不进入产物；`@JsApi` + KSP `JsApiDispatcher` 生成编译期分派表，miss 时回落反射，Rhino 黑名单屏蔽 `Runtime/ProcessBuilder/File/ClassLoader/AppDatabase` 等，`enableDangerousApi` 可绕过。

**我的项目接口与实现** [我的项目源码]：`legado/rules.py` 提供纯 Python 规则子集（BeautifulSoup+lxml，`{{key}}/{{page}}`、`URL,{json}`、class/id/tag/text/xpath 简化、`@` 链、叶子 `text/textNodes/ownText/html/href/src`、`##regex##repl`、`||`/`&&`、JSONPath/CSS 子集、`@put/@get` 变量表跨线程共享、按 `src_id=(书源名, bookSourceUrl)` 分键并加锁，仅页面上下文 `_TL` 为线程本地）；`legado/jsengine.py` 用可选 mini-racer/V8，隔离池 32、单 isolate 服务 300 次回收、单次 5s/总 20s/最多 64 轮，`HAS_JS` 为假时规则得空。JS 调 `java.*` 时先查 `__memo`，未命中把新请求写入 `__pend` 并抛 `__JSBRIDGE_SUSPEND__`，Python 执行宿主操作回填 memo 后从函数作用域重跑，以保持 Rhino 的同步调用语义；已实现 `ajax/ajaxAll/connect/get/post/base64Encode/base64Decode/md5Encode/md5Encode16/urlEncode/urlDecode/utf8Decode/gbkDecode/gbkEncode/timeFormat/getString/log`（`connect` 在胶水层转调 `ajax`），`getVerification/startBrowser` 未支持且当前仅记录 debug 日志后返回空。

**建议的契约设计（P0/P1）**：保持 Python 侧现有入口，抽出清晰协议，避免规则逻辑继续堆入 `rules.py`：

```python
from dataclasses import dataclass, field

@dataclass
class RuleContext:
    source_key: tuple[str, str] = ("", "")   # src_id = (书源名, bookSourceUrl)，变量按此隔离
    base_url: str = ""                       # 当前规则基准 URL，对应 baseUrl
    redirect_url: str = ""                   # 重定向后的 URL
    content: str = ""                        # 当前待解析正文
    chapter: dict | None = None              # 当前章节 {index,title,url}；目录阶段为空
    next_chapter_url: str = ""               # nextChapterUrl，供跨章规则使用
    pre_update_js: str = ""                  # preUpdateJs，规则执行前脚本（默认不执行）
    page: int = 1                            # 分页变量 {{page}}
    is_json: bool = False                    # 当前内容是否为 JSON
    is_regex: bool = False                   # 当前规则是否按正则模式解析
    variables: dict[str, str] = field(default_factory=dict)  # @put/@get 变量表
    selected_options: dict[str, str] = field(default_factory=dict)  # URL option 选中项
    timeout_s: float = 12.0                  # 单次规则/请求超时上限（秒）
    stop: object | None = None               # stop 事件（.is_set() 可检查），限流等待可中断

class RuleEngine(Protocol):
    def analyze(self, rule: str, content: str, ctx: RuleContext) -> list[str] | str: ...
class JsBridge(Protocol):
    def call(self, api: str, args: list, ctx: RuleContext) -> object: ...
```

以上默认值用于兼容现有调用：不传 `chapter`/`next_chapter_url` 时按纯正文解析，不触发跨章规则；`variables` 以 `source_key` 为键加锁隔离，避免不同书源互相污染；`stop` 为空表示不可取消，接入线程池时应传入共享事件 [我的项目源码][本地近似参考源码]。

1. **先补 JS API 兼容层**：以 `JsExtensionsCommon.kt` 为清单，`get/post` 已实现且走限流，优先补 `head`（走限流）、`getCookie`、`htmlFormat`、`t2s/s2t` 并对 `getString` 等已有项做回归测试；`webView/startBrowser/getVerificationCode` 单列“不支持并返回显式错误”，不再静默归空 [本地近似参考源码][我的项目源码]。2. **补规则语义**：`@js:`/`<js>` 之外，把 `SourceDebug` 调试出口（规则原文、输入、结果、耗时）接到 `core/verify.py` 的深度校验产物，便于定位规则空转。3. **契约测试**：对每条 js API 建 jsdom 风格 fixture（输入规则+HTML+JS），断言 Python 结果与参考源码语义一致；对超时/挂起重跑/隔离池回收单独压测。

### 4.3 校验、书源编辑与多媒体接口

#### 校验与书源编辑

- **参考源码（fork）**：`CheckSourceShared.kt` 维护 `keyword/timeout/checkSearch/checkDiscovery/checkInfo/checkCategory/checkContent` 状态，提供 `putConfig()`、`summary/upSummary()`，校验过程走 `WebBook` 与可取消协程（`withTimeout`、`ensureActive`），异常含 `ContentEmptyException`/`TocEmptyException`；`SourceVerificationHelpShared.kt`（227 行）与 `CheckSourceService` 承担实际验证 [本地近似参考源码]。`BookSourceEditViewModelShared.kt`（266 行）把 `initData/save/pasteSource/importSource×2/clearCookie` 六个方法下沉到 commonMain，依赖 `AppDbProviders`、`SharedJsScope`、OkHttp 与剪贴板/Toast 抽象；`BookSourceEditScreenModel` 与 `modules/web/src/config/bookSourceEditConfig.ts` 提供编辑页模型/字段配置 [本地近似参考源码]。legado-E 公开路径另有 `ui/book/source/edit/BookSourceEditActivity.kt`、`BookSourceEditAdapter.kt`、`CheckSourceConfig.kt`，README 声称“更方便的书源编辑” [legado-E 公开信息]。
- **我的项目**：`core/verify.py` 已有连通性检查、深度试搜/分类/正文探测、`PRUNE_MASS_FAIL_RATIO=0.5` 剪枝、`write_error_table`/`_write_good_table` 与 `*.good/error/deep.json` 产物；README 记载 384 并发体检与“完整可用 > 可搜 > 搜索空转 > 试搜失败”的等级划分；但 `core/artifacts.py` 实际输出的等级为 `正文可用/目录失效/正文失效/可搜/搜索空转/试搜失败/无法试搜`，与 README 文案尚待统一。WinUI `SourcesPage.xaml` 只有校验/深度校验/清除结果/导入删除等列表操作，无规则级编辑器或逐项检查配置 [我的项目源码]。
- **建议接口与字段**：保留现有 `verify.py` 产物与等级，新增结构化报告对象 `SourceCheckReport(source_key, level, checks: dict[str, CheckItem], errors: list[CheckError], elapsed_ms)`，`CheckItem(name, ok, reason, elapsed_ms)`，默认 `checks={}`、`errors=[]`；`deep_stage` 输出中记录各阶段耗时；在书源管理服务添加 `validate_source(raw) -> list[Issue]`，在 WinUI 编辑页以“字段/规则/示例请求”三栏展示。`Issue` 定义如下：

```python
@dataclass
class Issue:
    field: str                         # 字段路径，如 ruleSearch.name
    kind: str                          # schema / syntax / empty / http / unsupported
    message: str = ""
    rule: str | None = None            # 规则原文
    location: str | None = None        # 行号、字符区间或 JSONPath 定位
    severity: str = "error"            # error / warning
```

校验伪代码：

```python
def verify_source(source, keyword, timeout, deep=False):
    report = SourceCheckReport(source_key(src_id(source)))
    report.checks["search"] = run_search_check(source, keyword, timeout)
    if deep and report.checks["search"].ok:
        report.checks["explore"] = run_explore_check(source, timeout)
        report.checks["content"] = run_content_check(source, timeout)
    report.level = grade(report.checks)  # 不改变旧产物等级口径
    write_legacy_tables(report)          # 兼容现有 *.good/error/deep.json
    return report
```

#### 音频歌词与视频弹幕

- **fork 音频（源码实证）**：`AudioPlayController/AudioPlayManager/AudioPlaySession` 管播放会话，`LyricPublisher` 暴露 `LyricSink.publish(line)/clear()`、`register/invalidate/attach(scope, positionMs)/detach`，合并 `durLrc/status/speed/enabled/seekEpoch`，按下一行时间 `delay((next-now)/speed)` 唤醒并**回读引擎当前位置**而非累积延迟；空行把显示清回章节标题。`LrcParser/Lrc`（`LrcLine(timeMs, text, words)`、`LrcWord(timeMs, charIndex)`）用二分 `indexAt(positionMs)`，UI 按帧求值与发布器按行唤醒共用同一纯函数。Android 实现有 `ExoPlayerAudioPlayController`/`AudioPlayService`/`MediaButtonReceiver`，桌面有 `DesktopAudioPlayController` 等 [本地近似参考源码]。
- **视频/弹幕（legado-E 已定向核实，fork 证据仍不对称）**：fork 有 `VideoPlayViewModelShared`、`VideoPlayerScreenContent`、`VideoGestureShared`、`VideoResolution` 与桌面 `MediampVideoPlayPlatformProvider`，但**全仓无弹幕代码**；legado-E 在 `8b87c5a` 的 `app/src/main/java/io/legado/app/help/gsyVideo/` 含 10 个文件（`BiliDanmukuParser.kt`、`DanmakuAdapter.kt`、`Exo2MediaPlayer.kt`、`ExoPlayerManager.kt`、`ExoVideoManager.kt`、`FloatingPlayer.kt`、`VideoPlayer.kt`、`ChoiceEpisodeDialog.kt`、`ChoiceSpeedDialog.kt`、`SwitchVideoAdapter.kt`），`ui/video/` 含 `VideoPlayerActivity.kt`、`VideoPlayerViewModel.kt`、`ChapterAdapter.kt`、`config/SettingsDialog.kt`。**已核实链路**：`ContentRule` 没有独立 `danmaku` 字段，弹幕由 `ruleContent.subContent` 取得；`model/webBook/BookContent.kt` 在 `book.isVideo` 时调用 `BookChapter.putDanmaku(subContent)`（音频为 `putLyric(subContent)`），存入章节变量 `danmaku`/`lyric`；`BookChapter.getDanmaku()` 读取 `variableMap["danmaku"]`，缺省回退 `RuleBigDataHelp.getDanmakuFile(bookUrl, url)`（`md5(bookUrl)/md5(chapterUrl)/md5("danmaku").txt`）；`model/VideoPlay.kt` 将 String 或 File 交给播放器，`VideoPlayer.kt::createParser` 以 `DanmakuLoaderFactory.TAG_BILI` 加载文件/URL/字符串并由 `BiliDanmukuParser` 解析（B 站 XML 弹幕），支持开关、倍速、seek、全屏同步与 `DanmakuAdapter` 富文本缓存；音频侧 `AudioPlay.kt` 读取 `chapter.getVariable("lyric")` [本地近似参考源码][legado-E 公开信息]。
- **我的项目建议（P2，先不做 UI）**：数据层先按 4.1 接收 `bookSourceType`、`subContent(lrcRule)`、`musicCover`；定义最小契约 `LyricTrack(lines: list[LrcLine], raw: str | None)`、`LyricSink(Protocol): publish(line); clear()`，无歌词时 `LyricTrack.lines=[]` 且 `hasTimeline=False`；音频播放器可后接系统播放能力。视频/弹幕已取得 legado-E `subContent` → 章节变量 `danmaku` → B 站 XML 解析器的定向核实证据，后续按此定接口草案；实现前仍需用户排期，不把 fork 推测冒充其实现 [我的项目源码][本地近似参考源码][legado-E 公开信息]。

## 5. 数据流与并发模型

### 5.1 数据流

```mermaid
flowchart LR
  subgraph MY["我的项目（线程池）"]
    A1["server.py 命令"] --> A2["engine.search_sources（默认 24 / 运行时 384）"] --> A3["rules.py 解析 + 清洗/模糊/评分"] --> A4["core/search.py 增量排序"]
    A4 --> A5["fetch_book_info → fetch_toc 400 页"] --> A6["load_book（默认 8 / 运行时 10）/ 总尝试 3 次 / stop"] --> A7["export TXT/EPUB"]
    A8["BookHostGate 同站 2 本 + throttle 按 host"] -.-> A6
  end
  subgraph REF["参考源码 fork（协程）"]
    B1["SearchModel mapAsync"] --> B2["BookList 解析"] --> B3["BookChapterList 多 nextToc 并发/去重"] --> B4["BookContent 多页/替换"] --> B5["WebBook 后续流程"]
    B2 -.->|"SourceDebugLoggers 调试回放"| B4
  end
```

**我的项目主链路** [我的项目源码]：`server.py` 下发搜索/下载命令 → `legado/engine.py::search_sources` 用 `ThreadPoolExecutor`（函数默认 24；`core/search.py::search_run` 未指定时取 `core/config.py::SEARCH_WORKERS=384`）并发调源，逐源请求 `searchUrl` 后由 `legado/rules.py` 解析 `bookList`，再经 `clean_name/author/kind/last_chapter` 清洗；`core/search.py` 用 `relevant`/`score_hit` 做相关性打分，调用 `legado/engine.py::make_key_variants` 生成模糊变体、从 `legado/normalize.py` 导入 `merge_hits/dedupe_hits` 合并去重，`search_run` 增量 emit 结果并按最终分数排序。选定书籍后 `fetch_book_info` → `fetch_toc`（最多 400 页，`seen_pages` 防翻页环）→ `load_book` 章节并发（函数默认 8，下载链路按 `core/config.py::DOWNLOAD_WORKERS=10` 运行；单章总尝试 3 次 = 首次 + 2 次重试、间隔 1s，空正文也计失败，暂停 gate，`stop` 返回已抓部分）；单章正文 `_fetch_chapter` 最多 20 页，最后执行 `replaceRegex`。下载阶段 `core/download.py` 的 `BookHostGate` 限制同站点同时最多 2 本（可调），`try_one/_try_one_locked/download_run` 支持“万里挑一/全部下载”模式，`legado/export.py` 导出 TXT/EPUB。请求头优先级为“书源 `header` < 内嵌请求头 < 用户登录头（Cookie 覆盖）”，`_clamp_timeout` 将 `respondTime` 夹取到 4–12 秒 [我的项目源码]。

**参考源码主链路** [本地近似参考源码]：`SearchModel` 对每个源并发执行（`mapAsync(AppConfigProviders.get().threadCount)`、`SearchBookFilter`、`withTimeout`）→ `BookList` 解析 → `BookChapterList.analyzeChapterList` 先经 `parseRulePrefix(tocRule.chapterList)` 得列表规则与 `reverse`，`nextUrlList` 去重，多个下一页并发 `mapAsync`；章节字段 `title/url/tag/isVolume/isVip/isPay`，`url` 为空回退 `baseUrl`；`updateBook` 按 `url` `distinctBy` 去重、重排 `index`，并处理 `reverseToc/durChapterTitle/totalChapterNum/latestChapterTitle`；`BookContent` 支持 `nextContentUrl`、多页并发 `mapAsync`、`replaceRegex`，各阶段通过 `SourceDebugLoggers.impl?.log(... state=30)` 记录，可在源码调试中回放。对比看，我的项目在命中清洗/模糊合并/搜索增量输出/模糊排序与下载门闸上做得更细，参考项目在多 `nextTocUrl` 并发、源码调试回放与统一 `WebBook` 分层上更规范。

**缓存键与复用点**：参考源码 `CacheManager` 以内存 `CommonLruCache<String, Any>`（50MB）承载变量，`queryTTFMap` 容量 4，持久 KV 走 `cacheDao`、二进制走 `FileCacheProviders`（app 端 `ACacheFileCacheProvider`），另有 `SourceCacheProvider`/`ExploreKindsCacheProvider`/`ACacheBase`；`clearSourceVariables` 可清理内存源变量 [本地近似参考源码]。我的项目目前只有局部内存缓存（如 `review.py` 错字表/`textnorm.py` 字符归一化缓存）与 Cookie 持久化，**缺少统一缓存层** [我的项目源码]。建议：统一缓存键 `(source_key, stage, url_or_rule_hash)`，其中 `source_key=(bookSourceName, bookSourceUrl)`；内存放源变量、分类探测与规则编译结果，磁盘只放可重建数据（正文/目录/封面），TTL 与容量上限可配，并在校验/清缓存时按 source 清理。参考源码调试日志可作为后续“校验产物带规则追踪”的蓝本。

### 5.2 并发、线程边界与限流点

| 层面 | 我的项目（线程模型） | 参考源码（协程模型） | 边界与风险 |
|---|---|---|---|
| 搜索 | `search_sources` 函数默认 24；`core/config.py` 定义运行时 `SEARCH_WORKERS=384`（`core/search.py`/`server.py` 落入该配置；全量 3393 源实测并发 384 是稳定性拐点，瓶颈是“最慢单源 12s 超时尾巴”） | `SearchModel` 用协程 `mapAsync(threadCount)` + `withTimeout` | 主项目单源超时被夹到 4–12s，尾部源拖长整批；参考更易结构化取消 [我的项目源码][本地近似参考源码] |
| 正文/章节 | `load_book` 函数默认 workers=8，下载链路运行时 `DOWNLOAD_WORKERS=10`；单章总尝试 3 次（首次 + 2 次重试）/间隔 1s；`stop` 事件返回部分结果；`_DEEP` 深度校验状态表 | `BookContent`/`BookChapterList` 用 `mapAsync(threadCount)`，管多 nextToc 并发；`JsScope.ensureActive/checkRecursive` 限制递归 | 主项目取消是协作式 Event，需确保请求/限流等待都可中断 [我的项目源码][本地近似参考源码] |
| JS | V8 隔离池 32（`BoundedSemaphore` + `LifoQueue`），isolate 服务 300 次回收；单次 5s/总 20s/最大 64 轮；`@put/@get` 变量表跨线程共享、按 `src_id` 分键并加锁，仅 `_TL` 页面上下文线程本地 | `JsEngine` 硬编码 QuickJS；`JsScope` 含 `allowScriptRun/recursiveCount/ensureActive/checkRecursive`；QuickJS 引擎按调用创建/复用 scope；Rhino 黑名单仅作备用 | 主项目挂起-重跑会放大 JS 重跑次数，需限 `MAX_ROUNDS` 与宿主调用超时；参考 QuickJS 更轻，但 KSP 分派需维护注解处理器 [我的项目源码][本地近似参考源码] |
| HTTP/会话 | `fetcher.py` 会话 LRU 上限 512（`OrderedDict`+锁），curl_cffi `chrome124`；`cookie_store.py` 内存表 + `cookies.db` 后台 flush | `OkHttpClientProvider`/`CookieStoreProviderShared` 统一连接池/CookieJar 抽象 | 主项目会话缓存大且每条目独立 Cookie；需注意线程安全与清理策略 [我的项目源码][本地近似参考源码] |
| 限流 | `throttle.py` 按 **host** 串行与冷却：429 恒限流，403 需该域近期成功才视为限流，503 仅带 `Retry-After`；`auto` 档冷却 30s、上限 120s、`THROTTLE_RETRIES=3`；`BookHostGate` 同站同时最多 2 本；`core/sitespeed.py` 将域名级 `policy`+可选 `workers` 持久化到 `site_speed.json`（启动应用到 `throttle`） | `ConcurrentRateLimiter(source)` 按 **source.concurrentRate** 限流：无 `/` 时按毫秒间隔，有 `/` 时按“次数/毫秒”窗口；per-source `ConcurrentRecord`；`get/head/post` 内置 `withLimitBlocking` | **两侧限流维度不同**：主项目缺源级并发率；参考缺全局按 host 自适应冷却与持久化域名速度表 [我的项目源码][本地近似参考源码] |

**建议合并限流点（P0）**：在 `legado/throttle.py` 或新 `legado/rate_limit.py` 增加源级限流器，保留 host 级为最终保护；书源解析出 `concurrentRate` 后传入 `fetch`，先过源级窗口再过 host 级，不要在持 host 锁时睡眠。伪代码：

```python
def parse_concurrent_rate(text: str | None):
    if not text: return None
    if "/" in text:
        count, window_ms = text.split("/", 1)
        return ("window", int(count), int(window_ms))
    return ("interval", int(text))

def fetch_with_limits(source, host, request):
    gate_source(source)          # 按 source_key 串行/窗口等待，可被 stop 中断
    throttle.acquire(host)       # 现有按 host 自适应限流
    try: return raw_fetch(request)
    finally: throttle.release(host)
```

测试：①`"500"` 表示间隔 500ms，`"5/1000"` 表示 1s 内最多 5 次，非法值忽略并记日志；②多线程同源并发不超窗口、不同源互不排队；③host 冷却期间 stop 能及时退出，不把线程池拖满；④限流等待不计入 JS 执行超时。来源：字段语义来自 `ConcurrentRateLimiter.kt` [本地近似参考源码]，现有 host 限流实现来自 `throttle.py` [我的项目源码]。

## 6. 改造任务拆解表

### 6.1 改造任务拆解表（P0/P1）

| 编号 | 优先级 | 复杂度 | 任务 | 涉及模块/接口/字段 | 验收标准 | 测试用例 |
|---|---|---|---|---|---|---|
| T1 | P0 | M | 书源数据模型补齐与兼容归一化 | 新增 `legado/source_model.py`（或并入现有加载层）；`BookSource`/规则字段默认 `None`/空集合；`subContent` 兼容 `lrcRule`；未知字段保留 | 旧书源样本搜索/目录/正文结果与改造前一致；缺字段不报错；新字段默认值符合 4.1 [我的项目源码][本地近似参考源码] | `tests/test_source_model_compat.py` 覆盖 4.1 四类用例：旧源快照、空默认值、`subContent`/`lrcRule` 优先级、导入导出往返 |
| T2 | P0 | M | 接入书源级 `concurrentRate` 第二层限流 | `legado/fetcher.py`、`legado/throttle.py`（或新 `legado/rate_limit.py`）；`parse_concurrent_rate()`；`source_key=(bookSourceName, bookSourceUrl)` | 源级限流生效且 stop 可中断等待，不同源不互相阻塞；先源级后 host 级 [本地近似参考源码][我的项目源码] | 单测 `"500"`/`"5/1000"`/非法值；多线程同源窗口不超限、不同源不互斥；host 冷却期间 stop 及时退出；限流等待不计入 JS 超时；并发压测 |
| T3 | P0 | M | JS API 补齐与显式错误 | `legado/jsengine.py`、`legado/rules.py`；`get/post` 已实现（走限流），优先补 `head`（走限流）、`getCookie`、`htmlFormat`、`t2s/s2t`；`getVerification/startBrowser/webView` 返回显式未支持标记并记录 | 高频 JS API 可用；超时/挂起重跑不泄漏 isolate；未支持调用不再静默归空 [我的项目源码][本地近似参考源码] | 每条 API 的 fixture 回归；超时/64 轮上限/池回收压测；未支持 API 返回显式标记用例 |
| T4 | P0 | L | 规则语义回归基准 | `legado/rules.py`、`tests/`；以 `AnalyzeRuleCore`/`RuleAnalyzer` 为基准补平衡组、`@` 链、JSONPath/CSS、替换链、`\|\|`/`&&` 用例；补 `sourceRegex`/`webJs` 接入点评估 | 新增规则 fixture 集全绿；旧 `tests/` 28 个 `.py` 测试文件回归通过（递归全部 69 个文件含 41 个 `__pycache__/*.pyc`）；无法支持的语法产出明确诊断 [我的项目源码][本地近似参考源码] | 平衡组/`@` 链/JSONPath/CSS/替换链/`\|\|`/`&&` 规则 fixture；`pytest tests/` 全量回归；不支持语法诊断断言 |
| T5 | P1 | S | 校验报告结构化（保持旧产物） | `core/verify.py`：`SourceCheckReport/CheckItem/CheckError`、阶段耗时；`write_legacy_tables` 兼容 `*.good/error/deep.json` | 现有校验命令行为不变；新报告字段完整；`PRUNE_MASS_FAIL_RATIO=0.5` 与等级口径不变；WinUI 可展示阶段明细 [我的项目源码] | `SourceCheckReport`/`CheckItem`/`CheckError` 单测；旧产物兼容快照；`core/verify.py` 等级/剪枝回归 |
| T6 | P1 | M | 统一缓存层与清理入口 | 新增 `core/source_cache.py`（如需要）：键 `(source_key, stage, url_or_rule_hash)`，内存 LRU + 可重建磁盘缓存，TTL/容量可配 | 缓存命中不改变结果；按源/全局清理生效；并发读写无竞态 [本地近似参考源码][我的项目源码] | 键含 `source_key/stage/hash` 单测；按源失效与 TTL/容量淘汰；并发读写压测；与 `core/verify.py`、`legado/fetcher.py` 集成测试 |
| T7 | P1 | M | 书源编辑校验闭环（轻量） | `server.py` 新增书源校验命令；`frontends/winui/SourcesPage` 加字段级校验/单源试搜/出错阶段；复用 `validate_source(raw)`（4.3） | 不破坏现有导入/校验/登录流程；“编辑→校验→定位字段→保存”闭环可用；无规则字符串注入到 UI 执行 [我的项目源码] | `server.py` 校验命令单测；WinUI 手动 E2E（编辑→校验→保存）；`validate_source` 返回 `Issue` 的字段/规则定位断言 |

实施顺序：T1→T2→T3/T4（可与 T2 并行）→T5/T6→T7；每项独立提交前须通过对应单测与核心回归，不改变参考源码或 `_ref/`。

### 6.2 改造任务拆解表（P2）与构建分发

| 编号 | 优先级 | 复杂度 | 任务 | 模块/接口 | 验收标准 | 测试用例 |
|---|---|---|---|---|---|---|
| T8 | P2 | M | 音频歌词数据层与播放器接口 | 数据层接 4.1 `bookSourceType/subContent/musicCover`；实现 `LyricTrack`/`LyricSink`/`Lrc`（`indexAt` 纯函数）；优先保证无歌词/无时间轴降级 | 歌词解析为纯函数；无歌词/无时间轴可降级；不改变现有文本下载 [本地近似参考源码] | LRC 解析 fixture（逐行/逐字/无时间轴）；空行恢复章节标题；seek/倍速位置不漂移；无歌词降级单测 |
| T9 | P2 | L | 视频与弹幕能力（已取得核实证据，待排期） | 已定向核实：`ruleContent.subContent` → `BookChapter.putDanmaku` → 章节变量 `danmaku`/文件 → `VideoPlay.getDanmaku` → `BiliDanmukuParser`（详见 4.3）；抽象 `VideoPlaybackProvider`；弹幕解析/渲染独立适配层 | 按已核实链路定接口草案，不写死未确认的扩展字段；POC 用公开样例验证；不把 fork 无弹幕结论套到 legado-E [legado-E 公开信息] | 接口评审与证据清单通过；补 B 站 XML 弹幕解析 fixture 与播放 POC（实现前需用户排期） |
| T10 | P2 | M | 可视化书源编辑器增强 | WinUI 编辑页 + `server.py` 校验/试搜命令；参考 `BookSourceEditViewModelShared` 的 init/save/paste/import/clearCookie 分层与 `bookSourceEditConfig` 字段配置 | 新建/粘贴/导入/保存/清 Cookie 流程回归；字段校验定位到具体规则；不替代已有批量校验 [我的项目源码][本地近似参考源码] | 编辑流程单测（对应 VM 六方法）；WinUI 手动 E2E；`Issue` 字段/规则定位用例 |

**构建与分发对标**：

| 主题 | 我的项目 | 参考源码 / legado-E | 证据类型 | 建议 |
|---|---|---|---|---|
| 技术栈与产物 | WinUI 3（.NET 8）+ Python 后端（README 标注 Python 3.12；当前本机测试环境为 Python 3.14.7，3.12.12 环境未安装依赖、未复测），PyInstaller 安装包 EXE；未签名，README 提示杀软可能误报 | fork：KMP 多模块 + Compose，Gradle Kotlin DSL；legado-E：传统 Android `app` + Groovy Gradle | 主项目/本地源码实证；legado-E 公开信息 | 不移植 Android Gradle 机制；Windows 侧保留 EXE 安装器；先确认目标 Python 版本并复测 |
| 版本与数据目录 | 打包形态数据默认 `%LOCALAPPDATA%\BookSourceAggregator`（`core/config.py`，可被 `BOOKDL_DATA_DIR` 覆盖），开发态 `_data` | fork：`versionCode=10000+gitCommits`、`versionName="3.${releaseTime()}"`；legado-E `release.yml` 版本 `3.%y.%m%d%H`，签名依赖 `RELEASE_KEY_STORE` 等 secret，矩阵仅 `app/google`、`workflow_dispatch` 触发且 `prepare` 条件为 `refs/heads/master` | 本地源码实证；legado-E 公开信息 | 增加数据 schema 版本与升级迁移前备份；升级不得清空 `_data`；安装器展示版本/回滚说明 |
| 覆盖/共存包名 | 无 Android 包名；Windows 由安装器/可执行文件管理，当前未见多通道包名设计 | fork：`applicationId="shutiao.reader"`，`-PcoexistBuild=true` 时 release 后缀 `.releaseA`、APK 文件名同源后缀；debug 用 `.debug`；签名配置读取 `RELEASE_STORE_FILE/...`（V2/V3/V4）[本地近似参考源码]。legado-E README 称测试版(beta)与原版同包名可覆盖更新，正式版(plus)为共存包名、安装后是独立软件 [legado-E 公开信息]；公开 `main` 的 `app/build.gradle` 仅 `applicationId "io.legado.app"` + release 后缀 `.release` + 单一 `app` flavor，`release.yml` 也仅 `app/google`，未见 plus flavor/包名配置，需查其发布分支或 Gitee [需进一步核实] | 分列：代码实证 / 公开声明 | Windows 不照搬包名；若要测试通道，用**独立安装目录/数据目录/显示名**并明确升级与回退，不覆盖用户稳定数据；发布前补代码签名 |
| 旁注 | 工作区另有独立仓库 `../bookdl-android`（Compose + Chaquopy，`com.waku.bookdl`），不是主项目，不能把其 Gradle 结果当作本项目构建现状 | — | 本地源码实证 | 未来 Android 版如需 beta/plus，可参考 fork 的 suffix/signing 做法，不在本轮实施 |

## 7. 风险与技术债清单

| # | 风险 / 技术债 | 触发条件 | 证据类型 | 影响 | 缓解方案 | 需核实 | 优先级 |
|---|---|---|---|---|---|---|---|
| R1 | 本地参考源码是 `huajideshutiao/legado` 近似分支，不是 legado-E 精确副本；legado-E 已对 `8b87c5a` 定向核实弹幕/歌词/书源编辑主链，但未 clone 全仓 | 把 fork 结论直接用于 legado-E 决策，或把定向核实的弹幕主链外推为全部实现细节时 | 本地源码实证 + 公开信息 + 需核实 | 可能把 fork 做法误当 legado-E 事实，或遗漏未读取分支的差异，导致方案返工 | 报告与任务中严格分列证据类型；已核实项引用具体路径与提交；plus 发布分支与未读取实现继续标注需核实；不猜字段名 | legado-E 未读取的全仓实现、plus 共存包配置/发布分支（弹幕主链已核实） | 高 |
| R2 | 规则/JS 语义覆盖不完整：主项目为 Python 子集，参考为 `AnalyzeRuleCore` + QuickJS + `JsExtensionsCommon` 全量 API | 遇到使用高级 Legado 规则/未实现 JS API 的书源，或运行环境缺 `mini-racer` 导致 `HAS_JS=False` 时 | 我的项目源码 + 本地源码实证 | 复杂书源搜索结果空转、正文解析失败；用户误以为“源失效” | 按 T3/T4 先补规则 fixture 与高频 JS API；不支持的语法显式报错/落调试诊断，不静默归空 | 需统计实际缺失的语法/API 清单（T4 fixture 差异） | 高 |
| R3 | 双层限流接入顺序不当会互相阻塞/死锁或让线程池被睡眠占满 | 同源并发超过 `concurrentRate` 窗口；源级等待与 host 冷却嵌套；在持有 host 锁时 sleep；stop 未唤醒等待中的线程 | 我的项目源码 + 本地源码实证 | 搜索/下载吞吐下降甚至任务卡死 | 先源级后 host 级；等待过程可被 stop 中断；不在持锁期间 sleep；T2 并发单测+压测 | 死锁/占满线程池的具体组合需在 T2 压测中验证 | 高 |
| R4 | JS 挂起-重跑桥有副作用与轮次成本：每轮最多 64 次、重跑依赖函数作用域 | 单脚本多次调用 `java.*` 接近/超过 `MAX_ROUNDS=64`；宿主 API 有非幂等副作用；memo 键碰撞或函数作用域处理错误 | 我的项目源码 | 多次宿主调用慢；可能重复请求或得到不一致结果 | 明确允许调用的 API、限制 MAX_ROUNDS、宿主调用结果按调用序号 memo；对网络类 API 压测；超时返回可诊断错误 | 重复副作用场景与 64 轮上限的实际影响需压测确认 | 中 |
| R5 | 主项目缺统一缓存层，现仅局部内存缓存；引入缓存后存在脏读/跨源串数据风险 | 缓存键未包含 `source_key`/规则哈希；书源修改后未按源失效；TTL 未到；多线程同时读写缓存 | 我的项目源码 + 本地源码实证 | 书源修改后读取旧结果，或不同源共享错误变量 | 缓存键必须含 `source_key` 与规则/URL 哈希；源保存/校验时按源失效；可重建数据才落盘，加容量/TTL | 缓存一致性与淘汰策略需 T6 压测验证 | 中 |
| R6 | 书源模型扩展若用强制字段或默认值不当，破坏旧书源导入/运行 | 旧书源 JSON 缺新字段、含未知字段，或未显式配置 `enabledCookieJar`，而新代码使用非兼容默认值时 | 我的项目源码 + 本地源码实证 | 旧 JSON 加载失败，或“未配置 CookieJar”被误判为关闭 | 所有新字段可空/旧行为等价默认；未知字段保留回传；T1 快照与导入导出往返测试 | 旧书源样本覆盖率需用全量书源验证 | 高 |
| R7 | 多媒体（歌词/视频/弹幕）范围大、平台差异明显；主项目无播放基础设施 | 在规则/限流/模型稳定前投入播放器 UI，或把已核实的弹幕主链当成全部书源样例已验证时 | 我的项目源码 + 本地源码实证 + 公开信息 | 过早投入 UI 导致主线（规则/稳定性）被拖延 | 先做 T8 数据层/纯函数歌词解析；T9 已取得 `subContent`→章节变量 `danmaku`→`BiliDanmukuParser` 核实证据，实现前仍需用户排期与样例验证；播放器放独立模块，不侵入下载链路 | legado-E 弹幕主链已核实；真实书源样例覆盖率与扩展字段未核实 | 中 |
| R8 | 构建分发缺少签名与升级迁移保障；未签名 EXE 易被误报；legado-E beta/plus 是 README 声明而公开 main 未见相关配置/工作流证据 | 安装包未签名被执行 SmartScreen/杀软拦截；升级涉及数据 schema 变更且无迁移；测试通道与稳定通道共用数据目录时 | 我的项目源码 + 公开信息 + 需核实 | 用户安装受阻；升级丢数据；把公开声明当实现会误判 | 增加数据 schema 版本/升级前备份；规划代码签名；测试通道用独立目录/数据，不覆盖稳定版；需要时再核实 legado-E 发布分支 | Windows 代码签名证书策略、legado-E plus 实际发布分支实现 | 中 |
| R9 | 当前工作树含未提交 v1.46.0 改动（`core/review.py` 审校/三阶过滤、`core/data/typo_*.json`、Review 页面与测试等）；本次全套测试仅在 Python 3.14.7 跑通，而 README 标注 Python 3.12 | 把工作树快照当成已提交基线发布/回退，覆盖审校改动；或在未装依赖的 3.12 环境直接构建/测试 | 我的项目源码 + git 状态 + 本次测试记录 | 审校与词库能力尚未进入版本历史，基线随工作树漂移；目标 Python 版本不一致可能导致打包/运行差异 | 将验证通过的改动提交为明确回滚点（由用户决定）；不 stash/覆盖用户改动；确认目标 Python 版本并在该环境复跑 `pytest` | Python 3.12 兼容性、未提交改动归属与提交计划 | 高 |

补充技术债：① `legado/rules.py` 体量已超 1407 行，继续堆叠功能前应先按 T4 抽离契约与测试；② `legado/jsengine.py` 依赖可选 `mini-racer`/`py_mini_racer`，缺失时静默降级为 None，需在启动/校验时显式提示（本次测试环境已装 `py_mini_racer`，`HAS_JS=True`）；③ legado-fork 单提交浅克隆无法给出上游演进谱系，后续如需追踪需单独获取完整历史（由用户决定）；④ 当前 v1.46.0 审校与分层词库改动未提交，`core/review.py` 相对 HEAD 约 +936 行，提交前需补归属/文档与最终回归确认 [我的项目源码][本地源码实证]。

## 8. 附录

### 8.1 证据文件与 SHA256（前 16 位）

采集时实际读取并计算哈希的核心文件：

| 文件 | SHA256 前 16 位 |
|---|---|
| `legado/engine.py` | `09a99954a6a01a7d` |
| `legado/rules.py` | `a35861dae62c91f3` |
| `legado/jsengine.py` | `92f8806616f1d9b1` |
| `legado/fetcher.py` | `216709d4a3c66166` |
| `legado/throttle.py` | `db1cbd919e1f74c8` |
| `core/config.py` | `5d4ede1caade63c8` |
| `server.py` | `502cfa1e09e897ae` |
| `_ref/legado-fork/.../AnalyzeRuleCore.kt` | `d4b05dd55a6bd726` |
| `_ref/legado-fork/.../JsEngine.kt` | `919328963255d6a8` |
| `_ref/legado-fork/.../JsExtensionsCommon.kt` | `5df454ac48fb98dd` |
| `_ref/legado-fork/.../LyricPublisher.kt` | `6289102ae52516a9` |
| `_ref/legado-fork/.../LrcParser.kt` | `313902e8b17ec76d` |
| `_ref/legado-fork/.../BookChapterList.kt` | `cbf8d7c2bff94a2a` |
| `_ref/legado-fork/app/build.gradle.kts` | `0d87eb35ca2ffdde` |

说明：上表仅列采集时计算过哈希的文件；报告正文还引用了 `BookContent.kt`、`SearchModel.kt`、`CheckSourceShared.kt`、`CacheManager.kt`、`BookSource.kt` 等已读取文件，但未逐一计算哈希。legado-E 文件均为在线读取、未落盘，未计算本地哈希；若无法访问或后续需复核，标为“需核实（文件未读取）”，不填写占位哈希 [本地源码实证][legado-E 公开信息]。

### 8.2 GitHub API 元数据

- `Luoyacheng/legado-E`：`main` @ `8b87c5aba4df91c39a3a0939a68a1180b9f2ee1c`（2026-08-01T05:07:58Z，提交信息“优化工作流文件”）；description “阅读Sigma是legado的继承，保持开源免费，延续开源精神。”；递归 tree 2236 项；README 声明 beta 与原版同包名可覆盖更新、plus 为共存包名 [legado-E 公开信息]。
- `huajideshutiao/legado`：fork=`true`，`master`，本地 commit `f49687dda3bd039d28d7b9c0698b57f8b7015b41`（2026-09-12）；`gedoor/legado` 为 `_ref/legado-upstream` 记录的 `main` @ `9bb0569269ed557753fc3866250970de6d454fcf`（2026-05-27，仅 2 文件）[本地源码实证]。

### 8.3 术语

- **书源 / BookSource**：描述站点 URL、搜索/详情/目录/正文规则及登录、限流等配置的实体。
- **规则实体**：`SearchRule`、`ExploreRule`、`BookInfoRule`、`TocRule`、`ContentRule` 等；`subContent` 与旧名 `lrcRule` 指音频歌词附加内容规则。
- **挂起-重跑（suspend-and-rerun）**：主项目 JS 桥在 V8 中让同步 `java.*` 调用暂停并抛出信号，Python 执行宿主操作并回填 memo 后重跑脚本的方案。
- **`@JsApi`**：参考 fork 用 KSP 生成编译期 JS 分派表的注解。
- **`coexistBuild`**：fork 的 Gradle 属性开关，控制共存包 `applicationIdSuffix` 与 APK 文件名后缀；与 legado-E README 所称 plus 共存包不是同一份代码证据。

### 8.4 仍需用户补充的信息清单

1. 确认输出路径 `docs/legado-E-technical-benchmark.md` 与占位符默认值（项目路径、搜索范围、技术问题表述）是否符合原意。
2. 精确对标范围：是否仍需获取 legado-E 的发布分支/完整仓库或 Gitee 发布物，以核实 README 所称 beta/plus 共存包与公开 `main` 的 `release.yml`（仅 `app/google`）、`app/build.gradle`（仅 `app` flavor）之间的差异；本轮已按授权定向读取 `8b87c5a` 的弹幕/歌词/书源编辑/发布工作流文件，未 clone 全仓。
3. 改造优先级：先做 T1–T4（规则/JS/限流/模型兼容），还是优先 T5/T7（校验/编辑）或 T8/T9（歌词/视频弹幕）；T1–T10 尚未开始实施。
4. 发布与签名约束：Windows EXE/安装器是否有代码签名证书、是否要测试通道与稳定通道分离（对应 legado-E 的 beta/plus 思路）。
5. Python 版本基线：README 徽章标注 3.12；本次测试在 3.14.7 跑通（`py_mini_racer` 已安装，`HAS_JS=True`），uv 的 3.12.12 未安装 pytest/curl_cffi/lxml/py_mini_racer 未复测；需确认目标运行时版本及是否要求在 3.12 复跑全套。
6. 未提交改动归属：当前工作树含 v1.46.0 审校/三阶过滤/分层错字词库/Review 页面/测试等未提交改动（`core/review.py` 相对 HEAD 约 +936 行），是否需要先提交为明确回滚点再进入 T1–T10，或继续保留在未提交工作树。
7. 仍需补充的真实书源样例：已核实 legado-E 弹幕由 `ruleContent.subContent` 生成章节变量 `danmaku` 并交 B 站 XML 解析器播放，但未抽检真实视频书源 `subContent` 写法与异常降级覆盖。

报告结束。本次未下载参考源码、未修改 `_ref`、未提交或推送。
