<div align="center">

<img src="docs/search.png" width="100%" alt="书源聚合下载器实机截图：搜索西游记，按作者、最新章节和书源挑选版本">

<h1>书源聚合下载器 · Beta0.1</h1>

<h3>一本书，多个出处，挑一份带走。</h3>

<p>用书名或作者搜遍多个 Legado 书源，选好版本，存成 TXT 或 EPUB。</p>

<p><strong>开源 · Windows 11 · 原生 WinUI 3 界面 · 自行导入书源</strong></p>

<p>
<a href="https://github.com/WakuOOXX/book-source-aggregator/releases/tag/Beta0.1"><img width="166" alt="下载 Windows 版" src="https://img.shields.io/badge/下载_Windows_版-0967AD?style=for-the-badge"/></a>
&nbsp;
<a href="https://WakuOOXX.github.io/book-source-aggregator/"><img width="110" alt="项目官网" src="https://img.shields.io/badge/项目官网-536580?style=for-the-badge"/></a>
&nbsp;
<a href="docs/技术文档.md"><img width="110" alt="技术文档" src="https://img.shields.io/badge/技术文档-536580?style=for-the-badge"/></a>
</p>

[![最新版本](https://img.shields.io/github/v/release/WakuOOXX/book-source-aggregator?include_prereleases)](https://github.com/WakuOOXX/book-source-aggregator/releases/tag/Beta0.1)
[![累计下载](https://img.shields.io/github/downloads/WakuOOXX/book-source-aggregator/total)](https://github.com/WakuOOXX/book-source-aggregator/releases)
[![许可](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[快速上手](#快速上手) · [使用与开发](#使用与开发) · [更新日志](CHANGELOG.md)

</div>

<br>

<table>
<tr>
<td width="46%" align="center"><img src="docs/filters.png" width="100%" alt="西游记搜索会话、模糊搜索和只看相关"></td>
<td width="54%">
<h3>边搜边挑</h3>
<p>搜「西游记」，吴承恩的原著和同名衍生小说可能一起出现。看一眼作者和最新章节，就能先选中想读的那本，其他书源还会继续返回结果。</p>
</td>
</tr>
<tr>
<td align="center"><img src="docs/mode.png" width="160" alt="下载模式菜单中的万里挑一和全部下载"></td>
<td>
<h3>万里挑一</h3>
<p>同一本书选几个书源，程序会挨个尝试，成功一本就停。想把几个版本都留着对照，选「全部下载」。</p>
</td>
</tr>
<tr>
<td align="center"><img src="docs/review.png" width="100%" alt="校验页的多源交叉选项与逐章比对说明"></td>
<td>
<h3>同一章，几个版本对着看</h3>
<p>读到一半发现缺章、乱码或疑似错字？在「校验」页选「多源交叉」，程序会先对齐章节，再逐章比对正文。你可以自己判断差异，也可以启用 AI 审校。</p>
</td>
</tr>
</table>

## 快速上手

1. **安装**　从 [最新版发布页](https://github.com/WakuOOXX/book-source-aggregator/releases/tag/Beta0.1) 下载运行 `BookSourceAggregator-Setup-Beta0.1.exe`。安装包已包含 Python 后端和 JavaScript 引擎。
2. **导入书源**　在「书源」页点击「添加书源文件」，选择自己的书源 JSON 文件。
3. **搜书**　在「搜索」页输入书名或作者，按回车。结果会陆续出现，看到想要的版本就可以选中。按住 Ctrl 可加选，按住 Shift 可连续选择。
4. **下载**　选好格式和模式，点击下载。完成后到「下载」页双击打开文件，或直接打开所在文件夹。

## 使用与开发

<details>
<summary><strong>常见问题与清理选项</strong></summary>

**一本也搜不到怎么办？**

先检查搜索范围，再到「书源」页做深度校验。回到搜索页，勾选「只搜试搜通过源」重试。

**能搜到书，为什么目录为空或正文出现 `[抓取失败]`？**

先换一个书源试试。需要登录的站点可在「登录头」页完成登录。若同一站点连续抓取失败，稍后再试。

**清理数据会删掉下载的书吗？**

| | 清除缓存 | 清除数据 |
|---|---|---|
| 校验产物 `*.good/error/deep.json` | 删 | 删 |
| 校验记录 / 选项记忆 | 清 | 清 |
| 登录头（Cookie / 请求头 / cookies.db） | 不动 | 删 |
| 书源文件 | 不动 | 删（需重新导入） |
| 已下载的书 | 不动 | 不动 |

</details>

<details>
<summary><strong>数据目录与文件用途</strong></summary>

| 位置 | 说明 |
|---|---|
| `%LOCALAPPDATA%\BookSourceAggregator\` | 数据根目录（安装版默认，设置页可改）；源码运行时是仓库根下的 `_data\` |
| `…\shuyuan\` | 书源 JSON 和校验产物，属于个人数据，禁止打包；登录头存档 `auth_state.json`、运行时 Cookie 库 `cookies.db`、AI 服务配置 `ai_config.json` 也在这里 |
| `…\downloads\` | 下载输出，「下载」页看的就是这里；校验报告在 `downloads\reports\` |
| `…\sel_state.json` | 运行状态：选中书目 / 文件清单 / 校验记录 / 选项 |
| `…\auth_profile\` | 登录抓取用的浏览器配置目录 |
| `%LOCALAPPDATA%\NovelDownloader\settings.json` | 界面设置：主题、首启引导、数据目录覆盖 |

</details>

<details>
<summary><strong>从源码运行与构建</strong></summary>

WinUI 3 桌面端通过 JSONL 与 Python 后端通信。以下命令分别用于命令行工具、后端调试和桌面端构建。

从源码运行需要先安装 uv 并将它加入 PATH。uv 会使用 Python 3.12。

```bash
git clone https://github.com/WakuOOXX/book-source-aggregator.git
cd book-source-aggregator
uv sync --locked                        # 基础环境，Python 3.12
uv run --locked python cli.py           # 命令行版
uv run --locked python server.py        # 独立调试 JSONL 后端
uv sync --locked --extra js             # 启用带 JS 的书源
uv run --locked --extra js python cli.py
```

基础环境包含用于繁简转换的 `opencc`。需要 JS 时，后续 `uv run` 也要带 `--extra js`。修改依赖后运行 `uv lock`，将 `pyproject.toml` 和 `uv.lock` 一起纳入版本管理。开发检查用以下命令。

```powershell
uv run --locked --extra js ruff check .
uv run --locked --extra js ruff format --check cli.py  # 按实际修改的文件替换
uv run --locked --extra js python -m pytest tests
```

在 Windows PowerShell 中执行 `.\.venv\Scripts\Activate.ps1`，从同一终端启动 WinUI 调试程序，让它通过 PATH 找到项目的 Python。制作安装包运行 `.\build-installer.bat`，脚本按同一份 `uv.lock` 同步独立的 `.build-venv`，包含 JS 引擎和 PyInstaller。

WinUI 3 前端在 `frontends/winui/`，要 .NET 8 SDK 和 Windows 11：

```bash
dotnet build frontends/winui/NovelDownloader.sln -c Debug -p:Platform=x64
dotnet test  frontends/winui/NovelDownloader.sln -c Debug
```

</details>

## 免责声明

本项目只用于学习和研究网络请求与规则解析技术。随包附的书源清单来自公开网络共享，不保证能用，作者不对任何源的内容负责。请尊重版权：仅供个人试读，下载内容请于 24 小时内删除，长期阅读请去起点、晋江等官方平台支持正版。

## 许可

[Apache License 2.0](LICENSE)。
