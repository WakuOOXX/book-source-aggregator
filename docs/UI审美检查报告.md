# WinUI 3 界面审美检查报告

> 检查日期：2026-09-18 · 检查范围：`frontends/winui/src/NovelDownloader/` 全部 XAML + Converters
> 总体评价：**工程底子很好**——设计令牌化、明暗双主题、自动化属性齐全、表格对齐方案正确。问题集中在少数硬编码色、页面间距叠加、页头模式不统一、破坏性操作视觉层级偏弱。按 P0→P3 排列，P0 是真 bug。

---

## P0 · 必须修（深色主题下内容不可见 / 违反自己的令牌规则）

### 1. 深色主题下"书源"列文字近乎隐形

`Converters/BlockedToForegroundConverter.cs:12-13` 把两个画刷**写死**了：

```csharp
private static readonly SolidColorBrush DangerBrush = new(...(255, 196, 43, 28));   // #C42B1C
private static readonly SolidColorBrush DefaultBrush = new(...(255, 27, 27, 27));    // #1B1B1B
```

`#1B1B1B` 是浅色主题的正文色。深色主题背景是 `#202020`，这条画刷一换主题就变成「黑字压黑底」，对比度约 1.1:1，`MainPage.xaml:213` 的书源列整列不可读。

**修法**：照抄 `VerifyStateToBrushConverter.cs:25` 已有的正确做法——运行时从 `Application.Current.Resources` 按 key 取 `TextPrimaryBrush` / `DangerBrush`，删掉静态硬编码：

```csharp
var key = value is true ? "DangerBrush" : "TextPrimaryBrush";
if (Application.Current?.Resources.TryGetValue(key, out var res) == true && res is Brush b) return b;
```

### 2. 框选矩形硬编码绿色，与全局蓝色 Fluent 体系打架

`Themes/Colors.xaml:145-146`：

```xml
<SolidColorBrush x:Key="MarqueeBrush" Color="#6CC04A" />
<SolidColorBrush x:Key="MarqueeFillBrush" Color="#1F6CC04A" />
```

文件头注释自己写着「禁硬编码色」，这两行却破例，而且绿色框选在蓝色主调界面里非常跳。Windows 资源管理器的框选就是**主题色半透明**，直接跟随系统即可：

```xml
<SolidColorBrush x:Key="MarqueeBrush" Color="{ThemeResource AccentColor}" />
<SolidColorBrush x:Key="MarqueeFillBrush" Color="{ThemeResource AccentColor}" Opacity="0.12" />
```

顺带：`MainWindow.xaml:118` 的遮罩 `#4D000000` 也建议换成系统 `{ThemeResource SmokeFillColorDefault}`，深色主题下系统遮罩会自动调亮，手写 `#4D000000` 不会。

### 3. `PageMargin` 被相邻行重复使用，垂直间距叠加成 40px

`PageMargin` 令牌是 `24,16,24,24`（上 16 下 24）。`DownloadsPage.xaml` 把它同时打在四个相邻 Row 上（行 21/33/44/139），`SourcesPage.xaml:25,60`、`LogSettingsPage.xaml:19,31` 同样如此。结果：上一个区域的下边距 24 + 下一个区域的上边距 16 = **行间空白 40px**，是设计意图（8~12px）的三倍多，页面显得松散、头重脚轻。

对比 `MainPage.xaml:24` 手工写的 `24,16,24,8`——作者其实意识到了，但只在主页做了。

**修法**：每个页面只在**最外层容器**打一次 `PageMargin`（或拆两个令牌：`PageHeaderMargin="24,16,24,8"` + `PageContentMargin="24,0,24,24"`），行间间距交给 `RowSpacing` / `StackPanel.Spacing` 统一控制。

---

## P1 · 跨页面一致性

### 4. 页头模式不统一：三个页面有大标题，两个页面没有

| 页面 | 页头 |
|---|---|
| Sources / Downloads / LogSettings | 28px 大标题 + 副标题说明 |
| MainPage | 无标题，上来就是搜索框 |
| AuthPage | 无标题，直接两列布局 |

Win11 自带应用（设置、截图工具、终端）的惯例是**每个页面都有页头**，用户切页时能立刻确认"我在哪"。建议统一：MainPage 加「搜索」页头（搜索框随之下移一行），AuthPage 加「登录头」页头。如果坚持主页留白，那至少 AuthPage 要补上——它现在的左上区域只有一个图标+计数，没有页面身份。

### 5. 列表容器风格分裂：主页表格"裸奔"，其他页面有卡片

- `MainPage.xaml:117-228` 的结果表格直接铺在页面背景上，只有 1px 行分隔线
- `SourcesPage` / `DownloadsPage` / `AuthPage` 的列表全部包在 `CardBrush` + `CardCornerRadius` 白卡里

同一应用两种语言。建议主页结果区也包一层卡片（表头 `CardSoftBrush` 底色保留，正好当卡内表头），空态提示、底部操作栏、状态栏位置不动。

### 6. 破坏性操作全是普通按钮

以下按钮都执行删除/清除，但视觉上是普通 `Button`，和"刷新""打开目录"毫无区分：

- `SourcesPage.xaml:160` 每行的「移出清单」
- `LogSettingsPage.xaml:208`「清除数据」（全应用最危险操作：删登录头+书源）
- `LogSettingsPage.xaml:191`「清除缓存」
- `AuthPage.xaml:216`「删除所选」与 Accent 样式的「保存到所选」并排，易误点

WinUI 惯例：破坏性操作用红色文字或红色边框警示，最危险的再加 `ContentDialog` 二次确认。建议抽一个 `DangerButtonStyle`（`Foreground="{ThemeResource DangerBrush}"`），至少「清除数据」「删除所选」要用上；「移出清单」收到行级右键菜单或选中后的批量操作栏里，别在每行末尾摆一个常驻删除钮。

### 7. 图标与文本符号混用

- `AuthPage.xaml:259`「▶ 自动抓取」用文本符号 ▶（U+25B6），渲染靠字体 fallback，粗细和旁边的 Fluent 图标不一致 → 换 `FontIcon Glyph="&#xE768;"`
- `AuthPage.xaml:87-98` 的 ●/○ 状态点是**文字字符**，随字号缩放、基线漂移 → 换 8~10px `Ellipse` 控件（SourcesPage 的状态点就是这么做的，内部都不统一）
- 各处 `FontIcon`  Glyph 本身没问题（E700/E721 等在 Segoe Fluent Icons 里都存在），保持即可

---

## P2 · 逐页细节

### MainPage（搜索）

1. **表头右侧提示文字会压列标题**：`MainPage.xaml:145-149` 的「Ctrl 加选 · Shift 连选 · 空白处拖动框选」用 `ColumnSpan="5"` 浮在表头行右端，窗口宽度 < ~700px 时与「最新章节」「书源」两个列标题直接重叠。而这行字和 `MainPage.xaml:168` 的 `ToolTip` 内容完全一样——建议删掉表头那行，只留 ToolTip，或挪到状态栏。
2. **选项行在窄窗口下会挤成一团**：`MainPage.xaml:61-87` 左侧三个 CheckBox + 右侧「全选/反选/清空 + 书源分组」挤在同一行。两组语义不同（搜索选项 vs 结果选择），建议拆两行，或至少把三个选择按钮收成一个小型 `DropDownButton`。
3. **操作栏主按钮位置**：`MainPage.xaml:247-253`「下载」在卡片最左，格式/模式在最右，中间大片空白。Windows 对话框惯例是主操作靠右、且与相关配置项相邻——建议把下载钮挪到右侧与两个 ComboBox 排在一起。（此条主观，可不改。）
4. `Colors.xaml:200` 定义了 `ResultRowHeight=56` 但没有任何地方引用，要么用上要么删掉令牌。

### SourcesPage（书源）

5. 两个主按钮「校验」(Accent) 和「深度校验」(普通) 并排，但深度校验是更重、更慢的操作，视觉层级反而更低。建议普通校验用默认样式、深度校验加图标和说明 ToolTip，或调换——让用户对"哪个更贵"有直觉。
6. 校验进行中，进度区在滚动容器里（`SourcesPage.xaml:172-228`），用户滚回文件清单就看不到进度了。建议校验中在页头下方贴一条 `muxc:InfoBar`（`IsClosable="False"`）显示百分比，滚到哪里都看得见。

### DownloadsPage（下载）

7. `DownloadsPage.xaml:114` 的格式徽标字号 `FontSize="11"` 是全项目唯一一处硬编码字号，走令牌（`FontSizeCaption=12` 即可）。
8. 文件列表表头不可点击、无排序。书名/大小/时间排序对这个页面是刚需（找最近下的书），至少给「下载时间」列加倒序排。
9. 双击打开文件很好，但缺「打开所在位置」——加行级右键 `MenuFlyout`（打开 / 打开所在文件夹 / 删除）。

### AuthPage（登录头）

10. Cookie 框 `Height="84"`、Header 框 `Height="56"` 定死（`AuthPage.xaml:170,184`），大屏幕上右侧详情卡下半截全是空白。改 `MinHeight` + 所在行 `Height="Auto"` 允许拉伸。
11. 左侧源列表列宽 `Width="280"` 定死（`AuthPage.xaml:16`），宽窗口下不会受益。改 `Width="280"` → `MinWidth="280" Width="3*"` 配右侧 `7*`，或接受定宽但把省下的空间给 Cookie 编辑框。
12. 批量抓取区右上角的阶段 pill（`AuthPage.xaml:240-247`）用 `CardSoftBrush` 底色，和主页命中徽标的 `AccentLightBrush` 是两种样式——同类「状态徽标」统一成 AccentLight。

### LogSettingsPage（设置）

13. 主题三选横排 RadioButton 功能没问题，但「外观」卡片只有这一个选项，显得空。可以把未来的「强调色跟随系统」「字体大小」预占位，或把外观与关于合并、数据卡片提上来——纯排版建议，低优先。

### MainWindow（外壳）

14. **全局日志 Expander 默认展开且常驻 120px**（`MainWindow.xaml:70-111`），挤压所有页面的可视面积，而日志 99% 的时间没人看。建议 `IsExpanded="False"` 默认收起，或改成状态栏右侧一个「日志」 ToggleButton 点击弹出抽屉。
15. 标题栏品牌文字 `FontSize="13"` + Secondary 色（`MainWindow.xaml:52-56`）：Win11 标题栏文字惯例是 12px Caption，且建议只在窗口**非激活**时降色，激活时给 Primary——当前常灰看起来像禁用态。

---

## P3 · WinUI 3 规范向（架构级，可不动）

### 16. 手写导航面板 → NavigationView

`MainWindow.xaml:115-206` 手搓了遮罩 + `TranslateTransform` 滑入面板 + 双汉堡按钮联动。WinUI 3 自带的 `muxc:NavigationView`（`PaneDisplayMode="LeftMinimal"`）开箱提供：汉堡按钮、滑入动画（带 spring 物理）、遮罩、选中指示条、PaneFooter（正好放版本号）、无障碍语义。现在这版手写实现功能都对，但动画是线性位移、没有选中条、维护成本高。**不急着换**——当前交互（任务管理器式原位开关）确实比 NavigationView 默认行为更贴合这个应用；但如果未来导航项增多或要做紧凑模式，换 NavigationView 是一劳永逸的路。

### 17. Default 主题字典与 Light 完全重复

`Colors.xaml:95-128` 整段复制了 Light。WinUI 的 ThemeDictionaries 查找需要 Default 兜底，这是对的；但两处手抄意味着「改 Light 忘改 Default」是迟早的事。在文件头加一行醒目注释提醒同步，或用构建脚本校验两字典 key 集合一致。

### 18. 窗口最小尺寸

窗口缩到过窄时选项行/操作栏会挤压（见第 2 条）。WinUI 3 的 `Window` 没有 `MinWidth` 属性，需要在 code-behind 通过 `AppWindow.Resize` / Win32 子类化限制，建议最小 **960×600**。

---

## 行动清单

| 优先级 | 事项 | 涉及文件 | 工作量 |
|---|---|---|---|
| P0 | 修 BlockedConverter 深色主题隐形文字 | BlockedToForegroundConverter.cs | 10 分钟 |
| P0 | 框选绿→主题色、遮罩走系统令牌 | Colors.xaml, MainWindow.xaml | 10 分钟 |
| P0 | 消灭 PageMargin 相邻叠加 | Downloads/Sources/LogSettings 三页 | 半小时 |
| P1 | 统一页头、主页表格包卡片 | MainPage, AuthPage | 1 小时 |
| P1 | DangerButtonStyle + 破坏性操作归位 | 全页面 | 1 小时 |
| P1 | ▶/●/○ 文本符号 → FontIcon/Ellipse | AuthPage | 20 分钟 |
| P2 | 删表头重叠提示、日志默认收起、InfoBar 进度 | MainPage/MainWindow/Sources | 1 小时 |
| P2 | 下载页排序+右键菜单、AuthPage 定高改弹性 | DownloadsPage/AuthPage | 半天 |
| P3 | NavigationView 评估、窗口最小尺寸 | MainWindow | 按需 |

---

## 值得保留的好设计（别在重构里弄丢）

- `Colors.xaml` 的令牌体系与「控件一律绑 ThemeResource」纪律——正是它让 P0 那几个硬编码显得格外刺眼
- 表格方案（表头 Grid 与 ItemTemplate 列宽逐列对齐 + ItemContainerStyle 内边距归零）——WinUI 没有 DataGrid 时的正确解
- `ItemContainerTransitions` 置空防命中洪流撑爆 UI 线程——性能意识到位
- 每个可交互控件都有 `AutomationProperties.Name`——无障碍与 UIA 自动化测试双赢
- `VerifyStateToBrushConverter` 从主题字典动态取色——P0 第 1 条的修复范本就在项目里

---

## 复核结果（2026-09-18）

对着代码逐条重查了一遍。行号均为整改前位置，即本文上面各条引用的那些。结论分三种：成立、部分成立（诊断对但药方要改）、不成立。

### 逐条判定

| 条目 | 判定 | 证据与说明 | 本轮处置 |
|---|---|---|---|
| P0-1 深色隐形文字 | 成立 | `BlockedToForegroundConverter.cs:12-13` 两条静态画刷 `#C42B1C`/`#1B1B1B`，静态单例切主题永不重建；同文件 `:7` 的注释本来就写着用 `TextPrimaryBrush`，代码与注释不一致 | 已改 |
| P0-2 框选绿色 | 部分成立 | 硬编码违反自家令牌规则属实（`Colors.xaml:145-146`）。两处要纠正，见下文「纠正」①② | 已改 |
| P0-3 间距叠加 | 成立 | `DownloadsPage.xaml:21/36/44/139`、`SourcesPage.xaml:25/60`、`LogSettingsPage.xaml:19/31` 把 `PageMargin`(24,16,24,24) 打在相邻 Row 上，行间 24+16=40px。报告引的 Downloads 33 是标签行，Margin 实际在 36 | 已改 |
| P1-4 页头不统一 | 成立 | `FontSizeTitleLarge`(28) 只在 `DownloadsPage.xaml:24`、`LogSettingsPage.xaml:22`、`SourcesPage.xaml:35` 出现 | 已改（五页都有页头；主页按拍板只留标题不带副标题） |
| P1-5 主页表格裸奔 | 成立 | `MainPage.xaml:110-236` 结果区无卡片包裹，其余四页列表都在 `CardBrush` + `CardCornerRadius` 里 | 已改（结果区包进 `CardBrush` + `CardCornerRadius`） |
| P1-6 破坏性按钮 | 部分成立 | 视觉层级偏弱属实；但「清除数据/清除缓存缺二次确认」不成立，见「纠正」③ | 已改 |
| P1-7 符号混用 | 成立 | `AuthPage.xaml:259` 的 ▶（U+25B6）、`:87-98` 的 ●/○ 都是文字字符；`SourcesPage.xaml:142-143` 同类状态点已经是 `Ellipse`，内部确实不统一 | 已改 |
| P2-1 表头提示重叠 | 成立 | `MainPage.xaml:145-149` 与 `:168` 的 ToolTip 逐字相同，删前者即可 | 已改 |
| P2-2 选项行拥挤 | 成立 | `MainPage.xaml:61-87` 一组搜索选项 + 一组结果选择挤一行 | 已改（拆两行：搜索选项一行，计数 + 全选/反选/清空 + 书源分组一行） |
| P2-3 下载钮位置 | 成立（主观） | `:248-252` 在最左，两个 ComboBox 在 `:255-278` 最右 | 已改（下载钮右移到两个下拉之后） |
| P2-4 死令牌 | 成立 | `Colors.xaml:200` `ResultRowHeight=56` 全项目零引用 | 已删 |
| P2-5 校验/深度校验层级 | 主观 | 无对应令牌或功能问题，纯排版判断 | 待议，本轮不做 |
| P2-6 进度滚走不可见 | 成立 | 进度块 `SourcesPage.xaml:173-228` 在 `:59`→`:230` 的 ScrollViewer 内 | 已改（顶栏下加 `muxc:InfoBar` 贴顶常驻，`IsOpen` 绑 `IsVerifying`；滚动区里的逐文件进度保留） |
| P2-7 硬编码字号 | 部分成立（少列） | 不止一处：TextBlock 级硬编码共 3 处，见「纠正」④ | 已改 |
| P2-8 下载页无排序 | 部分成立 | 无表头排序交互属实；「列表没排序、要加倒序」不成立，见「纠正」⑤ | 排序不做 |
| P2-9 缺右键菜单 | 成立 | 整改前全项目零 `MenuFlyout` | 已改 |
| P2-10 Cookie/Header 定高 | 成立 | `AuthPage.xaml:170` `Height="84"`、`:184` `Height="56"` | 已改 |
| P2-11 左列定宽 280 | 部分成立 | 定宽不随宽窗口受益属实；建议的 `MinWidth="280" Width="3*"` 不能用，见「纠正」⑥ | 不做（拍板保留 280 定宽：窗口已有 960 硬下限，比例列在窄窗口只会截得更早） |
| P2-12 pill 底色不统一 | 成立，且少列一处 | `AuthPage.xaml:240-247` 之外，`:298-306` 并行标签徽标同样用 `CardSoftBrush` | 已改 |
| P2-13 外观卡偏空 | 主观 | 同上 P2-5 | 待议，本轮不做 |
| P2-14 Expander 常驻 | 成立，占位被低估 | `MainWindow.xaml:72` `IsExpanded="True"`；报告说 120px 偏小，120 是 `:86` 列表高度，含 Expander 外壳实际约 160px | 已改 |
| P2-15 标题栏常灰 | 成立 | `MainWindow.xaml:55-56` 13px + Secondary | 已改（静态取 `TextPrimaryBrush` + `FontSizeCaption`；跟随窗口激活态这条未做） |
| P3-16 手写导航面板 | 部分成立 | 线性位移、无选中条属实，真因见「纠正」⑦；但不换 NavigationView，理由同条 | 已改（补指示条 + 缓动 + 遮罩淡入 + Escape） |
| P3-17 字典重复 | 成立 | 程序化比对：`:95-128` Default 与 `:18-56` Light 28 个键、取值全等，暂无漂移。加注释挡不住，改用守卫测试 | 已加测试 |
| P3-18 窗口最小尺寸 | 成立，修法更新 | 不需要 Win32 子类化，见「纠正」⑧ | 已改 |

### 纠正

① P0-2 的第一句诊断没错，但改法要换。项目里已经有 `RubberBandColor`（`Colors.xaml:50/86/122` 三套主题各一份）和 `RubberBandBrush`（`:164`），整改前全项目零引用——`MainPage.xaml:223` 的绿色框选正是把这个现成令牌盖掉了。正确做法是把框选绑回去，而不是再造一个 `Marquee`。资源缺失的只有填充色，补 `RubberBandFillColor`/`RubberBandFillBrush` 一对。

② P0-2 顺带那句遮罩建议按原文写会拿不到东西：`SmokeFillColorDefault` 是 `Color`，画刷键叫 `SmokeFillColorDefaultBrush`；而且这个画刷在浅色和深色下取值都是 `#4D000000`，「深色主题下系统遮罩会自动调亮」不成立。换成系统令牌唯一的真实收益是 High Contrast 主题会跟随，视觉深浅色不变——值得换，但别按报告的理由换。

③ P1-6 说「清除数据」「清除缓存」裸奔，实际上它们早就有二次确认：`LogSettingsPage.xaml.cs:166` 调私有 `ConfirmAsync`（`:249-261`），改数据目录同样走它（`:117`）。真正没有确认的是每行的「移出清单」（`SourcesPage.xaml.cs:95-110` 直调 `SourcesRemoveAsync`）和「删除所选」（`AuthPage.xaml.cs:135-154` 直调 `AuthRemoveAsync`）。另外「移出清单」收进右键菜单这条本轮没做：它挂在每行末尾确实常驻，但行级右键要展开菜单再点，对高频操作反而更累，改成 DangerButtonStyle + 确认。

④ P2-7 说 11px 是全项目唯一一处硬编码字号，漏了两处：`MainWindow.xaml:55`（标题栏品牌 13）、`:203`（面板版本号 12）。三处都改走 `FontSizeCaption`。FontIcon 上的 `FontSize` 是图标尺寸不是排版字号，不动。

⑤ P2-8 要的倒序后端已经做了：`server.py:594` `items.sort(key=lambda d: -d["mtime"])`。缺的只是表头点击排序这个交互，而它要跨列维护排序状态和指示符，对这个页面的实际用法（找最近下的书）收益不大，本轮不做。

⑥ P2-11 给的 `MinWidth="280"` 是本项目已记录的编译雷——`ColumnDefinition` 上写 `MinWidth` 会让 XamlCompiler 静默 exit 1（`docs/技术文档.md` §13）。窄窗口下只给比例列会挤，mockup 对比后定案：保留 280 定宽。

⑦ P3-16 说动画是线性的，原因不是没写关键帧：`MainWindow.xaml.cs:199-206` 用的是 `EasingDoubleKeyFrame`，但整文件从未给 `EasingFunction` 赋值——关键帧类型名字里带 Easing，不赋函数就退化成线性。同时遮罩 `:190` 是动画播完直接置 Collapsed，硬跳比面板滑动更突兀，一并补淡出。不换 NavigationView 的理由：面板必须挂在根 Grid 的 `RowSpan=2` 才能盖住自定义标题栏、☰ 才能原位互换（`MainWindow.xaml:115-132`），NavigationView 只能落在 `Row=1`，内置汉堡会掉到标题栏下方，`PaneAcrylicBrush` 也不再作用于它的面板层。

⑧ P3-18 不需要 `AppWindow.Resize` 轮询或 Win32 子类化。已对装机的 Windows App SDK `1.7.260224002` 做过元数据核对：`OverlappedPresenter` 实现 `IOverlappedPresenter3`，公开 `PreferredMinimumWidth`/`PreferredMinimumHeight`（int，非实验特性），项目原本零 `DllImport`，保持零。注意这两个值取物理像素，要按 `XamlRoot.RasterizationScale` 换算并对工作区宽度夹顶（150% DPI 下 960 DIP = 1440px，会超过 1366 宽屏幕）。

### 漏项

- `RubberBandBrush` 是死令牌（见①），报告只看到框选颜色不对，没看到正确答案已经在文件里
- `Spacing*` 系列令牌整改前全部零引用（`ThemeResource Spacing` grep 零命中），`ControlGap`（`Colors.xaml:191`）零引用且与 `SpacingM` 重复——间距问题的另一半原因是令牌根本没人用。改用 `RowSpacing` 后 Spacing 活了，`ControlGap` 删了
- `Controls/BookResultCard.cs` 是 15 行空占位类，注释还在引用已废弃的「行高 56」，随 P2-4 一起删
- 硬编码字号实为 3 处（见④）
- 状态徽标不统一实为 2 处（P2-12 只数了第一个，`AuthPage.xaml:298-306` 还有一个）
- 三个文件声明了 `xmlns:muxc` 却没有任何 `muxc:` 元素：`SourcesPage.xaml:6`、`AuthPage.xaml:6`、`LogSettingsPage.xaml:6`（`muxc:` 真正用在 `MainWindow.xaml:70` 的 Expander 和 `MainPage.xaml:31/43/290`），已清
- `InfoBar` 全项目零使用，P2-6 提的方案要用新控件，属未验证路径。已落地在 `SourcesPage.xaml` 顶栏下方，同时踩到一个新编译雷：`muxc:InfoBar` 的 `Severity` 枚举成员是 `Informational`，写成 `Information` 会让 XamlCompiler 静默 exit 1（无诊断，只退 1），已补记 `docs/技术文档.md` §13
- 全局日志 Expander 实际占位约 160px 而非 120px（P2-14 低估了收益）
- `ContentGridThemeTransition` 不能顺手加：`MainPage.xaml:153-157` 的注释记着这个应用的 transitions 出过前科

### 行动清单修正

上面那张表里三行按实际待办改写：

- 「DangerButtonStyle + 破坏性操作归位」：清除类操作原本已有确认，真正要补的是「移出清单」「删除所选」两处 ContentDialog；「移出清单」不做收进右键菜单
- 「下载页排序+右键菜单」：排序无需做（后端已倒序），只做右键菜单
- 「符号统一」范围比表格更大：除了 XAML 里的 ●/○/▶，全局日志与状态文本里的 ✘ ✔ ▶ ℹ ⌨ ⚠ 也一并换成文字标签 `[失败] [完成] [开始] [提示] [操作] [注意]`（前端 65 处、Python 后端 16 处），`cli.py` 的纯控制台输出保持原样

---

## 第二轮执行结果（2026-09-19）

复核后遗留三项（下载页表头排序、AuthPage 左列宽度、字典重复防呆收尾），本轮逐项处理完毕：

| 遗留项 | 复核时的裁定 | 本轮处置 |
|---|---|---|
| 下载页表头排序 | 「本轮不做」（后端已时间倒序） | **已实现**：表头书名/大小/下载时间三列可点，同列再点翻转；用户明确要求继续执行报告，且交互不改变初始行为（默认仍是时间倒序） |
| AuthPage 左列 280 定宽 | 「拍板保留 280」（MinWidth 编译雷 + 960 下限下比例列更早挤压） | **维持拍板不动**，仅把定宽理由补进 `AuthPage.xaml` 头注释，防止后人再当遗漏改掉 |
| Colors.xaml Default/Light 防呆 | 已有 DesignTokenGuardTests | **收尾完成**：文件头补 ⚠ 防呆注释（指向守卫测试，防止误删），Default 字典处同步提醒 |

### 排序实现要点

- `DownloadBookRow` 新增原始字段 `SizeBytes`(long)/`ModifiedAt`(DateTimeOffset)，排序按原始值而非显示文本——避免 "1.0 MB" 与 "879 KB" 按字典序排错的经典坑（有专门测试用例守护）
- 换列默认方向：名称升序（拼音，`StringComparer.CurrentCulture`）、大小/时间降序；同列再点翻转
- 箭头指示符 `NameSortGlyph`/`SizeSortGlyph`/`TimeSortGlyph`（E70D/E70E），FontIcon 10px + AccentBrush，非当前列为空
- 表头钮 `SortHeaderButtonStyle`：透明化系统按钮只留可点语义，文字样式与原静态表头逐项一致；「格式」列无排序意义保持 TextBlock
- `ApplyList` 后保持当前排序（刷新不重置用户选择）
- VM 层零 UI 依赖，排序逻辑 4 个新单测覆盖（默认倒序/名称拼音+翻转/按字节排序/刷新保持）

### 验证

- `dotnet build` 零警告零错误
- `dotnet test` 151/151 通过（新增 4 个排序用例）
- AuthPage 构建产物与拍板一致（280 定宽未变，仅注释）
