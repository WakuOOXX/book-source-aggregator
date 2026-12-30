@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem ============================================================
rem  Book DL aggregator - one-shot installer build  (NOTE: keep all
rem  rem-lines ASCII: cmd under chcp 65001 intermittently desyncs on
rem  multibyte rem lines and executes the tail as a bogus command.)
rem  pipeline: freeze backend (PyInstaller onedir) -> publish frontend
rem  (self-contained) -> assemble installer\staging -> Inno Setup -> dist\
rem  prereq: dotnet SDK / uv (Python 3.12 + PyInstaller)
rem          / Inno Setup 6 / local _data\shuyuan\bookSource.json (seed, not in git)
rem ============================================================

rem Read the backend version and verify it before freezing the backend.
set "VERSION="
for /f "tokens=3" %%a in ('findstr /b /c:"VERSION = " "%~dp0server.py"') do set "VERSION=%%~a"
if not defined VERSION (echo [X] Missing VERSION in server.py & exit /b 1)
set VENV=.build-venv
set STAGING=installer\staging

echo [1/5] 环境检测...

where dotnet >nul 2>nul
if errorlevel 1 (echo   [X] 缺 dotnet SDK, 请先安装 .NET 8 SDK。 & exit /b 1)

where uv >nul 2>nul
if errorlevel 1 (echo   [X] 请先安装 uv 并加入 PATH。 & exit /b 1)

set "UV_PROJECT_ENVIRONMENT=%VENV%"
uv sync --locked --no-dev --group build --extra js
if errorlevel 1 (echo   [X] 同步打包依赖失败，请检查 uv.lock 和 Python 3.12。 & exit /b 1)

"%VENV%\Scripts\python.exe" tools\release.py check --expected "%VERSION%"
if errorlevel 1 exit /b 1

"%VENV%\Scripts\python.exe" -c "import bs4, curl_cffi, ftfy, lxml.etree, opencc, PyInstaller, regex, requests, websocket; from legado import jsengine; raise SystemExit(0 if jsengine.HAS_JS else 1)"
if errorlevel 1 (echo   [X] 打包依赖导入或 JS 引擎自检失败。 & exit /b 1)

set "ISCC="
where iscc >nul 2>nul && set "ISCC=iscc"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
rem winget user-scope install lands here (JRSoftware.InnoSetup without admin).
if not defined ISCC if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    echo   [X] 缺 Inno Setup 6。安装: winget install JRSoftware.InnoSetup
    exit /b 1
)

if not exist _data\shuyuan\bookSource.json (
    echo   [X] 缺种子书源 _data\shuyuan\bookSource.json ^(构建机本地文件, 不入 git^)。
    exit /b 1
)

echo   dotnet / pyinstaller / Inno Setup / 种子书源 OK

rmdir /s /q "%STAGING%" 2>nul
rmdir /s /q "installer\dist" 2>nul
rmdir /s /q "installer\build" 2>nul

echo [2/5] 冻结后端 bookdl-backend (PyInstaller onedir)...
"%VENV%\Scripts\pyinstaller.exe" installer\backend.spec --noconfirm --distpath installer\dist --workpath installer\build
if errorlevel 1 (echo   [X] 后端冻结失败, 见上方 PyInstaller 输出。 & exit /b 1)

echo [3/5] 发布前端 (Release win-x64 self-contained)...
dotnet publish frontends\winui\src\NovelDownloader\NovelDownloader.csproj -c Release -r win-x64 --self-contained true -o "%STAGING%"
if errorlevel 1 (echo   [X] 前端发布失败。 & exit /b 1)

echo [4/5] 组装 staging (后端 onedir 目录 + 种子书源)...
if not exist "installer\dist\bookdl-backend\bookdl-backend.exe" (echo   [X] 找不到 installer\dist\bookdl-backend\ ^(onedir 产物^)。 & exit /b 1)
xcopy /y /e /q "installer\dist\bookdl-backend\*" "%STAGING%\" >nul || (echo   [X] 后端目录拷贝失败。 & exit /b 1)
mkdir "%STAGING%\seed" 2>nul
copy /y _data\shuyuan\bookSource.json "%STAGING%\seed\bookSource.json" >nul

echo [5/5] 编译安装包 (Inno Setup)...
set "ISL="
if exist "%ProgramFiles(x86)%\Inno Setup 6\Languages\ChineseSimplified.isl" set "ISL=%ProgramFiles(x86)%\Inno Setup 6\Languages\ChineseSimplified.isl"
if not defined ISL if exist "%ProgramFiles%\Inno Setup 6\Languages\ChineseSimplified.isl" set "ISL=%ProgramFiles%\Inno Setup 6\Languages\ChineseSimplified.isl"
if not defined ISL if exist "%LocalAppData%\Programs\Inno Setup 6\Languages\ChineseSimplified.isl" set "ISL=%LocalAppData%\Programs\Inno Setup 6\Languages\ChineseSimplified.isl"
if defined ISL (
    "%ISCC%" /DAppVersion=%VERSION% "/DChineseIsl=%ISL%" installer\setup.iss
) else (
    echo   ! 未装简中语言文件 ChineseSimplified.isl, 向导用英文。
    "%ISCC%" /DAppVersion=%VERSION% installer\setup.iss
)
if errorlevel 1 (echo   [X] 安装包编译失败。 & exit /b 1)

mkdir dist 2>nul
if "%VERSION%"=="0.1.0-beta.1" set "VERSION=Beta0.1"
copy /y "installer\out\*-%VERSION%.exe" dist\ >nul

echo.
echo ✔ 完成: dist\ 下的 BookSourceAggregator-Setup-%VERSION%.exe
echo   直接上传 GitHub Release (资产名限 ASCII, 与产物同名)。
