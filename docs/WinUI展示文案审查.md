# 书源聚合下载器 · WinUI 展示文案审查

按当前工作区源码评审主窗口、九个导航页面、设置子页、导引、弹窗、读屏名称及运行时提示。合计 **785 组**，其中建议直接改 10 组，改名前需确认 18 组，事实待核实 8 组，明确保留 749 组。

路径相对 `frontends/winui/src/NovelDownloader/`。行号以审查时的工作树为准。未发现集中式多语言资源键。候选第一项“保留原名”指完整沿用当前列。建议改名列为“否”时，即便风险高也保留。风险针对换词产生的影响。

相同来源和职责的展示点合列。斜线分隔不同状态或可见名称与读屏名称。动态内容以代码模板或片段显示，候选中的花括号代指现有数据。日志前缀、协议、路径和动态值以原始代码为准，候选仅用于评审。操作名只在错误条出现时按对应动作阅读。

这是源码静态审查。未启动桌面程序，未验证实际读屏、安装包初始状态及后端按环境返回的内容。书名、网站、正文、用户输入、系统提供的菜单、后端透传文案只审查前端定义的标签与模板。排除构建输出、搜索用 Tag、协议比较、仅写磁盘的诊断及开发注释。

**快速定位**　[建议直接改](#low)　[需确认](#ask)　[明确保留](#keep)　[执行范围](#files)

优先处理会误导用户操作的句子。例如下载列表双击只能打开，选择校验方式时可选的是「多源交叉」。每个候选都只是评审用语，执行清单只收录低风险建议。

高风险项还包括建议保留的导航、登录凭据、删除确认、读屏名称、外部协议和测试关联项。可在逐项表搜索“高·需确认”。需要决策的项目集中在第二份清单。

清单中的 W 编号只供对照，不加入产品。没有新增或调整任何字符串资源键。全文依据当前工作树，不以 README 的旧表述推断界面。

## 逐项审查

### 主窗口（10）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W001 主窗口 · Title | 书源聚合下载器 | 标识应用 | ① 保留原名　② 书源聚合下载器桌面版　③ 书源聚合下载器（Windows） | 保留原名 | 否 | 已能标识应用，用词与相邻操作一致。 | MainWindow.xaml:10 Title，MainWindow.xaml:107 Text | 高·需确认·产品名 |
| W002 主窗口 · Content | 搜索 | 打开书籍搜索 | ① 保留原名　② 搜书　③ 搜索书籍 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml:36 Content，MainWindow.xaml:36 AutomationProperties.Name，Views/MainPage.xaml:28 Text | 高·需确认·导航 |
| W003 主窗口 · Content | 书源 | 打开书源清单 | ① 保留原名　② 书源文件　③ 我的书源 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml:41 Content，MainWindow.xaml:41 AutomationProperties.Name | 高·需确认·导航 |
| W004 主窗口 · Content | 下载 | 查看已下载和修复的书 | ① 保留原名　② 下载记录　③ 已下载与修复版 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml:46 Content，MainWindow.xaml:46 AutomationProperties.Name，Views/DownloadsPage.xaml:32 Text | 高·需确认·导航 |
| W005 主窗口 · Content | 登录头 | 编辑书源登录请求头 | ① 保留原名　② 书源登录　③ 登录请求头 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml:51 Content，MainWindow.xaml:51 AutomationProperties.Name，Views/AuthPage.xaml:21 Text | 高·需确认·导航 |
| W006 主窗口 · Content | 校验 | 检查已下载书籍的正文质量 | ① 保留原名　② 书籍校验　③ 正文检查 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml:56 Content，MainWindow.xaml:56 AutomationProperties.Name，Views/ReviewPage.xaml:26 Text | 高·需确认·导航与跨页指引 |
| W007 主窗口 · Content | AI 联动 | 连接本机AI助手 | ① 保留原名　② AI控制　③ 本机AI联动 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml:61 Content，MainWindow.xaml:61 AutomationProperties.Name，Views/BridgePage.xaml:25 Text | 高·需确认·导航 |
| W008 主窗口 · Content | 进程 | 查看并控制各类后台任务 | ① 保留原名　② 任务　③ 后台任务 | 任务 | 需确认 | 页面列出应用内任务，“进程”易与操作系统进程混淆，表头已用“任务名称”。 | MainWindow.xaml:68 Content，MainWindow.xaml:68 AutomationProperties.Name，Views/ProcessesPage.xaml:26 Text | 高·需确认·导航。MainWindow.xaml.cs 的导引、搜索和修复结果引用进程页，导航标识受保护。 |
| W009 主窗口 · Content | 日志 | 查看运行记录 | ① 保留原名　② 运行日志　③ 操作记录 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml:73 Content，MainWindow.xaml:73 AutomationProperties.Name，Views/LogPage.xaml:23 Text | 高·需确认·导航 |
| W010 主窗口 · Content | 设置 | 调整应用选项 | ① 保留原名　② 应用设置　③ 偏好设置 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml:78 Content，MainWindow.xaml:78 AutomationProperties.Name，Views/LogSettingsPage.xaml:46 Text | 高·需确认·导航 |

### 新手导引（24）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W011 新手导引 · 动态文案 | 欢迎使用书源聚合下载器 | 引入首次使用流程 | ① 保留原名　② 书源聚合下载器使用导引　③ 开始使用书源聚合下载器 | 保留原名 | 否 | 已能引入首次使用流程，用词与相邻操作一致。 | MainWindow.xaml.cs:155 | 高·需确认·产品名 |
| W012 新手导引 · 动态文案 | 导入「阅读」App 的书源，一次搜全网，批量下载成 TXT / EPUB。接下来用 10 步走完核心流程，随时可点「跳过导引」。 | 介绍导引流程和退出方式 | ① 保留原名　② 导入「阅读」书源，搜书并导出TXT或EPUB。共10步，可随时跳过导引。　③ 10步了解书源导入、搜索和批量下载，随时可点「跳过导引」。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | MainWindow.xaml.cs:156 | 高·需确认·外部约定 |
| W013 新手导引 · 动态文案 | 第一步：导入书源文件 | 指引首次导入 | ① 保留原名　② 第一步：添加书源文件　③ 第一步：从阅读导入 | 保留原名 | 否 | 已能指引首次导入，用词与相邻操作一致。 | MainWindow.xaml.cs:157 | 低 |
| W014 新手导引 · 动态文案 | 软件不内置书源，先导入才有内容。点击「添加书源文件」，选择「阅读」（Legado）导出的 JSON 书源文件，可以一次选中多个批量导入。 | 说明书源来源和导入方式 | ① 保留原名　② 点「添加书源文件」，选择「阅读」导出的 JSON，支持多选。　③ 可一次添加多个「阅读」（Legado）书源文件。 | 保留原名 | 待核实 | 引导称首次使用无内置书源，清除数据说明称恢复内置书源。安装和重置条件待核实。 | MainWindow.xaml.cs:158 | 高·需确认·外部约定 |
| W015 新手导引 · 动态文案 | 第二步：校验书源 | 引导检测书源 | ① 保留原名　② 第二步：检查书源可用性　③ 第二步：筛查失效书源 | 保留原名 | 否 | 已能引导检测书源，用词与相邻操作一致。 | MainWindow.xaml.cs:159 | 低 |
| W016 新手导引 · 动态文案 | 导入后点「校验书源」：自动测试每个源能否搜索，打不开的失效源会标红。书源很多时勾选「深度校验」，给有效源标注质量等级。 | 说明书源校验层次 | ① 保留原名　② 导入后点「校验书源」检查可用性。勾选「深度校验」后还会对有效源试搜和探测分类。　③ 先校验书源，若需追加试搜和分类探测，请勾选「深度校验」。 | 导入后点「校验书源」检查可用性。勾选「深度校验」后还会对有效源试搜和探测分类。 | 需确认 | 校验引导应与书源页的深度选项一致，联查 SourcesPage.xaml:58。 | MainWindow.xaml.cs:160 | 高·需确认·引导，关联 SourcesPage.xaml:58 |
| W017 新手导引 · 动态文案 | 第三步：搜索 | 引导输入搜索条件 | ① 保留原名　② 第三步：搜书　③ 第三步：按书名或作者查找 | 保留原名 | 否 | 已能引导输入搜索条件，用词与相邻操作一致。 | MainWindow.xaml.cs:161 | 低 |
| W018 新手导引 · 动态文案 | 书源就绪了。输入书名或作者，点击「搜索」，结果会逐条实时出现。一次搜不完？再点一次「搜索」——新搜索立刻可用，刚才那次会转入进程页继续跑。 | 说明搜索与多次搜索的关系 | ① 保留原名　② 输入书名或作者点「搜索」，结果逐条显示。上次搜索可在进程页查看。　③ 再次搜索时，前一次仍在后台运行，可到进程页查看。 | 保留原名 | 否 | 现有说明能说明搜索与多次搜索的关系，没有发现会引错操作的信息。 | MainWindow.xaml.cs:162 | 高·需确认·引导 |
| W019 新手导引 · 动态文案 | 第四步：选择并下载 | 引导选择来源并下载 | ① 保留原名　② 第四步：下载选中的书　③ 第四步：选择书籍版本 | 保留原名 | 否 | 已能引导选择来源并下载，用词与相邻操作一致。 | MainWindow.xaml.cs:163 | 低 |
| W020 新手导引 · 动态文案 | 同一个书常有多个来源。点选想要的版本（按住 Ctrl 可多选），然后点「下载选中」。导出格式默认 TXT，想收 EPUB 就去「设置」里改。 | 说明多选操作及导出格式 | ① 保留原名　② 按住Ctrl多选版本，点「下载选中」。默认格式可在设置中修改。　③ 选中书后点「下载选中」，可在搜索页选择TXT或EPUB。 | 保留原名 | 否 | 现有说明能说明多选操作及导出格式，没有发现会引错操作的信息。 | MainWindow.xaml.cs:164 | 高·需确认·引导 |
| W021 新手导引 · 动态文案 | 第五步：进程页盯着进度 | 引导查看后台进度 | ① 保留原名　② 第五步：查看任务进度　③ 第五步：跟踪后台操作 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | MainWindow.xaml.cs:165 | 高·需确认·导航 |
| W022 新手导引 · 动态文案 | 所有耗时的操作都在这里：搜索、下载、校验、批量抓取，进度条实时刷新。任何任务都能暂停、停止；搜索任务还能一键返回当时的搜索界面。 | 解释任务可用操作 | ① 保留原名　② 这里实时显示搜索、下载、校验和批量抓取进度。可用操作随任务状态变化，搜索任务可返回搜索页。　③ 在这里查看各项进度。可用操作随任务状态变化，搜索任务可返回搜索页。 | 这里实时显示搜索、下载、校验和批量抓取进度。可用操作随任务状态变化，搜索任务可返回搜索页。 | 需确认 | 排队或限流时隐藏暂停按钮，参见 ProcessesViewModel.cs 的 ShowPause。 | MainWindow.xaml.cs:166 | 高·需确认·引导。ProcessesViewModel.cs:807 仅在运行且未冷却时允许暂停。 |
| W023 新手导引 · 动态文案 | 第六步：出问题看日志 | 引导排查失败 | ① 保留原名　② 第六步：查看运行日志　③ 第六步：排查失败原因 | 保留原名 | 否 | 已能引导排查失败，用词与相邻操作一致。 | MainWindow.xaml.cs:167 | 低 |
| W024 新手导引 · 动态文案 | 搜索没结果、下载失败时，来这里查原因。顶部按来源筛选：校验、搜索、下载、登录头、AI 联动；右上角可一键导出日志文件。 | 解释筛选及导出日志 | ① 保留原名　② 搜索或下载失败时，可按来源筛选日志并导出。　③ 按校验、搜索、下载、登录头或AI联动筛选，再点「导出」。 | 保留原名 | 否 | 现有说明能解释筛选及导出日志，没有发现会引错操作的信息。 | MainWindow.xaml.cs:168 | 高·需确认·引导 |
| W025 新手导引 · 动态文案 | 第七步：校验下载好的书 | 引导检查下载内容 | ① 保留原名　② 第七步：校验书籍正文　③ 第七步：检查错字和缺章 | 保留原名 | 否 | 已能引导检查下载内容，用词与相邻操作一致。 | MainWindow.xaml.cs:169 | 低 |
| W026 新手导引 · 动态文案 | 下载的书可能有错字、缺章、乱码。选「多源交叉」：先对齐章节，再逐章比对多个版本。报告按类型分组，勾选后可直接应用修复。 | 说明交叉比对与修复 | ① 保留原名　② 选「多源交叉」对齐章节并比较版本，勾选问题后生成修复版。　③ 多版本可逐章比对，按问题类型查看报告并选择修复项。 | 保留原名 | 否 | 现有说明能说明交叉比对与修复，没有发现会引错操作的信息。 | MainWindow.xaml.cs:170 | 高·需确认·引导 |
| W027 新手导引 · 动态文案 | 第八步：让 AI 替你操作 | 引导开启AI控制 | ① 保留原名　② 第八步：开启AI联动　③ 第八步：连接本机AI助手 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | MainWindow.xaml.cs:171 | 高·需确认·权限 |
| W028 新手导引 · 动态文案 | 打开这个开关，复制下方「安装提示词」发给 AI 助手——之后一句话就能让它帮你搜书、批量下载、盯进度。 | 说明如何复制联动提示词 | ① 保留原名　② 打开开关，把下方「Skill 安装提示词」完整发给 AI 助手，即可搜书、批量下载和跟踪进度。　③ 开启后点「复制完整提示词」，将复制的内容发给 AI 助手以搜索、下载和查看进度。 | 打开开关，把下方「Skill 安装提示词」完整发给 AI 助手，即可搜书、批量下载和跟踪进度。 | 需确认 | 导引引用的「安装提示词」与实际卡片标题不一致，涉及授权指引。 | MainWindow.xaml.cs:172 | 高·需确认·权限 |
| W029 新手导引 · 动态文案 | 第九步：按习惯调一调 | 引导个性化设置 | ① 保留原名　② 第九步：调整设置　③ 第九步：设置主题和下载格式 | 保留原名 | 否 | 已能引导个性化设置，用词与相邻操作一致。 | MainWindow.xaml.cs:173 | 低 |
| W030 新手导引 · 动态文案 | 深浅色主题、默认导出格式（TXT / EPUB）、日志详细程度、并发档位都在这里设置。点「完成」结束导引。 | 介绍偏好选项并结束导引 | ① 保留原名　② 可设置主题、格式、日志和并发上限。点「完成」结束导引。　③ 按需调整外观和下载偏好，点「完成」退出。 | 保留原名 | 否 | 现有说明能介绍偏好选项并结束导引，没有发现会引错操作的信息。 | MainWindow.xaml.cs:174 | 低 |
| W031 新手导引 · 动态文案 | 完成 | 结束最后一步 | ① 保留原名　② 结束导引　③ 完成设置 | 保留原名 | 否 | 结合所在区域可直接结束最后一步，扩写会增加阅读负担。 | MainWindow.xaml.cs:212 Content | 低 |
| W032 新手导引 · 动态文案 | 开始导引 | 开始分步介绍 | ① 保留原名　② 查看使用步骤　③ 从导入书源开始 | 保留原名 | 否 | 结合所在区域可直接开始分步介绍，扩写会增加阅读负担。 | MainWindow.xaml.cs:212 Content | 低 |
| W033 新手导引 · 动态文案 | 下一步 | 前进一个步骤 | ① 保留原名　② 继续　③ 查看下一步 | 保留原名 | 否 | 结合所在区域可直接前进一个步骤，扩写会增加阅读负担。 | MainWindow.xaml.cs:212 Content | 低 |
| W034 新手导引 · 动态文案 | 跳过导引 | 提前退出导引 | ① 保留原名　② 直接使用　③ 结束导引 | 保留原名 | 否 | 结合所在区域可直接提前退出导引，扩写会增加阅读负担。 | MainWindow.xaml.cs:226 Content | 低 |

### 确认框（1）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W035 确认框 · 动态文案 | 取消 | 取消当前确认操作 | ① 保留原名　② 返回　③ 不执行 | 保留原名 | 否 | 结合所在区域可直接取消当前确认操作，扩写会增加阅读负担。 | Services/ConfirmDialog.cs:28 CloseButtonText | 高·需确认·共享 |

### 启动与错误（2）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W036 启动与错误 · 动态文案 | {err.Op}出错: {err.Exception.Message} | 显示操作异常 | ① 保留原名　② {err.Op}失败：{err.Exception.Message}　③ 无法完成{err.Op}，原因：{err.Exception.Message} | 保留原名 | 否 | 已能显示操作异常，现有变量保留了定位所需的信息。 | App.xaml.cs:83 | 高·需确认·共享 |
| W037 启动与错误 · 动态文案 | 界面操作出错: {err.Exception.Message} | 标识未分类的界面异常 | ① 保留原名　② 当前操作　③ 应用操作 | 保留原名 | 否 | 已能标识未分类的界面异常，现有变量保留了定位所需的信息。 | App.xaml.cs:99 异常操作名 | 高·需确认·共享 |

### 连接与协议（7）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W038 连接与协议 · 动态文案 | 已连接后端 v{Version} · JS 引擎{(Js ? "可用" : "不可用")} · 工作源 {Sources} 个 · 书源文件 {Files} 个（勾选 {Checked}）· 登录头 {Auth} 条 | 显示后端版本及资源数量 | ① 保留原名　② 已连接后端 v{Version} · JS 引擎{状态} · {源统计}　③ 服务版本{Version}·脚本引擎{状态}·{源统计} | 保留原名 | 否 | 已能显示后端版本及资源数量，现有变量保留了定位所需的信息。 | Services/Backend/BackendEvents.cs:238，Services/Backend/BackendEvents.cs:239 | 高·需确认·动态条件及占位符 |
| W523 连接与协议 · 动态文案 | JSON 解析失败: {ex.Message} | 标识协议和数据解码异常 | ① 保留原名　② 服务消息解析失败：{具体原因}　③ 无法识别服务返回内容：{类型及错误详情} | 保留原名 | 否 | 沿用日志事件的操作名和诊断上下文，便于按原文排查。 | Services/Backend/BackendEvents.cs:605 error | 高·需确认·日志或诊断提示 |
| W524 连接与协议 · 动态文案 | 事件 {env.Kind} payload 解析失败: {ex.Message} | 标识协议和数据解码异常 | ① 保留原名　② 服务消息解析失败：{具体原因}　③ 无法识别服务返回内容：{类型及错误详情} | 保留原名 | 否 | 沿用日志事件的操作名和诊断上下文，便于按原文排查。 | Services/Backend/BackendEvents.cs:634 error | 高·需确认·日志或诊断提示 |
| W525 连接与协议 · 动态文案 | 未知事件 kind: {kind} | 标识协议和数据解码异常 | ① 保留原名　② 服务消息解析失败：{具体原因}　③ 无法识别服务返回内容：{类型及错误详情} | 保留原名 | 否 | 沿用日志事件的操作名和诊断上下文，便于按原文排查。 | Services/Backend/BackendEvents.cs:694 | 高·需确认·日志或诊断提示 |
| W526 连接与协议 · 动态文案 | items 行反序列化失败 | 标识协议和数据解码异常 | ① 保留原名　② 服务消息解析失败：{具体原因}　③ 无法识别服务返回内容：{类型及错误详情} | 保留原名 | 否 | 沿用日志事件的操作名和诊断上下文，便于按原文排查。 | Services/Backend/BackendEvents.cs:972 | 高·需确认·日志或诊断提示 |
| W527 连接与协议 · 动态文案 | items 行反序列化失败 | 标识协议和数据解码异常 | ① 保留原名　② 服务消息解析失败：{具体原因}　③ 无法识别服务返回内容：{类型及错误详情} | 保留原名 | 否 | 沿用日志事件的操作名和诊断上下文，便于按原文排查。 | Services/Backend/BackendEvents.cs:1048 | 高·需确认·日志或诊断提示 |
| W528 连接与协议 · 动态文案 | 无法反序列化为 {typeof(T).Name} | 标识协议和数据解码异常 | ① 保留原名　② 服务消息解析失败：{具体原因}　③ 无法识别服务返回内容：{类型及错误详情} | 保留原名 | 否 | 沿用日志事件的操作名和诊断上下文，便于按原文排查。 | Services/Backend/BackendEvents.cs:1161 | 高·需确认·日志或诊断提示 |

### 后端状态（8）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W039 后端状态 · 动态文案 | 未知协议错误 | 协议异常时提供兜底说明 | ① 保留原名　② 无法识别服务响应　③ 后端通信异常 | 保留原名 | 否 | 已能协议异常时提供兜底说明，用词与相邻操作一致。 | Services/EventRouter.cs:237 msg | 高·需确认·共享 |
| W040 后端状态 · 动态文案 | 后端错误:  | 提示服务端错误 | ① 保留原名　② 服务出错：　③ 操作失败： | 保留原名 | 否 | 已能提示服务端错误，用词与相邻操作一致。 | Services/EventRouter.cs:241 StatusChanged | 高·需确认·共享 |
| W041 后端状态 · 动态文案 | 后端忙 (正在跑 {running}), 已拒绝本条命令。 | 提示冲突任务占用 | ① 保留原名　② 正在执行{running}，请稍后重试。　③ 当前请求未受理，{running}仍在运行。 | 保留原名 | 否 | 已能提示冲突任务占用，现有变量保留了定位所需的信息。 | Services/EventRouter.cs:286 msg | 高·需确认·共享 |
| W042 后端状态 · 动态文案 | 后端进程已退出 (退出码 {code})。 | 通知后台服务退出 | ① 保留原名　② 后端服务已停止　③ 服务连接已断开 | 保留原名 | 否 | 已能通知后台服务退出，现有变量保留了定位所需的信息。 | Services/EventRouter.cs:824 msg | 高·需确认·共享 |
| W043 后端状态 · 动态文案 | 后端进程已退出 | 通知后台服务退出 | ① 保留原名　② 后端服务已停止　③ 服务连接已断开 | 保留原名 | 否 | 已能通知后台服务退出，用词与相邻操作一致。 | Services/EventRouter.cs:830 | 高·需确认·共享 |
| W044 后端状态 · 动态文案 | 后端进程已退出 | 通知后台服务退出 | ① 保留原名　② 后端服务已停止　③ 服务连接已断开 | 保留原名 | 否 | 已能通知后台服务退出，用词与相邻操作一致。 | Services/EventRouter.cs:831 | 高·需确认·共享 |
| W045 后端状态 · 动态文案 | 后端进程已退出 | 通知后台服务退出 | ① 保留原名　② 后端服务已停止　③ 服务连接已断开 | 保留原名 | 否 | 已能通知后台服务退出，用词与相邻操作一致。 | Services/EventRouter.cs:833 | 高·需确认·共享 |
| W046 后端状态 · 动态文案 | 后端进程已退出 | 通知后台服务退出 | ① 保留原名　② 后端服务已停止　③ 服务连接已断开 | 保留原名 | 否 | 已能通知后台服务退出，用词与相邻操作一致。 | Services/EventRouter.cs:835 | 高·需确认·共享 |

### 搜索（59）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W047 搜索 · PlaceholderText | 输入书名 / 作者 … | 提示可输入的关键词 | ① 保留原名　② 输入关键词　③ 输入书名、作者等 | 保留原名 | 待核实 | 搜索域还支持分类，需核对分类实际输入格式 | Views/MainPage.xaml:51 PlaceholderText | 高·需确认·动态 |
| W048 搜索 · AutomationProperties.Name | 搜索关键词 | 标识搜索输入框 | ① 保留原名　② 书籍关键词　③ 书名或作者等 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/MainPage.xaml:52 AutomationProperties.Name | 高·需确认·读屏名称 |
| W049 搜索 · AutomationProperties.Name | 搜索域 | 指定关键词匹配字段 | ① 保留原名　② 搜索范围　③ 按字段搜索 | 搜索范围 | 需确认 | 实际选项为自动、书名、作者、分类。“域”容易被理解成站点域名。 | Views/MainPage.xaml:60 AutomationProperties.Name | 高·需确认·读屏名称 |
| W050 搜索 · Content | 搜索 | 执行当前搜索 | ① 保留原名　② 立即搜索　③ 搜书 | 保留原名 | 否 | 结合所在区域可直接执行当前搜索，扩写会增加阅读负担。 | Views/MainPage.xaml:67 Content | 高·需确认·复用 |
| W051 搜索 · AutomationProperties.Name | 开始搜索 | 执行当前搜索 | ① 保留原名　② 启动搜索　③ 立即搜书 | 保留原名 | 否 | 读屏用户可以分辨开始和停止两类操作。 | Views/MainPage.xaml:69 AutomationProperties.Name | 高·需确认·无障碍 |
| W052 搜索 · 动态文案 | 搜索 | 执行当前搜索 | ① 保留原名　② 开始搜索　③ 搜书 | 保留原名 | 否 | 结合所在区域可直接执行当前搜索，扩写会增加阅读负担。 | ViewModels/MainViewModel.cs:410 SearchButtonText | 高·需确认·复用 |
| W053 搜索 · Content | 停止本次搜索 | 中止当前搜索 | ① 保留原名　② 停止搜索　③ 结束本次检索 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/MainPage.xaml:73 Content | 高·需确认·无障碍 |
| W054 搜索 · AutomationProperties.Name | 停止本次搜索 | 中止当前搜索 | ① 保留原名　② 停止搜索　③ 结束本次检索 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/MainPage.xaml:76 AutomationProperties.Name | 高·需确认·无障碍 |
| W055 搜索 · Content | 模糊搜索 | 启用模糊匹配 | ① 保留原名　② 允许近似匹配　③ 放宽匹配条件 | 保留原名 | 否 | 结合所在区域可直接启用模糊匹配，扩写会增加阅读负担。 | Views/MainPage.xaml:85 Content | 低 |
| W056 搜索 · Content | 只看相关 | 过滤无关命中 | ① 保留原名　② 隐藏无关结果　③ 按相关性筛选 | 保留原名 | 否 | 结合所在区域可直接过滤无关命中，扩写会增加阅读负担。 | Views/MainPage.xaml:87 Content | 低 |
| W057 搜索 · Content | 只搜试搜通过源 | 限定试搜成功的书源 | ① 保留原名　② 仅使用试搜通过的书源　③ 只搜通过试搜的书源 | 仅使用试搜通过的书源 | 是 | “只搜试搜通过源”连用两个“搜”，不容易看出限制的是书源。 | Views/MainPage.xaml:89 Content | 低。只改显示值，核对搜索工具栏宽度及说明。 |
| W058 搜索 · Text | 按住拖动框选 · Ctrl 加选 · Shift 连选 · Esc 清空 | 说明框选和多选快捷键 | ① 保留原名　② 按住拖动框选 · Ctrl 加选 · Shift 连选 · Esc 取消选择　③ 拖动框选，Ctrl 追加，Shift 连选，Esc 取消勾选。 | 按住拖动框选 · Ctrl 加选 · Shift 连选 · Esc 取消选择 | 是 | Esc 和结果区按钮都只取消选择，名称应一致。 | Views/MainPage.xaml:117 Text | 低。同页两处配套修改。 |
| W059 搜索 · Content | 全选 | 选中全部搜索结果 | ① 保留原名　② 全选结果　③ 选中所有书目 | 保留原名 | 否 | 结合所在区域可直接选中全部搜索结果，扩写会增加阅读负担。 | Views/MainPage.xaml:126 Content | 低 |
| W060 搜索 · Content | 反选 | 翻转搜索结果选中状态 | ① 保留原名　② 反向选择　③ 切换所有勾选 | 保留原名 | 否 | 结合所在区域可直接翻转搜索结果选中状态，扩写会增加阅读负担。 | Views/MainPage.xaml:127 Content | 低 |
| W061 搜索 · Content | 清空 | 取消当前结果选择 | ① 保留原名　② 取消选择　③ 取消勾选 | 取消选择 | 是 | 与全选、反选并列。这里只清除勾选，“清空”可能让人误以为会移除搜索结果。 | Views/MainPage.xaml:128 Content | 低。同页两处配套修改。 |
| W062 搜索 · Text | 书源分组: | 限定参与搜索的书源组 | ① 保留原名　② 搜索分组　③ 选择书源组 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/MainPage.xaml:129 Text | 高·需确认·无障碍 |
| W063 搜索 · AutomationProperties.Name | 书源分组 | 限定参与搜索的书源组 | ① 保留原名　② 搜索分组　③ 选择书源组 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/MainPage.xaml:137 AutomationProperties.Name | 高·需确认·无障碍 |
| W064 搜索 · PlaceholderText | 全部 | 搜索所有分组 | ① 保留原名　② 全部分组　③ 不限书源组 | 保留原名 | 否 | “全部”参与取值或判断，改显示值可能改变现有匹配。 | Views/MainPage.xaml:136 PlaceholderText，ViewModels/MainViewModel.cs:205，ViewModels/MainViewModel.cs:212，ViewModels/MainViewModel.cs:218 list，ViewModels/MainViewModel.cs:228 SourceGroup | 高·需确认·取值 |
| W065 搜索 · Text | 书名 | 展示命中书籍标题 | ① 保留原名　② 作品名　③ 书籍标题 | 保留原名 | 否 | 结合所在区域可直接展示命中书籍标题，扩写会增加阅读负担。 | Views/MainPage.xaml:173 Text | 低 |
| W066 搜索 · Text | 作者 | 展示作品作者 | ① 保留原名　② 作者名　③ 著者 | 保留原名 | 否 | 结合所在区域可直接展示作品作者，扩写会增加阅读负担。 | Views/MainPage.xaml:174 Text | 低 |
| W067 搜索 · Text | 分类 | 展示书籍分类 | ① 保留原名　② 书籍类别　③ 作品类型 | 保留原名 | 否 | 结合所在区域可直接展示书籍分类，扩写会增加阅读负担。 | Views/MainPage.xaml:175 Text | 低 |
| W068 搜索 · Text | 最新章节 | 显示最近更新的章节 | ① 保留原名　② 最新章名　③ 更新至 | 保留原名 | 否 | 结合所在区域可直接显示最近更新的章节，扩写会增加阅读负担。 | Views/MainPage.xaml:176 Text | 低 |
| W069 搜索 · Text | 书源 | 标明结果来自哪个源 | ① 保留原名　② 来源站点　③ 书籍来源 | 保留原名 | 否 | 结合所在区域可直接标明结果来自哪个源，扩写会增加阅读负担。 | Views/MainPage.xaml:177 Text | 低 |
| W070 搜索 · Text | 还没有结果 · 输入关键词后回车或点「搜索」 | 提示首次发起搜索 | ① 保留原名　② 输入关键词，按回车搜索。　③ 暂无结果，输入关键词后点「搜索」。 | 保留原名 | 否 | 现有说明能提示首次发起搜索，没有发现会引错操作的信息。 | Views/MainPage.xaml:250 Text | 低 |
| W071 搜索 · AutomationProperties.Name | 导出格式 | 选择保存文件格式 | ① 保留原名　② 导出文件类型　③ 保存为 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/MainPage.xaml:271 AutomationProperties.Name | 高·需确认·无障碍 |
| W072 搜索 · ToolTipService.ToolTip | 万里挑一: 选中的书依次换源试下, 第一本成功即停。全部下载: 每本选中的书都各存一个文件。 | 对比两种下载模式 | ① 保留原名　② 万里挑一：依次尝试，成功一本即停。全部下载：每本各存一份。　③ 只需一份选「万里挑一」，每本都要选「全部下载」。 | 保留原名 | 否 | “万里挑一: 选中的书依次”参与取值或判断，改显示值可能改变现有匹配。 | Views/MainPage.xaml:279 ToolTipService.ToolTip | 高·需确认·取值 |
| W073 搜索 · AutomationProperties.Name | 下载模式 | 选择下载成功后的处理方式 | ① 保留原名　② 下载方式　③ 下载策略 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/MainPage.xaml:280 AutomationProperties.Name | 高·需确认·无障碍 |
| W074 搜索 · Content | 万里挑一 | 依次尝试到首次成功 | ① 保留原名　② 成功一本即停　③ 依次尝试直至成功 | 保留原名 | 否 | “万里挑一”参与取值或判断，改显示值可能改变现有匹配。 | Views/MainPage.xaml:283 Content，ViewModels/MainViewModel.cs:63 _downloadMode，ViewModels/MainViewModel.cs:68 _downloadMode，Views/MainPage.xaml.cs:190 mode | 高·需确认·取值 |
| W075 搜索 · Content | 全部下载 | 逐本保存选中项 | ① 保留原名　② 每本各存一份　③ 下载全部所选 | 保留原名 | 否 | “全部下载”参与取值或判断，改显示值可能改变现有匹配。 | Views/MainPage.xaml:284 Content | 高·需确认·取值 |
| W076 搜索 · 动态文案 | {Author} · 最新:{LastChapter} | 补充作者和最新章节 | ① 保留原名　② {Author}·更新至{LastChapter}　③ {Author}·最新章节：{LastChapter} | 保留原名 | 否 | 已能补充作者和最新章节，现有变量保留了定位所需的信息。 | Models/HitItem.cs:50 | 低 |
| W077 搜索 · 动态文案 | 就绪 | 等待用户发起搜索 | ① 保留原名　② 可以搜索　③ 等待输入 | 保留原名 | 否 | 结合所在区域可直接等待用户发起搜索，扩写会增加阅读负担。 | ViewModels/MainViewModel.cs:36 _searchProgress | 低 |
| W078 搜索 · 动态文案 | 后端未连接 | 提示搜索页服务离线 | ① 保留原名　② 服务未连接　③ 尚未连接后端 | 保留原名 | 否 | 已能提示搜索页服务离线，用词与相邻操作一致。 | ViewModels/MainViewModel.cs:37 _backendStatus | 低 |
| W079 搜索 · 动态文案 | 自动 | 自动选择匹配字段 | ① 保留原名　② 自动判断　③ 自动选择搜索范围 | 保留原名 | 否 | “自动”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/MainViewModel.cs:38 _domain，ViewModels/MainViewModel.cs:61 _domain，ViewModels/MainViewModel.cs:167 | 高·需确认·取值 |
| W080 搜索 · 动态文案 | 书名 | 按书名查找 | ① 保留原名　② 搜书名　③ 按作品名 | 保留原名 | 否 | “书名”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/MainViewModel.cs:167 | 高·需确认·取值 |
| W081 搜索 · 动态文案 | 作者 | 按作者查找 | ① 保留原名　② 搜作者　③ 按作者名 | 保留原名 | 否 | “作者”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/MainViewModel.cs:167 | 高·需确认·取值 |
| W082 搜索 · 动态文案 | 分类 | 按分类查找 | ① 保留原名　② 搜分类　③ 按书籍类别 | 保留原名 | 否 | “分类”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/MainViewModel.cs:167 | 高·需确认·取值 |
| W083 搜索 · 动态文案 | 搜索中 | 展示搜索会话进行状态 | ① 保留原名　② 正在搜索　③ 搜索未结束 | 保留原名 | 否 | “搜索中”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/MainViewModel.cs:91，ViewModels/MainViewModel.cs:569 IsSearching，ViewModels/MainViewModel.cs:573 int | 高·需确认·判断 |
| W084 搜索 · 动态文案 | 会话 #{TaskId}「{Keyword}」· {State} | 标明当前搜索及状态 | ① 保留原名　② 搜索#{TaskId}「{Keyword}」·{State}　③ 「{Keyword}」{State}（会话{TaskId}） | 保留原名 | 否 | 已能标明当前搜索及状态，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:101 Badge | 低 |
| W085 搜索 · 动态文案 | 尚无搜索会话 | 提示还未建立搜索 | ① 保留原名　② 暂无搜索　③ 尚未发起搜索 | 保留原名 | 否 | 已能提示还未建立搜索，用词与相邻操作一致。 | ViewModels/MainViewModel.cs:141 SessionBadge | 低 |
| W086 搜索 · 动态文案 | 停止中… | 等待下载停止 | ① 保留原名　② 正在停止下载…　③ 正在结束下载… | 保留原名 | 否 | 结合所在区域可直接等待下载停止，扩写会增加阅读负担。 | ViewModels/MainViewModel.cs:337 | 低 |
| W087 搜索 · 动态文案 | 停止下载（{_downloadBookIndex + 1}/{_downloadBookCount}） | 中止当前下载并显示序号 | ① 保留原名　② 停止下载（第{_downloadBookIndex+1}本，共{_downloadBookCount}本）　③ 停止本轮下载·{_downloadBookIndex+1}/{_downloadBookCount} | 保留原名 | 否 | 已能中止当前下载并显示序号，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:342 | 低 |
| W088 搜索 · 动态文案 | 下载选中（{_selectedCount}） | 下载勾选书目 | ① 保留原名　② 下载所选（{_selectedCount}）　③ 下载{_selectedCount}本 | 保留原名 | 否 | 已能下载勾选书目，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:345 | 高·需确认·引导 |
| W089 搜索 · 动态文案 | 命中 {_hitCount} 本 | 显示搜索命中数 | ① 保留原名　② 找到{_hitCount}本　③ 搜索结果{_hitCount}本 | 保留原名 | 否 | 已能显示搜索命中数，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:412 HitBadgeText | 低 |
| W090 搜索 · 动态文案 | 已选 {_selectedCount} 本 | 显示已选书目数量 | ① 保留原名　② 已选中{_selectedCount}本　③ 选中书目：{_selectedCount} | 保留原名 | 否 | 已能显示已选书目数量，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:414 SelectedBadgeText | 低 |
| W091 搜索 · 动态文案 | 章节 {dlprog.Done}/{dlprog.Total} · {dlprog.Message} | 显示章节下载进度 | ① 保留原名　② 已下载{dlprog.Done}/{dlprog.Total}章·{dlprog.Message}　③ 章节进度{dlprog.Done}/{dlprog.Total}·{dlprog.Message} | 保留原名 | 否 | 已能显示章节下载进度，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:456 DownloadStatus | 低 |
| W092 搜索 · 动态文案 | 完成 | 标记单本下载结束 | ① 保留原名　② 已完成　③ 下载完成 | 保留原名 | 否 | 结合所在区域可直接标记单本下载结束，扩写会增加阅读负担。 | ViewModels/MainViewModel.cs:474 Status，ViewModels/MainViewModel.cs:1131 | 高·需确认·复用位置需联查 |
| W093 搜索 · 动态文案 | 搜索中… ({_domain}) | 显示当前搜索域 | ① 保留原名　② 正在搜索（{_domain}）…　③ 按{_domain}搜索中… | 保留原名 | 否 | 已能显示当前搜索域，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:527 SearchProgress | 低 |
| W094 搜索 · 动态文案 | 已完成 | 标明搜索会话结束 | ① 保留原名　② 搜索完成　③ 已结束 | 保留原名 | 否 | 结合所在区域可直接标明搜索会话结束，扩写会增加阅读负担。 | ViewModels/MainViewModel.cs:591 session.State | 高·需确认·状态 |
| W095 搜索 · 动态文案 | 搜索结束: 命中 {hits.Count} 本{(sres.Fuzzy ? "(模糊)" : "")} ／ 搜索结束: 命中 {hits.Count} 本{suffix}{extra}（(模糊) ／ (精确) ／ · 引擎全量 {sres.HitCount} 本） | 汇总匹配类型及命中数 | ① 保留原名　② 搜索完成，共找到{hits.Count}本{suffix}{extra}　③ 本次结果{hits.Count}本{suffix}{extra} | 保留原名 | 否 | 已能汇总匹配类型及命中数，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:592 session.LastProgress，ViewModels/MainViewModel.cs:600 suffix，ViewModels/MainViewModel.cs:602，ViewModels/MainViewModel.cs:604 SearchProgress | 高·需确认·动态条件及占位符 |
| W096 搜索 · 动态文案 | 已停止 | 标记搜索已中断 | ① 保留原名　② 搜索已停止　③ 已终止 | 保留原名 | 否 | 结合所在区域可直接标记搜索已中断，扩写会增加阅读负担。 | ViewModels/MainViewModel.cs:757 dropped.State | 高·需确认·状态 |
| W097 搜索 · 动态文案 | 已命中 {session.Hits.Count} 本 | 显示会话累计结果 | ① 保留原名　② 已找到{session.Hits.Count}本　③ 当前结果{session.Hits.Count}本 | 保留原名 | 否 | 已能显示会话累计结果，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:832 session.LastProgress，ViewModels/MainViewModel.cs:855 session.LastProgress | 高·需确认·复用位置需联查 |
| W098 搜索 · 动态文案 | 准备下载 {bookCount} 本 ({mode}/{fmt})… | 汇报待下载数量与选项 | ① 保留原名　② 即将下载{bookCount}本（{mode}/{fmt}）…　③ 正在准备{bookCount}本·{mode}·{fmt} | 保留原名 | 否 | 已能汇报待下载数量与选项，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:1072 DownloadStatus | 低 |
| W099 搜索 · 动态文案 | 下载结束: 成功 {okCount} 本, 失败 {failCount} 本 | 汇总下载成功与失败数量 | ① 保留原名　② 下载完成：{okCount}本成功，{failCount}本失败　③ 下载结果：成功{okCount}本，失败{failCount}本 | 保留原名 | 否 | 已能汇总下载成功与失败数量，现有变量保留了定位所需的信息。 | ViewModels/MainViewModel.cs:1090 DownloadStatus | 低 |
| W100 搜索 · 动态文案 | 下载中 | 标记书籍下载进行中 | ① 保留原名　② 正在下载　③ 获取章节中 | 保留原名 | 否 | 结合所在区域可直接标记书籍下载进行中，扩写会增加阅读负担。 | ViewModels/MainViewModel.cs:1131 | 低 |
| W101 搜索 · 动态文案 | 失败 | 标记下载未成功 | ① 保留原名　② 下载失败　③ 未能下载 | 保留原名 | 否 | 结合所在区域可直接标记下载未成功，扩写会增加阅读负担。 | ViewModels/MainViewModel.cs:1131 | 低 |
| W102 搜索 · 动态文案 | 下载完成 · 成功 {okCount} 本, 失败 {failCount} 本 | 通知本轮下载结果 | ① 保留原名　② 下载结束·已成功{okCount}本{失败数后缀}　③ 下载结果：成功{okCount}本{失败数后缀} | 保留原名 | 否 | 已能通知本轮下载结果，现有变量保留了定位所需的信息。 | Views/MainPage.xaml.cs:227 | 高·需确认·动态 |
| W103 搜索 · 动态文案 | 下载完成 · 成功 {okCount} 本 | 通知本轮下载结果 | ① 保留原名　② 下载结束·已成功{okCount}本{失败数后缀}　③ 下载结果：成功{okCount}本{失败数后缀} | 保留原名 | 否 | 已能通知本轮下载结果，现有变量保留了定位所需的信息。 | Views/MainPage.xaml.cs:228 | 高·需确认·动态 |
| W104 搜索 · 动态文案 | 全部 | 搜索任意书源分组 | ① 保留原名　② 全部分组　③ 不限分组 | 保留原名 | 否 | “全部”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/MainViewModel.cs:39 _sourceGroup | 高·需确认·取值 |
| W531 搜索 · 动态文案 | [失败] | 识别失败提示的前缀 | ① 保留原名　② [出错]　③ [未成功] | 保留原名 | 否 | “[失败]”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/MainViewModel.cs:942 | 高·需确认·日志或诊断提示 |

### 日志 · 搜索（16）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W105 日志 · 搜索 · 动态文案 | [失败] 后端未运行, 无法搜索。 | 提示搜索下载依赖后台 | ① 保留原名　② [失败]请连接后端后重试{操作}。　③ [失败]无法{操作}，服务未开启。 | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示搜索下载依赖后台的环节，需沿用原级别及操作名。 | Views/MainPage.xaml.cs:91 | 高·需确认·日志或诊断提示 |
| W106 日志 · 搜索 · 动态文案 | [失败] 后端未运行, 无法下载。 | 提示搜索下载依赖后台 | ① 保留原名　② [失败]请连接后端后重试{操作}。　③ [失败]无法{操作}，服务未开启。 | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示搜索下载依赖后台的环节，需沿用原级别及操作名。 | Views/MainPage.xaml.cs:186 | 高·需确认·日志或诊断提示 |
| W452 日志 · 搜索 · 动态文案 | [完成]  | 为日志标识类型与结果 | ① 保留原名　② 【完成】　③ 〔完成〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/MainViewModel.cs:605 | 高·需确认·日志或诊断提示 |
| W453 日志 · 搜索 · 动态文案 | [失败]  | 为日志标识类型与结果 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/MainViewModel.cs:753 | 高·需确认·日志或诊断提示 |
| W454 日志 · 搜索 · 动态文案 | [失败]  | 为日志标识类型与结果 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/MainViewModel.cs:990 | 高·需确认·日志或诊断提示 |
| W455 日志 · 搜索 · 动态文案 | [失败]  | 为日志标识类型与结果 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/MainViewModel.cs:1014 | 高·需确认·日志或诊断提示 |
| W456 日志 · 搜索 · 动态文案 | [失败]  | 为日志标识类型与结果 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/MainViewModel.cs:1108 | 高·需确认·日志或诊断提示 |
| W471 日志 · 搜索 · 动态文案 | [开始] 下载 [{dlbook.BookIndex + 1}/{dlbook.BookCount}] {dlbook.Name} · {dlbook.Source} | 记录当前下载书目和源 | ① 保留原名　② [开始]第{dlbook.BookIndex+1}/{dlbook.BookCount}本《{dlbook.Name}》·{dlbook.Source}　③ [开始]{dlbook.Source}下载《{dlbook.Name}》·{dlbook.BookIndex+1}/{dlbook.BookCount} | 保留原名 | 否 | 日志中的“[开始] 下载 [{dlbo”可用于定位记录当前下载书目和源的环节，需沿用原级别及操作名。 | ViewModels/MainViewModel.cs:450 | 高·需确认·日志或诊断提示 |
| W472 日志 · 搜索 · 动态文案 | [完成] [{dlone.BookIndex + 1}/{dlone.BookCount}] {dlone.Book.Title} → {dlone.Path} | 记录成品输出路径 | ① 保留原名　② [完成]已保存{dlone.Book.Title}到{dlone.Path}（{序号}）　③ [完成]{序号}·{dlone.Book.Title}·输出{dlone.Path} | 保留原名 | 否 | 日志中的“[完成] [{dlone.B”可用于定位记录成品输出路径的环节，需沿用原级别及操作名。 | ViewModels/MainViewModel.cs:476 | 高·需确认·日志或诊断提示 |
| W473 日志 · 搜索 · 动态文案 | [开始] 搜索「{keyword}」· 分组 {SourceGroup} · 域 {_domain} · 模糊 {(Fuzzy ? "开" : "关")} ／ · 只看相关 {(RelatedOnly ? "开" : "关")} ／ · 只搜试搜通过源 {(DeepOnly ? "开" : "关")} | 记录搜索参数及筛选开关 | ① 保留原名　② [开始]搜索「{keyword}」·{SourceGroup}·{_domain}·{三个开关状态}　③ [开始]「{keyword}」{_domain}·分组{SourceGroup}·{三个开关状态} | 保留原名 | 否 | 日志中的“[开始] 搜索「{keywo”可用于定位记录搜索参数及筛选开关的环节，需沿用原级别及操作名。 | ViewModels/MainViewModel.cs:535，ViewModels/MainViewModel.cs:536，ViewModels/MainViewModel.cs:537 | 高·需确认·日志或诊断提示 |
| W474 日志 · 搜索 · 动态文案 | [提示] 命中 {hits.Count} 本超过 {ReorderThreshold}, 保持到达序 ／ (跳过相关度重排以免界面卡死)。 | 说明大量结果维持返回顺序 | ① 保留原名　② [提示]命中{hits.Count}本超过{ReorderThreshold}，为避免卡顿按到达顺序展示。　③ [提示]超过{ReorderThreshold}本，{hits.Count}条命中将跳过相关度排序。 | 保留原名 | 否 | 日志中的“[提示] 命中 {hits.”可用于定位说明大量结果维持返回顺序的环节，需沿用原级别及操作名。 | ViewModels/MainViewModel.cs:674，ViewModels/MainViewModel.cs:675 | 高·需确认·日志或诊断提示 |
| W475 日志 · 搜索 · 动态文案 | [开始] 下载: {bookCount} 本 · 模式 {mode} · 格式 {fmt} | 记录选定下载参数 | ① 保留原名　② [开始]下载{bookCount}本·{mode}·{fmt}　③ [开始]以{mode}保存{bookCount}本为{fmt} | 保留原名 | 否 | 日志中的“[开始] 下载: {book”可用于定位记录选定下载参数的环节，需沿用原级别及操作名。 | ViewModels/MainViewModel.cs:1077 | 高·需确认·日志或诊断提示 |
| W476 日志 · 搜索 · 动态文案 | [完成] 下载结束: 成功 {okCount} 本, 失败 {failCount} 本 | 汇报下载批次结果 | ① 保留原名　② [完成]成功{okCount}本，失败{failCount}本　③ [完成]下载结果·{okCount}本成功·{failCount}本失败 | 保留原名 | 否 | 日志中的“[完成] 下载结束: 成功 ”可用于定位汇报下载批次结果的环节，需沿用原级别及操作名。 | ViewModels/MainViewModel.cs:1094 | 高·需确认·日志或诊断提示 |
| W477 日志 · 搜索 · 动态文案 |  [失败] [{f.Index}] {f.Name} ({f.Source}): {f.Error} | 记录单本失败的具体原因 | ① 保留原名　② [失败]{f.Index}·{f.Name}·{f.Source}：{f.Error}　③ [失败]第{f.Index}本《{f.Name}》来自{f.Source}，原因{f.Error} | 保留原名 | 否 | 日志中的“ [失败] [{f.Ind”可用于定位记录单本失败的具体原因的环节，需沿用原级别及操作名。 | ViewModels/MainViewModel.cs:1098 | 高·需确认·日志或诊断提示 |
| W506 日志 · 搜索 · 动态文案 | 请输入搜索关键词。 | 提醒搜索框缺少输入 | ① 保留原名　② 输入关键词再搜索。　③ 请填写书名或作者等关键词。 | 保留原名 | 否 | 日志中的“请输入搜索关键词。”可用于定位提醒搜索框缺少输入的环节，需沿用原级别及操作名。 | Views/MainPage.xaml.cs:84 | 高·需确认·日志或诊断提示 |
| W507 日志 · 搜索 · 动态文案 | 请先选中要下载的书目。 | 提醒下载前先选书 | ① 保留原名　② 请选择待下载的书。　③ 请勾选书籍再下载。 | 保留原名 | 否 | 日志中的“请先选中要下载的书目。”可用于定位提醒下载前先选书的环节，需沿用原级别及操作名。 | Views/MainPage.xaml.cs:179 | 高·需确认·日志或诊断提示 |

### 设置（71）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W107 设置 · Content | TXT | 选择纯文本格式 | ① 保留原名　② TXT文本　③ 纯文本（TXT） | 保留原名 | 否 | “TXT”参与取值或判断，改显示值可能改变现有匹配。 | Views/LogSettingsPage.xaml:166 Content，Views/MainPage.xaml:274 Content | 高·需确认·导出选项、格式约定及保存值 |
| W108 设置 · Content | EPUB | 选择电子书格式 | ① 保留原名　② EPUB电子书　③ 电子出版物（EPUB） | 保留原名 | 否 | “EPUB”参与取值或判断，改显示值可能改变现有匹配。 | Views/LogSettingsPage.xaml:170 Content，Views/MainPage.xaml:275 Content | 高·需确认·导出选项、格式约定及保存值 |
| W502 设置 · 动态文案 | 无 ／ ; 新目录已有同名内容、保留在原处的: {string.Join("、", result.KeptOld)} ／ [完成] 数据目录已切换到 {result.Paths.DataDir} · 搬走: {moved}{kept} | 汇报搬迁和冲突保留情况 | ① 保留原名　② [完成]已切换至{result.Paths.DataDir}，迁移{moved}{kept}　③ [完成]迁移{moved}{kept}·当前目录{result.Paths.DataDir} | 保留原名 | 否 | 已能汇报搬迁和冲突保留情况，现有变量保留了定位所需的信息。 | Views/LogSettingsPage.xaml.cs:317 moved，Views/LogSettingsPage.xaml.cs:319，Views/LogSettingsPage.xaml.cs:321 | 高·需确认·路径 |
| W503 设置 · 动态文案 | 缓存 ／ 数据 ／ · 释放 {FormatSize(result.FreedBytes)} ／ [完成] 清除{what}完成: 删除 {result.Deleted.Count} 项{freed}。{result.Note} | 汇报清理类别及释放容量 | ① 保留原名　② [完成]已清理{what}，删除{result.Deleted.Count}项{freed}。{result.Note}　③ [完成]删除{result.Deleted.Count}项{what}{freed}。{result.Note} | 保留原名 | 否 | 沿用日志事件的操作名和诊断上下文，便于按原文排查。 | Views/LogSettingsPage.xaml.cs:326 what，Views/LogSettingsPage.xaml.cs:328，Views/LogSettingsPage.xaml.cs:330 | 高·需确认·日志 |
| W532 设置 · PlaceholderText | 搜索设置 | 在设置内检索选项 | ① 保留原名　② 查找设置　③ 按关键词筛选设置 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:51 PlaceholderText，Views/LogSettingsPage.xaml:52 AutomationProperties.Name | 高·需确认·无障碍 |
| W533 设置 · AutomationProperties.Name | 设置分类 | 标识分类导航 | ① 保留原名　② 设置分组　③ 选择设置类别 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:61 AutomationProperties.Name | 高·需确认·无障碍 |
| W534 设置 · Content | 外观 | 组织主题和列表显示设置 | ① 保留原名　② 主题与列表　③ 界面外观 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogSettingsPage.xaml:62 Content，Views/LogSettingsPage.xaml:77 Header | 高·需确认·筛选 |
| W535 设置 · Content | 下载与导出 | 管理默认文件输出 | ① 保留原名　② 下载格式　③ 导出偏好 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogSettingsPage.xaml:63 Content | 高·需确认·筛选 |
| W536 设置 · Content | 书籍校验 | 组织正文校验规则 | ① 保留原名　② 正文检查　③ 书籍校验规则 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/LogSettingsPage.xaml:64 Content，Views/LogSettingsPage.xaml:180 Header，Views/ReadingRulesPage.xaml:15 Text | 高·需确认·导航 |
| W537 设置 · Content | 性能与日志 | 组织并发限制和日志选项 | ① 保留原名　② 并发与日志　③ 请求上限与运行日志 | 保留原名 | 否 | 能组织并发限制和日志选项，与设置页的分类和关键词一致。 | Views/LogSettingsPage.xaml:65 Content | 高·需确认·筛选 |
| W538 设置 · Content | 数据与存储 | 组织目录与清理操作 | ① 保留原名　② 存储与清理　③ 数据目录与清理 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogSettingsPage.xaml:66 Content | 高·需确认·筛选 |
| W539 设置 · Content | 关于 | 展示版本及运行环境 | ① 保留原名　② 关于本应用　③ 版本信息 | 保留原名 | 否 | 与应用信息区标题一致，便于定位版本和引擎信息。 | Views/LogSettingsPage.xaml:67 Content，Views/LogSettingsPage.xaml:204 Header | 高·需确认·筛选 |
| W540 设置 · Text | 没有找到相关设置 | 提示设置检索无命中 | ① 保留原名　② 未找到匹配项　③ 请换个关键词查找设置 | 保留原名 | 否 | 能提示设置检索无命中，与设置页的分类和关键词一致。 | Views/LogSettingsPage.xaml:73 Text | 低 |
| W541 设置 · Text | 主题 | 选择界面配色 | ① 保留原名　② 界面主题　③ 配色方案 | 保留原名 | 否 | 结合所在区域可直接选择界面配色，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:82 Text | 低 |
| W542 设置 · Content | 跟随系统 ／ 跟随系统主题 | 随系统切换明暗 | ① 保留原名　② 使用系统配色　③ 同步系统主题 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:92 Content，Views/LogSettingsPage.xaml:95 AutomationProperties.Name | 高·需确认·无障碍 |
| W543 设置 · Content | 浅色 ／ 浅色主题 | 选择明亮配色 | ① 保留原名　② 浅色模式　③ 亮色主题 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:98 Content，Views/LogSettingsPage.xaml:101 AutomationProperties.Name | 高·需确认·无障碍 |
| W544 设置 · Content | 深色 ／ 深色主题 | 选择暗色配色 | ① 保留原名　② 深色模式　③ 暗色主题 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:104 Content，Views/LogSettingsPage.xaml:107 AutomationProperties.Name | 高·需确认·无障碍 |
| W545 设置 · Content | 重看新手导引 | 再次查看上手步骤 | ① 保留原名　② 再看新手导引　③ 重新开始导引 | 保留原名 | 否 | 已能再次查看上手步骤，用词与相邻操作一致。 | Views/LogSettingsPage.xaml:111 Content | 低 |
| W546 设置 · Header | 列表隔行变色 | 切换列表交替底色 | ① 保留原名　② 交替行底色　③ 隔行显示底色 | 保留原名 | 否 | 已能切换列表交替底色，用词与相邻操作一致。 | Views/LogSettingsPage.xaml:115 Header | 低 |
| W547 设置 · OnContent | 开 | 显示隔行变色已开启 | ① 保留原名　② 启用　③ 已生效 | 保留原名 | 否 | 结合所在区域可直接展示隔行变色开启状态，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:116 OnContent | 高·需确认·状态 |
| W548 设置 · OffContent | 关 | 显示隔行变色已关闭 | ① 保留原名　② 停用　③ 已停用 | 保留原名 | 否 | 结合所在区域可直接展示隔行变色关闭状态，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:116 OffContent | 高·需确认·状态 |
| W549 设置 · Header | 日志 | 调整运行记录的详细度 | ① 保留原名　② 日志记录　③ 运行日志 | 保留原名 | 否 | 结合所在区域可直接调整运行记录的详细度，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:123 Header | 低 |
| W550 设置 · Text | 详细程度 (影响「日志」页输出密度) | 选择日志输出量 | ① 保留原名　② 日志详细程度　③ 记录级别 | 保留原名 | 否 | 已能选择日志输出量，用词与相邻操作一致。 | Views/LogSettingsPage.xaml:130 Text | 高·需确认·读屏名称与显示值 |
| W551 设置 · Content | 简洁 ／ 简洁日志 | 只保留关键节点 | ① 保留原名　② 仅关键事件　③ 简洁记录 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:134 Content，Views/LogSettingsPage.xaml:136 AutomationProperties.Name | 高·需确认·无障碍 |
| W552 设置 · Content | 标准 ／ 标准日志 | 选择常规日志量 | ① 保留原名　② 标准记录　③ 常规日志 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:138 Content，Views/LogSettingsPage.xaml:140 AutomationProperties.Name | 高·需确认·无障碍 |
| W553 设置 · Content | 详细（毫秒时间戳） ／ 详细日志 | 记录全部事件及毫秒时间 | ① 保留原名　② 详细日志（精确到毫秒）　③ 全部记录（含毫秒） | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:142 Content，Views/LogSettingsPage.xaml:144 AutomationProperties.Name | 高·需确认·读屏名称与显示值 |
| W554 设置 · Text | 简洁：仅记录开始、完成、失败；详细：记录全部日志并附加毫秒级时间戳。 | 解释简洁与详细日志差异 | ① 保留原名　② 简洁只记录开始、完成和失败。详细保留全部日志，时间精确到毫秒。　③ 简洁保留三个关键节点，详细保留所有事件及毫秒时间戳。 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogSettingsPage.xaml:147 Text | 高·需确认·筛选 |
| W555 设置 · Header | 导出 | 标识文件导出首选项 | ① 保留原名　② 下载与导出　③ 书籍导出 | 保留原名 | 否 | 结合所在区域可直接设置默认保存格式，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:157 Header | 低 |
| W556 设置 · Text | 默认导出格式 (「自动」已按反馈移除) | 选择下载时默认文件类型 | ① 保留原名　② 默认导出格式　③ 默认保存格式 | 默认导出格式 | 是 | 移除自动选项的开发反馈与当前选择 TXT 或 EPUB 无关。 | Views/LogSettingsPage.xaml:162 Text | 低。设置检索依赖 Tag，不改 Tag。 |
| W557 设置 · AutomationProperties.Name | 默认导出 TXT | 标明TXT导出选项 | ① 保留原名　② 默认保存为 TXT　③ 将 TXT 设为默认格式 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:168 AutomationProperties.Name | 高·需确认·读屏与格式选项 |
| W558 设置 · AutomationProperties.Name | 默认导出 EPUB | 标明EPUB导出选项 | ① 保留原名　② 默认保存为 EPUB　③ 将 EPUB 设为默认格式 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:172 AutomationProperties.Name | 高·需确认·读屏与格式选项 |
| W559 设置 · Content | 广告 | 打开广告匹配规则 | ① 保留原名　② 广告规则　③ 广告清理 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/LogSettingsPage.xaml:186 Content，Views/ReadingRulesPage.xaml:18 Text，Views/ReadingRulesPage.xaml:31 Text | 高·需确认·导航 |
| W560 设置 · Content | 分章与查词 | 打开章节识别和词典 | ① 保留原名　② 分章规则与查词　③ 章节划分与词义查询 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/LogSettingsPage.xaml:187 Content，Views/ReadingRulesPage.xaml:19 Text | 高·需确认·导航 |
| W561 设置 · Text | 校验比对时抹平排版/字形差异(全半角、繁简、零宽字符、标点、空白)。HTML 实体还原始终生效, 不受此开关影响。 | 解释校验忽略的差异 | ① 保留原名　② 忽略全半角、繁简、零宽字符、标点和空白的差异。HTML 实体始终还原。　③ 统一排版和字形后比对。HTML 实体还原始终有效。 | 保留原名 | 否 | 现有说明能解释校验忽略的差异，没有发现会引错操作的信息。 | Views/LogSettingsPage.xaml:189 Text | 低 |
| W562 设置 · Header | 归一化等价层 | 控制校验时对等价文字的处理 | ① 保留原名　② 忽略排版和字形差异　③ 统一排版和字形后比对 | 忽略排版和字形差异 | 是 | “归一化等价层”描述技术实现，开关下方说明实际列出的是忽略哪些排版和字形差异。 | Views/LogSettingsPage.xaml:194 Header | 低。说明和开关相邻，保留其开关值。 |
| W563 设置 · OnContent | 开 | 显示归一化已开启 | ① 保留原名　② 启用　③ 已生效 | 保留原名 | 否 | 结合所在区域可直接展示归一化开启状态，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:195 OnContent | 高·需确认·状态 |
| W564 设置 · OffContent | 关 | 显示归一化已关闭 | ① 保留原名　② 停用　③ 已停用 | 保留原名 | 否 | 结合所在区域可直接展示归一化关闭状态，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:195 OffContent | 高·需确认·状态 |
| W565 设置 · Header | 数字写法等价(十二 = 12) | 将中文数字和阿拉伯数字视为相同 | ① 保留原名　② 忽略数字写法差异（十二=12）　③ 中文和阿拉伯数字按相同数值比较 | 保留原名 | 否 | 已能将中文数字和阿拉伯数字视为相同，用词与相邻操作一致。 | Views/LogSettingsPage.xaml:198 Header | 低 |
| W566 设置 · OnContent | 开 | 显示数字等价已开启 | ① 保留原名　② 启用　③ 已生效 | 保留原名 | 否 | 结合所在区域可直接展示数字等价开启状态，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:199 OnContent | 高·需确认·状态 |
| W567 设置 · OffContent | 关 | 显示数字等价已关闭 | ① 保留原名　② 停用　③ 已停用 | 保留原名 | 否 | 结合所在区域可直接展示数字等价关闭状态，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:199 OffContent | 高·需确认·状态 |
| W568 设置 · Text | 应用版本 | 显示当前桌面端版本 | ① 保留原名　② 软件版本　③ 客户端版本 | 保留原名 | 否 | 结合所在区域可直接显示当前桌面端版本，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:220 Text | 低 |
| W569 设置 · Text | 后端版本 | 显示后台服务版本 | ① 保留原名　② 服务版本　③ 后端程序版本 | 保留原名 | 否 | 结合所在区域可直接显示后台服务版本，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:225 Text | 低 |
| W570 设置 · Text | JS 引擎 | 标明脚本引擎运行状态 | ① 保留原名　② JavaScript引擎　③ 脚本引擎 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/LogSettingsPage.xaml:230 Text | 高·需确认·外部约定 |
| W571 设置 · Text | 后端摘要 | 汇总连接状态及加载统计 | ① 保留原名　② 后端概况　③ 服务与书源统计 | 保留原名 | 否 | 结合所在区域可直接汇总连接状态及加载统计，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:235 Text | 低 |
| W572 设置 · Header | 数据 | 汇集目录和清理设置 | ① 保留原名　② 数据与存储　③ 存储与清理 | 保留原名 | 否 | 结合所在区域可直接汇集目录和清理设置，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml:245 Header | 低 |
| W573 设置 · Text | 数据存储目录 | 展示当前文件存放位置 | ① 保留原名　② 数据目录　③ 本地数据位置 | 保留原名 | 否 | 已能展示当前文件存放位置，用词与相邻操作一致。 | Views/LogSettingsPage.xaml:251 Text | 低 |
| W574 设置 · Text | 书源文件、下载的书、登录头都存在这里。更改目录时这些内容会一起搬过去。 | 介绍目录内容和迁移范围 | ① 保留原名　② 这里保存书源、下载书籍和登录头，更改目录时会一起迁移。　③ 切换目录时会迁移这里的书源文件、书籍和登录头。 | 保留原名 | 否 | 现有说明能介绍目录内容和迁移范围，没有发现会引错操作的信息。 | Views/LogSettingsPage.xaml:259 Text | 高·需确认·路径 |
| W575 设置 · Content | 打开数据目录 | 打开当前数据文件夹 | ① 保留原名　② 查看数据文件夹　③ 前往数据目录 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:266 Content，Views/LogSettingsPage.xaml:270 AutomationProperties.Name | 高·需确认·无障碍 |
| W576 设置 · Content | 更改目录… ／ 更改数据存储目录 | 发起目录选择和迁移 | ① 保留原名　② 迁移数据目录…　③ 更改存储位置… | 保留原名 | 否 | 已能发起目录选择和迁移，用词与相邻操作一致。 | Views/LogSettingsPage.xaml:273 Content，Views/LogSettingsPage.xaml:277 AutomationProperties.Name，Views/LogSettingsPage.xaml.cs:240 | 高·需确认·路径 |
| W577 设置 · Text | 清除缓存 | 清理校验产生的中间数据 | ① 保留原名　② 清理校验缓存　③ 清除校验记录与缓存 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/LogSettingsPage.xaml:285 Text，Views/LogSettingsPage.xaml:292 Content，Views/LogSettingsPage.xaml:298 AutomationProperties.Name，Views/LogSettingsPage.xaml.cs:259，Views/LogSettingsPage.xaml.cs:263 | 高·需确认·删除 |
| W578 设置 · Text | 删掉校验留下的中间文件和校验记录, 连同上次的勾选一起清空, 需要重新校验。书源文件、登录头、下载的书都不动。 | 说明校验资料清除边界 | ① 保留原名　② 清除校验中间文件、记录和上次勾选后需重校，保留书源、登录头和下载。　③ 删除校验缓存与上次选择。书源文件、登录头和书籍保留，需重新校验。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/LogSettingsPage.xaml:288 Text | 高·需确认·删除 |
| W579 设置 · Text | 清除数据 | 清理本地配置并重置书源 | ① 保留原名　② 重置书源并清除登录信息　③ 清除本地运行数据 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/LogSettingsPage.xaml:303 Text，Views/LogSettingsPage.xaml:310 Content，Views/LogSettingsPage.xaml:316 AutomationProperties.Name，Views/LogSettingsPage.xaml.cs:267，Views/LogSettingsPage.xaml.cs:271 | 高·需确认·删除 |
| W580 设置 · Text | 删掉登录头、全部书源文件和运行记录, 书源恢复成内置的那一份, 相当于回到刚装好的状态。下载的书保留。 | 说明恢复内置书源和保留书籍 | ① 保留原名　② 移除登录头、全部书源文件和运行记录，恢复内置书源，保留下载书籍。　③ 重置书源并删除导入文件、登录头和运行记录，已下载书籍保留。 | 保留原名 | 待核实 | 引导称首次使用无内置书源，清除数据说明称恢复内置书源。安装和重置条件待核实。 | Views/LogSettingsPage.xaml:306 Text | 高·需确认·删除 |
| W581 设置 · Header | 并发默认档 | 设置各操作的并发请求上限 | ① 保留原名　② 默认并发上限　③ 并发请求数 | 保留原名 | 待核实 | “档”暗示从预设中选择，实际要填请求上限。检索词保存在 Tag，需单独确认旧检索习惯。 | Views/LogSettingsPage.xaml:324 Header | 高·需确认·设置筛选与 Tag |
| W582 设置 · Description | 同时向站点发出的请求数上限。留空 = 默认(搜索/校验 384, 下载 10)。并发越大越快, 也越容易触发站点限流; 被大量封源时可先调小。 | 解释并发上限和站点限流 | ① 保留原名　② 留空采用搜索和校验384、下载10。并发越高越易被限流，频繁受限时请调低。　③ 限制同时请求数，默认搜索和校验384、下载10，站点限流时可降低。 | 保留原名 | 否 | “同时向站点发出的请求数上”参与取值或判断，改显示值可能改变现有匹配。 | Views/LogSettingsPage.xaml:325 Description | 高·需确认·取值 |
| W583 设置 · Header | 搜索并发 | 设置搜索请求数上限 | ① 保留原名　② 搜索并发上限　③ 同时搜索请求数 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:331 Header，Views/LogSettingsPage.xaml:337 AutomationProperties.Name | 高·需确认·无障碍 |
| W584 设置 · Header | 校验并发 | 设置校验请求数上限 | ① 保留原名　② 校验并发上限　③ 同时校验请求数 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:339 Header，Views/LogSettingsPage.xaml:345 AutomationProperties.Name | 高·需确认·无障碍 |
| W585 设置 · Header | 下载并发 | 设置下载请求数上限 | ① 保留原名　② 下载并发上限　③ 同时下载请求数 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/LogSettingsPage.xaml:347 Header，Views/LogSettingsPage.xaml:353 AutomationProperties.Name | 高·需确认·无障碍 |
| W586 设置 · 动态文案 | 新目录: {target}↵↵ ／ 书源文件、下载的书、登录头和运行记录会一起搬过去; ／ 新目录里已有同名内容的会留在原处不覆盖。↵↵ ／ 搬家期间请等待完成提示, 不要关闭应用。 | 解释迁移范围和同名文件保留 | ① 保留原名　② 数据将移至{target}，同名内容留在原处，完成前请勿关闭。　③ 将书源、书籍、登录头和记录移到{target}，冲突项保留原处，迁移完成前请等待。 | 保留原名 | 否 | 已能解释迁移范围和同名文件保留，现有变量保留了定位所需的信息。 | Views/LogSettingsPage.xaml.cs:241，Views/LogSettingsPage.xaml.cs:242，Views/LogSettingsPage.xaml.cs:243，Views/LogSettingsPage.xaml.cs:244 | 高·需确认·路径 |
| W587 设置 · 动态文案 | 开始搬家 | 确认移动数据文件 | ① 保留原名　② 开始迁移　③ 移到新目录 | 保留原名 | 否 | 结合所在区域可直接确认移动数据文件，扩写会增加阅读负担。 | Views/LogSettingsPage.xaml.cs:245 | 高·需确认·数据迁移确认框 |
| W588 设置 · 动态文案 | 将删除: 校验产生的中间文件、校验记录、上次的选择和选项。↵ ／ 保留: 书源文件、书源勾选清单、登录头、已下载的书。↵ ／ 清除后需要重新校验书源。 | 确认删除校验记录及选择 | ① 保留原名　② 清除校验中间文件、记录、选择和选项，保留书源清单、文件、登录头和书籍，需重新校验。　③ 保留书源及勾选清单、登录头和书籍。删除校验记录、缓存与上次选项后需重校。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/LogSettingsPage.xaml.cs:260，Views/LogSettingsPage.xaml.cs:261，Views/LogSettingsPage.xaml.cs:262 | 高·需确认·删除 |
| W589 设置 · 动态文案 | 将删除: 登录头、Cookie、抓取浏览器配置、全部书源文件 (内置和你导入的)、运行记录。↵ ／ 删除后书源恢复成出厂自带的那一份。↵ ／ 保留: 已下载的书。 | 确认清除凭据书源和运行记录 | ① 保留原名　② 删除登录头、Cookie、抓取浏览器配置、所有书源文件及记录，恢复内置书源，保留书籍。　③ 仅保留已下载书籍，清除书源文件、登录头、Cookie、抓取浏览器配置及运行记录后恢复内置书源。 | 保留原名 | 待核实 | 引导称首次使用无内置书源，清除数据说明称恢复内置书源。安装和重置条件待核实。 | Views/LogSettingsPage.xaml.cs:268，Views/LogSettingsPage.xaml.cs:269，Views/LogSettingsPage.xaml.cs:270 | 高·需确认·删除 |
| W590 设置 · 动态文案 | 未连接 | 表示还未连接服务 | ① 保留原名　② 尚未连接　③ 等待连接 | 保留原名 | 否 | 结合所在区域可直接表示还未连接服务，扩写会增加阅读负担。 | ViewModels/LogSettingsViewModel.cs:25 _backendVersion，ViewModels/LogSettingsViewModel.cs:26 _jsEngineStatus | 高·需确认·复用 |
| W591 设置 · 动态文案 | 后端未连接 | 说明服务连接状态 | ① 保留原名　② 服务未连接　③ 后端离线 | 保留原名 | 否 | 已能说明服务连接状态，用词与相邻操作一致。 | ViewModels/LogSettingsViewModel.cs:95 DataDirDisplay | 低 |
| W592 设置 · 动态文案 | 正在更改数据目录… | 表示数据迁移中 | ① 保留原名　② 正在迁移数据…　③ 正在切换数据目录… | 保留原名 | 否 | 已能表示数据迁移中，用词与相邻操作一致。 | ViewModels/LogSettingsViewModel.cs:117 | 低 |
| W593 设置 · 动态文案 | 正在清除缓存… | 表示校验缓存清理中 | ① 保留原名　② 正在删除校验缓存…　③ 正在清理校验记录… | 保留原名 | 否 | 已能表示校验缓存清理中，用词与相邻操作一致。 | ViewModels/LogSettingsViewModel.cs:118 | 低 |
| W594 设置 · 动态文案 | 正在清除数据… | 表示本地数据重置中 | ① 保留原名　② 正在清理本地数据…　③ 正在重置数据… | 保留原名 | 否 | 已能表示本地数据重置中，用词与相邻操作一致。 | ViewModels/LogSettingsViewModel.cs:119 | 低 |
| W595 设置 · 动态文案 | 正在执行… | 提示设置操作尚未结束 | ① 保留原名　② 正在处理…　③ 操作进行中… | 保留原名 | 否 | 已能提示设置操作尚未结束，用词与相邻操作一致。 | ViewModels/LogSettingsViewModel.cs:120 | 低 |
| W596 设置 · 动态文案 | 未知 | 提示引擎状态未确定 | ① 保留原名　② 暂无法判断　③ 状态待查 | 保留原名 | 否 | 结合所在区域可直接提示引擎状态未确定，扩写会增加阅读负担。 | ViewModels/LogSettingsViewModel.cs:186 BackendVersion，ViewModels/LogSettingsViewModel.cs:236 | 高·需确认·复用 |
| W597 设置 · 动态文案 | 可用 | 标记脚本引擎正常 | ① 保留原名　② 已就绪　③ 可运行脚本 | 保留原名 | 否 | 结合所在区域可直接标记脚本引擎正常，扩写会增加阅读负担。 | ViewModels/LogSettingsViewModel.cs:187 JsEngineStatus | 低 |
| W598 设置 · 动态文案 | 不可用 | 标记脚本引擎无法使用 | ① 保留原名　② 无法执行脚本　③ 引擎不可用 | 保留原名 | 否 | 结合所在区域可直接标记脚本引擎无法使用，扩写会增加阅读负担。 | ViewModels/LogSettingsViewModel.cs:187 JsEngineStatus | 低 |

### 书源（57）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W109 书源 · Text | 书源管理 | 展示书源文件和校验操作 | ① 保留原名　② 书源清单　③ 书源文件与校验 | 保留原名 | 否 | 结合所在区域可直接展示书源文件和校验操作，扩写会增加阅读负担。 | Views/SourcesPage.xaml:35 Text | 低 |
| W110 书源 · Text | 校验书源文件、查看有效/失效源、移出或添加书源。校验进行中切换页面不中断。 | 说明清单操作及后台校验 | ① 保留原名　② 可添加或移出书源，查看有效和失效统计。切换页面时校验继续。　③ 在这里校验书源并调整清单，离开本页仍会继续校验。 | 保留原名 | 否 | 现有说明能说明清单操作及后台校验，没有发现会引错操作的信息。 | Views/SourcesPage.xaml:40 Text | 低 |
| W111 书源 · Content | 清除校验结果 | 清除有效表和深度判定 | ① 保留原名　② 删除校验记录　③ 重置书源校验结果 | 保留原名 | 否 | 已能清除有效表和深度判定，用词与相邻操作一致。 | Views/SourcesPage.xaml:47 Content，Views/SourcesPage.xaml:50 AutomationProperties.Name，Views/SourcesPage.xaml.cs:108 | 高·需确认·确认框 |
| W112 书源 · ToolTipService.ToolTip | 删除校验产生的有效/失效表与深度判定, 搜索恢复使用原始书源文件; 不影响书源文件、登录头和已下载的书。 | 说明清除后搜索范围 | ① 保留原名　② 删除校验表及深度判定后，搜索将使用原始文件。保留书源、登录头和下载内容。　③ 恢复全量书源搜索，清除校验数据，保留原文件、登录头和书籍。 | 保留原名 | 否 | 现有说明能说明清除后搜索范围，没有发现会引错操作的信息。 | Views/SourcesPage.xaml:49 ToolTipService.ToolTip | 高·需确认·确认框 |
| W113 书源 · Content | 深度校验 | 对有效源追加可用性检查 | ① 保留原名　② 深度校验书源　③ 追加试搜和分类检测 | 保留原名 | 否 | 结合所在区域可直接对有效源追加可用性检查，扩写会增加阅读负担。 | Views/SourcesPage.xaml:53 Content | 低 |
| W114 书源 · ToolTipService.ToolTip | 勾选后校验会对有效源追加试搜+分类探测, 耗时明显更长 | 解释深度校验额外耗时 | ① 保留原名　② 对有效书源试搜并探测分类，耗时更长。　③ 勾选后增加搜索和分类测试，校验时间会明显延长。 | 保留原名 | 否 | 现有说明能解释深度校验额外耗时，没有发现会引错操作的信息。 | Views/SourcesPage.xaml:58 ToolTipService.ToolTip | 低 |
| W115 书源 · AutomationProperties.Name | 深度校验选项 | 标识深度检查开关 | ① 保留原名　② 启用深度校验　③ 深度校验书源 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/SourcesPage.xaml:59 AutomationProperties.Name | 高·需确认·无障碍 |
| W116 书源 · AutomationProperties.Name | 校验书源 | 启动清单校验 | ① 保留原名　② 开始校验　③ 检查所列书源 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/SourcesPage.xaml:65 AutomationProperties.Name，ViewModels/SourcesViewModel.cs:86 | 高·需确认·无障碍 |
| W117 书源 · AutomationProperties.Name | 恢复已移出 | 重新纳入已移出的书源文件 | ① 保留原名　② 恢复已移出的文件　③ 重新加入已移出的书源 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/SourcesPage.xaml:94 AutomationProperties.Name，Views/SourcesPage.xaml:98 Text | 高·需确认·无障碍 |
| W118 书源 · AutomationProperties.Name | 添加书源文件 | 选择文件加入书源清单 | ① 保留原名　② 导入书源文件　③ 选择书源JSON | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/SourcesPage.xaml:102 AutomationProperties.Name，Views/SourcesPage.xaml:106 Text | 高·需确认·无障碍 |
| W119 书源 · Text | 正在加载书源清单… | 提示正在读取清单 | ① 保留原名　② 正在读取书源文件列表…　③ 正在获取书源清单… | 保留原名 | 否 | 已能提示正在读取清单，用词与相邻操作一致。 | Views/SourcesPage.xaml:113 Text | 低 |
| W120 书源 · Text | 文件名 | 标明书源文件名称 | ① 保留原名　② 书源文件名　③ 文件 | 保留原名 | 否 | 结合所在区域可直接标明书源文件名称，扩写会增加阅读负担。 | Views/SourcesPage.xaml:127 Text | 低 |
| W121 书源 · Text | 源数 | 显示每个文件包含的书源数量 | ① 保留原名　② 书源数　③ 书源总数 | 保留原名 | 否 | 结合所在区域可直接显示每个文件包含的书源数量，扩写会增加阅读负担。 | Views/SourcesPage.xaml:130 Text | 低 |
| W122 书源 · Text | 状态 | 展示文件是否在清单内 | ① 保留原名　② 清单状态　③ 文件状态 | 保留原名 | 否 | 结合所在区域可直接展示文件是否在清单内，扩写会增加阅读负担。 | Views/SourcesPage.xaml:133 Text | 低 |
| W123 书源 · Text | 操作 | 放置文件级命令 | ① 保留原名　② 文件操作　③ 可用操作 | 保留原名 | 否 | 结合所在区域可直接放置文件级命令，扩写会增加阅读负担。 | Views/SourcesPage.xaml:136 Text | 低 |
| W124 书源 · Content | 移出清单 | 将文件排除出搜索和校验 | ① 保留原名　② 从清单移出　③ 停用此文件 | 保留原名 | 否 | 结合所在区域可直接将文件排除出搜索和校验，扩写会增加阅读负担。 | Views/SourcesPage.xaml:188 Content，Views/SourcesPage.xaml:192 AutomationProperties.Name，Views/SourcesPage.xaml.cs:156，Views/SourcesPage.xaml.cs:159 | 高·需确认·复用 |
| W125 书源 · Text | 校验 | 展示文件校验结果 | ① 保留原名　② 校验结果　③ 有效与失效 | 保留原名 | 否 | 结合所在区域可直接展示文件校验结果，扩写会增加阅读负担。 | Views/SourcesPage.xaml:210 Text | 低 |
| W126 书源 · Text | 逐文件进度 | 展示各文件的检测进度 | ① 保留原名　② 文件校验进度　③ 各文件进度 | 保留原名 | 否 | 已能展示各文件的检测进度，用词与相邻操作一致。 | Views/SourcesPage.xaml:227 Text | 低 |
| W127 书源 · 动态文案 | 就绪 | 等待书源操作 | ① 保留原名　② 可以校验　③ 等待操作 | 保留原名 | 否 | 结合所在区域可直接等待书源操作，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:37 _verifyStatus | 低 |
| W128 书源 · 动态文案 | 停止中… | 等待书源校验中止 | ① 保留原名　② 正在停止校验…　③ 正在结束检查… | 保留原名 | 否 | 结合所在区域可直接等待书源校验中止，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:85 | 低 |
| W129 书源 · 动态文案 | 停止 | 中止正在执行的书源校验 | ① 保留原名　② 停止校验　③ 中止检查 | 保留原名 | 否 | 结合所在区域可直接中止正在执行的书源校验，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:85 | 低 |
| W130 书源 · 动态文案 | 书源文件 ({SourceFiles.Count}) | 显示书源文件数 | ① 保留原名　② 清单文件（{SourceFiles.Count}）　③ 共{SourceFiles.Count}个书源文件 | 保留原名 | 否 | 已能显示书源文件数，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:144 FileCountText | 低 |
| W131 书源 · 动态文案 | 失效原因:  | 引出书源失败详情 | ① 保留原名　② 失效原因如下：　③ 失败原因： | 保留原名 | 否 | 已能引出书源失败详情，用词与相邻操作一致。 | ViewModels/SourcesViewModel.cs:243 | 低 |
| W132 书源 · 动态文案 | 可搜 | 标记试搜成功 | ① 保留原名　② 试搜通过　③ 搜索可用 | 保留原名 | 否 | 结合所在区域可直接标记试搜成功，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:253 | 低 |
| W133 书源 · 动态文案 | 空转 | 标记试搜未返回结果 | ① 保留原名　② 试搜无结果　③ 试搜未命中书籍 | 试搜无结果 | 需确认 | search_no_result 表示没有搜到书。“空转”难以区分无结果和试搜出错。 | ViewModels/SourcesViewModel.cs:253 | 高·需确认·SourcesViewModelTests.cs:132 断言“空转”。 |
| W134 书源 · 动态文案 | 试搜失败 | 标记试搜出错 | ① 保留原名　② 搜索测试失败　③ 未通过试搜 | 保留原名 | 否 | 结合所在区域可直接标记试搜出错，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:254 | 低 |
| W135 书源 · 动态文案 | 正文可用 | 标记书源正文可用 | ① 保留原名　② 正文可读　③ 能获取正文 | 保留原名 | 否 | 结合所在区域可直接标记书源正文可用，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:254 | 低 |
| W136 书源 · 动态文案 | 正文失效 | 标记正文抓取失败 | ① 保留原名　② 正文不可用　③ 正文获取失败 | 保留原名 | 否 | 结合所在区域可直接标记正文抓取失败，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:255 | 低 |
| W137 书源 · 动态文案 | 深度:  | 引出深入探测结果 | ① 保留原名　② 深度校验：　③ 深度检测结果： | 保留原名 | 否 | 结合所在区域可直接引出深入探测结果，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:267 | 低 |
| W138 书源 · 动态文案 | 书源文件已变更, 此校验结果已过期: 搜索正在使用全量表, 重校验后恢复有效表。 | 说明文件更新后的校验失效 | ① 保留原名　② 书源已更新，搜索暂用全部书源。重新校验后只用有效源。　③ 校验已过期，请重新校验以恢复有效源筛选。 | 保留原名 | 否 | 现有说明能说明文件更新后的校验失效，没有发现会引错操作的信息。 | ViewModels/SourcesViewModel.cs:273 | 低 |
| W139 书源 · 动态文案 | 连不上 | 标记网站连接失败 | ① 保留原名　② 无法连接　③ 连接失败 | 保留原名 | 否 | 结合所在区域可直接标记网站连接失败，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:285 | 低 |
| W140 书源 · 动态文案 | 超时 | 标记连接超时 | ① 保留原名　② 请求超时　③ 等待超时 | 保留原名 | 否 | 结合所在区域可直接标记连接超时，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:286 | 低 |
| W141 书源 · 动态文案 | 无URL | 标记缺少地址 | ① 保留原名　② 缺少网址　③ 未提供URL | 保留原名 | 否 | 结合所在区域可直接标记缺少地址，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:287 | 低 |
| W142 书源 · 动态文案 | 深度校验准备中… | 提示深度校验准备中 | ① 保留原名　② 正在准备深度校验…　③ 正在准备试搜和分类检测… | 保留原名 | 否 | 已能准备追加试搜检查，用词与相邻操作一致。 | ViewModels/SourcesViewModel.cs:319 VerifyStatus | 低 |
| W143 书源 · 动态文案 | 准备校验书源文件… | 准备校验书源文件 | ① 保留原名　② 正在准备书源校验…　③ 即将检查书源文件… | 保留原名 | 否 | 已能准备校验书源文件，用词与相邻操作一致。 | ViewModels/SourcesViewModel.cs:319 VerifyStatus | 低 |
| W144 书源 · 动态文案 | 文件 {e.FileIndex}/{e.FileCount} · {e.FileName} | 显示当前校验文件 | ① 保留原名　② 正在检查{e.FileName}（{e.FileIndex}/{e.FileCount}）　③ 第{e.FileIndex}个文件：{e.FileName}（共{e.FileCount}个） | 保留原名 | 否 | 已能显示当前校验文件，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:377 VerifyStatus | 低 |
| W145 书源 · 动态文案 | 文件 {e.FileIndex}/{e.FileCount} · 探测 {e.Done}/{e.Total} · 有效 {e.OkCount} · 失效 {e.BadCount} | 汇报文件探测进度及结果 | ① 保留原名　② 已测{e.Done}/{e.Total}，有效{e.OkCount}，失效{e.BadCount}（文件{e.FileIndex}/{e.FileCount}）　③ 文件{e.FileIndex}/{e.FileCount}：有效{e.OkCount}，失效{e.BadCount}，进度{e.Done}/{e.Total} | 保留原名 | 否 | 已能汇报文件探测进度及结果，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:384 VerifyStatus | 低 |
| W146 书源 · 动态文案 | 校验中 | 显示文件检测进行中 | ① 保留原名　② 正在检查　③ 检测中 | 保留原名 | 否 | 结合所在区域可直接显示文件检测进行中，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:407 vf.Status | 低 |
| W147 书源 · 动态文案 | 完成 | 标记文件校验结束 | ① 保留原名　② 校验完成　③ 已检查 | 保留原名 | 否 | 结合所在区域可直接标记文件校验结束，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:426 vf.Status | 低 |
| W148 书源 · 动态文案 | {e.FileName} 完成 · 有效 {e.OkCount} · 失效 {e.BadCount} (耗时 {e.ElapsedSeconds:0.0}s) | 汇总单文件耗时和结果 | ① 保留原名　② {e.FileName}：有效{e.OkCount}，失效{e.BadCount}，用时{e.ElapsedSeconds:0.0}秒　③ {e.ElapsedSeconds:0.0}秒完成{e.FileName}，可用{e.OkCount}，失效{e.BadCount} | 保留原名 | 否 | 已能汇总单文件耗时和结果，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:429 VerifyStatus | 低 |
| W149 书源 · 动态文案 | 深度校验 文件 {e.FileIndex}/{e.FileCount} · {e.FileName} · {e.Phase} ({e.Done}/{e.Total}) | 显示深度检查阶段 | ① 保留原名　② 文件{e.FileIndex}/{e.FileCount}·{e.FileName}：{e.Phase}{e.Done}/{e.Total}　③ {e.Phase}进度{e.Done}/{e.Total}·深度校验{e.FileName}（{e.FileIndex}/{e.FileCount}） | 保留原名 | 否 | 已能显示深度检查阶段，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:436 VerifyStatus | 低 |
| W150 书源 · 动态文案 | 校验已停止 · {e.FileCount} 文件 · 有效 {e.TotalOk} · 失效 {e.TotalBad} | 汇总停止时的有效和失效数 | ① 保留原名　② 已停止检查{e.FileCount}个文件，有效{e.TotalOk}，失效{e.TotalBad}　③ 校验中止·文件{e.FileCount}·有效{e.TotalOk}·失效{e.TotalBad} | 保留原名 | 否 | 已能汇总停止时的有效和失效数，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:458 VerifyStatus | 低 |
| W151 书源 · 动态文案 | 校验结束 · {e.FileCount} 文件 · 有效 {e.TotalOk} · 失效 {e.TotalBad} (耗时 {e.ElapsedSeconds:0.0}s) | 汇总最终统计和耗时 | ① 保留原名　② 已查{e.FileCount}个文件，有效{e.TotalOk}，失效{e.TotalBad}，耗时{e.ElapsedSeconds:0.0}秒　③ 用时{e.ElapsedSeconds:0.0}秒·文件{e.FileCount}·有效{e.TotalOk}·失效{e.TotalBad} | 保留原名 | 否 | 已能汇总最终统计和耗时，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:463 VerifyStatus | 低 |
| W152 书源 · 动态文案 | 清单内 | 标识文件已纳入 | ① 保留原名　② 已在清单　③ 参与搜索 | 保留原名 | 否 | 结合所在区域可直接标识文件已纳入，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:605 CheckedText | 低 |
| W153 书源 · 动态文案 | 未入清单 | 标识清单外文件 | ① 保留原名　② 未加入　③ 已排除 | 保留原名 | 否 | 结合所在区域可直接标识清单外文件，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:605 CheckedText | 低 |
| W154 书源 · 动态文案 | 文件缺失 | 标识无法找到文件 | ① 保留原名　② 找不到文件　③ 文件不存在 | 保留原名 | 否 | 结合所在区域可直接标识无法找到文件，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:694 | 低 |
| W155 书源 · 动态文案 | 校验中… | 标记文件正在接受校验 | ① 保留原名　② 正在校验…　③ 检查中… | 保留原名 | 否 | 结合所在区域可直接标记文件正在接受校验，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:699 VerifyState.Verifying | 低 |
| W156 书源 · 动态文案 | 有效 {GoodCount} · 失效 {BadCount} | 统计文件内可用性 | ① 保留原名　② 可用{GoodCount}·失效{BadCount}　③ 有效源{GoodCount}个，失效源{BadCount}个 | 保留原名 | 否 | 已能统计文件内可用性，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:700 VerifyState.Done | 低 |
| W157 书源 · 动态文案 |  · 已过期 | 标记统计结果已失效 | ① 保留原名　② 需重新校验　③ 结果已过期 | 保留原名 | 否 | 已能标记统计结果已失效，用词与相邻操作一致。 | ViewModels/SourcesViewModel.cs:702 | 低 |
| W158 书源 · 动态文案 | 已中止 | 表示校验提前中止 | ① 保留原名　② 已停止　③ 校验中止 | 保留原名 | 否 | 结合所在区域可直接表示校验提前中止，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:703 VerifyState.Aborted | 低 |
| W159 书源 · 动态文案 | 校验失败 | 提示文件检测出错 | ① 保留原名　② 检查失败　③ 未能完成校验 | 保留原名 | 否 | 结合所在区域可直接提示文件检测出错，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:704 VerifyState.Failed | 低 |
| W160 书源 · 动态文案 | 未校验 | 标明缺少检测结果 | ① 保留原名　② 尚未检查　③ 待校验 | 保留原名 | 否 | 结合所在区域可直接标明缺少检测结果，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:705 | 低 |
| W161 书源 · 动态文案 | 等待 | 表示文件正在排队 | ① 保留原名　② 等待校验　③ 排队中 | 保留原名 | 否 | 结合所在区域可直接表示文件正在排队，扩写会增加阅读负担。 | ViewModels/SourcesViewModel.cs:729 _status | 低 |
| W162 书源 · 动态文案 | [{Index}] {Name} · 有效 {OkCount} · 失效 {BadCount} · {Status} | 汇报分文件进度 | ① 保留原名　② {Name}（{Index}）·{Status}·有效{OkCount}·失效{BadCount}　③ 第{Index}项{Status}：{Name}，可用{OkCount}，失效{BadCount} | 保留原名 | 否 | 已能汇报分文件进度，现有变量保留了定位所需的信息。 | ViewModels/SourcesViewModel.cs:797 Line | 高·需确认·运行日志及筛选 |
| W163 书源 · 动态文案 | 删除校验产生的数据(有效表/失效表/深度判定), 搜索恢复使用你提供的原始书源文件。↵ ／ 不影响书源文件本身、登录头和已下载的书; 想恢复统计需重新校验。 | 确认恢复原始书源搜索 | ① 保留原名　② 删除有效表、失效表和深度结果，恢复全量搜索。保留原文件、登录头和书籍，统计需重建。　③ 清除后按原始书源搜索。书源文件、登录头和书籍保留，重新校验可恢复统计。 | 保留原名 | 否 | 现有说明能确认恢复原始书源搜索，没有发现会引错操作的信息。 | Views/SourcesPage.xaml.cs:109，Views/SourcesPage.xaml.cs:110 | 高·需确认·确认框 |
| W164 书源 · 动态文案 | 清除 | 确认清理校验记录 | ① 保留原名　② 确认清除　③ 清除结果 | 保留原名 | 否 | 结合所在区域可直接确认清理校验记录，扩写会增加阅读负担。 | Views/SourcesPage.xaml.cs:111 | 高·需确认·确认框 |
| W165 书源 · 动态文案 | 把「{item.Name}」从书源勾选清单里移出, 它不再参与校验和搜索。↵ ／ 磁盘上的书源文件不会删除, 想用回来点「添加书源文件」重新选它。 | 说明移出后的影响和恢复办法 | ① 保留原名　② 移出「{item.Name}」后停止搜索和校验，保留文件。可点「添加书源文件」恢复。　③ 将「{item.Name}」排除出校验和搜索？文件保留，可重新添加。 | 保留原名 | 否 | 已能说明移出后的影响和恢复办法，现有变量保留了定位所需的信息。 | Views/SourcesPage.xaml.cs:157，Views/SourcesPage.xaml.cs:158 | 高·需确认·确认框 |

### 日志 · 书源（20）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W166 日志 · 书源 · 动态文案 | [失败] 后端未运行, 无法校验。 | 提示服务未启动阻断书源操作 | ① 保留原名　② [失败]请先启动服务再{操作}{原因}　③ [失败]暂时无法{操作}，后端未运行{原因} | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示服务未启动阻断书源操作的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:57 | 高·需确认·日志或诊断提示 |
| W167 日志 · 书源 · 动态文案 | [失败] 后端未运行, 无法清除。 | 提示服务未启动阻断书源操作 | ① 保留原名　② [失败]请先启动服务再{操作}{原因}　③ [失败]暂时无法{操作}，后端未运行{原因} | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示服务未启动阻断书源操作的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:103 | 高·需确认·日志或诊断提示 |
| W168 日志 · 书源 · 动态文案 | [失败] 后端未运行, 无法恢复清单。 | 提示服务未启动阻断书源操作 | ① 保留原名　② [失败]请先启动服务再{操作}{原因}　③ [失败]暂时无法{操作}，后端未运行{原因} | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示服务未启动阻断书源操作的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:133 | 高·需确认·日志或诊断提示 |
| W169 日志 · 书源 · 动态文案 | [失败] 后端未运行, 无法移出清单。 | 提示服务未启动阻断书源操作 | ① 保留原名　② [失败]请先启动服务再{操作}{原因}　③ [失败]暂时无法{操作}，后端未运行{原因} | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示服务未启动阻断书源操作的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:151 | 高·需确认·日志或诊断提示 |
| W170 日志 · 书源 · 动态文案 | [失败] 后端未运行, 无法添加书源文件。 | 提示服务未启动阻断书源操作 | ① 保留原名　② [失败]请先启动服务再{操作}{原因}　③ [失败]暂时无法{操作}，后端未运行{原因} | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示服务未启动阻断书源操作的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:179 | 高·需确认·日志或诊断提示 |
| W171 日志 · 书源 · 动态文案 | [失败] 后端未运行, 无法刷新书源清单 ({why})。 | 提示服务未启动阻断书源操作 | ① 保留原名　② [失败]请先启动服务再{操作}{原因}　③ [失败]暂时无法{操作}，后端未运行{原因} | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示服务未启动阻断书源操作的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:231 | 高·需确认·日志或诊断提示 |
| W478 日志 · 书源 · 动态文案 | · 书源清单: {result.Checked.Count} 个文件 · 目录 {result.Dir} ／ （{hidden} 个已移出清单, 未显示） | 统计清单和隐藏文件 | ① 保留原名　② 书源目录{result.Dir}·选中{result.Checked.Count}个{隐藏数}　③ 已选{result.Checked.Count}个文件·{result.Dir}{隐藏数} | 保留原名 | 否 | 日志中的“· 书源清单: {resul”可用于定位统计清单和隐藏文件的环节，需沿用原级别及操作名。 | ViewModels/SourcesViewModel.cs:198，ViewModels/SourcesViewModel.cs:199 | 高·需确认·日志或诊断提示 |
| W479 日志 · 书源 · 动态文案 | · 书源清单读取失败, 保持现有清单。 | 提醒书源加载失败沿用旧清单 | ① 保留原名　② 书源读取失败，继续使用现有清单。　③ 无法更新清单，保留原有书源。 | 保留原名 | 否 | 日志中的“· 书源清单读取失败, 保持”可用于定位提醒书源加载失败沿用旧清单的环节，需沿用原级别及操作名。 | ViewModels/SourcesViewModel.cs:295 | 高·需确认·日志或诊断提示 |
| W480 日志 · 书源 · 动态文案 | [开始] {(deep ? "深度校验" : "校验")}书源文件… | 记录开始的校验类别 | ① 保留原名　② [开始]{方式}书源　③ [开始]书源文件检查·{方式} | 保留原名 | 否 | 日志中的“[开始] {(deep ? ”可用于定位记录开始的校验类别的环节，需沿用原级别及操作名。 | ViewModels/SourcesViewModel.cs:320 | 高·需确认·日志或诊断提示 |
| W481 日志 · 书源 · 动态文案 | [开始] 校验文件 [{e.FileIndex}/{e.FileCount}] {e.FileName} | 记录单个文件开始校验 | ① 保留原名　② [开始]{e.FileName}·第{e.FileIndex}/{e.FileCount}个文件　③ [开始]正在检查{e.FileName}（{e.FileIndex}/{e.FileCount}） | 保留原名 | 否 | 日志中的“[开始] 校验文件 [{e.”可用于定位记录单个文件开始校验的环节，需沿用原级别及操作名。 | ViewModels/SourcesViewModel.cs:378 | 高·需确认·日志或诊断提示 |
| W482 日志 · 书源 · 动态文案 | [完成] {e.FileName} 校验完成: 有效 {e.OkCount} · 失效 {e.BadCount} (耗时 {e.ElapsedSeconds:0.0}s) | 记录单文件校验结束 | ① 保留原名　② [完成]{e.FileName}有效{e.OkCount}，失效{e.BadCount}，用时{e.ElapsedSeconds:0.0}秒　③ [完成]{e.FileName}·耗时{e.ElapsedSeconds:0.0}秒·可用{e.OkCount}·失效{e.BadCount} | 保留原名 | 否 | 日志中的“[完成] {e.FileNa”可用于定位记录单文件校验结束的环节，需沿用原级别及操作名。 | ViewModels/SourcesViewModel.cs:430 | 高·需确认·日志或诊断提示 |
| W483 日志 · 书源 · 动态文案 | [注意] 校验已停止 · 有效 {e.TotalOk} · 失效 {e.TotalBad} | 汇总校验终态及有效失效数量 | ① 保留原名　② {终态}·有效{e.TotalOk}·失效{e.TotalBad}　③ 校验{终态}，可用{e.TotalOk}个，失效{e.TotalBad}个 | 保留原名 | 否 | 日志中的“[注意] 校验已停止 · 有”可用于定位汇总校验终态及有效失效数量的环节，需沿用原级别及操作名。 | ViewModels/SourcesViewModel.cs:459 | 高·需确认·日志或诊断提示 |
| W484 日志 · 书源 · 动态文案 | [完成] 校验结束 · 有效 {e.TotalOk} · 失效 {e.TotalBad} (耗时 {e.ElapsedSeconds:0.0}s) | 汇总校验终态及有效失效数量 | ① 保留原名　② {终态}·有效{e.TotalOk}·失效{e.TotalBad}　③ 校验{终态}，可用{e.TotalOk}个，失效{e.TotalBad}个 | 保留原名 | 否 | 日志中的“[完成] 校验结束 · 有效”可用于定位汇总校验终态及有效失效数量的环节，需沿用原级别及操作名。 | ViewModels/SourcesViewModel.cs:464 | 高·需确认·日志或诊断提示 |
| W508 日志 · 书源 · 动态文案 | [失败] 书源清单还没加载好, 无法校验。 | 提示书源清单还在读取 | ① 保留原名　② [失败]请等待书源清单加载完成。　③ [失败]清单尚未就绪，稍后再试。 | 保留原名 | 否 | 日志中的“[失败] 书源清单还没加载好”可用于定位提示书源清单还在读取的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:63 | 高·需确认·日志或诊断提示 |
| W509 日志 · 书源 · 动态文案 | [操作] 已请求停止校验… | 提示已请求终止校验 | ① 保留原名　② [操作]已申请停止校验…　③ [操作]正在停止书源校验… | 保留原名 | 否 | 日志中的“[操作] 已请求停止校验…”可用于定位提示已请求终止校验的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:89 | 高·需确认·日志或诊断提示 |
| W510 日志 · 书源 · 动态文案 | [操作] 已清除校验结果, 书源恢复为原始全量文件。 | 告知搜索恢复全量表 | ① 保留原名　② [操作]已恢复全量书源，校验结果已清除。　③ [操作]校验结果已清除，搜索改用原始书源。 | 保留原名 | 否 | 日志中的“[操作] 已清除校验结果, ”可用于定位告知搜索恢复全量表的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:117 | 高·需确认·日志或诊断提示 |
| W511 日志 · 书源 · 动态文案 | [操作] 移出清单: {item.Name} | 记录排除的书源文件 | ① 保留原名　② [操作]已请求移出{item.Name}　③ [操作]从清单排除{item.Name} | 保留原名 | 否 | 日志中的“[操作] 移出清单: {it”可用于定位记录排除的书源文件的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:165 | 高·需确认·日志或诊断提示 |
| W512 日志 · 书源 · 动态文案 | [操作] 添加书源文件: {string.Join(" · ", paths)} | 列出加入清单的书源文件 | ① 保留原名　② [操作]已请求添加书源：{文件列表}　③ [操作]加入书源清单：{文件列表} | 保留原名 | 否 | 日志中的“[操作] 添加书源文件: {”可用于定位列出加入清单的书源文件的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:189 | 高·需确认·日志或诊断提示 |
| W513 日志 · 书源 · 动态文案 | [失败] 文件选择器不可用: {ex.Message} | 提示无法打开导入文件选择器 | ① 保留原名　② [失败]无法选择文件：{ex.Message}　③ [失败]文件选择器打开失败：{ex.Message} | 保留原名 | 否 | 日志中的“[失败] 文件选择器不可用:”可用于定位提示无法打开导入文件选择器的环节，需沿用原级别及操作名。 | Views/SourcesPage.xaml.cs:219 | 高·需确认·日志或诊断提示 |
| W722 日志 · 书源 · 动态文案 | [失败]  | 标记校验报告及书源错误 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/SourcesViewModel.cs:368 | 高·需确认·日志或诊断提示 |

### 下载（35）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W172 下载 · Text | 下载目录里已有的书。双击或右键某一行可打开、定位或删除。「修复版」页签列出生成的修复成品。 | 解释文件操作和两个页签 | ① 保留原名　② 双击打开书籍，右键可打开、定位或删除。「修复版」列出生成的修复文件。　③ 「修复版」列出修复文件。双击打开书籍，定位和删除请使用右键菜单。 | 双击打开书籍，右键可打开、定位或删除。「修复版」列出生成的修复文件。 | 是 | 双击只打开文件，定位和删除在右键菜单。 | Views/DownloadsPage.xaml:37 Text | 低。DownloadsPage.xaml.cs:149 绑定打开操作。 |
| W173 下载 · Text | 已下载 | 列出下载的原始书籍 | ① 保留原名　② 下载原版　③ 原始文件 | 保留原名 | 否 | 结合所在区域可直接列出下载的原始书籍，扩写会增加阅读负担。 | Views/DownloadsPage.xaml:42 Text，ViewModels/DownloadsViewModel.cs:90 ModeLabel | 高·需确认·复用 |
| W174 下载 · Text | 修复版 | 列出修复生成的新文件 | ① 保留原名　② 修复成品　③ 修复后文件 | 保留原名 | 否 | 与生成修复文件的页签、下载说明及结果提示一致。 | Views/DownloadsPage.xaml:43 Text，ViewModels/DownloadsViewModel.cs:90 ModeLabel，Views/DownloadsPage.xaml.cs:218 | 高·需确认·复用 |
| W175 下载 · Label | 刷新 | 重新读取当前目录 | ① 保留原名　② 刷新列表　③ 重新加载 | 保留原名 | 否 | 结合所在区域可直接重新读取当前目录，扩写会增加阅读负担。 | Views/DownloadsPage.xaml:49 Label | 低 |
| W176 下载 · Label | 打开下载目录 | 在文件管理器打开下载目录 | ① 保留原名　② 打开下载文件夹　③ 前往下载目录 | 保留原名 | 否 | 已能在文件管理器打开下载目录，用词与相邻操作一致。 | Views/DownloadsPage.xaml:50 Label | 低 |
| W177 下载 · Label | 删除选中 | 批量删除选中文件 | ① 保留原名　② 删除所选书籍　③ 删除勾选文件 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/DownloadsPage.xaml:51 Label | 高·需确认·删除 |
| W178 下载 · Text | 打开 | 打开当前行书籍 | ① 保留原名　② 打开书籍　③ 阅读此书 | 保留原名 | 否 | 结合所在区域可直接打开当前行书籍，扩写会增加阅读负担。 | Views/DownloadsPage.xaml:71 Text | 低 |
| W179 下载 · Text | 打开所在文件夹 | 定位到书籍所在目录 | ① 保留原名　② 定位文件　③ 在文件夹中查看 | 保留原名 | 否 | 已能定位到书籍所在目录，用词与相邻操作一致。 | Views/DownloadsPage.xaml:72 Text | 低 |
| W180 下载 · Text | 查看修复旁注 | 展示修复决策细节 | ① 保留原名　② 查看修复记录　③ 查看修改依据 | 保留原名 | 否 | 已能展示修复决策细节，用词与相邻操作一致。 | Views/DownloadsPage.xaml:73 Text，Views/DownloadsPage.xaml:121 AutomationProperties.Name | 高·需确认·复用 |
| W181 下载 · Text | 删除 | 删除当前行书籍 | ① 保留原名　② 删除这本书　③ 删除文件 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/DownloadsPage.xaml:76 Text | 高·需确认·删除 |
| W182 下载 · Header | 书名 | 显示下载文件对应书名 | ① 保留原名　② 书籍名称　③ 作品名 | 保留原名 | 否 | 结合所在区域可直接显示下载文件对应书名，扩写会增加阅读负担。 | Views/DownloadsPage.xaml:80 Header | 低 |
| W183 下载 · Header | 格式 | 显示书籍文件类型 | ① 保留原名　② 文件格式　③ 文件类型 | 保留原名 | 否 | 结合所在区域可直接显示书籍文件类型，扩写会增加阅读负担。 | Views/DownloadsPage.xaml:90 Header | 低 |
| W184 下载 · Header | 大小 | 显示书籍文件占用空间 | ① 保留原名　② 文件大小　③ 占用空间 | 保留原名 | 否 | 结合所在区域可直接显示书籍文件占用空间，扩写会增加阅读负担。 | Views/DownloadsPage.xaml:103 Header | 低 |
| W185 下载 · Header | 下载时间 | 显示书籍下载日期时间 | ① 保留原名　② 下载于　③ 下载日期 | 保留原名 | 否 | 结合所在区域可直接显示书籍下载日期时间，扩写会增加阅读负担。 | Views/DownloadsPage.xaml:112 Header | 低 |
| W186 下载 · ToolTipService.ToolTip | 查看修复旁注（AI 裁决依据） | 说明旁注包含裁决依据 | ① 保留原名　② 查看修复依据和记录　③ 查看修复旁注及AI判断详情 | 保留原名 | 否 | 已能说明旁注包含裁决依据，用词与相邻操作一致。 | Views/DownloadsPage.xaml:122 ToolTipService.ToolTip | 低 |
| W187 下载 · Text | 还没有下载的书。去「搜索」页挑几本下载吧。 | 提示书目为空并指引下载 | ① 保留原名　② 暂无下载，前往「搜索」选择书籍。　③ 先在「搜索」页下载书籍。 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/DownloadsPage.xaml:133 Text | 高·需确认·跨页操作指引 |
| W188 下载 · 动态文案 | 就绪 | 等待读取书目 | ① 保留原名　② 可以刷新　③ 等待操作 | 保留原名 | 否 | 结合所在区域可直接等待读取书目，扩写会增加阅读负担。 | ViewModels/DownloadsViewModel.cs:22 _status | 低 |
| W189 下载 · 动态文案 | 正在读取下载目录… | 提示文件列表读取中 | ① 保留原名　② 正在加载书目…　③ 正在扫描下载文件夹… | 保留原名 | 否 | 已能提示文件列表读取中，用词与相邻操作一致。 | ViewModels/DownloadsViewModel.cs:127 Status，ViewModels/DownloadsViewModel.cs:134 | 高·需确认·状态 |
| W190 下载 · 动态文案 | 下载目录读取失败 | 提示目录读取异常 | ① 保留原名　② 无法读取下载目录　③ 下载列表加载失败 | 保留原名 | 否 | 已能提示目录读取异常，用词与相邻操作一致。 | ViewModels/DownloadsViewModel.cs:136 Status | 低 |
| W191 下载 · 动态文案 | 下载目录里还没有书 | 表示目录无书 | ① 保留原名　② 下载目录为空　③ 尚无下载书籍 | 保留原名 | 否 | 已能表示目录无书，用词与相邻操作一致。 | ViewModels/DownloadsViewModel.cs:151 Status | 低 |
| W192 下载 · 动态文案 | 共 {Files.Count} 本 | 统计当前页签书目 | ① 保留原名　② 当前列表{Files.Count}本　③ 书籍数量：{Files.Count} | 保留原名 | 否 | 已能统计当前页签书目，现有变量保留了定位所需的信息。 | ViewModels/DownloadsViewModel.cs:151 Status | 低 |
| W193 下载 · 动态文案 | 已删除「{Files[i].Name}」 | 展示删除成功的书名 | ① 保留原名　② 「{Files[i].Name}」已删除　③ 已移除文件「{Files[i].Name}」 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/DownloadsViewModel.cs:216 Status | 高·需确认·删除 |
| W194 下载 · 动态文案 | 操作失败: {message} | 反馈下载页操作错误 | ① 保留原名　② 无法完成操作：{message}　③ 处理出错：{message} | 保留原名 | 否 | 已能反馈下载页操作错误，现有变量保留了定位所需的信息。 | ViewModels/DownloadsViewModel.cs:245 Status | 低 |
| W195 下载 · 动态文案 | 后端未运行, 无法刷新 ({why}) | 无法获取下载清单 | ① 保留原名　② 无法刷新，服务未启动（{why}）　③ 请先启动后端再刷新（{why}） | 保留原名 | 否 | 已能无法获取下载清单，现有变量保留了定位所需的信息。 | Views/DownloadsPage.xaml.cs:76 | 低 |
| W196 下载 · 动态文案 | 下载目录还不存在, 先下载一本书或到设置页检查数据目录。 | 提示首次下载或检查目录 | ① 保留原名　② 下载目录尚未创建，请先下载或检查数据目录。　③ 请检查设置中的数据目录，首次下载会创建下载目录。 | 保留原名 | 否 | 现有说明能提示首次下载或检查目录，没有发现会引错操作的信息。 | Views/DownloadsPage.xaml.cs:135 | 低 |
| W197 下载 · 动态文案 | 打开下载目录失败。 | 提示文件夹打开异常 | ① 保留原名　② 无法打开下载目录　③ 下载文件夹打开失败 | 保留原名 | 否 | 已能提示文件夹打开异常，用词与相邻操作一致。 | Views/DownloadsPage.xaml.cs:145 | 低 |
| W198 下载 · 动态文案 | 打开所在文件夹失败。 | 提示定位书籍失败 | ① 保留原名　② 无法打开文件所在目录　③ 文件夹定位失败 | 保留原名 | 否 | 已能提示定位书籍失败，用词与相邻操作一致。 | Views/DownloadsPage.xaml.cs:188 | 低 |
| W199 下载 · 动态文案 | 正在读取「{row.Name}」的旁注… | 等待旁注加载 | ① 保留原名　② 正在加载「{row.Name}」修复记录…　③ 正在打开「{row.Name}」旁注… | 保留原名 | 否 | 已能等待旁注加载，现有变量保留了定位所需的信息。 | Views/DownloadsPage.xaml.cs:209 ViewModel.Status | 低 |
| W200 下载 · 动态文案 | 先在列表里选中要删除的书。 | 提醒先选书 | ① 保留原名　② 请先选书　③ 请选择要删除的书 | 保留原名 | 否 | 已能提醒先选书，用词与相邻操作一致。 | Views/DownloadsPage.xaml.cs:231，Views/DownloadsPage.xaml.cs:272 | 高·需确认·复用 |
| W201 下载 · 动态文案 | 删除这 {rows.Count} 本书? | 确认批量永久删除 | ① 保留原名　② 确认删除{rows.Count}本书？　③ 永久删除所选{rows.Count}本？ | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/DownloadsPage.xaml.cs:241 | 高·需确认·删除 |
| W202 下载 · 动态文案 | 「{rows[0].File}」等 {rows.Count} 个文件将从下载目录永久删除, 无法恢复。 | 说明批量删除不可恢复 | ① 保留原名　② 将永久删除「{rows[0].File}」等{rows.Count}个文件，无法撤销。　③ 下载目录中含「{rows[0].File}」的{rows.Count}个文件将永久删除，无法找回。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/DownloadsPage.xaml.cs:242 | 高·需确认·删除 |
| W203 下载 · 动态文案 | 删除 | 确认执行文件删除 | ① 保留原名　② 永久删除　③ 确认删除 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/DownloadsPage.xaml.cs:243，Views/DownloadsPage.xaml.cs:279 | 高·需确认·删除 |
| W204 下载 · 动态文案 | 后端未运行, 无法删除。 | 提示无法提交删除请求 | ① 保留原名　② 服务未启动，无法删除。　③ 请先连接后端再删除。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/DownloadsPage.xaml.cs:252，Views/DownloadsPage.xaml.cs:266 | 高·需确认·删除 |
| W205 下载 · 动态文案 | 删除这本书? | 确认永久删除单本书 | ① 保留原名　② 确认删除此书？　③ 永久删除这本书？ | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/DownloadsPage.xaml.cs:277 | 高·需确认·删除 |
| W206 下载 · 动态文案 | 「{row.File}」将从下载目录永久删除, 无法恢复。 | 说明单个文件永久删除 | ① 保留原名　② 将永久删除「{row.File}」，无法撤销。　③ 「{row.File}」将从下载目录删除且无法找回。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/DownloadsPage.xaml.cs:278 | 高·需确认·删除 |

### 修复旁注（11）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W207 修复旁注 · 动态文案 | 修复旁注 · {bookName} | 标识书籍修复详情 | ① 保留原名　② {bookName}·修复记录　③ 《{bookName}》修复依据 | 保留原名 | 否 | 已能标识书籍修复详情，现有变量保留了定位所需的信息。 | Services/NotesDialog.cs:33 Title | 低 |
| W208 修复旁注 · 动态文案 | 关闭 | 退出修复旁注 | ① 保留原名　② 返回书目　③ 关闭旁注 | 保留原名 | 否 | 结合所在区域可直接退出修复旁注，扩写会增加阅读负担。 | Services/NotesDialog.cs:35 CloseButtonText | 高·需确认·对话框 |
| W209 修复旁注 · 动态文案 | 注意 | 标出旁注警示内容 | ① 保留原名　② 注意事项　③ 修复提醒 | 保留原名 | 否 | 结合所在区域可直接标出旁注警示内容，扩写会增加阅读负担。 | Services/NotesDialog.cs:59 | 低 |
| W210 修复旁注 · 动态文案 | 这一版没有逐处记录。 | 提示缺少逐项记录 | ① 保留原名　② 暂无逐处修复记录　③ 此版本未记录每处修改 | 保留原名 | 否 | 已能提示缺少逐项记录，用词与相邻操作一致。 | Services/NotesDialog.cs:69 | 低 |
| W211 修复旁注 · 动态文案 | 逐处记录 ({rows.Count}) | 列出按位置记录的处理结果 | ① 保留原名　② 修改明细（{rows.Count}）　③ 修复位置（{rows.Count}） | 保留原名 | 否 | 已能列出按位置记录的处理结果，现有变量保留了定位所需的信息。 | Services/NotesDialog.cs:73 | 低 |
| W212 修复旁注 · 动态文案 | 已应用 | 统计采用的修复数 | ① 保留原名　② 已应用修复　③ 已处理 | 保留原名 | 否 | 结合所在区域可直接统计采用的修复数，扩写会增加阅读负担。 | Services/NotesDialog.cs:96 | 低 |
| W213 修复旁注 · 动态文案 | 未采纳 | 统计被拒绝的建议数 | ① 保留原名　② 未采用建议　③ 已拒绝 | 保留原名 | 否 | 结合所在区域可直接统计被拒绝的建议数，扩写会增加阅读负担。 | Services/NotesDialog.cs:97 | 低 |
| W214 修复旁注 · 动态文案 | 警告 | 统计修复警告数 | ① 保留原名　② 风险提示　③ 警告条数 | 保留原名 | 否 | 结合所在区域可直接统计修复警告数，扩写会增加阅读负担。 | Services/NotesDialog.cs:98 | 低 |
| W215 修复旁注 · 动态文案 | 来源 {sources.Count} 个版本 | 显示来源版本数量 | ① 保留原名　② 参考版本共{sources.Count}份　③ 参考版本：{sources.Count}个 | 保留原名 | 否 | 已能显示来源版本数量，现有变量保留了定位所需的信息。 | Services/NotesDialog.cs:108 | 低 |
| W216 修复旁注 · 动态文案 |  · 骨架 {skeleton} | 指出章节对齐使用的底本 | ① 保留原名　②  · 基准版本 {skeleton}　③  · 章节对齐底本 {skeleton} |  · 基准版本 {skeleton} | 需确认 | 用户要判断保留哪个版本。“骨架”没有说明该版本用于对齐其他版本。 | Services/NotesDialog.cs:109 | 高·需确认·联查人工裁决和修复版旁注术语 |
| W217 修复旁注 · 动态文案 | 未采纳 | 识别被拒绝的旁注记录 | ① 保留原名　② 建议未采纳　③ 未采用此项 | 保留原名 | 否 | “未采纳”参与取值或判断，改显示值可能改变现有匹配。 | Services/NotesDialog.cs:137 | 高·需确认·判断 |

### 登录头（81）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W218 登录头 · Text | 给需要登录的书源配 Cookie，可从浏览器登录抓取或手动粘贴。 | 说明搜索下载所需登录配置 | ① 保留原名　② 可登录浏览器抓取Cookie，也可粘贴给需要登录的书源。　③ 为需要登录的书源填写Cookie，支持浏览器抓取和手动输入。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml:26 Text | 高·需确认·权限 |
| W219 登录头 · Text | = 已配登录头 | 指示已保存登录头 | ① 保留原名　② 已设置登录头　③ 有登录配置 | 保留原名 | 否 | 已能指示已保存登录头，用词与相邻操作一致。 | Views/AuthPage.xaml:60 Text | 高·需确认·凭据相关术语 |
| W220 登录头 · Text | = 未配置 | 指示未保存登录头 | ① 保留原名　② 未设置登录头　③ 无登录配置 | 保留原名 | 否 | 已能指示未保存登录头，用词与相邻操作一致。 | Views/AuthPage.xaml:67 Text | 低 |
| W221 登录头 · PlaceholderText | 过滤: 名称 / URL… | 展示站点过滤字段 | ① 保留原名　② 按名称或 URL 过滤　③ 按站点名称或URL筛选 | 保留原名 | 否 | 已能展示站点过滤字段，用词与相邻操作一致。 | Views/AuthPage.xaml:76 PlaceholderText | 低 |
| W222 登录头 · AutomationProperties.Name | 过滤登录头源 | 标识左侧筛选输入框 | ① 保留原名　② 筛选书源　③ 查找登录站点 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:78 AutomationProperties.Name | 高·需确认·无障碍 |
| W223 登录头 · Text | 正在加载已配置站点… | 提示读取站点配置 | ① 保留原名　② 正在读取站点配置…　③ 正在载入登录站点… | 保留原名 | 否 | 已能提示读取站点配置，用词与相邻操作一致。 | Views/AuthPage.xaml:87 Text | 低 |
| W224 登录头 · Content | 全选 | 选择列表中的站点 | ① 保留原名　② 全选站点　③ 选中列表全部站点 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:153 Content，Views/AuthPage.xaml:156 AutomationProperties.Name | 高·需确认·无障碍 |
| W225 登录头 · Content | 清空 | 取消勾选站点 | ① 保留原名　② 取消选择　③ 取消站点勾选 | 取消选择 | 需确认 | 只取消站点选择。读屏名已是“清空选择”，需核对两种入口。 | Views/AuthPage.xaml:159 Content | 高·需确认·可见标签与读屏名称联查 |
| W226 登录头 · AutomationProperties.Name | 清空选择 | 取消勾选站点 | ① 保留原名　② 取消站点勾选　③ 取消当前选择 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:162 AutomationProperties.Name | 高·需确认·勾选范围及读屏标签 |
| W227 登录头 · Text | Cookie（多行，可粘贴整段）· 搜索与下载时自动带上 | 说明Cookie输入和用途 | ① 保留原名　② Cookie（可粘贴多行）· 搜索和下载自动携带　③ 搜索和下载使用的Cookie（可整段粘贴） | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml:192 Text | 高·需确认·权限 |
| W228 登录头 · Text | 自定义 Header JSON（可空，如 {"Referer": "https://xx.com/"}） | 提示可选请求头格式 | ① 保留原名　② 可选请求头（JSON），例如 {"Referer": "https://xx.com/"}　③ 附加请求头JSON（选填，如Referer） | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/AuthPage.xaml:206 Text | 高·需确认·外部约定 |
| W229 登录头 · PlaceholderText | 例: {"Referer": "https://…"} | 示例请求头结构 | ① 保留原名　② {"Referer":"https://example.org/"}　③ {"Referer":"https://example.com/books"} | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/AuthPage.xaml:217 PlaceholderText | 高·需确认·外部约定 |
| W230 登录头 · AutomationProperties.Name | 自定义Header | 标识请求头编辑框 | ① 保留原名　② 自定义请求头　③ 附加HTTP请求头 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:218 AutomationProperties.Name | 高·需确认·无障碍 |
| W231 登录头 · Content | 保存到所选 | 将凭据应用至所选书源 | ① 保留原名　② 保存所选配置　③ 写入所选书源 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml:233 Content，Views/AuthPage.xaml:236 AutomationProperties.Name | 高·需确认·权限 |
| W232 登录头 · AutomationProperties.Name | 浏览器登录抓取 | 通过登录浏览器读取Cookie | ① 保留原名　② 从浏览器抓取　③ 登录后获取Cookie | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:242 AutomationProperties.Name，ViewModels/AuthViewModel.cs:60 _fetchButtonText，ViewModels/AuthViewModel.cs:547 | 高·需确认·无障碍 |
| W233 登录头 · Content | 删除所选 | 删除所选源的登录配置 | ① 保留原名　② 删除所选登录头　③ 移除所选配置 | 删除所选登录头 | 需确认 | 凭据编辑页同时显示源列表和登录头，“删除所选”无法判断删除的对象。 | Views/AuthPage.xaml:245 Content | 高·需确认·站点凭据，关联删除确认框及无障碍名称 |
| W234 登录头 · AutomationProperties.Name | 删除所选 | 删除所选源的登录配置 | ① 保留原名　② 删除所选登录头　③ 移除所选配置 | 删除所选登录头 | 需确认 | 凭据编辑页同时显示源列表和登录头，“删除所选”无法判断删除的对象。 | Views/AuthPage.xaml:249 AutomationProperties.Name | 高·需确认·站点凭据，关联删除确认框及无障碍名称 |
| W235 登录头 · Text | 批量抓取 | 集中抓取多个站点凭据 | ① 保留原名　② 批量抓取登录头　③ 多站点抓取 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml:265 Text | 高·需确认·权限 |
| W236 登录头 · AutomationProperties.Name | 自动抓取 | 启动自动批量获取 | ① 保留原名　② 自动批量抓取　③ 自动获取Cookie | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:289 AutomationProperties.Name | 高·需确认·无障碍 |
| W237 登录头 · Text | 自动抓取 | 启动自动批量获取 | ① 保留原名　② 自动批量抓取　③ 自动获取Cookie | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml:293 Text | 高·需确认·权限 |
| W238 登录头 · Content | 手动逐站 | 逐站手动处理登录 | ① 保留原名　② 逐站登录　③ 逐个站点抓取 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml:297 Content，Views/AuthPage.xaml:299 AutomationProperties.Name，ViewModels/AuthViewModel.cs:201 | 高·需确认·权限 |
| W239 登录头 · Content | 跳过已配置站点 | 排除已经设置的站点 | ① 保留原名　② 仅抓未配置站点　③ 略过已有配置 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml:302 Content，Views/AuthPage.xaml:306 AutomationProperties.Name | 高·需确认·权限 |
| W240 登录头 · AutomationProperties.Name | 并行标签数 ／ 并行标签 | 限定同时打开的标签数量 | ① 保留原名　② 并行标签页数　③ 同时打开的标签数 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:327 AutomationProperties.Name，Views/AuthPage.xaml:329 Text | 高·需确认·无障碍 |
| W241 登录头 · AutomationProperties.Name | 暂停继续 | 标识切换批量暂停状态 | ① 保留原名　② 暂停或继续抓取　③ 切换抓取状态 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:361 AutomationProperties.Name | 高·需确认·无障碍 |
| W242 登录头 · Content | 抓取本站 | 获取当前站点Cookie | ① 保留原名　② 抓取当前站点　③ 读取本站Cookie | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml:364 Content，Views/AuthPage.xaml:367 AutomationProperties.Name | 高·需确认·权限 |
| W243 登录头 · Content | 跳过该站 | 略过当前站点 | ① 保留原名　② 跳过本站　③ 不抓取此站 | 保留原名 | 否 | 结合所在区域可直接略过当前站点，扩写会增加阅读负担。 | Views/AuthPage.xaml:370 Content，Views/AuthPage.xaml:373 AutomationProperties.Name | 高·需确认 |
| W244 登录头 · Content | 结束批量 | 停止后续站点抓取 | ① 保留原名　② 结束批量抓取　③ 停止本批 | 保留原名 | 否 | 结合所在区域可直接停止后续站点抓取，扩写会增加阅读负担。 | Views/AuthPage.xaml:376 Content，Views/AuthPage.xaml:378 AutomationProperties.Name | 高·需确认 |
| W245 登录头 · 动态文案 | 未选中 · 在左侧列表点选站点（可多选） | 提示选择待编辑的站点 | ① 保留原名　② 从左侧选择一个或多个站点　③ 尚未选择，请在左侧点选站点 | 保留原名 | 否 | 已能提示选择待编辑的站点，用词与相邻操作一致。 | ViewModels/AuthViewModel.cs:56 _detailTitle，ViewModels/AuthViewModel.cs:379 DetailTitle | 高·需确认·复用 |
| W246 登录头 · 动态文案 | 就绪: 选中单个站点后可「浏览器登录抓取」 | 说明单站抓取条件 | ① 保留原名　② 选中单站后可点「浏览器登录抓取」。　③ 单选站点即可使用「浏览器登录抓取」。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:59 _fetchStatus | 高·需确认·权限 |
| W247 登录头 · 动态文案 | 批量抓取待命: 选中源后点「自动抓取」或「手动逐站」 | 引导选择批量抓取方式 | ① 保留原名　② 请核对站点范围，再点「自动抓取」或「手动逐站」。　③ 请先核对范围，再选择自动或手动抓取。 | 保留原名 | 待核实 | 未选时页面代码可回退到全部书源，需确认按钮可用条件 | ViewModels/AuthViewModel.cs:69 _batchProgress，ViewModels/AuthViewModel.cs:774 BatchProgress | 高·需确认·权限 |
| W248 登录头 · 动态文案 | 已配置站点 ({Sources.Count}) | 统计配置列表站点数 | ① 保留原名　② 已设置{Sources.Count}个站点　③ 站点配置（{Sources.Count}） | 保留原名 | 否 | 已能统计配置列表站点数，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:132 SourceCountText | 低 |
| W249 登录头 · 动态文案 | 已配 {Sources.Count} · 显示 {FilteredSources.Count} | 对照配置总数与过滤结果 | ① 保留原名　② 显示{FilteredSources.Count}个，共配置{Sources.Count}个　③ 已配置{Sources.Count}站·筛选出{FilteredSources.Count}站 | 保留原名 | 否 | 已能对照配置总数与过滤结果，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:135 FilteredCountText | 低 |
| W250 登录头 · 动态文案 | 已选 {_selectedUrls.Count} | 统计勾选站点 | ① 保留原名　② 已选{_selectedUrls.Count}站　③ 勾选数量：{_selectedUrls.Count} | 保留原名 | 否 | 已能统计勾选站点，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:138 SelectedCountText | 低 |
| W251 登录头 · 动态文案 | 并行扫 | 标记并发尝试抓取阶段 | ① 保留原名　② 并行抓取　③ 多站同时抓取 | 保留原名 | 否 | 结合所在区域可直接标记并发尝试抓取阶段，扩写会增加阅读负担。 | ViewModels/AuthViewModel.cs:202 | 高·需确认·状态 |
| W252 登录头 · 动态文案 | 并行登录扫 | 标记并发等待登录阶段 | ① 保留原名　② 并行登录抓取　③ 多站登录阶段 | 保留原名 | 否 | 已能标记并发等待登录阶段，用词与相邻操作一致。 | ViewModels/AuthViewModel.cs:203 | 高·需确认·状态 |
| W253 登录头 · 动态文案 | 待命 | 等待批量抓取开始 | ① 保留原名　② 等待抓取　③ 准备就绪 | 保留原名 | 否 | 结合所在区域可直接等待批量任务开始，扩写会增加阅读负担。 | ViewModels/AuthViewModel.cs:204 | 低 |
| W254 登录头 · 动态文案 | 继续 | 恢复暂停的批次 | ① 保留原名　② 继续抓取　③ 恢复倒计时 | 保留原名 | 否 | 结合所在区域可直接恢复暂停的批次，扩写会增加阅读负担。 | ViewModels/AuthViewModel.cs:222 PauseButtonText | 低 |
| W255 登录头 · 动态文案 | 暂停 | 暂停批量抓取计时 | ① 保留原名　② 暂停抓取　③ 暂停倒计时 | 保留原名 | 否 | 结合所在区域可直接暂停批量抓取计时，扩写会增加阅读负担。 | ViewModels/AuthViewModel.cs:222 PauseButtonText | 低 |
| W256 登录头 · 动态文案 | 当前源: {e.Name} · {(e.HasCookie ? "已配置" : "未配置")} | 显示当前源及配置状态 | ① 保留原名　② {e.Name}·{配置状态}　③ 书源「{e.Name}」：{配置状态} | 保留原名 | 否 | 已能显示当前源及配置状态，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:366 DetailTitle，ViewModels/AuthViewModel.cs:1046 ConfigText | 高·需确认·动态条件及占位符 |
| W257 登录头 · 动态文案 | 已选 {_selectedUrls.Count} 个源 · 输入将整项覆盖保存到所选全部源 | 警示多选保存会整体覆盖 | ① 保留原名　② 保存将覆盖全部{_selectedUrls.Count}个所选源的配置。　③ 已选{_selectedUrls.Count}个源，保存会整项替换各源配置。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:373 DetailTitle | 高·需确认·权限 |
| W258 登录头 · 动态文案 | 正在启动浏览器… | 等待登录浏览器打开 | ① 保留原名　② 正在打开登录浏览器…　③ 正在准备浏览器… | 保留原名 | 否 | 已能等待登录浏览器打开，用词与相邻操作一致。 | ViewModels/AuthViewModel.cs:459 FetchStatus | 低 |
| W259 登录头 · 动态文案 | 正在从浏览器抓取 Cookie… | 等待浏览器返回Cookie | ① 保留原名　② 正在读取浏览器Cookie…　③ 正在获取站点Cookie… | 保留原名 | 否 | 已能等待浏览器返回Cookie，用词与相邻操作一致。 | ViewModels/AuthViewModel.cs:472 FetchStatus | 低 |
| W260 登录头 · 动态文案 | 浏览器已启动 —— 在浏览器里登录该站即可(已登录可忽略), 完成后点「我登录好了 → 抓取」。 | 指导登录后手动抓取 | ① 保留原名　② 浏览器已启动。登录该站后点「我登录好了 → 抓取」，已登录可直接抓取。　③ 请先确认已登录目标站，再点「我登录好了 → 抓取」。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:516 FetchStatus | 高·需确认·权限 |
| W261 登录头 · 动态文案 | 已抓取 {info.Cookie.Split(';', StringSplitOptions.RemoveEmptyEntries).Length} 条 Cookie 并填入 → 点「保存到所选」写入。 | 提示抓取后还需保存 | ① 保留原名　② 已填入{条数}条Cookie，请点「保存到所选」。　③ 已抓取{条数}条Cookie，保存到所选后生效。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:528 FetchStatus | 高·需确认·权限 |
| W262 登录头 · 动态文案 | 没抓到该站点的 Cookie —— 浏览器打开的可能不是目标站点(网址无效会落到浏览器主页), 可点「重试抓取」或手动粘贴。 | 引导处理未获取Cookie | ① 保留原名　② 未获取Cookie，请核对网址后重试或手动粘贴。　③ 无效网址可能打开浏览器主页，请进入目标站点后重试抓取或粘贴Cookie。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:532 FetchStatus | 高·需确认·权限 |
| W263 登录头 · 动态文案 | 启动中… | 表示浏览器启动中 | ① 保留原名　② 正在打开…　③ 正在启动浏览器… | 保留原名 | 否 | 结合所在区域可直接表示浏览器启动中，扩写会增加阅读负担。 | ViewModels/AuthViewModel.cs:544 | 低 |
| W264 登录头 · 动态文案 | 我登录好了 → 抓取 | 确认已登录并发起抓取 | ① 保留原名　② 已登录，抓取Cookie　③ 从当前登录页抓取 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:545 | 高·需确认·权限 |
| W265 登录头 · 动态文案 | 抓取中… | 表示正在提取凭据 | ① 保留原名　② 正在抓取…　③ 正在读取Cookie… | 保留原名 | 否 | 结合所在区域可直接表示正在提取凭据，扩写会增加阅读负担。 | ViewModels/AuthViewModel.cs:546 | 低 |
| W266 登录头 · 动态文案 | 批量抓取中止: ／ 批量已中止:  | 提示批量任务异常结束 | ① 保留原名　② 批量抓取已中止：　③ 批量任务中断： | 保留原名 | 否 | 已能提示批量任务异常结束，用词与相邻操作一致。 | ViewModels/AuthViewModel.cs:559，ViewModels/AuthViewModel.cs:784 | 高·需确认·复用 |
| W267 登录头 · 动态文案 | 全自动完成: 处理 {_paraTotal} 站 · 抓到并保存 {_paraDone} 站。 | 汇报自动处理和保存的站点数 | ① 保留原名　② 已处理{_paraTotal}站，已保存{_paraDone}站。　③ 自动抓取完成，保存{_paraDone}/{_paraTotal}站。 | 保留原名 | 否 | 已能汇报自动处理和保存的站点数，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:694 | 低 |
| W268 登录头 · 动态文案 | 批量抓取结束: 共处理 {_hosts.Count} 个站点, Cookie 已全部注入。 | 通知手动批次结束 | ① 保留原名　② 批量抓取结束，共处理 {_hosts.Count} 个站点。　③ 本批已结束，站点总数为 {_hosts.Count}。 | 批量抓取结束，共处理 {_hosts.Count} 个站点。 | 需确认 | 允许跳过站点且抓取可能失败，不能依据处理站点数宣称全部注入。 | ViewModels/AuthViewModel.cs:695 | 高·需确认·权限 |
| W269 登录头 · 动态文案 | 并行扫 {_paraDone + 1}/{_paraTotal} 站({_paraTabs} 标签): 正在打开 {_curHost} … | 显示即将打开的站点 | ① 保留原名　② 并行抓取{_paraDone+1}/{_paraTotal}，正在打开{_curHost}（{_paraTabs}页）　③ {_curHost}打开中·{_paraTabs}个标签·第{_paraDone+1}/{_paraTotal}站 | 保留原名 | 否 | 已能显示即将打开的站点，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:702 BatchProgress | 高·需确认·动态进度，保留阶段、计数和单位。 |
| W270 登录头 · 动态文案 | 批量 {_batchIndex + 1}/{_hosts.Count}: {_curHost} —— 在浏览器里登录(已登录可忽略), 点「抓取本站」; 不用配 Cookie 点「跳过该站」。 | 指导逐站登录或跳过 | ① 保留原名　② 第{_batchIndex+1}/{_hosts.Count}站{_curHost}，登录后点「抓取本站」，无需配置可跳过。　③ {_curHost}（{_batchIndex+1}/{_hosts.Count}），已登录可直接抓取，否则登录或跳过。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:706 BatchProgress | 高·需确认·权限 |
| W271 登录头 · 动态文案 | 并行阶段进行中, 不支持单站跳过; 超时的站会自动跳过, 也可点「结束批量」。 | 解释并行时跳过限制 | ① 保留原名　② 并行抓取时无法单独跳过，超时自动跳过，可结束批量。　③ 正在并行抓取，站点超时自动略过。要停止请点「结束批量」。 | 保留原名 | 否 | 现有说明能解释并行时跳过限制，没有发现会引错操作的信息。 | ViewModels/AuthViewModel.cs:729 BatchProgress | 低 |
| W272 登录头 · 动态文案 | 已暂停: 全部标签倒计时已冻结(标签保持打开), 点「继续」恢复。 | 说明暂停后标签和计时状态 | ① 保留原名　② 标签页保持打开，倒计时暂停，点「继续」恢复。　③ 已冻结所有标签计时，点「继续」恢复抓取。 | 保留原名 | 否 | 现有说明能说明暂停后标签和计时状态，没有发现会引错操作的信息。 | ViewModels/AuthViewModel.cs:748 | 低 |
| W273 登录头 · 动态文案 | 已继续。 | 通知已恢复处理 | ① 保留原名　② 抓取已继续　③ 已恢复倒计时 | 保留原名 | 否 | 结合所在区域可直接通知已恢复处理，扩写会增加阅读负担。 | ViewModels/AuthViewModel.cs:749 | 低 |
| W274 登录头 · 动态文案 | 已结束批量(并行登录扫收尾, 已抓到的 Cookie 保留)。 | 提示停止后保留抓取结果 | ① 保留原名　② 正在结束并行登录，已抓取的Cookie保留。　③ 批量已停止，保留本次已获取的Cookie。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:762 | 高·需确认·权限 |
| W275 登录头 · 动态文案 | 批量抓取已结束(已完成站点的 Cookie 保留)。 | 提示保留完成站点的凭据 | ① 保留原名　② 批量结束，保留已完成站点的Cookie。　③ 已停止，已抓取的Cookie仍保留。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:763 | 高·需确认·权限 |
| W276 登录头 · 动态文案 | 并行扫 {_paraDone + 1}/{_paraTotal} 站({_paraTabs} 标签): {_curHost} 已打开, 正在抓取… | 反馈并发抓取当前站点 | ① 保留原名　② {_curHost}已打开，正在抓取（{_paraDone+1}/{_paraTotal}，{_paraTabs}个标签）　③ 第{_paraDone+1}/{_paraTotal}站{_curHost}抓取中·{_paraTabs}个标签 | 保留原名 | 否 | 已能反馈并发抓取当前站点，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:803 BatchProgress | 高·需确认·动态进度，保留阶段、计数和单位。 |
| W277 登录头 · 动态文案 |  [注意] 打开页与目标站不符(页面在 {HostOf(info.Url)}) | 警示浏览器打开的域名不符 | ① 保留原名　② 当前打开的是{HostOf(info.Url)}，请核对站点。　③ 目标站点与当前页{HostOf(info.Url)}不一致。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:809 | 高·需确认·权限 |
| W278 登录头 · 动态文案 | 批量 {_batchIndex + 1}/{_hosts.Count}: {_curHost} —— 浏览器已打开{warn}。在浏览器里登录后点「抓取本站」, 或点「跳过该站」。 | 说明浏览器打开后的操作 | ① 保留原名　② {_curHost}已打开{warn}，登录后抓取或跳过（{_batchIndex+1}/{_hosts.Count}）。　③ 第{_batchIndex+1}/{_hosts.Count}站{_curHost}{warn}，请登录并抓取，或跳过。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:811 BatchProgress | 高·需确认·权限 |
| W279 登录头 · 动态文案 | [失败] 批量抓取中断: {s.Error}(已抓到的登录头已保留) | 提示中断及已保留的凭据 | ① 保留原名　② 批量中断：{s.Error}，已抓取的登录头保留。　③ 已保留抓取结果，本批因{s.Error}中断。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:876 | 高·需确认·日志或诊断提示 |
| W280 登录头 · 动态文案 | 批量已结束(手动停止): 秒过 {s.Instant} · 并行扫抓到 {s.Para} · 登录扫抓到 {s.LoginGot}/{s.Login}。 | 概括手动停止后的三阶段统计 | ① 保留原名　② 批量已结束(手动停止): 直接通过 {s.Instant} · 并行获取 {s.Para} · 登录获取 {s.LoginGot}/{s.Login}。　③ 批量已结束(手动停止): 即时成功 {s.Instant} · 并行成功 {s.Para} · 登录成功 {s.LoginGot}/{s.Login}。 | 保留原名 | 否 | 已能汇总三个阶段的站点处理量，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:878 | 高·需确认·动态进度，保留阶段、计数和单位。 |
| W281 登录头 · 动态文案 | 全自动完成: 秒过 {s.Instant} · 并行扫抓到 {s.Para} · 登录扫抓到 {s.LoginGot}/{s.Login}。 | 汇总自动完成时的三阶段统计 | ① 保留原名　② 全自动完成: 直接通过 {s.Instant} · 并行获取 {s.Para} · 登录获取 {s.LoginGot}/{s.Login}。　③ 全自动完成: 即时成功 {s.Instant} · 并行成功 {s.Para} · 登录成功 {s.LoginGot}/{s.Login}。 | 保留原名 | 否 | 已能汇总三个阶段的站点处理量，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:879 | 高·需确认·动态进度，保留阶段、计数和单位。 |
| W282 登录头 · 动态文案 | 并行扫 {done}/{total} 站({k} 标签, 完成后进入并行登录扫)… | 告知并发扫描进度和下一阶段 | ① 保留原名　② 正在抓取{done}/{total}站，随后并行登录（{k}页）　③ {k}个标签同步抓取，进度{done}/{total}，之后进入登录阶段 | 保留原名 | 否 | 已能告知并发扫描进度和下一阶段，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:901 BatchProgress | 高·需确认·动态进度，保留阶段、计数和单位。 |
| W283 登录头 · 动态文案 | 并行扫完成: 秒过 {nInstant} 站 + 并行扫抓到 {nPara} 站; 剩余 {nLeft} 站进入并行登录扫({k} 标签)。 | 汇总直接获取和待登录站点 | ① 保留原名　② 即时{nInstant}站，并行获取{nPara}站，待登录{nLeft}站（{k}页）。　③ 剩余{nLeft}站并行登录（{k}页），已即时获得{nInstant}站、并行获得{nPara}站。 | 保留原名 | 否 | 已能汇总直接获取和待登录站点，现有变量保留了定位所需的信息。 | ViewModels/AuthViewModel.cs:911 BatchProgress | 高·需确认·动态进度，保留阶段、计数和单位。 |
| W284 登录头 · 动态文案 | 并行登录 {done}/{total} 站（{k} 个标签）: 已抓 {got} · 已跳 {skip}｜{curHost} —— 在浏览器里登录该站即可，{idle}s 无操作会自动抓取并跳到下一站。 | 说明当前登录站点及自动跳转 | ① 保留原名　② {curHost}请登录，空闲{idle}秒自动抓取并切站。{done}/{total}站·{k}页·已抓{got}·跳过{skip}　③ 并行登录{done}/{total}（{k}页），已抓{got}，已跳{skip}。登录{curHost}，闲置{idle}秒后自动抓取并跳转。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/AuthViewModel.cs:925 BatchProgress | 高·需确认·计数与登录倒计时 |
| W285 登录头 · 动态文案 | 删除所选登录头 | 确认删除站点凭据 | ① 保留原名　② 确认移除所选登录头　③ 删除所选站点的登录配置 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml.cs:175 | 高·需确认·涉及删除登录配置 |
| W286 登录头 · 动态文案 | 将删除 {payload.Urls.Count} 个源的登录头配置 (cookie / header)。↵ ／ 书源文件本身不动; 重新抓取或手填一次就回来了。 | 说明凭据删除范围和恢复方式 | ① 保留原名　② 删除{payload.Urls.Count}个源的Cookie和请求头，保留书源。可重新抓取或填写。　③ 确认移除{payload.Urls.Count}份登录配置？书源文件保留，配置可重新填写或抓取。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml.cs:176，Views/AuthPage.xaml.cs:177 | 高·需确认·权限 |
| W287 登录头 · 动态文案 | 删除所选 | 确认移除登录头 | ① 保留原名　② 删除登录头　③ 确认删除配置 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml.cs:178 | 高·需确认·删除登录配置 |
| W288 登录头 · 动态文案 | 批量未开始: 没有可抓取的站点。 | 说明缺少抓取对象 | ① 保留原名　② 无可抓取站点，批量未启动。　③ 批量未启动，请检查站点列表。 | 保留原名 | 否 | 已能说明缺少抓取对象，用词与相邻操作一致。 | Views/AuthPage.xaml.cs:306 | 低 |
| W289 登录头 · 动态文案 | 批量未开始: 选中的站点全都配过 Cookie(勾选了「跳过已配站」)。 | 说明过滤后没有抓取目标 | ① 保留原名　② 批量未开始：所选站点均有 Cookie，已按「跳过已配置站点」跳过。　③ 所选站点均已配置，本次全部跳过。 | 批量未开始：所选站点均有 Cookie，已按「跳过已配置站点」跳过。 | 需确认 | 实际复选框为「跳过已配置站点」，提示引用「跳过已配站」会让用户找不到开关。 | Views/AuthPage.xaml.cs:307 | 高·需确认·凭据范围 |
| W290 登录头 · 动态文案 | 选中的站点全都配过 Cookie | 告知所选站点均已配置 | ① 保留原名　② 全部所选站点已有Cookie　③ 所选站点均已配置 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml.cs:315 | 高·需确认·权限 |
| W291 登录头 · 动态文案 | 「跳过已配站」把它们全部跳过了。要忽略跳过、全部重抓一遍吗? | 确认忽略跳过选项重抓 | ① 保留原名　② 已勾选「跳过已配置站点」，是否忽略此设置，重新抓取全部所选站点？　③ 所选站点均被跳过，是否本次全部重抓？ | 已勾选「跳过已配置站点」，是否忽略此设置，重新抓取全部所选站点？ | 需确认 | 实际复选框为「跳过已配置站点」，提示引用「跳过已配站」会让用户找不到开关。 | Views/AuthPage.xaml.cs:316 | 高·需确认·凭据范围 |
| W292 登录头 · 动态文案 | 全部重抓 | 确认抓取全部已选站点 | ① 保留原名　② 重抓全部所选　③ 重新抓取所有所选站点 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/AuthPage.xaml.cs:317 | 高·需确认·权限 |
| W294 登录头 · PlaceholderText | BDUSS=…; … | 提示Cookie键值对写法 | ① 保留原名　② BDUSS=…;key=…　③ Cookie名=值;… | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/AuthPage.xaml:203 PlaceholderText | 高·需确认·外部约定 |
| W295 登录头 · AutomationProperties.Name | Cookie | 为登录凭据输入框提供读屏名称 | ① 保留原名　② 站点Cookie　③ 登录Cookie | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/AuthPage.xaml:204 AutomationProperties.Name | 高·需确认·无障碍 |
| W486 登录头 · 动态文案 | [操作] 删除所选: {payload.Urls.Count} 个源 (仅移除登录头配置, 不删书源) | 记录仅删除登录头 | ① 保留原名　② [操作]已请求删除{payload.Urls.Count}个源的登录头，保留文件。　③ [操作]保留书源，删除{payload.Urls.Count}份登录配置。 | 保留原名 | 否 | 日志中的“[操作] 删除所选: {pa”可用于定位记录仅删除登录头的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:184 | 高·需确认·日志或诊断提示 |
| W488 登录头 · 动态文案 | [失败] 批量已在运行中, 先点「结束批量」。 | 提示已有抓取批次 | ① 保留原名　② [失败]请先结束当前批次。　③ [失败]已有批量任务，先点「结束批量」。 | 保留原名 | 否 | 日志中的“[失败] 批量已在运行中, ”可用于定位提示已有抓取批次的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:240 | 高·需确认·日志或诊断提示 |
| W492 登录头 · 动态文案 | [失败] 选中的站点全都配过 Cookie(勾选了「跳过已配站」), 可取消勾选后重试。 | 说明跳过选项排除了全部站点 | ① 保留原名　② [失败] 所选站点都已配置 Cookie，请取消勾选「跳过已配置站点」后重试。　③ [失败]全部所选站点均已跳过，请调整跳过选项。 | [失败] 所选站点都已配置 Cookie，请取消勾选「跳过已配置站点」后重试。 | 需确认 | 实际复选框为「跳过已配置站点」，提示引用「跳过已配站」会让用户找不到开关。 | Views/AuthPage.xaml.cs:277 | 高·需确认·已进入日志，需联查开关和重抓确认框 |
| W723 登录头 · 动态文案 | 进入登录头页出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「进入登录头页」时出错：{err.Exception.Message}　③ 未能完成「进入登录头页」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:52 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |

### 日志 · 登录头（22）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W293 日志 · 登录头 · 动态文案 | [失败] 后端未运行, 无法保存。 ／ [失败] 后端未运行, 无法删除。 ／ [失败] 后端未运行, 无法抓取。 ／ [失败] 后端未运行, 无法批量抓取。 ／ [失败] 后端未运行, 无法刷新源列表 ({why})。 | 提示凭据操作依赖后台服务 | ① 保留原名　② [失败]请启动服务后再{操作}{原因}　③ [失败]后端离线，无法{操作}{原因} | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示凭据操作依赖后台服务的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:137，Views/AuthPage.xaml.cs:164，Views/AuthPage.xaml.cs:199，Views/AuthPage.xaml.cs:234，Views/AuthPage.xaml.cs:478 | 高·需确认·日志或诊断提示 |
| W450 日志 · 登录头 · 动态文案 | [失败]  | 为日志标识类型与结果 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/AuthViewModel.cs:567 | 高·需确认·日志或诊断提示 |
| W451 日志 · 登录头 · 动态文案 | [完成]  | 为日志标识类型与结果 | ① 保留原名　② 【完成】　③ 〔完成〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/AuthViewModel.cs:776 | 高·需确认·日志或诊断提示 |
| W461 日志 · 登录头 · 动态文案 | · 登录头清单: {Sources.Count} 个已配置站点 | 统计已配置登录站点 | ① 保留原名　② 站点配置数：{Sources.Count}　③ 登录头清单共{Sources.Count}站 | 保留原名 | 否 | 日志中的“· 登录头清单: {Sour”可用于定位统计已配置登录站点的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:278 | 高·需确认·日志或诊断提示 |
| W462 日志 · 登录头 · 动态文案 | · 登录头清单读取失败, 保持现有列表。 | 说明加载失败时沿用原列表 | ① 保留原名　② 读取配置失败，沿用原列表。　③ 登录头清单未更新，保留原有内容。 | 保留原名 | 否 | 日志中的“· 登录头清单读取失败, 保”可用于定位说明加载失败时沿用原列表的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:286 | 高·需确认·日志或诊断提示 |
| W463 日志 · 登录头 · 动态文案 | [失败] 未选中任何源, 无法保存。 | 提示登录头操作缺少目标 | ① 保留原名　② [失败]请先选择要{操作}的书源。　③ [失败]没有选择书源，无法{操作}。 | 保留原名 | 否 | 日志中的“[失败] 未选中任何源, 无”可用于定位提示登录头操作缺少目标的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:402 | 高·需确认·日志或诊断提示 |
| W464 日志 · 登录头 · 动态文案 | [失败] 未选中任何源, 无法删除。 | 提示登录头操作缺少目标 | ① 保留原名　② [失败]请先选择要{操作}的书源。　③ [失败]没有选择书源，无法{操作}。 | 保留原名 | 否 | 日志中的“[失败] 未选中任何源, 无”可用于定位提示登录头操作缺少目标的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:414 | 高·需确认·日志或诊断提示 |
| W465 日志 · 登录头 · 动态文案 | [完成] 已保存: 应用到所选 {_selectedUrls.Count} 个站点 · 现有配置共 {count} 条。 | 告知保存范围及配置总数 | ① 保留原名　② [完成]更新{_selectedUrls.Count}站，现共{count}条。　③ [完成]现有{count}条配置，本次保存{_selectedUrls.Count}站。 | 保留原名 | 否 | 日志中的“[完成] 已保存: 应用到所”可用于定位告知保存范围及配置总数的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:424 | 高·需确认·日志或诊断提示 |
| W466 日志 · 登录头 · 动态文案 | [失败] 浏览器登录抓取需选中单个站点（当前选中 {_selectedUrls.Count} 个）。 | 解释浏览器只接受单选 | ① 保留原名　② [失败]请只选一个站点，当前已选{_selectedUrls.Count}个。　③ [失败]已选{_selectedUrls.Count}站，浏览器抓取需单选。 | 保留原名 | 否 | 日志中的“[失败] 浏览器登录抓取需选”可用于定位解释浏览器只接受单选的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:453 | 高·需确认·日志或诊断提示 |
| W467 日志 · 登录头 · 动态文案 | [开始] 批量抓取({(auto ? "自动" : "手动逐站")}): {_hosts.Count} 个站点 · 并行标签 {k} ／ [开始] 批量抓取(三段式·后端驱动): {hosts}/{nAll} 个站点 ／ (跳过已配 {skipped}) ／ · 并行标签 {k} | 汇报启动方式和并行数 | ① 保留原名　② [开始]批量抓取·{模式}·{站点数}·并行{标签数}·{跳过数}　③ [开始]{模式}抓取{站点数}，并行{标签数}页{跳过数} | 保留原名 | 否 | 日志中的“[开始] 批量抓取({(au”可用于定位汇报启动方式和并行数的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:679，ViewModels/AuthViewModel.cs:863，ViewModels/AuthViewModel.cs:864 | 高·需确认·日志或诊断提示 |
| W468 日志 · 登录头 · 动态文案 | 批量: 跳过 {_curHost} | 记录略过站点 | ① 保留原名　② 已跳过站点{_curHost}　③ 本批略过{_curHost} | 保留原名 | 否 | 日志中的“批量: 跳过 {_curHo”可用于定位记录略过站点的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:733 | 高·需确认·日志或诊断提示 |
| W469 日志 · 登录头 · 动态文案 | 批量: 已保存 {info.Host} 的 Cookie({TargetUrlsFor(info.Host).Count} 个源) | 通知站点凭据已保存 | ① 保留原名　② 已写入{info.Host}的Cookie，涉及{源数}个源　③ 站点{info.Host}登录信息已保存至{源数}个源 | 保留原名 | 否 | 日志中的“批量: 已保存 {info.”可用于定位通知站点凭据已保存的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:830 | 高·需确认·日志或诊断提示 |
| W470 日志 · 登录头 · 动态文案 | 批量: {info.Host} 未抓到 Cookie(可能打不开/不是目标站), 已跳过 | 解释站点自动跳过原因 | ① 保留原名　② 未读到{info.Host}的Cookie，已跳过，请检查网址。　③ 已跳过{info.Host}，请确认已打开目标站并登录。 | 保留原名 | 否 | 日志中的“批量: {info.Host”可用于定位解释站点自动跳过原因的环节，需沿用原级别及操作名。 | ViewModels/AuthViewModel.cs:834 | 高·需确认·日志或诊断提示 |
| W485 日志 · 登录头 · 动态文案 | [操作] 保存到所选: {payload.Urls.Count} 个源 ／ (cookie/header 都空 = 移除所选配置) | 记录配置应用与留空移除 | ① 保留原名　② [操作]更新{payload.Urls.Count}源{清空提示}　③ [操作]保存至{payload.Urls.Count}源{清空提示} | 保留原名 | 否 | 日志中的“[操作] 保存到所选: {p”可用于定位记录配置应用与留空移除的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:147，Views/AuthPage.xaml.cs:149 | 高·需确认·日志或诊断提示 |
| W487 日志 · 登录头 · 动态文案 | [操作] 浏览器登录抓取: {url} | 标识浏览器抓取目标 | ① 保留原名　② [操作]从浏览器抓取{url}　③ [操作]登录抓取目标：{url} | 保留原名 | 否 | 日志中的“[操作] 浏览器登录抓取: ”可用于定位标识浏览器抓取目标的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:216 | 高·需确认·日志或诊断提示 |
| W489 日志 · 登录头 · 动态文案 | [失败] 源列表为空, 无法批量抓取。 | 提示没有可供抓取的源 | ① 保留原名　② [失败]书源列表为空。　③ [失败]请先加载书源再批量抓取。 | 保留原名 | 否 | 日志中的“[失败] 源列表为空, 无法”可用于定位提示没有可供抓取的源的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:250 | 高·需确认·日志或诊断提示 |
| W490 日志 · 登录头 · 动态文案 | 批量: 未选中任何源, 按全部 {urls.Count} 个源按站点去重抓取。 | 提示未选择时使用全部站点 | ① 保留原名　② 未选择书源，将对全部{urls.Count}个源按站点去重抓取。　③ 按全部{urls.Count}源抓取，重复站点只抓一次。 | 保留原名 | 否 | 日志中的“批量: 未选中任何源, 按全”可用于定位提示未选择时使用全部站点的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:254 | 高·需确认·日志或诊断提示 |
| W491 日志 · 登录头 · 动态文案 | [失败] 选中的源没有有效网址。 | 提示所选源缺少有效地址 | ① 保留原名　② [失败]所选源的网址均无效。　③ [失败]请检查所选书源地址。 | 保留原名 | 否 | 日志中的“[失败] 选中的源没有有效网”可用于定位提示所选源缺少有效地址的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:271 | 高·需确认·日志或诊断提示 |
| W493 日志 · 登录头 · 动态文案 | 批量: 已跳过 {result.Skipped}/{result.TotalHosts} 个配过 Cookie 的站点。 | 统计批量排除的站点 | ① 保留原名　② 已略过{result.Skipped}/{result.TotalHosts}个已设置Cookie的站点。　③ 共{result.TotalHosts}站，跳过已有Cookie的{result.Skipped}站。 | 保留原名 | 否 | 日志中的“批量: 已跳过 {resul”可用于定位统计批量排除的站点的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:283 | 高·需确认·日志或诊断提示 |
| W494 日志 · 登录头 · 动态文案 | 批量: 正在抓取 {host} 的 Cookie… | 记录进行中的凭据获取 | ① 保留原名　② 正在读取{host}的Cookie…　③ 批量抓取中·目标{host}… | 保留原名 | 否 | 日志中的“批量: 正在抓取 {host”可用于定位记录进行中的凭据获取的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:378 | 高·需确认·日志或诊断提示 |
| W495 日志 · 登录头 · 动态文案 | [操作] 已请求结束批量… | 提示已发送停止批次命令 | ① 保留原名　② [操作]已请求停止本批…　③ [操作]正在结束批量抓取… | 保留原名 | 否 | 日志中的“[操作] 已请求结束批量…”可用于定位提示已发送停止批次命令的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:417 | 高·需确认·日志或诊断提示 |
| W496 日志 · 登录头 · 动态文案 | [操作] 已抓取 {info.Host} 的 Cookie → 点「保存到所选」写入。 | 引导手动持久化抓取结果 | ① 保留原名　② [操作]已获取{info.Host}的Cookie，点击「保存到所选」。　③ [操作]请保存已抓取的{info.Host}登录配置。 | 保留原名 | 否 | 日志中的“[操作] 已抓取 {info”可用于定位引导手动持久化抓取结果的环节，需沿用原级别及操作名。 | Views/AuthPage.xaml.cs:468 | 高·需确认·日志或诊断提示 |

### AI 联动（43）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W296 AI 联动 · Text | 允许本机 AI 助手（Skill）通过安全接口控制本软件：搜索、下载、校验、登录头、书籍管理、进程控制。软件需保持运行。 | 说明AI助手可控制的功能 | ① 保留原名　② 软件运行时，本机AI助手可搜索、下载、校验并控制任务、登录头和书籍。　③ 允许本机AI通过接口操作书源、书籍和任务，使用期间请保持软件运行。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:30 Text | 高·需确认·权限 |
| W297 AI 联动 · Text | 联动服务 | 控制本机服务启停 | ① 保留原名　② 启用AI联动　③ 本机联动开关 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:49 Text | 高·需确认·权限 |
| W298 AI 联动 · Text | 开启后将在本机回环地址（127.0.0.1）开放控制接口，AI 凭令牌调用；关闭后立即断开。 | 说明监听范围与令牌要求 | ① 保留原名　② 开启后AI凭令牌访问127.0.0.1，关闭即断开。　③ 本机接口仅在开启时接受带令牌的调用（127.0.0.1）。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:51 Text | 高·需确认·权限 |
| W299 AI 联动 · Text | 连接信息 | 汇集地址和访问凭据 | ① 保留原名　② 联动连接信息　③ 接入参数 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:80 Text | 高·需确认·权限 |
| W300 AI 联动 · Text | 监听地址 | 显示服务地址 | ① 保留原名　② 本机地址　③ 联动接口地址 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml:83 Text | 高·需确认·外部约定 |
| W301 AI 联动 · Text | 访问令牌 | 标注访问凭据 | ① 保留原名　② 联动令牌　③ 接口访问令牌 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:91 Text | 高·需确认·令牌权限 |
| W302 AI 联动 · Content | 显示/隐藏 | 切换令牌明文可见性 | ① 保留原名　② 显示或隐藏令牌　③ 切换令牌可见性 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:97 Content | 高·需确认·权限 |
| W303 AI 联动 · Content | 复制 | 复制联动凭据 | ① 保留原名　② 复制令牌　③ 复制访问令牌 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:98 Content | 高·需确认·令牌权限 |
| W304 AI 联动 · Content | 重置 | 使旧令牌失效并生成新令牌 | ① 保留原名　② 重置令牌　③ 换发令牌 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:99 Content | 高·需确认·令牌权限 |
| W305 AI 联动 · Text | 发现文件：%LOCALAPPDATA%\BookSourceAggregator\bridge.json | 提供桥接配置文件位置 | ① 保留原名　② 联动配置文件：%LOCALAPPDATA%\BookSourceAggregator\bridge.json　③ 连接信息路径：%LOCALAPPDATA%\BookSourceAggregator\bridge.json | 保留原名 | 待核实 | 复制内容另列开发环境路径，需核对两种启动方式 | Views/BridgePage.xaml:101 Text | 高·需确认·外部约定 |
| W306 AI 联动 · Text | 仅监听 127.0.0.1 · 请求须携带 Bearer 令牌 · 关闭软件或关闭开关后令牌即失效 | 说明令牌使用范围与失效条件 | ① 保留原名　② 只接受127.0.0.1上的Bearer令牌请求，关闭软件或联动后令牌失效。　③ 接口仅监听127.0.0.1，须用Bearer令牌，退出或停用后失效。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml:104 Text | 高·需确认·权限 |
| W307 AI 联动 · Text | Skill 安装提示词 | 标识发给助手的指令 | ① 保留原名　② AI接入提示词　③ Skill接入说明 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml:123 Text | 高·需确认·外部约定 |
| W308 AI 联动 · Content | 复制完整提示词 | 复制完整接入指令 | ① 保留原名　② 复制安装提示词　③ 复制整段接入说明 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml:126 Content | 高·需确认·外部约定 |
| W309 AI 联动 · Text | 将以下完整提示词发送给 AI（ZCode、Claude 等），它将自动发现并接入当前运行的软件，无需额外说明： | 介绍发送提示词后的接入流程 | ① 保留原名　② 将完整提示词发给ZCode或Claude等助手，以发现并连接当前软件。　③ 把下方指令发给AI助手，让它自动查找本机服务并接入。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml:130 Text | 高·需确认·外部约定 |
| W310 AI 联动 · Text | 最近调用 | 显示最近的接口操作 | ① 保留原名　② 最近的AI请求　③ 联动调用记录 | 保留原名 | 否 | 结合所在区域可直接显示最近的接口操作，扩写会增加阅读负担。 | Views/BridgePage.xaml:157 Text | 低 |
| W311 AI 联动 · 动态文案 | 你可以通过本机回环接口操控正在运行的桌面软件「书源聚合下载器」(bookdl)。↵↵ | 介绍可控制的桌面应用 | ① 保留原名　② 通过本机回环接口控制运行中的「书源聚合下载器」(bookdl)。　③ 「书源聚合下载器」(bookdl)运行时可通过本机回环接口操作。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:17 | 高·需确认·外部约定 |
| W312 AI 联动 · 动态文案 | 【前置检查】↵ | 指定连接前的准备条件 | ① 保留原名　② 【连接前检查】　③ 【启动条件】 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:18 | 高·需确认·外部约定 |
| W313 AI 联动 · 动态文案 | 读取发现文件 bridge.json（内容含 port / token / pid / version）：安装版在 %LOCALAPPDATA%\BookSourceAggregator\，直接跑 python server.py 的开发形态在仓库根。↵ | 指明两种模式的发现文件 | ① 保留原名　② 读取bridge.json中的port、token、pid、version，安装版在%LOCALAPPDATA%\BookSourceAggregator\，开发版在仓库根。　③ 安装版到%LOCALAPPDATA%\BookSourceAggregator\、直接运行python服务器时到仓库根读取bridge.json（port/token/pid/version）。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:19 | 高·需确认·外部约定 |
| W314 AI 联动 · 动态文案 | 文件不存在或 pid 已退出 → 软件未运行或未开启联动：请提示用户："请启动软件，并在侧边栏「AI 联动」页打开开关"。然后停止。严禁猜测端口或令牌。↵↵ | 限制没有有效服务时的操作 | ① 保留原名　② 文件缺失或pid退出时提示启动软件并开启「AI联动」，随即停止，严禁猜端口和令牌。　③ 未找到文件或进程已结束，请提示启动软件并开启「AI联动」后停止，禁止猜测端口和令牌。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml.cs:20 | 高·需确认·权限 |
| W315 AI 联动 · 动态文案 | 【调用方式】↵ | 引出请求格式 | ① 保留原名　② 【接口调用】　③ 【请求和事件】 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:21 | 高·需确认·外部约定 |
| W316 AI 联动 · 动态文案 | 命令：POST http://127.0.0.1:{port}/cmd，请求头 Authorization: Bearer {token}，body 为 JSON，如 {"cmd":"search","keyword":"诡秘之主"}。↵ | 说明发送控制命令的格式 | ① 保留原名　② 提交指令：POST http://127.0.0.1:{port}/cmd，请求头 Authorization: Bearer {token}，body 为 JSON，如 {"cmd":"search","keyword":"诡秘之主"}。↵　③ 发送命令：POST http://127.0.0.1:{port}/cmd，请求头 Authorization: Bearer {token}，body 为 JSON，如 {"cmd":"search","keyword":"诡秘之主"}。↵ | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:22 | 高·需确认·外部约定 |
| W317 AI 联动 · 动态文案 | 事件轮询：GET http://127.0.0.1:{port}/events?since=序号，返回增量事件（进度/命中/完成）。↵ | 说明增量事件接口 | ① 保留原名　② 获取增量事件：GET http://127.0.0.1:{port}/events?since=序号，返回增量事件（进度/命中/完成）。↵　③ 轮询任务进度：GET http://127.0.0.1:{port}/events?since=序号，返回增量事件（进度/命中/完成）。↵ | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:23 | 高·需确认·外部约定 |
| W318 AI 联动 · 动态文案 | 所有响应均为 JSON；收到 {"type":"busy"} 表示有同类任务在跑，等待轮询结果即可。↵↵ | 说明忙状态下应等待 | ① 保留原名　② 响应为JSON，busy时等待轮询结果。　③ 收到JSON忙状态表示同类任务运行中，继续轮询等待。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:24 | 高·需确认·外部约定 |
| W319 AI 联动 · 动态文案 | 【命令清单】↵ | 引出支持的控制指令 | ① 保留原名　② 【可用命令】　③ 【接口命令一览】 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:25 | 高·需确认·外部约定 |
| W320 AI 联动 · 动态文案 | search 搜索（可并发多次，各自独立会话）&#124; download 下载（须传完整命中对象）&#124;↵ | 说明搜索和下载调用要求 | ① 保留原名　② search 搜索书目（可并发多次，各自独立会话）&#124; download 下载（须传完整命中对象）&#124;↵　③ search 搜索（可并发多次，各自独立会话）&#124; download 下载所选书目（须传完整命中对象）&#124;↵ | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:26 | 高·需确认·外部约定 |
| W321 AI 联动 · 动态文案 | verify 书源校验（deep=深度）&#124; review 书籍校验（mode=local/cross，ai=是否 AI 定夺）&#124;↵ | 说明两类校验命令 | ① 保留原名　② verify 校验书源（deep=深度）&#124; review 书籍校验（mode=local/cross，ai=是否 AI 定夺）&#124;↵　③ verify 书源校验（deep=深度）&#124; review 校验书籍正文（mode=local/cross，ai=是否 AI 定夺）&#124;↵ | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:27 | 高·需确认·外部约定 |
| W322 AI 联动 · 动态文案 | tasks.list / task.stop / task.pause 进程控制 &#124; sources.list / add / remove 书源管理 &#124;↵ | 说明任务与书源命令 | ① 保留原名　② tasks.list / task.stop / task.pause 控制任务 &#124; sources.list / add / remove 书源管理 &#124;↵　③ tasks.list / task.stop / task.pause 进程控制 &#124; sources.list / add / remove 维护书源清单 &#124;↵ | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:28 | 高·需确认·外部约定 |
| W323 AI 联动 · 动态文案 | auth.list / auth.save 登录头 &#124; downloads.list / open / delete 书籍管理 &#124;↵ | 说明凭据与下载文件命令 | ① 保留原名　② auth.list / auth.save 登录头配置 &#124; downloads.list / open / delete 书籍管理 &#124;↵　③ auth.list / auth.save 登录头 &#124; downloads.list / open / delete 操作下载书籍 &#124;↵ | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:29 | 高·需确认·外部约定 |
| W324 AI 联动 · 动态文案 | ai.config AI 配置 &#124; reports.get 校验报告 &#124; cache.clear / data.clear 清理（危险，必须先向用户确认）。↵↵ | 列出配置报告及清理授权要求 | ① 保留原名　② ai.config AI 配置 &#124; reports.get 读取校验报告 &#124; cache.clear / data.clear 清理（危险，必须先向用户确认）。↵↵　③ ai.config 配置 AI 服务 &#124; reports.get 校验报告 &#124; cache.clear / data.clear 清理（危险，必须先向用户确认）。↵↵ | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:30 | 高·需确认·外部约定 |
| W325 AI 联动 · 动态文案 | 【行为约束】↵ | 引出助手执行限制 | ① 保留原名　② 【操作限制】　③ 【执行要求】 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:31 | 高·需确认·外部约定 |
| W326 AI 联动 · 动态文案 | 1. 长任务（搜索/下载/校验）受理后用 tasks.list 轮询进度，完成前不要重复下发。↵ | 禁止重复提交运行中任务 | ① 保留原名　② 长任务受理后用tasks.list查看进度，完成前禁止重复提交。　③ 搜索、下载、校验只提交一次，完成前用tasks.list轮询。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:32 | 高·需确认·外部约定 |
| W327 AI 联动 · 动态文案 | 2. 涉及删除/清空的命令必须先向用户确认再执行。↵ | 约束删除和清空需先确认 | ① 保留原名　② 删除或清空前必须先取得用户确认。　③ 先向用户确认，获准后才能删除或清空。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml.cs:33 | 高·需确认·权限 |
| W328 AI 联动 · 动态文案 | 3. 软件未运行或命令失败时明确告知用户，不得静默失败。↵ | 要求报告离线及调用故障 | ① 保留原名　② 软件未启动或命令失败时必须通知用户。　③ 遇到离线或执行失败须明确告知用户。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:34 | 高·需确认·外部约定 |
| W329 AI 联动 · 动态文案 | 4. 任务完成后把结果汇总成清单汇报（成功几本 / 失败几本 / 失败原因）。 | 要求按结果反馈处理数量 | ① 保留原名　② 结束时汇报成功数、失败数及失败原因。　③ 完成后列出成功和失败的本数并说明失败原因。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/BridgePage.xaml.cs:35 | 高·需确认·外部约定 |
| W330 AI 联动 · 动态文案 | 后端未运行, 无法开启联动 | 提示联动服务无法启动 | ① 保留原名　② 服务未启动，无法开启联动　③ 请先启动后端服务再开启联动 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml.cs:64 ViewModel.Status | 高·需确认·权限 |
| W331 AI 联动 · 动态文案 | 令牌已复制 | 反馈令牌复制成功 | ① 保留原名　② 已复制访问令牌　③ 令牌已复制到剪贴板 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml.cs:91 ViewModel.Status | 高·需确认·权限 |
| W332 AI 联动 · 动态文案 | 令牌已重置，旧令牌立即失效 | 提示旧访问令牌失效 | ① 保留原名　② 已换发令牌，原令牌立即失效　③ 原令牌已失效，请使用新令牌 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/BridgePage.xaml.cs:108 ViewModel.Status | 高·需确认·旧令牌失效 |
| W333 AI 联动 · 动态文案 | 安装提示词已复制 | 反馈提示词复制完成 | ① 保留原名　② 已复制完整提示词　③ AI接入指令已复制 | 保留原名 | 否 | 已能反馈提示词复制完成，用词与相邻操作一致。 | Views/BridgePage.xaml.cs:116 ViewModel.Status | 低 |
| W334 AI 联动 · 动态文案 | 未启用 | 表示联动处于关闭状态 | ① 保留原名　② 未开启　③ 联动已关闭 | 保留原名 | 否 | 结合所在区域可直接表示联动处于关闭状态，扩写会增加阅读负担。 | ViewModels/BridgeViewModel.cs:39 _status，ViewModels/BridgeViewModel.cs:126 Status | 高·需确认·复用 |
| W335 AI 联动 · 动态文案 | 启动中… | 等待接口启动 | ① 保留原名　② 正在开启联动…　③ 正在启动服务… | 保留原名 | 否 | 结合所在区域可直接等待接口启动，扩写会增加阅读负担。 | ViewModels/BridgeViewModel.cs:99 Status | 低 |
| W336 AI 联动 · 动态文案 | 关闭中… | 等待接口关闭 | ① 保留原名　② 正在关闭联动…　③ 正在停止服务… | 保留原名 | 否 | 结合所在区域可直接等待接口关闭，扩写会增加阅读负担。 | ViewModels/BridgeViewModel.cs:99 Status | 低 |
| W337 AI 联动 · 动态文案 | 运行中 | 表示服务已启动 | ① 保留原名　② 联动已开启　③ 服务运行中 | 保留原名 | 否 | 结合所在区域可直接表示服务已启动，扩写会增加阅读负担。 | ViewModels/BridgeViewModel.cs:116 Status | 低 |
| W338 AI 联动 · 动态文案 | [失败] {message} | 反馈联动失败 | ① 保留原名　② 联动失败：{message}　③ 服务出错：{message} | 保留原名 | 否 | “[失败] {messag”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/BridgeViewModel.cs:145 Status | 高·需确认·日志或诊断提示 |

### 进程（85）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W339 进程 · Text | 所有耗时操作集中于此：搜索、下载、校验、批量抓取登录头。支持暂停、停止与一键返回操作界面。 | 说明任务类型和操作入口 | ① 保留原名　② 可查看搜索、下载、校验和批量抓取进度，按状态控制任务或返回原页面。　③ 在这里跟踪后台任务，按行暂停、停止或返回对应页面。 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/ProcessesPage.xaml:31 Text | 高·需确认·导航 |
| W340 进程 · Content | 清空已完成 | 批量清理终态任务记录 | ① 保留原名　② 清空已结束任务　③ 移除已结束记录 | 保留原名 | 待核实 | 核对清理是否也包含失败和取消任务 | Views/ProcessesPage.xaml:46 Content | 高·需确认·删除 |
| W341 进程 · Text | 站点速度 | 设置站点请求间隔 | ① 保留原名　② 站点限速　③ 请求间隔 | 保留原名 | 否 | 结合所在区域可直接设置站点请求间隔，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:68 Text | 低 |
| W342 进程 · Text | 未单独配置的站点使用全局默认速度档 | 解释未配置站点的速度来源 | ① 保留原名　② 未设置的站点沿用全局速度。　③ 未单独指定时按默认档限速。 | 保留原名 | 否 | 已能解释未配置站点的速度来源，用词与相邻操作一致。 | Views/ProcessesPage.xaml:71 Text | 低 |
| W343 进程 · Text | 全局默认速度档 | 设置未单独配置站点的请求间隔 | ① 保留原名　② 默认请求间隔　③ 全局限速档位 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ProcessesPage.xaml:75 Text，Views/ProcessesPage.xaml:80 AutomationProperties.Name | 高·需确认·无障碍 |
| W344 进程 · Content | 添加站点 | 发起站点速度设置 | ① 保留原名　② 添加限速站点　③ 单独设置站点速度 | 保留原名 | 否 | 结合所在区域可直接新建站点限速例外，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:82 Content | 高·需确认·关联对话框标题 |
| W345 进程 · Text | 还没有单独配置的站点 —— 所有站点按上面的全局默认档限速。 | 说明所有站点采用默认档 | ① 保留原名　② 暂无单独设置，所有站点使用默认档。　③ 所有站点均按全局速度限速。 | 保留原名 | 否 | 现有说明能说明所有站点采用默认档，没有发现会引错操作的信息。 | Views/ProcessesPage.xaml:86 Text | 低 |
| W346 进程 · Content | 移除 | 移除单站限速覆盖 | ① 保留原名　② 恢复默认速度　③ 移除站点设置 | 保留原名 | 否 | 结合所在区域可直接移除单站限速覆盖，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:124 Content | 低 |
| W347 进程 · Text | 类型 | 区分任务类别 | ① 保留原名　② 任务类型　③ 操作类别 | 保留原名 | 否 | 结合所在区域可直接区分任务类别，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:151 Text | 低 |
| W348 进程 · Text | 任务名称 | 标识任务具体对象 | ① 保留原名　② 任务　③ 任务标题 | 保留原名 | 否 | 结合所在区域可直接标识任务具体对象，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:152 Text | 低 |
| W349 进程 · Text | 方式 | 显示执行模式 | ① 保留原名　② 执行方式　③ 任务模式 | 保留原名 | 否 | 结合所在区域可直接显示执行模式，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:153 Text | 低 |
| W350 进程 · Text | 状态 | 显示任务生命周期状态 | ① 保留原名　② 任务状态　③ 运行状态 | 保留原名 | 否 | 结合所在区域可直接显示任务生命周期状态，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:154 Text | 低 |
| W351 进程 · Text | 进度 | 显示已完成比例 | ① 保留原名　② 完成进度　③ 处理进度 | 保留原名 | 否 | 结合所在区域可直接显示已完成比例，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:155 Text | 低 |
| W352 进程 · Text | 操作 | 列出当前可执行命令 | ① 保留原名　② 任务操作　③ 可用操作 | 保留原名 | 否 | 结合所在区域可直接列出当前可执行命令，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:156 Text | 低 |
| W353 进程 · Content | 暂停 | 暂停运行中的任务 | ① 保留原名　② 暂停任务　③ 暂停执行 | 保留原名 | 否 | 结合所在区域可直接暂停运行中的任务，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:224 Content | 低 |
| W354 进程 · Content | 继续 | 恢复暂停的任务 | ① 保留原名　② 继续任务　③ 恢复执行 | 保留原名 | 否 | 结合所在区域可直接恢复暂停的任务，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:226 Content | 低 |
| W355 进程 · Content | 停止 | 终止该行任务 | ① 保留原名　② 停止任务　③ 终止执行 | 保留原名 | 否 | 与暂停、继续分开，停止明确结束该行任务。 | Views/ProcessesPage.xaml:228 Content | 低 |
| W356 进程 · Content | 移除 | 移除已结束的任务行 | ① 保留原名　② 移除记录　③ 隐藏此任务 | 保留原名 | 否 | 结合所在区域可直接移除已结束的任务行，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:230 Content | 低 |
| W357 进程 · Content | 返回搜索页 | 打开关联搜索会话 | ① 保留原名　② 返回搜索　③ 查看搜索结果 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/ProcessesPage.xaml:232 Content | 高·需确认·导航 |
| W358 进程 · Content | 查看书籍 | 从任务跳转至下载列表 | ① 保留原名　② 查看下载列表　③ 前往下载页 | 查看下载列表 | 需确认 | 点击后仅跳转到下载列表，没有打开或定位当前书籍。 | Views/ProcessesPage.xaml:234 Content | 高·需确认·导航。ProcessesPage.xaml.cs:344 导航到 downloads。 |
| W359 进程 · Content | 返回校验页 | 打开已生成的书籍报告 | ① 保留原名　② 返回书籍校验　③ 返回校验结果 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/ProcessesPage.xaml:236 Content | 高·需确认·导航 |
| W360 进程 · Content | 停止整批 | 终止一组下载 | ① 保留原名　② 停止整批下载　③ 取消本批剩余任务 | 保留原名 | 否 | 结合所在区域可直接终止一组下载，扩写会增加阅读负担。 | Views/ProcessesPage.xaml:288 Content，Views/ProcessesPage.xaml.cs:263 | 高·需确认·确认框 |
| W361 进程 · Text | 暂无后台任务 · 搜索、校验、下载、批量抓取登录头的进度将在此显示 | 介绍空列表将显示的任务 | ① 保留原名　② 暂无后台任务，搜索、校验、下载及批量抓取开始后可查看进度。　③ 尚无任务，开始搜索、下载、校验或抓取后在这里跟踪。 | 保留原名 | 否 | 现有说明能介绍空列表将显示的任务，没有发现会引错操作的信息。 | Views/ProcessesPage.xaml:303 Text | 高·需确认·凭据相关术语 |
| W362 进程 · 动态文案 | 添加 | 提交新增站点设置 | ① 保留原名　② 添加配置　③ 加入限速列表 | 保留原名 | 否 | 结合所在区域可直接确认添加速度例外，扩写会增加阅读负担。 | Views/ProcessesPage.xaml.cs:122 PrimaryButtonText | 高·需确认·对话框 |
| W363 进程 · 动态文案 | 取消 | 退出添加站点 | ① 保留原名　② 放弃添加　③ 返回列表 | 保留原名 | 否 | 结合所在区域可直接退出添加站点，扩写会增加阅读负担。 | Views/ProcessesPage.xaml.cs:123 CloseButtonText | 低 |
| W364 进程 · 动态文案 | 后端未运行, 无法读取进程。 | 提示任务列表连接异常 | ① 保留原名　② 后端未启动，无法读取任务。　③ 无法获取进程，请先启动服务。 | 保留原名 | 否 | 已能提示任务列表连接异常，用词与相邻操作一致。 | Views/ProcessesPage.xaml.cs:180 ViewModel.Status | 低 |
| W365 进程 · 动态文案 | 后端未运行, 无法设置限流策略。 | 提示设置限流失败 | ① 保留原名　② 后端未启动，无法调整限速。　③ 请先启动服务再设置限流。 | 保留原名 | 否 | 已能提示设置限流失败，用词与相邻操作一致。 | Views/ProcessesPage.xaml.cs:215 ViewModel.Status | 低 |
| W366 进程 · 动态文案 | 后端未运行, 无法清理。 | 提示清理请求未提交 | ① 保留原名　② 服务未启动，无法清理任务。　③ 后端离线，无法移除记录。 | 保留原名 | 否 | 已能提示清理请求未提交，用词与相邻操作一致。 | Views/ProcessesPage.xaml.cs:231 ViewModel.Status | 低 |
| W367 进程 · 动态文案 | 停止这一批的 {group.Children.Count} 个任务? | 确认批次内待停止的任务数量 | ① 保留原名　② 确认停止这批{group.Children.Count}个任务？　③ 要终止本批{group.Children.Count}个下载任务吗？ | 保留原名 | 否 | 已能确认批次内待停止的任务数量，现有变量保留了定位所需的信息。 | Views/ProcessesPage.xaml.cs:261 | 高·需确认·确认框 |
| W368 进程 · 动态文案 | 整批下载会被取消, 已下载完的书不受影响。 | 说明取消整批对成品的影响 | ① 保留原名　② 已完成的书保留，其余下载将停止。　③ 停止本批下载，保留已下载完成的文件。 | 保留原名 | 否 | 现有说明能说明取消整批对成品的影响，没有发现会引错操作的信息。 | Views/ProcessesPage.xaml.cs:262 | 高·需确认·确认框 |
| W369 进程 · 动态文案 | 搜索  | 为搜索任务构造标题 | ① 保留原名　② 查找书籍　③ 搜书 | 保留原名 | 否 | “搜索 ”参与取值或判断，改显示值可能改变现有匹配。 | Views/ProcessesPage.xaml.cs:337 keyword | 高·需确认·判断 |
| W370 进程 · 动态文案 | 自动 · 先快后慢 | 自动调整请求间隔 | ① 保留原名　② 自动·逐步减速　③ 自动调速·逐步放慢 | 保留原名 | 否 | “自动 · 先快后慢”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:24 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W371 进程 · 动态文案 | 自动 · 先快后慢 | 自动调整请求间隔 | ① 保留原名　② 自动·逐步减速　③ 自动调速·逐步放慢 | 保留原名 | 否 | “自动 · 先快后慢”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:925 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W372 进程 · 动态文案 | 自动 · 先快后慢 | 自动调整请求间隔 | ① 保留原名　② 自动·逐步减速　③ 自动调速·逐步放慢 | 保留原名 | 否 | “自动 · 先快后慢”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:987 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W373 进程 · 动态文案 | 自动 · 先快后慢 | 自动调整请求间隔 | ① 保留原名　② 自动·逐步减速　③ 自动调速·逐步放慢 | 保留原名 | 否 | “自动 · 先快后慢”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:991 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W374 进程 · 动态文案 | 温和 · 3.5 秒/请求 | 以3.5秒间隔发请求 | ① 保留原名　② 温和·间隔3.5秒　③ 温和·请求间隔3.5秒 | 保留原名 | 否 | “温和 · 3.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:25 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W375 进程 · 动态文案 | 温和 · 3.5 秒/请求 | 以3.5秒间隔发请求 | ① 保留原名　② 温和·每3.5秒一次　③ 温和·请求间隔3.5秒 | 保留原名 | 否 | “温和 · 3.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:925 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W376 进程 · 动态文案 | 温和 · 3.5 秒/请求 | 以3.5秒间隔发请求 | ① 保留原名　② 温和·每3.5秒一次　③ 温和·请求间隔3.5秒 | 保留原名 | 否 | “温和 · 3.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:988 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W377 进程 · 动态文案 | 标准 · 1.5 秒/请求 | 以1.5秒间隔发请求 | ① 保留原名　② 标准·间隔1.5秒　③ 标准·请求间隔1.5秒 | 保留原名 | 否 | “标准 · 1.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:26 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W378 进程 · 动态文案 | 标准 · 1.5 秒/请求 | 以1.5秒间隔发请求 | ① 保留原名　② 标准·每1.5秒一次　③ 标准·请求间隔1.5秒 | 保留原名 | 否 | “标准 · 1.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:925 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W379 进程 · 动态文案 | 标准 · 1.5 秒/请求 | 以1.5秒间隔发请求 | ① 保留原名　② 标准·每1.5秒一次　③ 标准·请求间隔1.5秒 | 保留原名 | 否 | “标准 · 1.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:989 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W380 进程 · 动态文案 | 激进 · 0.5 秒/请求 | 以0.5秒间隔发请求 | ① 保留原名　② 激进·间隔0.5秒　③ 激进·请求间隔0.5秒 | 保留原名 | 否 | “激进 · 0.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:27 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W381 进程 · 动态文案 | 激进 · 0.5 秒/请求 | 以0.5秒间隔发请求 | ① 保留原名　② 激进·每0.5秒一次　③ 激进·请求间隔0.5秒 | 保留原名 | 否 | “激进 · 0.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:925 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W382 进程 · 动态文案 | 激进 · 0.5 秒/请求 | 以0.5秒间隔发请求 | ① 保留原名　② 激进·每0.5秒一次　③ 激进·请求间隔0.5秒 | 保留原名 | 否 | “激进 · 0.5 秒/请”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:990 | 高·需确认·ProcessesViewModel.cs:977–980 根据中文前缀选择档位。 |
| W383 进程 · 动态文案 | 就绪 | 等待任务操作 | ① 保留原名　② 等待任务　③ 可以操作 | 保留原名 | 否 | 结合所在区域可直接等待任务操作，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:68 _status | 低 |
| W384 进程 · 动态文案 | 共 {TotalCount} 个任务 · 进行中 {RunningCount} | 概览全部及活动任务 | ① 保留原名　② 运行中{RunningCount}项，共{TotalCount}项　③ 任务总数{TotalCount}·正在运行{RunningCount} | 保留原名 | 否 | 已能概览全部及活动任务，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:143 HeaderText | 低 |
| W385 进程 · 动态文案 | 已受理任务 #{id}: {title} | 反馈创建的任务编号与名称 | ① 保留原名　② 任务已受理：{title}（#{id}）　③ 已接收「{title}」·任务#{id} | 保留原名 | 否 | 已能反馈创建的任务编号与名称，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:181 Status | 低 |
| W386 进程 · 动态文案 | 还没有进程 | 提示任务清单为空 | ① 保留原名　② 暂无任务　③ 尚无后台任务 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | ViewModels/ProcessesViewModel.cs:204 Status | 高·需确认·导航 |
| W387 进程 · 动态文案 | 已加载 {Tasks.Count} 个进程 | 表示任务列表读取完成 | ① 保留原名　② 已加载{Tasks.Count}个任务　③ 已获取{Tasks.Count}条进程记录 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | ViewModels/ProcessesViewModel.cs:204 Status | 高·需确认·导航 |
| W388 进程 · 动态文案 | 任务 #{id} 已暂停 | 反馈指定任务暂停 | ① 保留原名　② 已暂停任务#{id}　③ 任务#{id}暂停成功 | 保留原名 | 否 | 已能反馈指定任务暂停，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:218 Status | 低 |
| W389 进程 · 动态文案 | 任务 #{id} 已继续 | 反馈指定任务恢复 | ① 保留原名　② 任务#{id}已恢复　③ 已继续执行任务#{id} | 保留原名 | 否 | 已能反馈指定任务恢复，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:218 Status | 低 |
| W390 进程 · 动态文案 | 已移除任务 #{id} | 反馈任务移除结果 | ① 保留原名　② 已移除任务#{id}　③ 已清理任务#{id}的记录 | 保留原名 | 否 | 已能反馈任务移除结果，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:228 Status | 低 |
| W391 进程 · 动态文案 | 任务仍在收尾, 稍后再移除 | 解释暂时无法移除 | ① 保留原名　② 任务结束中，请稍后移除。　③ 收尾完成后可移除。 | 保留原名 | 否 | 已能解释暂时无法移除，用词与相邻操作一致。 | ViewModels/ProcessesViewModel.cs:234 row.Note | 低 |
| W392 进程 · 动态文案 | 任务 #{id} 仍在收尾, 稍后再试 | 提示指定任务仍未结束 | ① 保留原名　② 任务#{id}结束中，请稍候。　③ 请等任务#{id}收尾后重试。 | 保留原名 | 否 | 已能提示指定任务仍未结束，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:237 Status | 低 |
| W393 进程 · 动态文案 | 已清空 {removedIds.Count} 个已完结进程 | 统计已清除的终态记录 | ① 保留原名　② 移除了{removedIds.Count}条已结束任务记录　③ 已清理{removedIds.Count}项已结束任务 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | ViewModels/ProcessesViewModel.cs:249 Status | 高·需确认·导航 |
| W394 进程 · 动态文案 | 已请求停止批次 #{batchId} 的 {count} 个任务 | 标明已发送批量停止请求 | ① 保留原名　② 已申请停止批次#{batchId}中的{count}项　③ 已发出停止请求·批次#{batchId}·{count}个任务 | 保留原名 | 否 | 已能标明已发送批量停止请求，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:258 Status | 低 |
| W395 进程 · 动态文案 | [失败] {message} | 反馈任务命令错误 | ① 保留原名　② 操作失败：{message}　③ 任务出错：{message} | 保留原名 | 否 | 已能反馈任务命令错误，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:276 Status | 高·需确认·日志或诊断提示 |
| W396 进程 · 动态文案 | [失败] {message} | 反馈任务命令错误 | ① 保留原名　② 操作失败：{message}　③ 任务出错：{message} | 保留原名 | 否 | 已能反馈任务命令错误，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:454 Status | 高·需确认·日志或诊断提示 |
| W397 进程 · 动态文案 | 域名 {cool.Host} 触发限流 (第 {cool.RetryCount} 次) | 通知特定域名触发限流 | ① 保留原名　② {cool.Host}第{cool.RetryCount}次被限流　③ 站点请求受限：{cool.Host}（第{cool.RetryCount}次） | 保留原名 | 否 | 已能通知特定域名触发限流，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:337 row.Note | 低 |
| W398 进程 · 动态文案 | {done.Title}: {done.IssueCount} 个问题 | 展示书籍报告问题数量 | ① 保留原名　② {done.Title}·发现{done.IssueCount}项　③ 《{done.Title}》有{done.IssueCount}处待查 | 保留原名 | 否 | 已能展示书籍报告问题数量，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:355 row.Note | 低 |
| W399 进程 · 动态文案 | 命中 {sres.HitCount} 本 | 汇总搜索任务命中数 | ① 保留原名　② 找到{sres.HitCount}本　③ 结果{sres.HitCount}本 | 保留原名 | 否 | 已能汇总搜索任务命中数，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:386 row.Note | 低 |
| W400 进程 · 动态文案 | {vprog.FileName} · {vprog.OkCount} 有效 / {vprog.BadCount} 失效 | 汇报正在探测文件的有效率 | ① 保留原名　② {vprog.FileName}·有效{vprog.OkCount}·失效{vprog.BadCount}　③ 已查{vprog.FileName}：可用{vprog.OkCount}，失效{vprog.BadCount} | 保留原名 | 否 | 已能汇报正在探测文件的有效率，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:408 row.Note | 低 |
| W401 进程 · 动态文案 | {vfd.FileName} · 有效 {vfd.OkCount} / 失效 {vfd.BadCount} | 汇总已探测文件的结果 | ① 保留原名　② {vfd.FileName}·可用{vfd.OkCount}个·失效{vfd.BadCount}个　③ 文件完成：{vfd.FileName}，有效{vfd.OkCount}，失效{vfd.BadCount} | 保留原名 | 否 | 已能汇总已探测文件的结果，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:412 row.Note | 低 |
| W402 进程 · 动态文案 | 校验完成 · 有效 {vdone.TotalOk} / 失效 {vdone.TotalBad} | 汇总整轮校验结果 | ① 保留原名　② 书源校验完成，有效{vdone.TotalOk}，失效{vdone.TotalBad}　③ 检查结束·可用{vdone.TotalOk}·失效{vdone.TotalBad} | 保留原名 | 否 | 已能汇总整轮校验结果，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:422 row.Note | 低 |
| W403 进程 · 动态文案 | 搜索 | 标记搜书任务 | ① 保留原名　② 搜书　③ 书籍搜索 | 保留原名 | 否 | 结合所在区域可直接标记搜书任务，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:618 | 低 |
| W404 进程 · 动态文案 | 书源校验 | 标识书源可用性校验任务 | ① 保留原名　② 检查书源　③ 书源可用性校验 | 保留原名 | 否 | 结合所在区域可直接区分书源连通性任务，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:619 | 低 |
| W405 进程 · 动态文案 | 校验 | 区分书籍校验与书源校验任务 | ① 保留原名　② 书籍校验　③ 校验书籍正文 | 书籍校验 | 是 | 同列已把 verify 标为“书源校验”。review 检查书籍正文，需点明对象。 | ViewModels/ProcessesViewModel.cs:620 | 低。只改 review 的显示分支。 |
| W406 进程 · 动态文案 | 登录头 | 标记批量获取凭据 | ① 保留原名　② 登录头抓取　③ 批量抓取登录头 | 保留原名 | 否 | 结合所在区域可直接标记批量获取凭据，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:621 | 高·需确认·凭据相关术语 |
| W407 进程 · 动态文案 | 下载 | 标记下载任务 | ① 保留原名　② 书籍下载　③ 下载书籍 | 保留原名 | 否 | 结合所在区域可直接标记下载任务，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:622 | 低 |
| W408 进程 · 动态文案 | 任务 #{Id} | 缺少标题时显示任务编号 | ① 保留原名　② 后台任务#{Id}　③ 任务编号{Id} | 保留原名 | 否 | 已能缺少标题时显示任务编号，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:649 | 低 |
| W409 进程 · 动态文案 | 单本 | 标识单本处理方式 | ① 保留原名　② 单本任务　③ 仅一本 | 保留原名 | 否 | 结合所在区域可直接标识单本处理方式，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:666 | 低 |
| W410 进程 · 动态文案 | 批量 | 标识成组处理方式 | ① 保留原名　② 批量处理　③ 多项执行 | 保留原名 | 否 | “批量”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:667 | 高·需确认·判断 |
| W411 进程 · 动态文案 | 批量 | 标识成组处理方式 | ① 保留原名　② 批量处理　③ 多项执行 | 保留原名 | 否 | “批量”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ProcessesViewModel.cs:668 | 高·需确认·判断 |
| W412 进程 · 动态文案 | 本地规则 | 标识本地检测方式 | ① 保留原名　② 本地检查　③ 按规则校验 | 保留原名 | 否 | 结合所在区域可直接标识本地检测方式，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:669 | 低 |
| W413 进程 · 动态文案 | 多源交叉 | 标识多版本比对方式 | ① 保留原名　② 多源比对　③ 跨源校验 | 保留原名 | 否 | 结合所在区域可直接标识多版本比对方式，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:670 | 低 |
| W414 进程 · 动态文案 | 深度 | 标识书源深入探测 | ① 保留原名　② 深度校验　③ 深度探测 | 保留原名 | 否 | 结合所在区域可直接标识书源深入探测，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:671 | 低 |
| W415 进程 · 动态文案 | 限流冷却 {RemainingCoolSeconds}s | 显示限流剩余等待时间 | ① 保留原名　② 限流等待{RemainingCoolSeconds}秒　③ 距恢复请求还有{RemainingCoolSeconds}秒 | 保留原名 | 否 | 已能显示限流剩余等待时间，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:777 | 低 |
| W416 进程 · 动态文案 | 排队中 | 标记已提交尚未运行 | ① 保留原名　② 等待执行　③ 正在排队 | 保留原名 | 否 | 结合所在区域可直接标记已提交尚未运行，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:780 | 低 |
| W417 进程 · 动态文案 | 进行中 | 标记运行中的任务 | ① 保留原名　② 正在执行　③ 运行中 | 保留原名 | 否 | 结合所在区域可直接标记运行中的任务，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:781 | 低 |
| W418 进程 · 动态文案 | 已暂停 | 标记可恢复的暂停状态 | ① 保留原名　② 暂停中　③ 等待继续 | 保留原名 | 否 | 结合所在区域可直接标记可恢复的暂停状态，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:782 | 低 |
| W419 进程 · 动态文案 | 已完成 | 标记任务成功结束 | ① 保留原名　② 执行完成　③ 已结束 | 保留原名 | 否 | 结合所在区域可直接标记任务成功结束，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:783 | 低 |
| W420 进程 · 动态文案 | 已取消 | 标记任务被取消 | ① 保留原名　② 已停止　③ 已撤销 | 保留原名 | 否 | 结合所在区域可直接标记任务被取消，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:784 | 低 |
| W421 进程 · 动态文案 | 失败 | 标记任务出错 | ① 保留原名　② 执行失败　③ 任务失败 | 保留原名 | 否 | 结合所在区域可直接标记任务出错，扩写会增加阅读负担。 | ViewModels/ProcessesViewModel.cs:785 | 低 |
| W422 进程 · 动态文案 | 下载 {Children.Count} 本 | 标识一组下载的规模 | ① 保留原名　② 批量下载·{Children.Count}本　③ 下载批次（{Children.Count}本） | 保留原名 | 否 | 已能标识一组下载的规模，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:876 | 低 |
| W423 进程 · 动态文案 | {done}/{Children.Count} 本完成 | 显示同批已结束书目数 | ① 保留原名　② 已完成{done}/{Children.Count}本　③ 共{Children.Count}本，完成{done}本 | 保留原名 | 否 | 已能显示同批已结束书目数，现有变量保留了定位所需的信息。 | ViewModels/ProcessesViewModel.cs:900 | 低 |

### 日志（19）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W424 日志 · Text | 全部运行日志：校验、搜索、下载、登录头、AI 联动。仅保留最近 5000 条。 | 说明日志来源与容量 | ① 保留原名　② 可按来源筛选，最多保留最近5000条记录。　③ 查看校验、搜索、下载、登录头和AI联动的最近5000条日志。 | 保留原名 | 否 | 现有说明能说明日志来源与容量，没有发现会引错操作的信息。 | Views/LogPage.xaml:28 Text | 高·需确认·复用 |
| W425 日志 · Text | 全部 | 显示所有来源 | ① 保留原名　② 全部来源　③ 所有日志 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogPage.xaml:37 Text | 高·需确认·筛选 |
| W426 日志 · 动态文案 | 全部 | 显示所有来源 | ① 保留原名　② 全部来源　③ 所有日志 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | ViewModels/LogViewModel.cs:23 | 高·需确认·筛选 |
| W427 日志 · Text | 校验 | 筛选校验事件 | ① 保留原名　② 校验日志　③ 校验记录 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogPage.xaml:38 Text，ViewModels/LogViewModel.cs:24，ViewModels/LogViewModel.cs:177 | 高·需确认·筛选 |
| W428 日志 · Text | 搜索 | 筛选搜索事件 | ① 保留原名　② 搜索日志　③ 搜书记录 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogPage.xaml:39 Text，ViewModels/LogViewModel.cs:25，ViewModels/LogViewModel.cs:178 | 高·需确认·筛选 |
| W429 日志 · Text | 下载 | 筛选下载事件 | ① 保留原名　② 下载日志　③ 下载记录 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogPage.xaml:40 Text，ViewModels/LogViewModel.cs:26，ViewModels/LogViewModel.cs:179 | 高·需确认·筛选 |
| W430 日志 · Text | 登录头 | 筛选登录头事件 | ① 保留原名　② 登录头日志　③ 登录配置记录 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogPage.xaml:41 Text，ViewModels/LogViewModel.cs:27，ViewModels/LogViewModel.cs:180 | 高·需确认·筛选 |
| W431 日志 · Text | AI 联动 | 筛选本机联动事件 | ① 保留原名　② AI联动日志　③ 联动记录 | 保留原名 | 否 | 与现有筛选词和来源名称一致，改名会影响查找。 | Views/LogPage.xaml:42 Text，ViewModels/LogViewModel.cs:28，ViewModels/LogViewModel.cs:181 | 高·需确认·筛选 |
| W432 日志 · Content | 自动滚动 | 跟随最新日志 | ① 保留原名　② 自动跟随　③ 滚动到最新 | 保留原名 | 否 | 结合所在区域可直接跟随最新日志，扩写会增加阅读负担。 | Views/LogPage.xaml:46 Content | 低 |
| W433 日志 · Label | 导出 | 导出当前筛选结果 | ① 保留原名　② 导出日志　③ 导出当前列表 | 保留原名 | 否 | 结合所在区域可直接导出当前筛选结果，扩写会增加阅读负担。 | Views/LogPage.xaml:48 Label | 低 |
| W434 日志 · Label | 清空 | 清除全部来源的运行日志 | ① 保留原名　② 清空全部日志　③ 清除所有来源的运行记录 | 清空全部日志 | 需确认 | 筛选只影响显示，清空会同时删除未显示来源的内存记录。 | Views/LogPage.xaml:49 Label | 高·需确认·LogViewModel.cs:162 清空所有来源 |
| W435 日志 · 动态文案 | 当前筛选下没有日志可导出 | 提示当前过滤结果为空 | ① 保留原名　② 当前没有可导出的记录。　③ 请调整筛选后再导出。 | 保留原名 | 否 | 已能提示当前过滤结果为空，用词与相邻操作一致。 | Views/LogPage.xaml.cs:98 ViewModel.Status | 低 |
| W436 日志 · 动态文案 | bookdl-运行日志-{DateTime.Now:yyyy-MM-dd-HHmmss} | 提供日志默认文件名 | ① 保留原名　② bookdl-日志-{时间}　③ 运行记录-{时间} | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/LogPage.xaml.cs:106 SuggestedFileName | 高·需确认·外部约定 |
| W437 日志 · 动态文案 | 文本文件 | 标识导出文件类型 | ① 保留原名　② 纯文本　③ TXT 文件 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/LogPage.xaml.cs:109 | 高·需确认·外部约定 |
| W438 日志 · 动态文案 | 已导出 {rows.Count} 行日志 | 反馈导出行数 | ① 保留原名　② 已保存 {rows.Count} 行日志　③ 导出完成·{rows.Count}行 | 保留原名 | 否 | 已能反馈导出行数，现有变量保留了定位所需的信息。 | Views/LogPage.xaml.cs:125 ViewModel.Status | 低 |
| W439 日志 · 动态文案 | [失败] 导出失败: {ex.Message} | 反馈导出异常 | ① 保留原名　② 无法导出日志：{ex.Message}　③ 保存失败：{ex.Message} | 保留原名 | 否 | 已能反馈导出异常，现有变量保留了定位所需的信息。 | Views/LogPage.xaml.cs:129 ViewModel.Status | 高·需确认·日志或诊断提示 |
| W440 日志 · 动态文案 | 就绪 | 等待日志事件 | ① 保留原名　② 等待记录　③ 准备就绪 | 保留原名 | 否 | 结合所在区域可直接等待日志事件，扩写会增加阅读负担。 | ViewModels/LogViewModel.cs:39 _status | 低 |
| W441 日志 · 动态文案 | 仅保留最近 {Capacity} 条 | 提示日志数量上限 | ① 保留原名　② 最多显示{Capacity}条　③ 保留最新{Capacity}条记录 | 保留原名 | 否 | 已能提示日志数量上限，现有变量保留了定位所需的信息。 | ViewModels/LogViewModel.cs:86 CapacityHint | 低 |
| W442 日志 · 动态文案 | 系统 | 标识系统来源事件 | ① 保留原名　② 系统日志　③ 应用运行 | 保留原名 | 否 | 结合所在区域可直接标识系统来源事件，扩写会增加阅读负担。 | ViewModels/LogViewModel.cs:182 | 低 |

### 日志 · 启动与错误（5）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W443 日志 · 启动与错误 · 动态文案 | [失败] {err.Op}出错: {err.Exception.Message} | 说明具体操作失败 | ① 保留原名　② [失败]{err.Op}失败：{err.Exception.Message}　③ [失败]无法完成{err.Op}：{err.Exception.Message} | 保留原名 | 否 | 日志中的“[失败] {err.Op}出”可用于定位说明具体操作失败的环节，需沿用原级别及操作名。 | App.xaml.cs:82 MainVM | 高·需确认·日志或诊断提示 |
| W444 日志 · 启动与错误 · 动态文案 | 正在启动后端服务… | 提示应用初始化 | ① 保留原名　② 正在连接后台服务…　③ 正在启动服务… | 保留原名 | 否 | 日志中的“正在启动后端服务…”可用于定位提示应用初始化的环节，需沿用原级别及操作名。 | App.xaml.cs:185 vm | 高·需确认·日志或诊断提示 |
| W445 日志 · 启动与错误 · 动态文案 | [失败] 后端启动失败, 后续操作不可用。 | 通知后台启动未成功 | ① 保留原名　② [失败]后台未启动，暂时无法操作。　③ [失败]后端启动失败，无法继续。 | 保留原名 | 否 | 日志中的“[失败] 后端启动失败, 后”可用于定位通知后台启动未成功的环节，需沿用原级别及操作名。 | App.xaml.cs:191 vm | 高·需确认·日志或诊断提示 |
| W446 日志 · 启动与错误 · 动态文案 | [失败] 后端启动异常: {ex.Message} | 记录服务启动异常 | ① 保留原名　② [失败]无法启动后端：{ex.Message}　③ [失败]启动服务时出错：{ex.Message} | 保留原名 | 否 | 日志中的“[失败] 后端启动异常: {”可用于定位记录服务启动异常的环节，需沿用原级别及操作名。 | App.xaml.cs:200 vm | 高·需确认·日志或诊断提示 |
| W447 日志 · 启动与错误 · 动态文案 | [失败] AI 联动桥自动恢复失败: {ex.Message} | 说明联动自恢复失败 | ① 保留原名　② [失败]无法恢复AI联动：{ex.Message}　③ [失败]重启联动服务失败：{ex.Message} | 保留原名 | 否 | 日志中的“[失败] AI 联动桥自动恢”可用于定位说明联动自恢复失败的环节，需沿用原级别及操作名。 | App.xaml.cs:234 MainVM | 高·需确认·日志或诊断提示 |

### 日志 · 后端状态（6）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W448 日志 · 后端状态 · 动态文案 | [失败]  | 为日志标识类型与结果 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | Services/EventRouter.cs:214 | 高·需确认·日志或诊断提示 |
| W449 日志 · 后端状态 · 动态文案 | [失败]  | 为日志标识类型与结果 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | Services/EventRouter.cs:330 | 高·需确认·日志或诊断提示 |
| W457 日志 · 后端状态 · 动态文案 | [失败] [后端]  | 标记来自后端的故障 | ① 保留原名　② [失败]服务端：　③ [失败]后端返回： | 保留原名 | 否 | 日志中的“[失败] [后端] ”可用于定位标记来自后端的故障的环节，需沿用原级别及操作名。 | Services/EventRouter.cs:242，ViewModels/AuthViewModel.cs:579，ViewModels/MainViewModel.cs:1007 | 高·需确认·日志或诊断提示 |
| W458 日志 · 后端状态 · 动态文案 | 已加入清单: {string.Join("、", added)} | 提示书源加入结果 | ① 保留原名　② 已添加书源文件{列表}　③ 已将{列表}纳入清单 | 保留原名 | 否 | 日志中的“已加入清单: {string”可用于定位提示书源加入结果的环节，需沿用原级别及操作名。 | Services/EventRouter.cs:615 | 高·需确认·日志或诊断提示 |
| W459 日志 · 后端状态 · 动态文案 | [注意] 跳过校验产物(不能当书源输入): {string.Join("、", skipped)} | 说明忽略校验产物的原因 | ① 保留原名　② [注意]校验文件不能导入，已跳过{列表}　③ [注意]仅接受原始书源，忽略{列表} | 保留原名 | 否 | 日志中的“[注意] 跳过校验产物(不能”可用于定位说明忽略校验产物的原因的环节，需沿用原级别及操作名。 | Services/EventRouter.cs:619 | 高·需确认·日志或诊断提示 |
| W460 日志 · 后端状态 · 动态文案 | 已移出清单: {removed} | 附加移除的文件名 | ① 保留原名　② 已从清单移出{removed}　③ 清单不再包含{removed} | 保留原名 | 否 | 日志中的“已移出清单: {remove”可用于定位附加移除的文件名的环节，需沿用原级别及操作名。 | Services/EventRouter.cs:635 | 高·需确认·日志或诊断提示 |

### 日志 · 设置（9）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W497 日志 · 设置 · 动态文案 | [提示] 数据目录还不存在, 先搜索或下载一次书就会建出来。 | 解释数据目录创建时机 | ① 保留原名　② [提示]首次搜索或下载将创建数据目录。　③ [提示]目录尚未生成，请先搜索或下载。 | 保留原名 | 否 | 日志中的“[提示] 数据目录还不存在,”可用于定位解释数据目录创建时机的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:202 | 高·需确认·日志筛选与导出 |
| W498 日志 · 设置 · 动态文案 | [失败] 打开数据目录失败: {ex.Message} | 反馈数据目录打开异常 | ① 保留原名　② [失败]无法打开数据目录：{ex.Message}　③ [失败]访问目录失败：{ex.Message} | 保留原名 | 否 | 日志中的“[失败] 打开数据目录失败:”可用于定位反馈数据目录打开异常的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:212 | 高·需确认·日志或诊断提示 |
| W499 日志 · 设置 · 动态文案 | [开始] 数据目录搬家 → {target} | 记录数据搬迁目标 | ① 保留原名　② [开始]迁移数据至{target}　③ [开始]目标数据目录：{target} | 保留原名 | 否 | 日志中的“[开始] 数据目录搬家 → ”可用于定位记录数据搬迁目标的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:252 | 高·需确认·日志筛选与导出 |
| W500 日志 · 设置 · 动态文案 | [开始] {title}… | 反馈清理开始 | ① 保留原名　② [开始]正在{title}…　③ [开始]执行{title}… | 保留原名 | 否 | 日志中的“[开始] {title}…”可用于定位反馈清理开始的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:294 | 高·需确认·日志筛选与导出 |
| W501 日志 · 设置 · 动态文案 | [提示] 新目录和当前目录相同, 没有搬家。 | 解释同路径无需迁移 | ① 保留原名　② [提示]目录相同，无需迁移。　③ [提示]已选择当前目录，未移动文件。 | 保留原名 | 否 | 日志中的“[提示] 新目录和当前目录相”可用于定位解释同路径无需迁移的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:312 | 高·需确认·日志筛选与导出 |
| W504 日志 · 设置 · 动态文案 |  [失败] 未能删除: {f} | 指出删除失败的具体文件 | ① 保留原名　② [失败]无法删除{f}　③ [失败]文件删除失败：{f} | 保留原名 | 否 | 日志中的“ [失败] 未能删除: {”可用于定位指出删除失败的具体文件的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:333 | 高·需确认·日志筛选与导出 |
| W505 日志 · 设置 · 动态文案 | [失败] 文件夹选择器不可用: {ex.Message} | 提示无法选取文件夹 | ① 保留原名　② [失败]无法选择目录：{ex.Message}　③ [失败]目录选择器错误：{ex.Message} | 保留原名 | 否 | 日志中的“[失败] 文件夹选择器不可用”可用于定位提示无法选取文件夹的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:366 | 高·需确认·日志或诊断提示 |
| W529 日志 · 设置 · 动态文案 | [失败] 后端未运行, 无法更改数据目录。 | 提示目录或清理服务不可用 | ① 保留原名　② [失败]后端离线，无法{操作}。　③ [失败]请启动后端后再{操作}。 | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示目录或清理服务不可用的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:224 | 高·需确认·日志或诊断提示 |
| W530 日志 · 设置 · 动态文案 | [失败] 后端未运行, 无法执行清理。 | 提示目录或清理服务不可用 | ① 保留原名　② [失败]后端离线，无法{操作}。　③ [失败]请启动后端后再{操作}。 | 保留原名 | 否 | 日志中的“[失败] 后端未运行, 无法”可用于定位提示目录或清理服务不可用的环节，需沿用原级别及操作名。 | Views/LogSettingsPage.xaml.cs:280 | 高·需确认·日志或诊断提示 |

### 日志 · 后端诊断（9）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W514 日志 · 后端诊断 · 动态文案 | 启动失败: 找不到仓库根 (向上未发现 server.py)。 | 解释后端启动失败原因 | ① 保留原名　② 后端启动失败：{原原因及环境信息}　③ 无法启动服务，请检查{依赖或路径}（{错误详情}） | 保留原名 | 否 | 日志中的“启动失败: 找不到仓库根 (”可用于定位解释后端启动失败原因的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:101 | 高·需确认·日志或诊断提示 |
| W515 日志 · 后端诊断 · 动态文案 | 启动失败: 未找到 python / py -3, 请确认 Python 已在 PATH。 | 解释后端启动失败原因 | ① 保留原名　② 后端启动失败：{原原因及环境信息}　③ 无法启动服务，请检查{依赖或路径}（{错误详情}） | 保留原名 | 否 | 日志中的“启动失败: 未找到 pyth”可用于定位解释后端启动失败原因的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:108 | 高·需确认·日志或诊断提示 |
| W516 日志 · 后端诊断 · 动态文案 | 启动失败: Process.Start 返回 false ({exe})。 | 解释后端启动失败原因 | ① 保留原名　② 无法启动服务：Process.Start 返回 false（{exe}）。　③ 无法启动服务，请检查{依赖或路径}（{错误详情}） | 保留原名 | 否 | 日志中的“启动失败: Process.”可用于定位解释后端启动失败原因的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:146 | 高·需确认·日志或诊断提示 |
| W517 日志 · 后端诊断 · 动态文案 | 启动后端进程失败: {ex.Message} ({exe} {args}) | 解释后端启动失败原因 | ① 保留原名　② 后端启动失败：{原原因及环境信息}　③ 无法启动服务，请检查{依赖或路径}（{错误详情}） | 保留原名 | 否 | 日志中的“启动后端进程失败: {ex.”可用于定位解释后端启动失败原因的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:153 | 高·需确认·日志或诊断提示 |
| W518 日志 · 后端诊断 · 动态文案 | 后端已启动: {LaunchCommand} (工作目录 {workDir}) | 通报后台启动命令和工作目录 | ① 保留原名　② 已启动{LaunchCommand}，工作目录{workDir}　③ 后端运行中·{workDir}·{LaunchCommand} | 保留原名 | 否 | 日志中的“后端已启动: {Launch”可用于定位通报后台启动命令和工作目录的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:170 | 高·需确认·日志或诊断提示 |
| W519 日志 · 后端诊断 · 动态文案 | 发送命令失败: 后端未运行。 | 说明命令写入异常 | ① 保留原名　② 命令发送失败：{原因}　③ 无法将命令写入后台：{原因} | 保留原名 | 否 | 日志中的“发送命令失败: 后端未运行。”可用于定位说明命令写入异常的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:187 | 高·需确认·日志或诊断提示 |
| W520 日志 · 后端诊断 · 动态文案 | 写入后端 stdin 失败: {ex.Message} | 说明命令写入异常 | ① 保留原名　② 命令发送失败：{原因}　③ 无法将命令写入后台：{原因} | 保留原名 | 否 | 日志中的“写入后端 stdin 失败:”可用于定位说明命令写入异常的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:200 | 高·需确认·日志或诊断提示 |
| W521 日志 · 后端诊断 · 动态文案 | 读取后端 stdout 异常: {ex.Message} | 反馈服务输出读取异常 | ① 保留原名　② 无法读取服务输出：{ex.Message}　③ 读取后端响应失败：{ex.Message} | 保留原名 | 否 | 日志中的“读取后端 stdout 异常”可用于定位反馈服务输出读取异常的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:693 | 高·需确认·日志或诊断提示 |
| W522 日志 · 后端诊断 · 动态文案 | 后端进程已退出 (退出码 {code})。 ／ 后端异常退出, 2 秒后自动重启 (第 {_restartCount}/{MaxAutoRestarts} 次)… ／ 后端自动重启失败, 请检查 Python 环境。 ／ ── stderr 尾巴 ── | 记录服务退出重启与诊断信息 | ① 保留原名　② 后端退出与恢复·{完整原始诊断}　③ 服务状态变化·{退出码、重启次数或错误详情} | 保留原名 | 否 | 日志中的“后端进程已退出 (退出码 {”可用于定位记录服务退出重启与诊断信息的环节，需沿用原级别及操作名。 | Services/Backend/BackendClient.cs:746，Services/Backend/BackendClient.cs:758，Services/Backend/BackendClient.cs:779，Services/Backend/BackendClient.cs:909 | 高·需确认·日志或诊断提示 |

### 广告、分章与查词（29）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W599 广告、分章与查词 · Content | 返回设置 | 回到设置主界面 | ① 保留原名　② 返回设置页　③ 回到应用设置 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/ReadingRulesPage.xaml:14 Content | 高·需确认·导航 |
| W600 广告、分章与查词 · Content | 新增规则 | 创建广告匹配表达式 | ① 保留原名　② 添加广告规则　③ 新建匹配规则 | 保留原名 | 否 | 结合所在区域可直接创建广告匹配表达式，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:32 Content | 低 |
| W601 广告、分章与查词 · Header | 匹配方式 | 指定按行或局部匹配 | ① 保留原名　② 匹配范围　③ 广告匹配方式 | 保留原名 | 否 | 结合所在区域可直接指定按行或局部匹配，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:38 Header | 低 |
| W602 广告、分章与查词 · Content | 整行 | 匹配时处理完整一行 | ① 保留原名　② 整行清理　③ 删除匹配行 | 保留原名 | 否 | “整行”参与取值或判断，改显示值可能改变现有匹配。 | Views/ReadingRulesPage.xaml:39 Content | 高·需确认·取值 |
| W603 广告、分章与查词 · Content | 行内 | 处理行内命中片段 | ① 保留原名　② 仅匹配部分　③ 行内清理 | 保留原名 | 否 | “行内”参与取值或判断，改显示值可能改变现有匹配。 | Views/ReadingRulesPage.xaml:40 Content | 高·需确认·取值 |
| W604 广告、分章与查词 · Header | 正则 | 输入识别广告的正则表达式 | ① 保留原名　② 正则表达式　③ 广告匹配表达式 | 保留原名 | 否 | 结合所在区域可直接输入识别广告的正则表达式，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:42 Header | 低 |
| W605 广告、分章与查词 · Header | 样例正文 | 输入测试广告的书籍片段 | ① 保留原名　② 用于试匹配的样例　③ 粘贴正文样例 | 保留原名 | 否 | 结合所在区域可直接输入测试广告的书籍片段，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:43 Header | 低 |
| W606 广告、分章与查词 · Content | AI 建议 | 从样例生成广告规则建议 | ① 保留原名　② AI建议规则　③ 用AI生成广告规则 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/ReadingRulesPage.xaml:45 Content | 高·需确认·权限 |
| W607 广告、分章与查词 · Content | 预览 | 试运行广告匹配规则 | ① 保留原名　② 预览匹配　③ 查看命中内容 | 保留原名 | 否 | 结合所在区域可直接试运行广告匹配规则，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:46 Content | 低 |
| W608 广告、分章与查词 · Content | 确认保存 | 写入广告过滤规则 | ① 保留原名　② 保存广告规则　③ 确认保存规则 | 保留原名 | 否 | 结合所在区域可直接写入广告过滤规则，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:47 Content | 低 |
| W609 广告、分章与查词 · Text | TXT 分章 | 为纯文本文件设置章节识别 | ① 保留原名　② TXT分章设置　③ TXT章节识别 | 保留原名 | 否 | 已能为纯文本文件设置章节识别，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml:56 Text | 低 |
| W610 广告、分章与查词 · Header | 书名 | 指定应用规则的目标书籍 | ① 保留原名　② 适用书名　③ 指定书籍 | 保留原名 | 否 | 结合所在区域可直接指定应用规则的目标书籍，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:58 Header | 低 |
| W611 广告、分章与查词 · PlaceholderText | 留空设置全局默认 | 说明不填书名的设置范围 | ① 保留原名　② 留空应用于所有默认书籍　③ 不填书名则设置默认规则 | 保留原名 | 否 | 已能说明不填书名的设置范围，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml:58 PlaceholderText | 低 |
| W612 广告、分章与查词 · Header | 分章规则 | 选择章节切分表达式 | ① 保留原名　② 章节识别规则　③ 章节划分方式 | 保留原名 | 否 | 结合所在区域可直接选择章节切分表达式，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:65 Header | 低 |
| W613 广告、分章与查词 · Content | 保存分章设置 | 保存章节识别方式 | ① 保留原名　② 保存分章规则　③ 应用分章设置 | 保留原名 | 否 | 已能保存章节识别方式，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml:67 Content | 低 |
| W614 广告、分章与查词 · Text | 查词 | 查询词语解释 | ① 保留原名　② 词语查询　③ 查词义 | 保留原名 | 否 | 结合所在区域可直接查询词语解释，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:74 Text | 低 |
| W615 广告、分章与查词 · PlaceholderText | 输入词语 | 提示输入待查词 | ① 保留原名　② 填写查询词　③ 输入要查的词 | 保留原名 | 否 | 结合所在区域可直接提示输入待查词，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:76 PlaceholderText | 低 |
| W616 广告、分章与查词 · AutomationProperties.Name | 查询词 | 标识查词输入框 | ① 保留原名　② 待查词语　③ 要查询的词 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ReadingRulesPage.xaml:76 AutomationProperties.Name | 高·需确认·无障碍 |
| W617 广告、分章与查词 · Content | 查询 | 执行词语检索 | ① 保留原名　② 查询词义　③ 开始查词 | 保留原名 | 否 | 结合所在区域可直接执行词语检索，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml:77 Content | 低 |
| W618 广告、分章与查词 · 动态文案 | 内置 {chapters.Length} 条规则。可设置默认规则，也可按书指定。 | 说明内置规则及单书覆盖 | ① 保留原名　② 内置{chapters.Length}条规则，可按书覆盖默认设置。　③ 共{chapters.Length}条内置规则，支持全局和单书设置。 | 保留原名 | 否 | 已能说明内置规则及单书覆盖，现有变量保留了定位所需的信息。 | Views/ReadingRulesPage.xaml.cs:55 ChapterSummary.Text | 低 |
| W619 广告、分章与查词 · 动态文案 | 后端未运行 | 提示规则服务离线 | ① 保留原名　② 服务尚未启动　③ 请先启动后端 | 保留原名 | 否 | 已能提示规则服务离线，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml.cs:104 | 低 |
| W620 广告、分章与查词 · 动态文案 | 后端响应超时 | 提示响应等待过久 | ① 保留原名　② 请求超时　③ 服务未及时响应 | 保留原名 | 否 | 已能提示响应等待过久，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml.cs:139 Feedback.Message | 低 |
| W621 广告、分章与查词 · 动态文案 | 样例没有可清理的匹配 | 提示预览未命中 | ① 保留原名　② 样例未命中广告规则　③ 暂未找到要清理的内容 | 保留原名 | 否 | 已能提示预览未命中，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml.cs:189 Matches.Text | 低 |
| W622 广告、分章与查词 · 动态文案 | 命中 {count} 处↵↵{string.Join("↵", matches)} | 列出预览匹配数量及片段 | ① 保留原名　② 共匹配{count}处{明细}　③ 预览结果：{count}处{明细} | 保留原名 | 否 | 已能列出预览匹配数量及片段，现有变量保留了定位所需的信息。 | Views/ReadingRulesPage.xaml.cs:190 | 低 |
| W623 广告、分章与查词 · 动态文案 | 已保存，下次校验时生效 | 提示规则延迟生效 | ① 保留原名　② 规则已保存，将在下次校验时应用。　③ 下次校验将使用新规则。 | 保留原名 | 否 | 已能提示规则延迟生效，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml.cs:217 Matches.Text | 低 |
| W624 广告、分章与查词 · 动态文案 | 正在查询… | 标记查词请求进行中 | ① 保留原名　② 正在查词…　③ 正在获取释义… | 保留原名 | 否 | 已能标记查词请求进行中，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml.cs:222 Definitions.Text | 低 |
| W625 广告、分章与查词 · 动态文案 | 跟随默认设置 | 使用全局章节识别规则 | ① 保留原名　② 沿用全局规则　③ 使用默认分章方式 | 保留原名 | 否 | 已能使用全局章节识别规则，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml.cs:250 | 低 |
| W626 广告、分章与查词 · 动态文案 | 自动识别 | 自动检测章节标题 | ① 保留原名　② 自动分章　③ 自动匹配章节规则 | 保留原名 | 否 | 结合所在区域可直接自动检测章节标题，扩写会增加阅读负担。 | Views/ReadingRulesPage.xaml.cs:251 | 低 |
| W627 广告、分章与查词 · 动态文案 | 分章设置已保存 | 提示分章配置保存成功 | ① 保留原名　② 已保存分章规则　③ 章节设置已更新 | 保留原名 | 否 | 已能提示分章配置保存成功，用词与相邻操作一致。 | Views/ReadingRulesPage.xaml.cs:264 Feedback.Message | 低 |

### 书籍校验（91）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W628 书籍校验 · Text | 检查已下载书籍的正文质量: 水印、错字、缺章、乱码, 深度方式再加多源交叉与 AI 审校。 | 说明两种书籍检查方式 | ① 保留原名　② 检查已下载书籍的水印、错字、缺章和乱码。选「多源交叉」可比对多个版本，也可启用 AI 审校。　③ 本地规则检查正文质量。「多源交叉」可比较不同版本，并按需启用 AI 审校。 | 检查已下载书籍的水印、错字、缺章和乱码。选「多源交叉」可比对多个版本，也可启用 AI 审校。 | 是 | “深度方式”不在选择列表中。按模式名指路，还能说明 AI 审校是可选项。 | Views/ReviewPage.xaml:31 Text | 低。ReviewViewModel.cs:28、29、208 给出模式和启用条件。 |
| W629 书籍校验 · Text | 校验方式 | 选择正文校验模式 | ① 保留原名　② 书籍校验方式　③ 检查方法 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ReviewPage.xaml:44 Text，Views/ReviewPage.xaml:50 AutomationProperties.Name | 高·需确认·无障碍 |
| W630 书籍校验 · Content | 修改 | 展开AI配置编辑 | ① 保留原名　② 修改配置　③ 编辑AI服务 | 保留原名 | 否 | 结合所在区域可直接展开AI配置编辑，扩写会增加阅读负担。 | Views/ReviewPage.xaml:76 Content | 低 |
| W631 书籍校验 · Text | AI 服务 (深度校验的 AI 审校环节使用) | 配置交叉比对时的AI判定 | ① 保留原名　② AI 服务（多源交叉时可用）　③ 多源交叉的AI审校服务 | AI 服务（多源交叉时可用） | 是 | “深度校验”在书源页，书籍页实际选项为“多源交叉”。 | Views/ReviewPage.xaml:85 Text | 低 |
| W632 书籍校验 · Text | 服务商 ／ AI 服务商 | 指定AI接口提供方 | ① 保留原名　② AI服务提供方　③ 选择服务商 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ReviewPage.xaml:91 Text，Views/ReviewPage.xaml:95 AutomationProperties.Name | 高·需确认·无障碍 |
| W633 书籍校验 · Text | API 地址 | 标识模型调用地址 | ① 保留原名　② 服务接口地址　③ AI接口地址 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/ReviewPage.xaml:97 Text，Views/ReviewPage.xaml:101 AutomationProperties.Name | 高·需确认·外部约定 |
| W634 书籍校验 · Text | 模型 ／ 模型名 | 标识模型ID | ① 保留原名　② 模型名称　③ AI模型名 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ReviewPage.xaml:102 Text，Views/ReviewPage.xaml:105 PlaceholderText | 高·需确认·无障碍 |
| W635 书籍校验 · AutomationProperties.Name | 模型 | 提示输入模型名称 | ① 保留原名　② 输入模型名　③ 指定模型 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ReviewPage.xaml:106 AutomationProperties.Name | 高·需确认·无障碍 |
| W636 书籍校验 · Text | 密钥 ／ API 密钥 | 标识服务认证凭据 | ① 保留原名　② API密钥　③ 服务密钥 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/ReviewPage.xaml:109 Text，Views/ReviewPage.xaml:112 AutomationProperties.Name | 高·需确认·权限 |
| W637 书籍校验 · Content | 测试连接 | 检测当前AI配置是否可用 | ① 保留原名　② 测试AI连接　③ 验证连接 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/ReviewPage.xaml:113 Content | 高·需确认·外部约定 |
| W638 书籍校验 · Content | 保存 | 持久化模型及连接参数 | ① 保留原名　② 保存AI配置　③ 保存连接设置 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/ReviewPage.xaml:114 Content | 高·需确认·权限 |
| W639 书籍校验 · Content | 允许内网/本机端点(使用本地 AI 网关时勾选, 如 new-api) ／ 允许内网端点 | 授权访问本机或私网模型服务 | ① 保留原名　② 允许访问本机和内网AI服务　③ 使用本地网关时允许内网及本机地址 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/ReviewPage.xaml:116 Content，Views/ReviewPage.xaml:118 AutomationProperties.Name | 高·需确认·权限 |
| W640 书籍校验 · Text | 校验对象（已下载的书） | 列出待检查的下载书籍 | ① 保留原名　② 选择已下载书籍　③ 待校验书目 | 保留原名 | 否 | 已能列出待检查的下载书籍，用词与相邻操作一致。 | Views/ReviewPage.xaml:144 Text | 低 |
| W641 书籍校验 · AutomationProperties.Name | 选择这本书 | 勾选一行书籍 | ① 保留原名　② 加入校验　③ 选中此书 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ReviewPage.xaml:183 AutomationProperties.Name | 高·需确认·无障碍 |
| W642 书籍校验 · Text | 下载目录里还没有书。去「搜索」页挑几本下载吧。 | 提示缺少待检查书籍 | ① 保留原名　② 请先从「搜索」下载要校验的书。　③ 暂无可校验书籍，前往「搜索」页下载。 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/ReviewPage.xaml:207 Text | 高·需确认·跨页操作指引 |
| W643 书籍校验 · Text | 范围 | 说明章节覆盖范围 | ① 保留原名　② 章节范围　③ 检查范围 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ReviewPage.xaml:217 Text | 高·需确认·无障碍 |
| W644 书籍校验 · AutomationProperties.Name | 校验范围 | 说明章节覆盖范围 | ① 保留原名　② 章节范围　③ 检查范围 | 保留原名 | 否 | 读屏名称已说明操作目标，需与可见控件一起核对。 | Views/ReviewPage.xaml:220 AutomationProperties.Name | 高·需确认·无障碍 |
| W645 书籍校验 · Content | 全部章节 | 指明整本扫描 | ① 保留原名　② 全书　③ 全书章节 | 保留原名 | 否 | 结合所在区域可直接指明整本扫描，扩写会增加阅读负担。 | Views/ReviewPage.xaml:221 Content | 低 |
| W646 书籍校验 · Content | AI 审校定夺 | 委托AI决定版本差异 | ① 保留原名　② AI判定差异　③ 由AI审校版本差异 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | Views/ReviewPage.xaml:223 Content，Views/ReviewPage.xaml:227 AutomationProperties.Name | 高·需确认·权限 |
| W647 书籍校验 · ToolTipService.ToolTip | 深度校验时把多版本差异交 AI 判定; 关闭则按类型分组交人工处理 | 对比AI和人工裁决流程 | ① 保留原名　② 开启后，AI 将判定「多源交叉」发现的版本差异。关闭后按类型分组，交由人工处理。　③ 使用「多源交叉」时，可交给 AI 判断版本差异，也可关闭此项，按类型分组人工处理。 | 开启后，AI 将判定「多源交叉」发现的版本差异。关闭后按类型分组，交由人工处理。 | 需确认 | “深度校验”在书源页。这里决定是否把多版本差异交给 AI 审校，需核对授权范围。 | Views/ReviewPage.xaml:228 ToolTipService.ToolTip | 高·需确认·AI 审校授权提示 |
| W648 书籍校验 · Text | v1.42 仅支持全量校验 | 解释范围选择被禁用 | ① 保留原名　② 当前仅支持全量校验　③ 仅能检查全部章节 | 当前仅支持全量校验 | 是 | 范围控件固定在全部章节，提示写死版本号可能让人以为只限制旧版本。 | Views/ReviewPage.xaml:234 Text | 低 |
| W649 书籍校验 · Text | 校验报告 | 展示校验发现和处理决策 | ① 保留原名　② 正文校验报告　③ 问题与修复建议 | 保留原名 | 否 | 结合所在区域可直接展示校验发现和处理决策，扩写会增加阅读负担。 | Views/ReviewPage.xaml:259 Text | 低 |
| W650 书籍校验 · Content | 修复 | 根据勾选项生成新书 | ① 保留原名　② 生成修复版　③ 修复所选 | 保留原名 | 否 | 结合所在区域可直接根据勾选项生成新书，扩写会增加阅读负担。 | Views/ReviewPage.xaml:276 Content | 高·需确认·引导 |
| W651 书籍校验 · ToolTipService.ToolTip | 按决策表生成修复版新文件(原文件不动), 旁注写入同名 .notes.json | 说明生成副本和旁注位置 | ① 保留原名　② 按决策表生成修复副本，保留原书，旁注存入同名 .notes.json。　③ 原书保留，另存修复版及同名 .notes.json 旁注。 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/ReviewPage.xaml:277 ToolTipService.ToolTip | 高·需确认·外部约定 |
| W652 书籍校验 · Content | 全选本组 | 切换同类问题的全部选择 | ① 保留原名　② 选中本组　③ 勾选组内全部问题 | 保留原名 | 否 | 结合所在区域可直接切换同类问题的全部选择，扩写会增加阅读负担。 | Views/ReviewPage.xaml:303 Content | 低 |
| W653 书籍校验 · PlaceholderText | 选版本 | 指定差异采用的书籍版本 | ① 保留原名　② 选择版本　③ 选择参考版本 | 保留原名 | 否 | 结合所在区域可直接指定差异采用的书籍版本，扩写会增加阅读负担。 | Views/ReviewPage.xaml:378 PlaceholderText | 低 |
| W654 书籍校验 · Content | 采用 | 应用选定的裁决版本 | ① 保留原名　② 采用此版本　③ 确认选版 | 保留原名 | 否 | 结合所在区域可直接应用选定的裁决版本，扩写会增加阅读负担。 | Views/ReviewPage.xaml:381 Content | 低 |
| W655 书籍校验 · 动态文案 | [失败] 后端未运行, 无法测试。 | 提示测试连接依赖服务 | ① 保留原名　② 后端未运行，无法测试连接。　③ 请先启动服务再测试。 | 保留原名 | 否 | 已能提示测试连接依赖服务，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:113 ViewModel.AiStatus | 高·需确认·日志或诊断提示 |
| W656 书籍校验 · 动态文案 | 正在测试连接… | 等待模型连通性测试 | ① 保留原名　② 正在测试AI服务…　③ 正在检查连接… | 保留原名 | 否 | 已能等待模型连通性测试，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:119 ViewModel.AiStatus | 低 |
| W657 书籍校验 · 动态文案 | [失败] 后端未运行, 无法保存。 | 解释AI设置无法写入 | ① 保留原名　② 服务离线，无法保存配置。　③ 请先启动服务再保存。 | 保留原名 | 否 | 已能解释AI设置无法写入，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:134 ViewModel.AiStatus | 高·需确认·日志或诊断提示 |
| W658 书籍校验 · 动态文案 | [失败] 保存需要 API 地址与模型。 | 提示配置缺少必要字段 | ① 保留原名　② 请填写API地址和模型后保存。　③ 保存前请补全模型和接口地址。 | 保留原名 | 否 | 已能提示配置缺少必要字段，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:142 ViewModel.AiStatus | 高·需确认·日志或诊断提示 |
| W659 书籍校验 · 动态文案 | 正在保存… | 等待配置写入 | ① 保留原名　② 正在保存配置…　③ 正在写入设置… | 保留原名 | 否 | 已能等待配置写入，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:147 ViewModel.AiStatus | 低 |
| W660 书籍校验 · 动态文案 | 后端未运行, 无法读取下载目录。 | 说明无法读取待校验书目 | ① 保留原名　② 服务未启动，无法加载书目。　③ 请启动后端以读取下载目录。 | 保留原名 | 否 | 已能说明无法读取待校验书目，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:161 ViewModel.Status | 低 |
| W661 书籍校验 · 动态文案 | 先勾选要校验的书。 | 提示选择校验对象 | ① 保留原名　② 请先选择待校验书籍。　③ 至少勾选一本再开始。 | 保留原名 | 否 | 已能提示选择校验对象，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:187 ViewModel.Status | 低 |
| W662 书籍校验 · 动态文案 | [失败] 后端未运行, 无法校验。 | 提示书籍检查无法启动 | ① 保留原名　② 后端未启动，无法校验书籍。　③ 请连接服务后再校验。 | 保留原名 | 否 | 已能提示书籍检查无法启动，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:194 ViewModel.Status | 高·需确认·日志或诊断提示 |
| W663 书籍校验 · 动态文案 | 校验进程已创建 | 反馈校验已提交 | ① 保留原名　② 已创建校验任务　③ 已提交书籍校验 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/ReviewPage.xaml.cs:204 ViewModel.Status | 高·需确认·导航 |
| W664 书籍校验 · 动态文案 | [失败] 后端未运行, 无法读取报告。 | 提示获取报告失败 | ① 保留原名　② 服务未启动，无法加载校验报告。　③ 请启动服务后再读取报告。 | 保留原名 | 否 | 已能提示获取报告失败，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:219 ViewModel.Status | 高·需确认·日志或诊断提示 |
| W665 书籍校验 · 动态文案 | 正在读取报告 {reportName} … | 等待指定报告内容 | ① 保留原名　② 正在打开报告{reportName}…　③ 校验报告{reportName}加载中… | 保留原名 | 否 | 已能等待指定报告内容，现有变量保留了定位所需的信息。 | Views/ReviewPage.xaml.cs:223 ViewModel.Status | 低 |
| W666 书籍校验 · 动态文案 | 请先在下拉框里选择一个版本 | 提醒指定修复来源 | ① 保留原名　② 请先选择一个版本。　③ 请在版本列表中选择来源。 | 保留原名 | 否 | 已能提醒指定修复来源，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:292 ViewModel.Status | 低 |
| W667 书籍校验 · 动态文案 | 已按人工裁决设置该处(勾选后点「修复」生成修复版) | 说明人工选择仍需勾选并修复 | ① 保留原名　② 已记录人工选择。勾选后点「修复」生成修复版。　③ 已设置人工裁决，选中该项后点「修复」即可生成新文件。 | 保留原名 | 否 | 现有说明能说明人工选择仍需勾选并修复，没有发现会引错操作的信息。 | Views/ReviewPage.xaml.cs:296 ViewModel.Status | 高·需确认·引导 |
| W668 书籍校验 · 动态文案 | [失败] 后端未运行, 无法应用修复。 | 提示修复服务无法运行 | ① 保留原名　② 后端未启动，暂时无法修复。　③ 请连接服务后提交修复。 | 保留原名 | 否 | 已能提示修复服务无法运行，用词与相邻操作一致。 | Views/ReviewPage.xaml.cs:308 ViewModel.Status | 高·需确认·日志或诊断提示 |
| W669 书籍校验 · 动态文案 | 勾选的 {unmapped} 项补章找不到来源版本路径, 请重新校验一次。 | 提示补章缺少路径需重新校验 | ① 保留原名　② {unmapped}项补章缺失来源路径，请重新校验。　③ 请重新校验以获取{unmapped}项补章的版本路径。 | 保留原名 | 否 | 已能提示补章缺少路径需重新校验，现有变量保留了定位所需的信息。 | Views/ReviewPage.xaml.cs:320 | 低 |
| W670 书籍校验 · 动态文案 | 请先勾选要修复的问题 (人工定夺项不自动修改)。 | 提醒勾选并完成人工裁决 | ① 保留原名　② 请选择待修复项，需人工判断的差异请先选版。　③ 勾选问题再修复，人工裁决项需先选择版本。 | 保留原名 | 否 | 现有说明能提醒勾选并完成人工裁决，没有发现会引错操作的信息。 | Views/ReviewPage.xaml.cs:321 | 低 |
| W671 书籍校验 · 动态文案 | [失败] 该报告是旧格式(没有版本路径), 请重新校验一次。 | 说明旧格式缺失路径 | ① 保留原名　② 旧报告缺少版本路径，请重新校验。　③ 请重新校验以生成带版本路径的新报告。 | 保留原名 | 否 | 现有说明能说明旧格式缺失路径，没有发现会引错操作的信息。 | Views/ReviewPage.xaml.cs:328 ViewModel.Status | 高·需确认·日志或诊断提示 |
| W672 书籍校验 · 动态文案 | 已提交 {fixes.Count} 项修复 + {refetch.Count} 项补章 ／ ({paths.Count} 个版本), 修复版将生成在 downloads/repaired/, ／ 结果见进程页与日志页。 | 通知提交数量和结果位置 | ① 保留原名　② 已提交{fixes.Count}项修复与{refetch.Count}项补章，涉及{paths.Count}版。文件存入downloads/repaired/，进程和日志页可查。　③ {paths.Count}版·修复{fixes.Count}项·补章{refetch.Count}项已提交，输出到downloads/repaired/。可在进程与日志页查看。 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | Views/ReviewPage.xaml.cs:351 ViewModel.Status，Views/ReviewPage.xaml.cs:352，Views/ReviewPage.xaml.cs:353 | 高·需确认·导航 |
| W673 书籍校验 · 动态文案 | 本地规则 | 用本地规则检查正文 | ① 保留原名　② 本地规则校验　③ 按规则检查 | 保留原名 | 否 | “本地规则”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ReviewViewModel.cs:28，ViewModels/ReviewViewModel.cs:173 get | 高·需确认·取值 |
| W674 书籍校验 · 动态文案 | 多源交叉 | 比较多个书源的同一本书 | ① 保留原名　② 多版本交叉比对　③ 跨书源比对 | 保留原名 | 否 | “多源交叉”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ReviewViewModel.cs:29 | 高·需确认·取值 |
| W675 书籍校验 · 动态文案 | 智谱GLM | 选择智谱预设 | ① 保留原名　② 智谱GLM服务　③ 智谱GLM预设 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | ViewModels/ReviewViewModel.cs:35，ViewModels/ReviewViewModel.cs:44 | 高·需确认·外部约定 |
| W676 书籍校验 · 动态文案 | 通义千问 | 选择千问预设 | ① 保留原名　② 通义千问服务　③ 通义千问预设 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | ViewModels/ReviewViewModel.cs:35，ViewModels/ReviewViewModel.cs:45 | 高·需确认·外部约定 |
| W677 书籍校验 · 动态文案 | 自定义 | 手填模型接入信息 | ① 保留原名　② 自定义服务　③ 手动配置接口 | 保留原名 | 否 | “自定义”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ReviewViewModel.cs:35，ViewModels/ReviewViewModel.cs:338 Provider | 高·需确认·取值 |
| W678 书籍校验 · 动态文案 | 错别字 | 标记用字疑点 | ① 保留原名　② 疑似错字　③ 用字异常 | 保留原名 | 否 | 结合所在区域可直接标记用字疑点，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:51 | 低 |
| W679 书籍校验 · 动态文案 | 重复段落 | 标记重复出现的段落 | ① 保留原名　② 段落重复　③ 重复正文 | 保留原名 | 否 | 结合所在区域可直接标记重复出现的段落，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:52 | 低 |
| W680 书籍校验 · 动态文案 | 缺章断号 | 标记章节编号缺口 | ① 保留原名　② 章号不连续　③ 疑似缺章 | 保留原名 | 否 | 结合所在区域可直接标记章节编号缺口，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:53 | 低 |
| W681 书籍校验 · 动态文案 | 广告 | 标记推广内容 | ① 保留原名　② 广告段落　③ 疑似广告 | 保留原名 | 否 | 结合所在区域可直接标记推广内容，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:54 | 低 |
| W682 书籍校验 · 动态文案 | 引号异常 | 标记引号未正确配对 | ① 保留原名　② 引号不配对　③ 引号问题 | 保留原名 | 否 | 结合所在区域可直接标记引号未正确配对，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:55 | 低 |
| W683 书籍校验 · 动态文案 | 短章空壳 | 标记异常短或无内容的章节 | ① 保留原名　② 异常短章　③ 疑似空章 | 保留原名 | 否 | 结合所在区域可直接标记异常短或无内容的章节，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:56，ViewModels/ReviewViewModel.cs:57 | 高·需确认·复用 |
| W684 书籍校验 · 动态文案 | 乱码 | 标记异常编码文本 | ① 保留原名　② 文字乱码　③ 疑似编码异常 | 保留原名 | 否 | 结合所在区域可直接标记异常编码文本，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:58 | 低 |
| W685 书籍校验 · 动态文案 | 整段差异 | 标记大段文字不一致 | ① 保留原名　② 整段不一致　③ 段落内容差异 | 保留原名 | 否 | 结合所在区域可直接标记大段文字不一致，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:59 | 低 |
| W686 书籍校验 · 动态文案 | 章节错位 | 标记章节对应错误 | ① 保留原名　② 章节未对齐　③ 章节位置异常 | 保留原名 | 否 | 结合所在区域可直接标记章节对应错误，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:60 | 低 |
| W687 书籍校验 · 动态文案 | 漏段 | 标记缺少的段落 | ① 保留原名　② 缺失段落　③ 段落遗漏 | 保留原名 | 否 | 结合所在区域可直接标记缺少的段落，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:61 | 低 |
| W688 书籍校验 · 动态文案 | 前后矛盾 | 标记上下文冲突 | ① 保留原名　② 上下文冲突　③ 内容不一致 | 保留原名 | 否 | 结合所在区域可直接标记上下文冲突，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:62 | 低 |
| W689 书籍校验 · 动态文案 | 就绪 | 等待选择书籍 | ① 保留原名　② 准备校验　③ 等待校验 | 保留原名 | 否 | 结合所在区域可直接等待选择书籍，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:71 _status | 低 |
| W690 书籍校验 · 动态文案 | 先按规则对齐章节，再逐章交叉比对；勾选「AI 审校定夺」可将差异交 AI 判定，否则按类型分组交人工处理。单版本书的章号或页数差异不报告。 | 解释多版本比对和人工处理 | ① 保留原名　② 对齐后逐章比对，可用AI定夺或人工分组处理。单版本章号或页数差异不报。　③ 多源逐章对照，启用AI则交AI判断，否则人工按类型处理。忽略单版本的章号或页数差异。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/ReviewViewModel.cs:189 | 高·需确认·权限 |
| W691 书籍校验 · 动态文案 | 广告、引号配对、错别字候选对、章号断档、异常短章、乱码与重复段落。 | 列出规则覆盖的问题类型 | ① 保留原名　② 检查广告、引号、错字候选、章号、短章、乱码和重复段落。　③ 按规则查找广告、引号失配、疑似错字、章号断档、过短章节、乱码及重复段落。 | 保留原名 | 否 | 现有说明能列出规则覆盖的问题类型，没有发现会引错操作的信息。 | ViewModels/ReviewViewModel.cs:190 | 低 |
| W692 书籍校验 · 动态文案 | 已配置 {_provider} · {(string.IsNullOrWhiteSpace(_model) ? "未填模型" : _model)} | 展示已配置的服务和模型 | ① 保留原名　② AI服务：{_provider}·{模型状态}　③ {_provider}已配置·模型：{模型状态} | 保留原名 | 否 | 已能展示已配置的服务和模型，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:230 | 高·需确认·动态条件及占位符 |
| W693 书籍校验 · 动态文案 | 已保存，留空则不修改 | 提醒已保存密钥留空可沿用 | ① 保留原名　② 密钥已保存，留空沿用原值。　③ 留空保留已保存的密钥。 | 保留原名 | 否 | 保留现有操作范围及对象，改写容易改变用户对授权或后果的理解。 | ViewModels/ReviewViewModel.cs:284 KeyPlaceholder | 高·需确认·权限 |
| W694 书籍校验 · 动态文案 | 已保存。 | 提示AI配置写入成功 | ① 保留原名　② 配置已保存　③ 保存成功 | 保留原名 | 否 | 结合所在区域可直接提示AI配置写入成功，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:324 AiStatus | 低 |
| W695 书籍校验 · 动态文案 | 连接成功。{result.Note} | 反馈连接测试通过 | ① 保留原名　② 已连接。{result.Note}　③ 测试通过。{result.Note} | 保留原名 | 否 | 已能反馈连接测试通过，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:333 AiStatus | 低 |
| W696 书籍校验 · 动态文案 | 连接失败: {result.Note} | 反馈AI访问测试失败 | ① 保留原名　② 无法连接：{result.Note}　③ 测试未通过：{result.Note} | 保留原名 | 否 | 已能反馈AI访问测试失败，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:333 AiStatus | 低 |
| W697 书籍校验 · 动态文案 | 开始校验({_selectedCount}) | 发起所选书籍校验 | ① 保留原名　② 校验所选（{_selectedCount}）　③ 校验{_selectedCount}本 | 保留原名 | 否 | 已能发起所选书籍校验，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:385 StartButtonText | 低 |
| W698 书籍校验 · 动态文案 | 已选 {_selectedCount} 本 | 汇总勾选的待检书目 | ① 保留原名　② 待校验{_selectedCount}本　③ 选中{_selectedCount}本 | 保留原名 | 否 | 已能汇总勾选的待检书目，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:390 SelectedBadgeText | 低 |
| W699 书籍校验 · 动态文案 | 下载目录里还没有书, 先去「搜索」页下载。 | 说明缺少本地书籍 | ① 保留原名　② 暂无书籍，先到「搜索」页下载。　③ 请在「搜索」页下载后再校验。 | 保留原名 | 否 | 与导航入口及跨页指引一致，用户可按原名定位。 | ViewModels/ReviewViewModel.cs:436 Status | 高·需确认·跨页操作指引 |
| W700 书籍校验 · 动态文案 | 已加载 {Books.Count} 本 | 显示成功加载的书目数 | ① 保留原名　② 可选{Books.Count}本　③ 已读取{Books.Count}本 | 保留原名 | 否 | 已能显示成功加载的书目数，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:436 Status | 低 |
| W701 书籍校验 · 动态文案 | 校验中 《{prog.Title}》 {prog.Done}/{prog.Total} · {prog.Stage} | 展示当前书籍校验阶段 | ① 保留原名　② 《{prog.Title}》·{prog.Stage}·{prog.Done}/{prog.Total}　③ 正在检查《{prog.Title}》{prog.Done}/{prog.Total}（{prog.Stage}） | 保留原名 | 否 | 已能展示当前书籍校验阶段，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:625 Status | 低 |
| W702 书籍校验 · 动态文案 | 《{done.Title}》校验完成: {done.IssueCount} 个问题 | 显示单本书校验完成结果 | ① 保留原名　② 《{done.Title}》查出{done.IssueCount}处问题　③ 已查完《{done.Title}》，发现{done.IssueCount}项 | 保留原名 | 否 | 已能显示单本书校验完成结果，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:632 Status | 低 |
| W703 书籍校验 · 动态文案 | 《{report.Title}》 共 {report.Issues.Count} 个问题 | 展示报告问题总数 | ① 保留原名　② 《{report.Title}》问题数：{report.Issues.Count}　③ 共{report.Issues.Count}项·《{report.Title}》 | 保留原名 | 否 | 已能展示报告问题总数，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:726 ReportCountsText | 低 |
| W704 书籍校验 · 动态文案 | 报告已加载: 《{report.Title}》{ReportCountsText} | 提示报告已成功读取 | ① 保留原名　② 已打开《{report.Title}》报告{ReportCountsText}　③ 《{report.Title}》报告就绪{ReportCountsText} | 保留原名 | 否 | 已能提示报告已成功读取，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:730 | 低 |
| W705 书籍校验 · 动态文案 | 报告已加载: 《{report.Title}》没有发现问题。 | 反馈报告中没有发现问题 | ① 保留原名　② 《{report.Title}》报告已打开，未发现问题。　③ 校验报告无异常·《{report.Title}》 | 保留原名 | 否 | 已能反馈报告中没有发现问题，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:731 | 低 |
| W706 书籍校验 · 动态文案 | AI 建议 | 标记模型给出的处理意见 | ① 保留原名　② AI审校建议　③ 模型建议 | 保留原名 | 否 | 已能标记模型给出的处理意见，用词与相邻操作一致。 | ViewModels/ReviewViewModel.cs:740 | 低 |
| W707 书籍校验 · 动态文案 | 其他问题 | 为无对应类型的问题分组 | ① 保留原名　② 未分类问题　③ 未识别的问题类型 | 保留原名 | 否 | “其他问题”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ReviewViewModel.cs:741 | 高·需确认·判断 |
| W708 书籍校验 · 动态文案 | 本地 | 标记本地校验结果 | ① 保留原名　② 本地规则　③ 本地校验 | 保留原名 | 否 | 结合所在区域可直接标记本地校验结果，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:746 | 低 |
| W709 书籍校验 · 动态文案 | 交叉 | 标记多源比对结果 | ① 保留原名　② 多源交叉　③ 跨源比对 | 保留原名 | 否 | 结合所在区域可直接标记多源比对结果，扩写会增加阅读负担。 | ViewModels/ReviewViewModel.cs:747 | 低 |
| W710 书籍校验 · 动态文案 | {VersionCount} 个版本 | 统计可选版本数量 | ① 保留原名　② 可选{VersionCount}版　③ 共{VersionCount}版 | 保留原名 | 否 | 已能统计可选版本数量，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:810 VersionBadge | 低 |
| W711 书籍校验 · 动态文案 | 未采纳 | 标记未通过的修复建议 | ① 保留原名　② 未采用　③ 建议未通过 | 保留原名 | 否 | “未采纳”参与取值或判断，改显示值可能改变现有匹配。 | ViewModels/ReviewViewModel.cs:926 | 高·需确认·判断 |
| W712 书籍校验 · 动态文案 | 人工裁决: 保留骨架 | 指出人工保留对齐基准版本 | ① 保留原名　② 人工裁决：保留基准版本　③ 人工选择：沿用对齐底本 | 人工裁决：保留基准版本 | 需确认 | 用户要判断保留哪个版本。“骨架”没有说明该版本用于对齐其他版本。 | ViewModels/ReviewViewModel.cs:961 Decision | 高·需确认·ReviewViewModelTests.cs:451 断言“保留骨架”。 |
| W713 书籍校验 · 动态文案 | 人工裁决: 采用 {versionId} | 引出人工选定版本 | ① 保留原名　② 人工裁决：选用 {版本}　③ 按人工选择采用 {版本} | 保留原名 | 否 | 已能引出人工选定版本，现有变量保留了定位所需的信息。 | ViewModels/ReviewViewModel.cs:972 Note | 低 |
| W714 书籍校验 · PlaceholderText | https://api.example.com/v1 | 提示接口地址输入格式 | ① 保留原名　② https://example.org/v1　③ https://api.example.org/v1 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | Views/ReviewPage.xaml:100 PlaceholderText | 高·需确认·外部约定 |
| W715 书籍校验 · 动态文案 | DeepSeek | 标识深度求索模型服务 | ① 保留原名　② DeepSeek服务　③ DeepSeek预设 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | ViewModels/ReviewViewModel.cs:35 | 高·需确认·外部约定 |
| W716 书籍校验 · 动态文案 | Kimi | 选择月之暗面服务 | ① 保留原名　② Kimi服务　③ Kimi预设 | 保留原名 | 否 | 现有表述对应产品、接口或文件约定，替换可能影响外部引用。 | ViewModels/ReviewViewModel.cs:35 | 高·需确认·外部约定 |
| W720 书籍校验 · 动态文案 | [失败]  | 标记校验报告及书源错误 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/ReviewViewModel.cs:638 Status | 高·需确认·日志或诊断提示 |
| W721 书籍校验 · 动态文案 | [失败]  | 标记校验报告及书源错误 | ① 保留原名　② 【失败】　③ 〔失败〕 | 保留原名 | 否 | 日志页按前缀选择显示级别，原标记与筛选条件一致。 | ViewModels/ReviewViewModel.cs:764 Status | 高·需确认·日志或诊断提示 |

### 校验结果（3）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W717 校验结果 · 动态文案 | AI 采纳 | 显示AI判断获接纳 | ① 保留原名　② AI建议已采纳　③ 已接受AI判断 | 保留原名 | 否 | 已能显示AI判断获接纳，用词与相邻操作一致。 | Converters/PillConverters.cs:83 | 高·需确认·状态 |
| W718 校验结果 · 动态文案 | 未采纳 | 标记AI建议被拒绝 | ① 保留原名　② AI建议未采纳　③ 未接受建议 | 保留原名 | 否 | 结合所在区域可直接标记AI建议被拒绝，扩写会增加阅读负担。 | Converters/PillConverters.cs:84 | 高·需确认·状态 |
| W719 校验结果 · 动态文案 | 本地规则 | 标记本地规则来源 | ① 保留原名　② 本地检测　③ 规则判定 | 保留原名 | 否 | 结合所在区域可直接标记本地规则来源，扩写会增加阅读负担。 | Converters/PillConverters.cs:85 | 高·需确认·状态 |

### 操作异常（62）

| 位置/组件 | 当前展示名称 | 职责概括（≤30字） | 候选名称（3–5个，含保留原名） | 推荐名称 | 是否建议改名 | 理由 | 影响文件/文案键 | 风险 |
|---|---|---|---|---|---|---|---|---|
| W724 操作异常 · 动态文案 | 保存登录头出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「保存登录头」时出错：{err.Exception.Message}　③ 未能完成「保存登录头」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:130 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W725 操作异常 · 动态文案 | 删除登录头出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「删除登录头」时出错：{err.Exception.Message}　③ 未能完成「删除登录头」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:157 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W726 操作异常 · 动态文案 | 浏览器登录抓取出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「浏览器登录抓取」时出错：{err.Exception.Message}　③ 未能完成「浏览器登录抓取」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:192 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W727 操作异常 · 动态文案 | 自动抓取登录头出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「自动抓取登录头」时出错：{err.Exception.Message}　③ 未能完成「自动抓取登录头」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:224 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W728 操作异常 · 动态文案 | 手动逐站抓取出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「手动逐站抓取」时出错：{err.Exception.Message}　③ 未能完成「手动逐站抓取」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:227 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W729 操作异常 · 动态文案 | 处理批量抓取结果出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「处理批量抓取结果」时出错：{err.Exception.Message}　③ 未能完成「处理批量抓取结果」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:295 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W730 操作异常 · 动态文案 | 批量抓取完成后的刷新出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「批量抓取完成后的刷新」时出错：{err.Exception.Message}　③ 未能完成「批量抓取完成后的刷新」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:335 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W731 操作异常 · 动态文案 | 抓取本站出错: {err.Exception.Message} | 指明单站抓取异常 | ① 保留原名　② 执行「抓取本站」时出错：{err.Exception.Message}　③ 未能完成「抓取本站」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:362 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W732 操作异常 · 动态文案 | 跳过该站出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「跳过该站」时出错：{err.Exception.Message}　③ 未能完成「跳过该站」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:383 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W733 操作异常 · 动态文案 | 暂停或继续批量抓取出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「暂停或继续批量抓取」时出错：{err.Exception.Message}　③ 未能完成「暂停或继续批量抓取」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:395 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W734 操作异常 · 动态文案 | 结束批量抓取出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「结束批量抓取」时出错：{err.Exception.Message}　③ 未能完成「结束批量抓取」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:410 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W735 操作异常 · 动态文案 | 处理抓取结果出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「处理抓取结果」时出错：{err.Exception.Message}　③ 未能完成「处理抓取结果」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/AuthPage.xaml.cs:433 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W736 操作异常 · 动态文案 | 切换 AI 联动开关出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「切换 AI 联动开关」时出错：{err.Exception.Message}　③ 未能完成「切换 AI 联动开关」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/BridgePage.xaml.cs:57 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W737 操作异常 · 动态文案 | 重置联动令牌出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「重置联动令牌」时出错：{err.Exception.Message}　③ 未能完成「重置联动令牌」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/BridgePage.xaml.cs:95 异常操作名 | 高·需确认·令牌重置 |
| W738 操作异常 · 动态文案 | 进入下载页出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「进入下载页」时出错：{err.Exception.Message}　③ 未能完成「进入下载页」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:68 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W739 操作异常 · 动态文案 | 切换下载页签出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「切换下载页签」时出错：{err.Exception.Message}　③ 未能完成「切换下载页签」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:85 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W740 操作异常 · 动态文案 | 刷新下载列表出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「刷新下载列表」时出错：{err.Exception.Message}　③ 未能完成「刷新下载列表」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:91 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W741 操作异常 · 动态文案 | 打开已下载的书出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「打开已下载的书」时出错：{err.Exception.Message}　③ 未能完成「打开已下载的书」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:150 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W742 操作异常 · 动态文案 | 打开已下载的书出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「打开已下载的书」时出错：{err.Exception.Message}　③ 未能完成「打开已下载的书」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:161 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W743 操作异常 · 动态文案 | 删除已下载的书出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「删除已下载的书」时出错：{err.Exception.Message}　③ 未能完成「删除已下载的书」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:192 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W744 操作异常 · 动态文案 | 查看修复旁注出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「查看修复旁注」时出错：{err.Exception.Message}　③ 未能完成「查看修复旁注」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:199 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W745 操作异常 · 动态文案 | 展示修复旁注出错: {err.Exception.Message} | 标识打开修复旁注时的操作 | ① 保留原名　② 执行「展示修复旁注」时出错：{err.Exception.Message}　③ 未能完成「展示修复旁注」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:215 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W746 操作异常 · 动态文案 | 删除选中的书出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「删除选中的书」时出错：{err.Exception.Message}　③ 未能完成「删除选中的书」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/DownloadsPage.xaml.cs:223 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W747 操作异常 · 动态文案 | 导出日志出错: {err.Exception.Message} | 标记导出日志失败的操作 | ① 保留原名　② 执行「导出日志」时出错：{err.Exception.Message}　③ 未能完成「导出日志」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/LogPage.xaml.cs:91 异常操作名 | 高·需确认·导出错误上下文 |
| W748 操作异常 · 动态文案 | 更改数据目录出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「更改数据目录」时出错：{err.Exception.Message}　③ 未能完成「更改数据目录」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/LogSettingsPage.xaml.cs:217 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W749 操作异常 · 动态文案 | 清除缓存出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「清除缓存」时出错：{err.Exception.Message}　③ 未能完成「清除缓存」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/LogSettingsPage.xaml.cs:258 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W750 操作异常 · 动态文案 | 清除数据出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「清除数据」时出错：{err.Exception.Message}　③ 未能完成「清除数据」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/LogSettingsPage.xaml.cs:266 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W751 操作异常 · 动态文案 | 修改站点速度出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「修改站点速度」时出错：{err.Exception.Message}　③ 未能完成「修改站点速度」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:91 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W752 操作异常 · 动态文案 | 添加站点速度出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「添加站点速度」时出错：{err.Exception.Message}　③ 未能完成「添加站点速度」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:111 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W753 操作异常 · 动态文案 | 移除站点速度出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「移除站点速度」时出错：{err.Exception.Message}　③ 未能完成「移除站点速度」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:143 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W754 操作异常 · 动态文案 | 切换限流策略出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「切换限流策略」时出错：{err.Exception.Message}　③ 未能完成「切换限流策略」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:202 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W755 操作异常 · 动态文案 | 清理已结束任务出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「清理已结束任务」时出错：{err.Exception.Message}　③ 未能完成「清理已结束任务」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:224 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W756 操作异常 · 动态文案 | 停止整批出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「停止整批」时出错：{err.Exception.Message}　③ 未能完成「停止整批」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:250 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W757 操作异常 · 动态文案 | 暂停任务出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「暂停任务」时出错：{err.Exception.Message}　③ 未能完成「暂停任务」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:275 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W758 操作异常 · 动态文案 | 继续任务出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「继续任务」时出错：{err.Exception.Message}　③ 未能完成「继续任务」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:288 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W759 操作异常 · 动态文案 | 停止任务出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「停止任务」时出错：{err.Exception.Message}　③ 未能完成「停止任务」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:301 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W760 操作异常 · 动态文案 | 移除任务出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「移除任务」时出错：{err.Exception.Message}　③ 未能完成「移除任务」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ProcessesPage.xaml.cs:316 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W761 操作异常 · 动态文案 | 预览广告规则出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「预览广告规则」时出错：{err.Exception.Message}　③ 未能完成「预览广告规则」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReadingRulesPage.xaml.cs:194 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W762 操作异常 · 动态文案 | AI 建议广告规则出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「AI 建议广告规则」时出错：{err.Exception.Message}　③ 未能完成「AI 建议广告规则」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReadingRulesPage.xaml.cs:201 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W763 操作异常 · 动态文案 | 保存广告规则出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「保存广告规则」时出错：{err.Exception.Message}　③ 未能完成「保存广告规则」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReadingRulesPage.xaml.cs:210 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W764 操作异常 · 动态文案 | 查词出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「查词」时出错：{err.Exception.Message}　③ 未能完成「查词」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReadingRulesPage.xaml.cs:220 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W765 操作异常 · 动态文案 | 保存分章设置出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「保存分章设置」时出错：{err.Exception.Message}　③ 未能完成「保存分章设置」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReadingRulesPage.xaml.cs:258 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W766 操作异常 · 动态文案 | 测试 AI 连接出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「测试 AI 连接」时出错：{err.Exception.Message}　③ 未能完成「测试 AI 连接」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReviewPage.xaml.cs:106 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W767 操作异常 · 动态文案 | 保存 AI 配置出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「保存 AI 配置」时出错：{err.Exception.Message}　③ 未能完成「保存 AI 配置」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReviewPage.xaml.cs:127 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W768 操作异常 · 动态文案 | 开始校验出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「开始校验」时出错：{err.Exception.Message}　③ 未能完成「开始校验」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReviewPage.xaml.cs:180 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W769 操作异常 · 动态文案 | 打开校验报告出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「打开校验报告」时出错：{err.Exception.Message}　③ 未能完成「打开校验报告」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReviewPage.xaml.cs:212 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W770 操作异常 · 动态文案 | 应用修复出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「应用修复」时出错：{err.Exception.Message}　③ 未能完成「应用修复」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/ReviewPage.xaml.cs:301 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W771 操作异常 · 动态文案 | 进入书源页出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「进入书源页」时出错：{err.Exception.Message}　③ 未能完成「进入书源页」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/SourcesPage.xaml.cs:32 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W772 操作异常 · 动态文案 | 校验书源出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「校验书源」时出错：{err.Exception.Message}　③ 未能完成「校验书源」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/SourcesPage.xaml.cs:38 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W773 操作异常 · 动态文案 | 清除校验结果出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「清除校验结果」时出错：{err.Exception.Message}　③ 未能完成「清除校验结果」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/SourcesPage.xaml.cs:96 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W774 操作异常 · 动态文案 | 恢复已移出书源出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「恢复已移出书源」时出错：{err.Exception.Message}　③ 未能完成「恢复已移出书源」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/SourcesPage.xaml.cs:126 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W775 操作异常 · 动态文案 | 移出书源文件出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「移出书源文件」时出错：{err.Exception.Message}　③ 未能完成「移出书源文件」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/SourcesPage.xaml.cs:142 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W776 操作异常 · 动态文案 | 加入书源文件出错: {err.Exception.Message} | 标明异常发生时执行的操作 | ① 保留原名　② 执行「加入书源文件」时出错：{err.Exception.Message}　③ 未能完成「加入书源文件」：{err.Exception.Message} | 保留原名 | 否 | 错误条把操作名与异常详情连用，现有动作可对应触发入口。 | Views/SourcesPage.xaml.cs:172 异常操作名 | 高·需确认·测试及共享错误模板，联查 App.xaml.cs:99。 |
| W777 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新源列表 (保存后)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 保存后，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（保存后）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/AuthPage.xaml.cs:153，Views/AuthPage.xaml.cs:478 | 高·需确认·错误模板与日志 |
| W778 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新源列表 (删除后)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 删除后，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（删除后）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/AuthPage.xaml.cs:187，Views/AuthPage.xaml.cs:478 | 高·需确认·错误模板与日志 |
| W779 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新源列表 (批量完成)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 批量完成，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（批量完成）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/AuthPage.xaml.cs:335 异常操作名，Views/AuthPage.xaml.cs:478 | 高·需确认·错误模板与日志 |
| W780 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新源列表 (切换页签)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 切换页签，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（切换页签）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/DownloadsPage.xaml.cs:88，Views/DownloadsPage.xaml.cs:76 | 高·需确认·错误模板与日志 |
| W781 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新源列表 (点刷新)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 点刷新，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（点刷新）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/DownloadsPage.xaml.cs:91 异常操作名，Views/DownloadsPage.xaml.cs:76 | 高·需确认·错误模板与日志 |
| W782 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新书源清单 (清除校验结果后)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 清除校验结果后，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（清除校验结果后）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/SourcesPage.xaml.cs:119，Views/SourcesPage.xaml.cs:231 | 高·需确认·错误模板与日志 |
| W783 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新书源清单 (恢复已移出后)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 恢复已移出后，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（恢复已移出后）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/SourcesPage.xaml.cs:138，Views/SourcesPage.xaml.cs:231 | 高·需确认·错误模板与日志 |
| W784 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新书源清单 (移出清单后)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 移出清单后，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（移出清单后）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/SourcesPage.xaml.cs:167，Views/SourcesPage.xaml.cs:231 | 高·需确认·错误模板与日志 |
| W785 操作异常 · 动态文案 | [失败] 后端未运行, 无法刷新书源清单 (添加后)。 | 说明刷新失败时的操作上下文 | ① 保留原名　② [失败] 添加后，后端未运行，无法刷新列表。　③ [失败] 服务未启动，无法刷新（添加后）。 | 保留原名 | 否 | 用户可按动作区分刷新失败与主操作失败，保留触发环节。 | Views/SourcesPage.xaml.cs:191，Views/SourcesPage.xaml.cs:231 | 高·需确认·错误模板与日志 |

<a id="low"></a>

## 1. 建议直接修改的低风险项

|编号|原文|建议值|位置|
|---|---|---|---|
| W057 | 只搜试搜通过源 | 仅使用试搜通过的书源 | Views/MainPage.xaml:89 Content |
| W058 | 按住拖动框选 · Ctrl 加选 · Shift 连选 · Esc 清空 | 按住拖动框选 · Ctrl 加选 · Shift 连选 · Esc 取消选择 | Views/MainPage.xaml:117 Text |
| W061 | 清空 | 取消选择 | Views/MainPage.xaml:128 Content |
| W172 | 下载目录里已有的书。双击或右键某一行可打开、定位或删除。「修复版」页签列出生成的修复成品。 | 双击打开书籍，右键可打开、定位或删除。「修复版」列出生成的修复文件。 | Views/DownloadsPage.xaml:37 Text |
| W405 | 校验 | 书籍校验 | ViewModels/ProcessesViewModel.cs:620 |
| W556 | 默认导出格式 (「自动」已按反馈移除) | 默认导出格式 | Views/LogSettingsPage.xaml:162 Text |
| W562 | 归一化等价层 | 忽略排版和字形差异 | Views/LogSettingsPage.xaml:194 Header |
| W628 | 检查已下载书籍的正文质量: 水印、错字、缺章、乱码, 深度方式再加多源交叉与 AI 审校。 | 检查已下载书籍的水印、错字、缺章和乱码。选「多源交叉」可比对多个版本，也可启用 AI 审校。 | Views/ReviewPage.xaml:31 Text |
| W631 | AI 服务 (深度校验的 AI 审校环节使用) | AI 服务（多源交叉时可用） | Views/ReviewPage.xaml:85 Text |
| W648 | v1.42 仅支持全量校验 | 当前仅支持全量校验 | Views/ReviewPage.xaml:234 Text |

<a id="ask"></a>

## 2. 需要确认的高风险项

|编号|当前值|拟议值|确认依据|
|---|---|---|---|
| W008 | 进程 | 任务 | 页面列出应用内任务，“进程”易与操作系统进程混淆，表头已用“任务名称”。 高·需确认·导航。MainWindow.xaml.cs 的导引、搜索和修复结果引用进程页，导航标识受保护。 |
| W016 | 导入后点「校验书源」：自动测试每个源能否搜索，打不开的失效源会标红。书源很多时勾选「深度校验」，给有效源标注质量等级。 | 导入后点「校验书源」检查可用性。勾选「深度校验」后还会对有效源试搜和探测分类。 | 校验引导应与书源页的深度选项一致，联查 SourcesPage.xaml:58。 高·需确认·引导，关联 SourcesPage.xaml:58 |
| W022 | 所有耗时的操作都在这里：搜索、下载、校验、批量抓取，进度条实时刷新。任何任务都能暂停、停止；搜索任务还能一键返回当时的搜索界面。 | 这里实时显示搜索、下载、校验和批量抓取进度。可用操作随任务状态变化，搜索任务可返回搜索页。 | 排队或限流时隐藏暂停按钮，参见 ProcessesViewModel.cs 的 ShowPause。 高·需确认·引导。ProcessesViewModel.cs:807 仅在运行且未冷却时允许暂停。 |
| W028 | 打开这个开关，复制下方「安装提示词」发给 AI 助手——之后一句话就能让它帮你搜书、批量下载、盯进度。 | 打开开关，把下方「Skill 安装提示词」完整发给 AI 助手，即可搜书、批量下载和跟踪进度。 | 导引引用的「安装提示词」与实际卡片标题不一致，涉及授权指引。 高·需确认·权限 |
| W049 | 搜索域 | 搜索范围 | 实际选项为自动、书名、作者、分类。“域”容易被理解成站点域名。 高·需确认·读屏名称 |
| W133 | 空转 | 试搜无结果 | search_no_result 表示没有搜到书。“空转”难以区分无结果和试搜出错。 高·需确认·SourcesViewModelTests.cs:132 断言“空转”。 |
| W216 |  · 骨架 {skeleton} |  · 基准版本 {skeleton} | “骨架”指章节比对的基准版本，需与人工裁决、旁注约定一起核对。 高·需确认·与修复版旁注及人工裁决术语联查 |
| W225 | 清空 | 取消选择 | 只取消站点选择。读屏名已是“清空选择”，需核对两种入口。 高·需确认·勾选范围及读屏标签 |
| W233 | 删除所选 | 删除所选登录头 | 凭据编辑页同时显示源列表和登录头，“删除所选”无法判断删除的对象。 高·需确认·站点凭据，关联删除确认框及无障碍名称 |
| W234 | 删除所选 | 删除所选登录头 | 凭据编辑页同时显示源列表和登录头，“删除所选”无法判断删除的对象。 高·需确认·站点凭据，关联删除确认框及无障碍名称 |
| W268 | 批量抓取结束: 共处理 {_hosts.Count} 个站点, Cookie 已全部注入。 | 批量抓取结束，共处理 {_hosts.Count} 个站点。 | 允许跳过站点且抓取可能失败，不能依据处理站点数宣称全部注入。 高·需确认·权限 |
| W289 | 批量未开始: 选中的站点全都配过 Cookie(勾选了「跳过已配站」)。 | 批量未开始：所选站点均有 Cookie，已按「跳过已配置站点」跳过。 | 实际复选框为「跳过已配置站点」，提示引用「跳过已配站」会让用户找不到开关。 高·需确认·凭据范围 |
| W291 | 「跳过已配站」把它们全部跳过了。要忽略跳过、全部重抓一遍吗? | 已勾选「跳过已配置站点」，是否忽略此设置，重新抓取全部所选站点？ | 实际复选框为「跳过已配置站点」，提示引用「跳过已配站」会让用户找不到开关。 高·需确认·凭据范围 |
| W358 | 查看书籍 | 查看下载列表 | 按钮调用 NavigateToTag("downloads")，打开下载列表，未直接打开这本书。 高·需确认·导航。ProcessesPage.xaml.cs:344 导航到 downloads。 |
| W434 | 清空 | 清空全部日志 | 筛选仅影响显示，清空调用 _all.Clear()，其他来源的记录也会丢失。 高·需确认·LogViewModel.cs:162 清空全部来源。 |
| W492 | [失败] 选中的站点全都配过 Cookie(勾选了「跳过已配站」), 可取消勾选后重试。 | [失败] 所选站点都已配置 Cookie，请取消勾选「跳过已配置站点」后重试。 | 实际复选框为「跳过已配置站点」，提示引用「跳过已配站」会让用户找不到开关。 高·需确认·日志或诊断提示。联查同文件的日志及重抓确认框。 |
| W647 | 深度校验时把多版本差异交 AI 判定; 关闭则按类型分组交人工处理 | 开启后，AI 将判定「多源交叉」发现的版本差异。关闭后按类型分组，交由人工处理。 | “深度校验”是书源页选项。这里涉及把书籍差异交给 AI，需确认传送范围。 高·需确认·AI 审校授权提示 |
| W712 | 人工裁决: 保留骨架 | 人工裁决：保留基准版本 | “骨架”在此表示对齐所用的基准版本，术语需与旁注一致。 高·需确认·ReviewViewModelTests.cs:451 断言“保留骨架”。 |

### 事实待核实，暂保留

|编号|文案|核实原因|
|---|---|---|
| W014 | 软件不内置书源，先导入才有内容。点击「添加书源文件」，选择「阅读」（Legado）导出的 JSON 书源文件，可以一次选中多个批量导入。 | 引导称首次使用无内置书源，清除数据说明称恢复内置书源。安装和重置条件待核实。 |
| W047 | 输入书名 / 作者 … | 搜索域还支持分类，需核对分类实际输入格式 |
| W247 | 批量抓取待命: 选中源后点「自动抓取」或「手动逐站」 | 未选时页面代码可回退到全部书源，需确认按钮可用条件 |
| W305 | 发现文件：%LOCALAPPDATA%\BookSourceAggregator\bridge.json | 复制内容另列开发环境路径，需核对两种启动方式 |
| W340 | 清空已完成 | 核对清理是否也包含失败和取消任务 |
| W580 | 删掉登录头、全部书源文件和运行记录, 书源恢复成内置的那一份, 相当于回到刚装好的状态。下载的书保留。 | 引导称首次使用无内置书源，清除数据说明称恢复内置书源。安装和重置条件待核实。 |
| W581 | 并发默认档 | “档”暗示从预设中选择，实际要填请求上限。检索词保存在 Tag，需单独确认旧检索习惯。 |
| W589 | 将删除: 登录头、Cookie、抓取浏览器配置、全部书源文件 (内置和你导入的)、运行记录。↵ ／ 删除后书源恢复成出厂自带的那一份。↵ ／ 保留: 已下载的书。 | 引导称首次使用无内置书源，清除数据说明称恢复内置书源。安装和重置条件待核实。 |

<a id="keep"></a>

## 3. 明确建议保留原名的清单

|页面|数量|审查编号和原文|
|---|---|---|
| 主窗口 | 9 | W001「书源聚合下载器」、W002「搜索」、W003「书源」、W004「下载」、W005「登录头」、W006「校验」、W007「AI 联动」、W009「日志」、W010「设置」 |
| 新手导引 | 12 | W011「欢迎使用书源聚合下载器」、W012「导入「阅读」App 的书源，一次搜全网，批量下载成 TXT / EPUB。接下来用 10 步走完核心流程，随时可点「跳过导引」。」、W013「第一步：导入书源文件」、W015「第二步：校验书源」、W017「第三步：搜索」、W018「书源就绪了。输入书名或作者，点击「搜索」，结果会逐条实时出现。一次搜不完？再点一次「搜索」——新搜索立刻可用，刚才那次会转入进程页继续跑。」、W019「第四步：选择并下载」、W020「同一个书常有多个来源。点选想要的版本（按住 Ctrl 可多选），然后点「下载选中」。导出格式默认 TXT，想收 EPUB 就去「设置」里改。」、W021「第五步：进程页盯着进度」、W023「第六步：出问题看日志」、W024「搜索没结果、下载失败时，来这里查原因。顶部按来源筛选：校验、搜索、下载、登录头、AI 联动；右上角可一键导出日志文件。」、W025「第七步：校验下载好的书」 |
| 新手导引 | 8 | W026「下载的书可能有错字、缺章、乱码。选「多源交叉」：先对齐章节，再逐章比对多个版本。报告按类型分组，勾选后可直接应用修复。」、W027「第八步：让 AI 替你操作」、W029「第九步：按习惯调一调」、W030「深浅色主题、默认导出格式（TXT / EPUB）、日志详细程度、并发档位都在这里设置。点「完成」结束导引。」、W031「完成」、W032「开始导引」、W033「下一步」、W034「跳过导引」 |
| 确认框 | 1 | W035「取消」 |
| 启动与错误 | 2 | W036「{err.Op}出错: {err.Exception.Message}」、W037「界面操作出错: {err.Exception.Message}」 |
| 连接与协议 | 7 | W038「已连接后端 v{Version} · JS 引擎{(Js ? "可用" : "不可用")} · 工作源 {Sources} 个 · 书源文件 {Files} 个（勾选 {Checked}）· 登录头 {Auth} 条」、W523「JSON 解析失败: {ex.Message}」、W524「事件 {env.Kind} payload 解析失败: {ex.Message}」、W525「未知事件 kind: {kind}」、W526「items 行反序列化失败」、W527「items 行反序列化失败」、W528「无法反序列化为 {typeof(T).Name}」 |
| 后端状态 | 8 | W039「未知协议错误」、W040「后端错误: 」、W041「后端忙 (正在跑 {running}), 已拒绝本条命令。」、W042「后端进程已退出 (退出码 {code})。」、W043「后端进程已退出」、W044「后端进程已退出」、W045「后端进程已退出」、W046「后端进程已退出」 |
| 搜索 | 12 | W048「搜索关键词」、W050「搜索」、W051「开始搜索」、W052「搜索」、W053「停止本次搜索」、W054「停止本次搜索」、W055「模糊搜索」、W056「只看相关」、W059「全选」、W060「反选」、W062「书源分组:」、W063「书源分组」 |
| 搜索 | 12 | W064「全部」、W065「书名」、W066「作者」、W067「分类」、W068「最新章节」、W069「书源」、W070「还没有结果 · 输入关键词后回车或点「搜索」」、W071「导出格式」、W072「万里挑一: 选中的书依次换源试下, 第一本成功即停。全部下载: 每本选中的书都各存一个文件。」、W073「下载模式」、W074「万里挑一」、W075「全部下载」 |
| 搜索 | 12 | W076「{Author} · 最新:{LastChapter}」、W077「就绪」、W078「后端未连接」、W079「自动」、W080「书名」、W081「作者」、W082「分类」、W083「搜索中」、W084「会话 #{TaskId}「{Keyword}」· {State}」、W085「尚无搜索会话」、W086「停止中…」、W087「停止下载（{_downloadBookIndex + 1}/{_downloadBookCount}）」 |
| 搜索 | 12 | W088「下载选中（{_selectedCount}）」、W089「命中 {_hitCount} 本」、W090「已选 {_selectedCount} 本」、W091「章节 {dlprog.Done}/{dlprog.Total} · {dlprog.Message}」、W092「完成」、W093「搜索中… ({_domain})」、W094「已完成」、W095「搜索结束: 命中 {hits.Count} 本{(sres.Fuzzy ? "(模糊)" : "")} ／ 搜索结束: 命中 {hits.Count} 本{suffix}{extra}（(模糊) ／ (精确) ／ · 引擎全量 {sres.HitCount} 本）」、W096「已停止」、W097「已命中 {session.Hits.Count} 本」、W098「准备下载 {bookCount} 本 ({mode}/{fmt})…」、W099「下载结束: 成功 {okCount} 本, 失败 {failCount} 本」 |
| 搜索 | 6 | W100「下载中」、W101「失败」、W102「下载完成 · 成功 {okCount} 本, 失败 {failCount} 本」、W103「下载完成 · 成功 {okCount} 本」、W104「全部」、W531「[失败]」 |
| 日志 · 搜索 | 12 | W105「[失败] 后端未运行, 无法搜索。」、W106「[失败] 后端未运行, 无法下载。」、W452「[完成] 」、W453「[失败] 」、W454「[失败] 」、W455「[失败] 」、W456「[失败] 」、W471「[开始] 下载 [{dlbook.BookIndex + 1}/{dlbook.BookCount}] {dlbook.Name} · {dlbook.Source}」、W472「[完成] [{dlone.BookIndex + 1}/{dlone.BookCount}] {dlone.Book.Title} → {dlone.Path}」、W473「[开始] 搜索「{keyword}」· 分组 {SourceGroup} · 域 {_domain} · 模糊 {(Fuzzy ? "开" : "关")} ／ · 只看相关 {(RelatedOnly ? "开" : "关")} ／ · 只搜试搜通过源 {(DeepOnly ? "开" : "关")}」、W474「[提示] 命中 {hits.Count} 本超过 {ReorderThreshold}, 保持到达序 ／ (跳过相关度重排以免界面卡死)。」、W475「[开始] 下载: {bookCount} 本 · 模式 {mode} · 格式 {fmt}」 |
| 日志 · 搜索 | 4 | W476「[完成] 下载结束: 成功 {okCount} 本, 失败 {failCount} 本」、W477「 [失败] [{f.Index}] {f.Name} ({f.Source}): {f.Error}」、W506「请输入搜索关键词。」、W507「请先选中要下载的书目。」 |
| 设置 | 12 | W107「TXT」、W108「EPUB」、W502「无 ／ ; 新目录已有同名内容、保留在原处的: {string.Join("、", result.KeptOld)} ／ [完成] 数据目录已切换到 {result.Paths.DataDir} · 搬走: {moved}{kept}」、W503「缓存 ／ 数据 ／ · 释放 {FormatSize(result.FreedBytes)} ／ [完成] 清除{what}完成: 删除 {result.Deleted.Count} 项{freed}。{result.Note}」、W532「搜索设置」、W533「设置分类」、W534「外观」、W535「下载与导出」、W536「书籍校验」、W537「性能与日志」、W538「数据与存储」、W539「关于」 |
| 设置 | 12 | W540「没有找到相关设置」、W541「主题」、W542「跟随系统 ／ 跟随系统主题」、W543「浅色 ／ 浅色主题」、W544「深色 ／ 深色主题」、W545「重看新手导引」、W546「列表隔行变色」、W547「开」、W548「关」、W549「日志」、W550「详细程度 (影响「日志」页输出密度)」、W551「简洁 ／ 简洁日志」 |
| 设置 | 12 | W552「标准 ／ 标准日志」、W553「详细（毫秒时间戳） ／ 详细日志」、W554「简洁：仅记录开始、完成、失败；详细：记录全部日志并附加毫秒级时间戳。」、W555「导出」、W557「默认导出 TXT」、W558「默认导出 EPUB」、W559「广告」、W560「分章与查词」、W561「校验比对时抹平排版/字形差异(全半角、繁简、零宽字符、标点、空白)。HTML 实体还原始终生效, 不受此开关影响。」、W563「开」、W564「关」、W565「数字写法等价(十二 = 12)」 |
| 设置 | 12 | W566「开」、W567「关」、W568「应用版本」、W569「后端版本」、W570「JS 引擎」、W571「后端摘要」、W572「数据」、W573「数据存储目录」、W574「书源文件、下载的书、登录头都存在这里。更改目录时这些内容会一起搬过去。」、W575「打开数据目录」、W576「更改目录… ／ 更改数据存储目录」、W577「清除缓存」 |
| 设置 | 12 | W578「删掉校验留下的中间文件和校验记录, 连同上次的勾选一起清空, 需要重新校验。书源文件、登录头、下载的书都不动。」、W579「清除数据」、W582「同时向站点发出的请求数上限。留空 = 默认(搜索/校验 384, 下载 10)。并发越大越快, 也越容易触发站点限流; 被大量封源时可先调小。」、W583「搜索并发」、W584「校验并发」、W585「下载并发」、W586「新目录: {target}↵↵ ／ 书源文件、下载的书、登录头和运行记录会一起搬过去; ／ 新目录里已有同名内容的会留在原处不覆盖。↵↵ ／ 搬家期间请等待完成提示, 不要关闭应用。」、W587「开始搬家」、W588「将删除: 校验产生的中间文件、校验记录、上次的选择和选项。↵ ／ 保留: 书源文件、书源勾选清单、登录头、已下载的书。↵ ／ 清除后需要重新校验书源。」、W590「未连接」、W591「后端未连接」、W592「正在更改数据目录…」 |
| 设置 | 6 | W593「正在清除缓存…」、W594「正在清除数据…」、W595「正在执行…」、W596「未知」、W597「可用」、W598「不可用」 |
| 书源 | 12 | W109「书源管理」、W110「校验书源文件、查看有效/失效源、移出或添加书源。校验进行中切换页面不中断。」、W111「清除校验结果」、W112「删除校验产生的有效/失效表与深度判定, 搜索恢复使用原始书源文件; 不影响书源文件、登录头和已下载的书。」、W113「深度校验」、W114「勾选后校验会对有效源追加试搜+分类探测, 耗时明显更长」、W115「深度校验选项」、W116「校验书源」、W117「恢复已移出」、W118「添加书源文件」、W119「正在加载书源清单…」、W120「文件名」 |
| 书源 | 12 | W121「源数」、W122「状态」、W123「操作」、W124「移出清单」、W125「校验」、W126「逐文件进度」、W127「就绪」、W128「停止中…」、W129「停止」、W130「书源文件 ({SourceFiles.Count})」、W131「失效原因: 」、W132「可搜」 |
| 书源 | 12 | W134「试搜失败」、W135「正文可用」、W136「正文失效」、W137「深度: 」、W138「书源文件已变更, 此校验结果已过期: 搜索正在使用全量表, 重校验后恢复有效表。」、W139「连不上」、W140「超时」、W141「无URL」、W142「深度校验准备中…」、W143「准备校验书源文件…」、W144「文件 {e.FileIndex}/{e.FileCount} · {e.FileName}」、W145「文件 {e.FileIndex}/{e.FileCount} · 探测 {e.Done}/{e.Total} · 有效 {e.OkCount} · 失效 {e.BadCount}」 |
| 书源 | 12 | W146「校验中」、W147「完成」、W148「{e.FileName} 完成 · 有效 {e.OkCount} · 失效 {e.BadCount} (耗时 {e.ElapsedSeconds:0.0}s)」、W149「深度校验 文件 {e.FileIndex}/{e.FileCount} · {e.FileName} · {e.Phase} ({e.Done}/{e.Total})」、W150「校验已停止 · {e.FileCount} 文件 · 有效 {e.TotalOk} · 失效 {e.TotalBad}」、W151「校验结束 · {e.FileCount} 文件 · 有效 {e.TotalOk} · 失效 {e.TotalBad} (耗时 {e.ElapsedSeconds:0.0}s)」、W152「清单内」、W153「未入清单」、W154「文件缺失」、W155「校验中…」、W156「有效 {GoodCount} · 失效 {BadCount}」、W157「 · 已过期」 |
| 书源 | 8 | W158「已中止」、W159「校验失败」、W160「未校验」、W161「等待」、W162「[{Index}] {Name} · 有效 {OkCount} · 失效 {BadCount} · {Status}」、W163「删除校验产生的数据(有效表/失效表/深度判定), 搜索恢复使用你提供的原始书源文件。↵ ／ 不影响书源文件本身、登录头和已下载的书; 想恢复统计需重新校验。」、W164「清除」、W165「把「{item.Name}」从书源勾选清单里移出, 它不再参与校验和搜索。↵ ／ 磁盘上的书源文件不会删除, 想用回来点「添加书源文件」重新选它。」 |
| 日志 · 书源 | 12 | W166「[失败] 后端未运行, 无法校验。」、W167「[失败] 后端未运行, 无法清除。」、W168「[失败] 后端未运行, 无法恢复清单。」、W169「[失败] 后端未运行, 无法移出清单。」、W170「[失败] 后端未运行, 无法添加书源文件。」、W171「[失败] 后端未运行, 无法刷新书源清单 ({why})。」、W478「· 书源清单: {result.Checked.Count} 个文件 · 目录 {result.Dir} ／ （{hidden} 个已移出清单, 未显示）」、W479「· 书源清单读取失败, 保持现有清单。」、W480「[开始] {(deep ? "深度校验" : "校验")}书源文件…」、W481「[开始] 校验文件 [{e.FileIndex}/{e.FileCount}] {e.FileName}」、W482「[完成] {e.FileName} 校验完成: 有效 {e.OkCount} · 失效 {e.BadCount} (耗时 {e.ElapsedSeconds:0.0}s)」、W483「[注意] 校验已停止 · 有效 {e.TotalOk} · 失效 {e.TotalBad}」 |
| 日志 · 书源 | 8 | W484「[完成] 校验结束 · 有效 {e.TotalOk} · 失效 {e.TotalBad} (耗时 {e.ElapsedSeconds:0.0}s)」、W508「[失败] 书源清单还没加载好, 无法校验。」、W509「[操作] 已请求停止校验…」、W510「[操作] 已清除校验结果, 书源恢复为原始全量文件。」、W511「[操作] 移出清单: {item.Name}」、W512「[操作] 添加书源文件: {string.Join(" · ", paths)}」、W513「[失败] 文件选择器不可用: {ex.Message}」、W722「[失败] 」 |
| 下载 | 12 | W173「已下载」、W174「修复版」、W175「刷新」、W176「打开下载目录」、W177「删除选中」、W178「打开」、W179「打开所在文件夹」、W180「查看修复旁注」、W181「删除」、W182「书名」、W183「格式」、W184「大小」 |
| 下载 | 12 | W185「下载时间」、W186「查看修复旁注（AI 裁决依据）」、W187「还没有下载的书。去「搜索」页挑几本下载吧。」、W188「就绪」、W189「正在读取下载目录…」、W190「下载目录读取失败」、W191「下载目录里还没有书」、W192「共 {Files.Count} 本」、W193「已删除「{Files[i].Name}」」、W194「操作失败: {message}」、W195「后端未运行, 无法刷新 ({why})」、W196「下载目录还不存在, 先下载一本书或到设置页检查数据目录。」 |
| 下载 | 10 | W197「打开下载目录失败。」、W198「打开所在文件夹失败。」、W199「正在读取「{row.Name}」的旁注…」、W200「先在列表里选中要删除的书。」、W201「删除这 {rows.Count} 本书?」、W202「「{rows[0].File}」等 {rows.Count} 个文件将从下载目录永久删除, 无法恢复。」、W203「删除」、W204「后端未运行, 无法删除。」、W205「删除这本书?」、W206「「{row.File}」将从下载目录永久删除, 无法恢复。」 |
| 修复旁注 | 10 | W207「修复旁注 · {bookName}」、W208「关闭」、W209「注意」、W210「这一版没有逐处记录。」、W211「逐处记录 ({rows.Count})」、W212「已应用」、W213「未采纳」、W214「警告」、W215「来源 {sources.Count} 个版本」、W217「未采纳」 |
| 登录头 | 12 | W218「给需要登录的书源配 Cookie，可从浏览器登录抓取或手动粘贴。」、W219「= 已配登录头」、W220「= 未配置」、W221「过滤: 名称 / URL…」、W222「过滤登录头源」、W223「正在加载已配置站点…」、W224「全选」、W226「清空选择」、W227「Cookie（多行，可粘贴整段）· 搜索与下载时自动带上」、W228「自定义 Header JSON（可空，如 {"Referer": "https://xx.com/"}）」、W229「例: {"Referer": "https://…"}」、W230「自定义Header」 |
| 登录头 | 12 | W231「保存到所选」、W232「浏览器登录抓取」、W235「批量抓取」、W236「自动抓取」、W237「自动抓取」、W238「手动逐站」、W239「跳过已配置站点」、W240「并行标签数 ／ 并行标签」、W241「暂停继续」、W242「抓取本站」、W243「跳过该站」、W244「结束批量」 |
| 登录头 | 12 | W245「未选中 · 在左侧列表点选站点（可多选）」、W246「就绪: 选中单个站点后可「浏览器登录抓取」」、W248「已配置站点 ({Sources.Count})」、W249「已配 {Sources.Count} · 显示 {FilteredSources.Count}」、W250「已选 {_selectedUrls.Count}」、W251「并行扫」、W252「并行登录扫」、W253「待命」、W254「继续」、W255「暂停」、W256「当前源: {e.Name} · {(e.HasCookie ? "已配置" : "未配置")}」、W257「已选 {_selectedUrls.Count} 个源 · 输入将整项覆盖保存到所选全部源」 |
| 登录头 | 12 | W258「正在启动浏览器…」、W259「正在从浏览器抓取 Cookie…」、W260「浏览器已启动 —— 在浏览器里登录该站即可(已登录可忽略), 完成后点「我登录好了 → 抓取」。」、W261「已抓取 {info.Cookie.Split(';', StringSplitOptions.RemoveEmptyEntries).Length} 条 Cookie 并填入 → 点「保存到所选」写入。」、W262「没抓到该站点的 Cookie —— 浏览器打开的可能不是目标站点(网址无效会落到浏览器主页), 可点「重试抓取」或手动粘贴。」、W263「启动中…」、W264「我登录好了 → 抓取」、W265「抓取中…」、W266「批量抓取中止: ／ 批量已中止: 」、W267「全自动完成: 处理 {_paraTotal} 站 · 抓到并保存 {_paraDone} 站。」、W269「并行扫 {_paraDone + 1}/{_paraTotal} 站({_paraTabs} 标签): 正在打开 {_curHost} …」、W270「批量 {_batchIndex + 1}/{_hosts.Count}: {_curHost} —— 在浏览器里登录(已登录可忽略), 点「抓取本站」; 不用配 Cookie 点「跳过该站」。」 |
| 登录头 | 12 | W271「并行阶段进行中, 不支持单站跳过; 超时的站会自动跳过, 也可点「结束批量」。」、W272「已暂停: 全部标签倒计时已冻结(标签保持打开), 点「继续」恢复。」、W273「已继续。」、W274「已结束批量(并行登录扫收尾, 已抓到的 Cookie 保留)。」、W275「批量抓取已结束(已完成站点的 Cookie 保留)。」、W276「并行扫 {_paraDone + 1}/{_paraTotal} 站({_paraTabs} 标签): {_curHost} 已打开, 正在抓取…」、W277「 [注意] 打开页与目标站不符(页面在 {HostOf(info.Url)})」、W278「批量 {_batchIndex + 1}/{_hosts.Count}: {_curHost} —— 浏览器已打开{warn}。在浏览器里登录后点「抓取本站」, 或点「跳过该站」。」、W279「[失败] 批量抓取中断: {s.Error}(已抓到的登录头已保留)」、W280「批量已结束(手动停止): 秒过 {s.Instant} · 并行扫抓到 {s.Para} · 登录扫抓到 {s.LoginGot}/{s.Login}。」、W281「全自动完成: 秒过 {s.Instant} · 并行扫抓到 {s.Para} · 登录扫抓到 {s.LoginGot}/{s.Login}。」、W282「并行扫 {done}/{total} 站({k} 标签, 完成后进入并行登录扫)…」 |
| 登录头 | 12 | W283「并行扫完成: 秒过 {nInstant} 站 + 并行扫抓到 {nPara} 站; 剩余 {nLeft} 站进入并行登录扫({k} 标签)。」、W284「并行登录 {done}/{total} 站（{k} 个标签）: 已抓 {got} · 已跳 {skip}｜{curHost} —— 在浏览器里登录该站即可，{idle}s 无操作会自动抓取并跳到下一站。」、W285「删除所选登录头」、W286「将删除 {payload.Urls.Count} 个源的登录头配置 (cookie / header)。↵ ／ 书源文件本身不动; 重新抓取或手填一次就回来了。」、W287「删除所选」、W288「批量未开始: 没有可抓取的站点。」、W290「选中的站点全都配过 Cookie」、W292「全部重抓」、W294「BDUSS=…; …」、W295「Cookie」、W486「[操作] 删除所选: {payload.Urls.Count} 个源 (仅移除登录头配置, 不删书源)」、W488「[失败] 批量已在运行中, 先点「结束批量」。」 |
| 登录头 | 1 | W723「进入登录头页出错: {err.Exception.Message}」 |
| 日志 · 登录头 | 12 | W293「[失败] 后端未运行, 无法保存。 ／ [失败] 后端未运行, 无法删除。 ／ [失败] 后端未运行, 无法抓取。 ／ [失败] 后端未运行, 无法批量抓取。 ／ [失败] 后端未运行, 无法刷新源列表 ({why})。」、W450「[失败] 」、W451「[完成] 」、W461「· 登录头清单: {Sources.Count} 个已配置站点」、W462「· 登录头清单读取失败, 保持现有列表。」、W463「[失败] 未选中任何源, 无法保存。」、W464「[失败] 未选中任何源, 无法删除。」、W465「[完成] 已保存: 应用到所选 {_selectedUrls.Count} 个站点 · 现有配置共 {count} 条。」、W466「[失败] 浏览器登录抓取需选中单个站点（当前选中 {_selectedUrls.Count} 个）。」、W467「[开始] 批量抓取({(auto ? "自动" : "手动逐站")}): {_hosts.Count} 个站点 · 并行标签 {k} ／ [开始] 批量抓取(三段式·后端驱动): {hosts}/{nAll} 个站点 ／ (跳过已配 {skipped}) ／ · 并行标签 {k}」、W468「批量: 跳过 {_curHost}」、W469「批量: 已保存 {info.Host} 的 Cookie({TargetUrlsFor(info.Host).Count} 个源)」 |
| 日志 · 登录头 | 10 | W470「批量: {info.Host} 未抓到 Cookie(可能打不开/不是目标站), 已跳过」、W485「[操作] 保存到所选: {payload.Urls.Count} 个源 ／ (cookie/header 都空 = 移除所选配置)」、W487「[操作] 浏览器登录抓取: {url}」、W489「[失败] 源列表为空, 无法批量抓取。」、W490「批量: 未选中任何源, 按全部 {urls.Count} 个源按站点去重抓取。」、W491「[失败] 选中的源没有有效网址。」、W493「批量: 已跳过 {result.Skipped}/{result.TotalHosts} 个配过 Cookie 的站点。」、W494「批量: 正在抓取 {host} 的 Cookie…」、W495「[操作] 已请求结束批量…」、W496「[操作] 已抓取 {info.Host} 的 Cookie → 点「保存到所选」写入。」 |
| AI 联动 | 12 | W296「允许本机 AI 助手（Skill）通过安全接口控制本软件：搜索、下载、校验、登录头、书籍管理、进程控制。软件需保持运行。」、W297「联动服务」、W298「开启后将在本机回环地址（127.0.0.1）开放控制接口，AI 凭令牌调用；关闭后立即断开。」、W299「连接信息」、W300「监听地址」、W301「访问令牌」、W302「显示/隐藏」、W303「复制」、W304「重置」、W306「仅监听 127.0.0.1 · 请求须携带 Bearer 令牌 · 关闭软件或关闭开关后令牌即失效」、W307「Skill 安装提示词」、W308「复制完整提示词」 |
| AI 联动 | 12 | W309「将以下完整提示词发送给 AI（ZCode、Claude 等），它将自动发现并接入当前运行的软件，无需额外说明：」、W310「最近调用」、W311「你可以通过本机回环接口操控正在运行的桌面软件「书源聚合下载器」(bookdl)。↵↵」、W312「【前置检查】↵」、W313「读取发现文件 bridge.json（内容含 port / token / pid / version）：安装版在 %LOCALAPPDATA%\BookSourceAggregator\，直接跑 python server.py 的开发形态在仓库根。↵」、W314「文件不存在或 pid 已退出 → 软件未运行或未开启联动：请提示用户："请启动软件，并在侧边栏「AI 联动」页打开开关"。然后停止。严禁猜测端口或令牌。↵↵」、W315「【调用方式】↵」、W316「命令：POST http://127.0.0.1:{port}/cmd，请求头 Authorization: Bearer {token}，body 为 JSON，如 {"cmd":"search","keyword":"诡秘之主"}。↵」、W317「事件轮询：GET http://127.0.0.1:{port}/events?since=序号，返回增量事件（进度/命中/完成）。↵」、W318「所有响应均为 JSON；收到 {"type":"busy"} 表示有同类任务在跑，等待轮询结果即可。↵↵」、W319「【命令清单】↵」、W320「search 搜索（可并发多次，各自独立会话）&#124; download 下载（须传完整命中对象）&#124;↵」 |
| AI 联动 | 12 | W321「verify 书源校验（deep=深度）&#124; review 书籍校验（mode=local/cross，ai=是否 AI 定夺）&#124;↵」、W322「tasks.list / task.stop / task.pause 进程控制 &#124; sources.list / add / remove 书源管理 &#124;↵」、W323「auth.list / auth.save 登录头 &#124; downloads.list / open / delete 书籍管理 &#124;↵」、W324「ai.config AI 配置 &#124; reports.get 校验报告 &#124; cache.clear / data.clear 清理（危险，必须先向用户确认）。↵↵」、W325「【行为约束】↵」、W326「1. 长任务（搜索/下载/校验）受理后用 tasks.list 轮询进度，完成前不要重复下发。↵」、W327「2. 涉及删除/清空的命令必须先向用户确认再执行。↵」、W328「3. 软件未运行或命令失败时明确告知用户，不得静默失败。↵」、W329「4. 任务完成后把结果汇总成清单汇报（成功几本 / 失败几本 / 失败原因）。」、W330「后端未运行, 无法开启联动」、W331「令牌已复制」、W332「令牌已重置，旧令牌立即失效」 |
| AI 联动 | 6 | W333「安装提示词已复制」、W334「未启用」、W335「启动中…」、W336「关闭中…」、W337「运行中」、W338「[失败] {message}」 |
| 进程 | 12 | W339「所有耗时操作集中于此：搜索、下载、校验、批量抓取登录头。支持暂停、停止与一键返回操作界面。」、W341「站点速度」、W342「未单独配置的站点使用全局默认速度档」、W343「全局默认速度档」、W344「添加站点」、W345「还没有单独配置的站点 —— 所有站点按上面的全局默认档限速。」、W346「移除」、W347「类型」、W348「任务名称」、W349「方式」、W350「状态」、W351「进度」 |
| 进程 | 12 | W352「操作」、W353「暂停」、W354「继续」、W355「停止」、W356「移除」、W357「返回搜索页」、W359「返回校验页」、W360「停止整批」、W361「暂无后台任务 · 搜索、校验、下载、批量抓取登录头的进度将在此显示」、W362「添加」、W363「取消」、W364「后端未运行, 无法读取进程。」 |
| 进程 | 12 | W365「后端未运行, 无法设置限流策略。」、W366「后端未运行, 无法清理。」、W367「停止这一批的 {group.Children.Count} 个任务?」、W368「整批下载会被取消, 已下载完的书不受影响。」、W369「搜索 」、W370「自动 · 先快后慢」、W371「自动 · 先快后慢」、W372「自动 · 先快后慢」、W373「自动 · 先快后慢」、W374「温和 · 3.5 秒/请求」、W375「温和 · 3.5 秒/请求」、W376「温和 · 3.5 秒/请求」 |
| 进程 | 12 | W377「标准 · 1.5 秒/请求」、W378「标准 · 1.5 秒/请求」、W379「标准 · 1.5 秒/请求」、W380「激进 · 0.5 秒/请求」、W381「激进 · 0.5 秒/请求」、W382「激进 · 0.5 秒/请求」、W383「就绪」、W384「共 {TotalCount} 个任务 · 进行中 {RunningCount}」、W385「已受理任务 #{id}: {title}」、W386「还没有进程」、W387「已加载 {Tasks.Count} 个进程」、W388「任务 #{id} 已暂停」 |
| 进程 | 12 | W389「任务 #{id} 已继续」、W390「已移除任务 #{id}」、W391「任务仍在收尾, 稍后再移除」、W392「任务 #{id} 仍在收尾, 稍后再试」、W393「已清空 {removedIds.Count} 个已完结进程」、W394「已请求停止批次 #{batchId} 的 {count} 个任务」、W395「[失败] {message}」、W396「[失败] {message}」、W397「域名 {cool.Host} 触发限流 (第 {cool.RetryCount} 次)」、W398「{done.Title}: {done.IssueCount} 个问题」、W399「命中 {sres.HitCount} 本」、W400「{vprog.FileName} · {vprog.OkCount} 有效 / {vprog.BadCount} 失效」 |
| 进程 | 12 | W401「{vfd.FileName} · 有效 {vfd.OkCount} / 失效 {vfd.BadCount}」、W402「校验完成 · 有效 {vdone.TotalOk} / 失效 {vdone.TotalBad}」、W403「搜索」、W404「书源校验」、W406「登录头」、W407「下载」、W408「任务 #{Id}」、W409「单本」、W410「批量」、W411「批量」、W412「本地规则」、W413「多源交叉」 |
| 进程 | 10 | W414「深度」、W415「限流冷却 {RemainingCoolSeconds}s」、W416「排队中」、W417「进行中」、W418「已暂停」、W419「已完成」、W420「已取消」、W421「失败」、W422「下载 {Children.Count} 本」、W423「{done}/{Children.Count} 本完成」 |
| 日志 | 12 | W424「全部运行日志：校验、搜索、下载、登录头、AI 联动。仅保留最近 5000 条。」、W425「全部」、W426「全部」、W427「校验」、W428「搜索」、W429「下载」、W430「登录头」、W431「AI 联动」、W432「自动滚动」、W433「导出」、W435「当前筛选下没有日志可导出」、W436「bookdl-运行日志-{DateTime.Now:yyyy-MM-dd-HHmmss}」 |
| 日志 | 6 | W437「文本文件」、W438「已导出 {rows.Count} 行日志」、W439「[失败] 导出失败: {ex.Message}」、W440「就绪」、W441「仅保留最近 {Capacity} 条」、W442「系统」 |
| 日志 · 启动与错误 | 5 | W443「[失败] {err.Op}出错: {err.Exception.Message}」、W444「正在启动后端服务…」、W445「[失败] 后端启动失败, 后续操作不可用。」、W446「[失败] 后端启动异常: {ex.Message}」、W447「[失败] AI 联动桥自动恢复失败: {ex.Message}」 |
| 日志 · 后端状态 | 6 | W448「[失败] 」、W449「[失败] 」、W457「[失败] [后端] 」、W458「已加入清单: {string.Join("、", added)}」、W459「[注意] 跳过校验产物(不能当书源输入): {string.Join("、", skipped)}」、W460「已移出清单: {removed}」 |
| 日志 · 设置 | 9 | W497「[提示] 数据目录还不存在, 先搜索或下载一次书就会建出来。」、W498「[失败] 打开数据目录失败: {ex.Message}」、W499「[开始] 数据目录搬家 → {target}」、W500「[开始] {title}…」、W501「[提示] 新目录和当前目录相同, 没有搬家。」、W504「 [失败] 未能删除: {f}」、W505「[失败] 文件夹选择器不可用: {ex.Message}」、W529「[失败] 后端未运行, 无法更改数据目录。」、W530「[失败] 后端未运行, 无法执行清理。」 |
| 日志 · 后端诊断 | 9 | W514「启动失败: 找不到仓库根 (向上未发现 server.py)。」、W515「启动失败: 未找到 python / py -3, 请确认 Python 已在 PATH。」、W516「启动失败: Process.Start 返回 false ({exe})。」、W517「启动后端进程失败: {ex.Message} ({exe} {args})」、W518「后端已启动: {LaunchCommand} (工作目录 {workDir})」、W519「发送命令失败: 后端未运行。」、W520「写入后端 stdin 失败: {ex.Message}」、W521「读取后端 stdout 异常: {ex.Message}」、W522「后端进程已退出 (退出码 {code})。 ／ 后端异常退出, 2 秒后自动重启 (第 {_restartCount}/{MaxAutoRestarts} 次)… ／ 后端自动重启失败, 请检查 Python 环境。 ／ ── stderr 尾巴 ──」 |
| 广告、分章与查词 | 12 | W599「返回设置」、W600「新增规则」、W601「匹配方式」、W602「整行」、W603「行内」、W604「正则」、W605「样例正文」、W606「AI 建议」、W607「预览」、W608「确认保存」、W609「TXT 分章」、W610「书名」 |
| 广告、分章与查词 | 12 | W611「留空设置全局默认」、W612「分章规则」、W613「保存分章设置」、W614「查词」、W615「输入词语」、W616「查询词」、W617「查询」、W618「内置 {chapters.Length} 条规则。可设置默认规则，也可按书指定。」、W619「后端未运行」、W620「后端响应超时」、W621「样例没有可清理的匹配」、W622「命中 {count} 处↵↵{string.Join("↵", matches)}」 |
| 广告、分章与查词 | 5 | W623「已保存，下次校验时生效」、W624「正在查询…」、W625「跟随默认设置」、W626「自动识别」、W627「分章设置已保存」 |
| 书籍校验 | 12 | W629「校验方式」、W630「修改」、W632「服务商 ／ AI 服务商」、W633「API 地址」、W634「模型 ／ 模型名」、W635「模型」、W636「密钥 ／ API 密钥」、W637「测试连接」、W638「保存」、W639「允许内网/本机端点(使用本地 AI 网关时勾选, 如 new-api) ／ 允许内网端点」、W640「校验对象（已下载的书）」、W641「选择这本书」 |
| 书籍校验 | 12 | W642「下载目录里还没有书。去「搜索」页挑几本下载吧。」、W643「范围」、W644「校验范围」、W645「全部章节」、W646「AI 审校定夺」、W649「校验报告」、W650「修复」、W651「按决策表生成修复版新文件(原文件不动), 旁注写入同名 .notes.json」、W652「全选本组」、W653「选版本」、W654「采用」、W655「[失败] 后端未运行, 无法测试。」 |
| 书籍校验 | 12 | W656「正在测试连接…」、W657「[失败] 后端未运行, 无法保存。」、W658「[失败] 保存需要 API 地址与模型。」、W659「正在保存…」、W660「后端未运行, 无法读取下载目录。」、W661「先勾选要校验的书。」、W662「[失败] 后端未运行, 无法校验。」、W663「校验进程已创建」、W664「[失败] 后端未运行, 无法读取报告。」、W665「正在读取报告 {reportName} …」、W666「请先在下拉框里选择一个版本」、W667「已按人工裁决设置该处(勾选后点「修复」生成修复版)」 |
| 书籍校验 | 12 | W668「[失败] 后端未运行, 无法应用修复。」、W669「勾选的 {unmapped} 项补章找不到来源版本路径, 请重新校验一次。」、W670「请先勾选要修复的问题 (人工定夺项不自动修改)。」、W671「[失败] 该报告是旧格式(没有版本路径), 请重新校验一次。」、W672「已提交 {fixes.Count} 项修复 + {refetch.Count} 项补章 ／ ({paths.Count} 个版本), 修复版将生成在 downloads/repaired/, ／ 结果见进程页与日志页。」、W673「本地规则」、W674「多源交叉」、W675「智谱GLM」、W676「通义千问」、W677「自定义」、W678「错别字」、W679「重复段落」 |
| 书籍校验 | 12 | W680「缺章断号」、W681「广告」、W682「引号异常」、W683「短章空壳」、W684「乱码」、W685「整段差异」、W686「章节错位」、W687「漏段」、W688「前后矛盾」、W689「就绪」、W690「先按规则对齐章节，再逐章交叉比对；勾选「AI 审校定夺」可将差异交 AI 判定，否则按类型分组交人工处理。单版本书的章号或页数差异不报告。」、W691「广告、引号配对、错别字候选对、章号断档、异常短章、乱码与重复段落。」 |
| 书籍校验 | 12 | W692「已配置 {_provider} · {(string.IsNullOrWhiteSpace(_model) ? "未填模型" : _model)}」、W693「已保存，留空则不修改」、W694「已保存。」、W695「连接成功。{result.Note}」、W696「连接失败: {result.Note}」、W697「开始校验({_selectedCount})」、W698「已选 {_selectedCount} 本」、W699「下载目录里还没有书, 先去「搜索」页下载。」、W700「已加载 {Books.Count} 本」、W701「校验中 《{prog.Title}》 {prog.Done}/{prog.Total} · {prog.Stage}」、W702「《{done.Title}》校验完成: {done.IssueCount} 个问题」、W703「《{report.Title}》 共 {report.Issues.Count} 个问题」 |
| 书籍校验 | 12 | W704「报告已加载: 《{report.Title}》{ReportCountsText}」、W705「报告已加载: 《{report.Title}》没有发现问题。」、W706「AI 建议」、W707「其他问题」、W708「本地」、W709「交叉」、W710「{VersionCount} 个版本」、W711「未采纳」、W713「人工裁决: 采用 {versionId}」、W714「https://api.example.com/v1」、W715「DeepSeek」、W716「Kimi」 |
| 书籍校验 | 2 | W720「[失败] 」、W721「[失败] 」 |
| 校验结果 | 3 | W717「AI 采纳」、W718「未采纳」、W719「本地规则」 |
| 操作异常 | 12 | W724「保存登录头出错: {err.Exception.Message}」、W725「删除登录头出错: {err.Exception.Message}」、W726「浏览器登录抓取出错: {err.Exception.Message}」、W727「自动抓取登录头出错: {err.Exception.Message}」、W728「手动逐站抓取出错: {err.Exception.Message}」、W729「处理批量抓取结果出错: {err.Exception.Message}」、W730「批量抓取完成后的刷新出错: {err.Exception.Message}」、W731「抓取本站出错: {err.Exception.Message}」、W732「跳过该站出错: {err.Exception.Message}」、W733「暂停或继续批量抓取出错: {err.Exception.Message}」、W734「结束批量抓取出错: {err.Exception.Message}」、W735「处理抓取结果出错: {err.Exception.Message}」 |
| 操作异常 | 12 | W736「切换 AI 联动开关出错: {err.Exception.Message}」、W737「重置联动令牌出错: {err.Exception.Message}」、W738「进入下载页出错: {err.Exception.Message}」、W739「切换下载页签出错: {err.Exception.Message}」、W740「刷新下载列表出错: {err.Exception.Message}」、W741「打开已下载的书出错: {err.Exception.Message}」、W742「打开已下载的书出错: {err.Exception.Message}」、W743「删除已下载的书出错: {err.Exception.Message}」、W744「查看修复旁注出错: {err.Exception.Message}」、W745「展示修复旁注出错: {err.Exception.Message}」、W746「删除选中的书出错: {err.Exception.Message}」、W747「导出日志出错: {err.Exception.Message}」 |
| 操作异常 | 12 | W748「更改数据目录出错: {err.Exception.Message}」、W749「清除缓存出错: {err.Exception.Message}」、W750「清除数据出错: {err.Exception.Message}」、W751「修改站点速度出错: {err.Exception.Message}」、W752「添加站点速度出错: {err.Exception.Message}」、W753「移除站点速度出错: {err.Exception.Message}」、W754「切换限流策略出错: {err.Exception.Message}」、W755「清理已结束任务出错: {err.Exception.Message}」、W756「停止整批出错: {err.Exception.Message}」、W757「暂停任务出错: {err.Exception.Message}」、W758「继续任务出错: {err.Exception.Message}」、W759「停止任务出错: {err.Exception.Message}」 |
| 操作异常 | 12 | W760「移除任务出错: {err.Exception.Message}」、W761「预览广告规则出错: {err.Exception.Message}」、W762「AI 建议广告规则出错: {err.Exception.Message}」、W763「保存广告规则出错: {err.Exception.Message}」、W764「查词出错: {err.Exception.Message}」、W765「保存分章设置出错: {err.Exception.Message}」、W766「测试 AI 连接出错: {err.Exception.Message}」、W767「保存 AI 配置出错: {err.Exception.Message}」、W768「开始校验出错: {err.Exception.Message}」、W769「打开校验报告出错: {err.Exception.Message}」、W770「应用修复出错: {err.Exception.Message}」、W771「进入书源页出错: {err.Exception.Message}」 |
| 操作异常 | 12 | W772「校验书源出错: {err.Exception.Message}」、W773「清除校验结果出错: {err.Exception.Message}」、W774「恢复已移出书源出错: {err.Exception.Message}」、W775「移出书源文件出错: {err.Exception.Message}」、W776「加入书源文件出错: {err.Exception.Message}」、W777「[失败] 后端未运行, 无法刷新源列表 (保存后)。」、W778「[失败] 后端未运行, 无法刷新源列表 (删除后)。」、W779「[失败] 后端未运行, 无法刷新源列表 (批量完成)。」、W780「[失败] 后端未运行, 无法刷新源列表 (切换页签)。」、W781「[失败] 后端未运行, 无法刷新源列表 (点刷新)。」、W782「[失败] 后端未运行, 无法刷新书源清单 (清除校验结果后)。」、W783「[失败] 后端未运行, 无法刷新书源清单 (恢复已移出后)。」 |
| 操作异常 | 2 | W784「[失败] 后端未运行, 无法刷新书源清单 (移出清单后)。」、W785「[失败] 后端未运行, 无法刷新书源清单 (添加后)。」 |

<a id="files"></a>

## 4. 执行阶段文件和文案范围

仅在单独执行改名时调整以下展示值。改前复读工作树，按控件或显示分支精确定位，不做全文替换。

|文件|位置及新文案|
|---|---|
| Views/MainPage.xaml | W057 L89 仅使用试搜通过的书源 ／ W058 L117 按住拖动框选 · Ctrl 加选 · Shift 连选 · Esc 取消选择 ／ W061 L128 取消选择 |
| Views/DownloadsPage.xaml | W172 L37 双击打开书籍，右键可打开、定位或删除。「修复版」列出生成的修复文件。 |
| ViewModels/ProcessesViewModel.cs | W405 L620 书籍校验 |
| Views/LogSettingsPage.xaml | W556 L162 默认导出格式 ／ W562 L194 忽略排版和字形差异 |
| Views/ReviewPage.xaml | W628 L31 检查已下载书籍的水印、错字、缺章和乱码。选「多源交叉」可比对多个版本，也可启用 AI 审校。 ／ W631 L85 AI 服务（多源交叉时可用） ／ W648 L234 当前仅支持全量校验 |

本次只交付评审。验证时核对试搜开关和取消选择、下载页双击与右键、两类校验任务、导出格式、字形开关和两种书籍校验模式。检查窄窗口截断与提示换行。测试和共享配置相关项保留待确认。
