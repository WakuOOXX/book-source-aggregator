#Requires -Version 7.0
param([switch]$Probe, [int]$Width = 912, [int]$Height = 525, [switch]$AllSizes)
$ErrorActionPreference = 'Stop'
$source = Resolve-Path "$PSScriptRoot/../../../../frontends/winui/src/NovelDownloader"
$session = Resolve-Path "$PSScriptRoot/../.."
$run = [Guid]::NewGuid().ToString('N')
$config = "$session/data/pages/$run"
$isProbe = $Probe.IsPresent -or $AllSizes.IsPresent
New-Item -ItemType Directory -Force -Path "$session/output/pages",$config,"$PSScriptRoot/Views","$PSScriptRoot/Themes","$PSScriptRoot/Converters","$PSScriptRoot/ViewModels","$PSScriptRoot/Models" | Out-Null
New-Item -ItemType Directory -Force -Path "$PSScriptRoot/Services" | Out-Null
# 复用两页的实际布局、交互和 VM。App、MainWindow、日志和后端为内存替身，配置使用独立目录。
foreach ($file in 'app.manifest','App.xaml','Themes/Colors.xaml','Views/MainPage.xaml','Views/ProcessesPage.xaml',
    'Views/MainPage.xaml.cs','Views/ProcessesPage.xaml.cs','Views/ZebraRowStyle.cs',
    'Views/DownloadsPage.xaml','Views/ToolbarTabScroller.cs','ViewModels/DownloadsViewModel.cs',
    'ViewModels/MainViewModel.cs','ViewModels/RangeObservableCollection.cs',
    'Services/CardElevation.cs','Services/UiGuard.cs','Services/ConfirmDialog.cs','Services/SettingsStore.cs',
    'Views/MarqueeSelection.cs','Views/MarqueeSelection.Range.cs','Views/MarqueeRange.cs',
    'Models/HitItem.cs','ViewModels/ObservableObject.cs','ViewModels/ProcessesViewModel.cs',
    'Converters/NullToVisibilityConverter.cs','Converters/BoolToVisibilityConverter.cs',
    'Converters/BlockedToForegroundConverter.cs','Converters/PillConverters.cs','Converters/TaskStatusToBrushConverter.cs') {
    Copy-Item -LiteralPath "$source/$file" -Destination "$PSScriptRoot/$file"
}
Copy-Item -LiteralPath "$source/Services/Backend/BackendEvents.cs" -Destination "$PSScriptRoot/BackendEvents.cs"
# 仅提取行菜单上下文及确认逻辑，避免编入文件和资源管理器入口。
$downloads = Get-Content -Raw "$source/Views/DownloadsPage.xaml.cs"
function Section([string]$from, [string]$to) {
    $begin = $downloads.IndexOf($from, [StringComparison]::Ordinal)
    $end = $downloads.IndexOf($to, [StringComparison]::Ordinal)
    if ($begin -lt 0 -or $end -le $begin) { throw "Downloads page changed: $from" }
    $downloads.Substring($begin, $end - $begin)
}
$handlers = @(
    (Section 'private void FilesView_RowContextFlyoutOpening' 'private void OpenDir_Click')
    (Section 'private DownloadBookRow? RowOf' 'private async void RowOpen_Click')
    (Section 'private async void RowDelete_Click' 'private async void RowNotes_Click')
    (Section 'private async void Delete_Click' 'private Storyboard? _list')
) -join [Environment]::NewLine
if ($handlers -match 'Process\.Start|File\.|Directory\.|System\.IO|HttpClient') { throw 'Unsafe file or network dependency' }
@"
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using NovelDownloader.Services;
using NovelDownloader.ViewModels;
using WinUI.TableView;
namespace NovelDownloader.Views;
public sealed partial class DownloadsPage {
$handlers
}
"@ | Set-Content "$PSScriptRoot/Views/DownloadsPage.xaml.cs" -Encoding utf8
$project = (Get-Content -Raw "$source/NovelDownloader.csproj").Replace('<AssemblyName>NovelDownloader</AssemblyName>', '<AssemblyName>ArgusDemo</AssemblyName>').Replace('<OutputType>WinExe','<OutputType>Exe')
if (!(Test-Path "$PSScriptRoot/Demo.csproj") -or (Get-Content -Raw "$PSScriptRoot/Demo.csproj").TrimEnd() -ne $project.TrimEnd()) {
    Set-Content "$PSScriptRoot/Demo.csproj" $project -Encoding utf8
}

$env:NUGET_PACKAGES = (Get-Content -Raw "$source/obj/project.assets.json" | ConvertFrom-Json -AsHashtable).packageFolders.Keys | Select-Object -First 1
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = 'true'
Push-Location $PSScriptRoot
try {
    dotnet build Demo.csproj -c Debug -p:Platform=x64 -p:NuGetAudit=false --source $env:NUGET_PACKAGES -m:1 -v:q
    if ($LASTEXITCODE) { throw 'Demo build failed' }
    $exe = Get-ChildItem "$session/output/pages/bin" -Recurse -Filter ArgusDemo.exe | Select-Object -First 1
    if (!$exe) { throw 'ArgusDemo.exe missing' }
    $start = [Diagnostics.ProcessStartInfo]::new($exe.FullName)
    $start.UseShellExecute = $false
    $start.WorkingDirectory = $config
    $start.Environment['LOCALAPPDATA'] = $config
    $start.Environment['APPDATA'] = $config
    $start.Environment['ARGUS_WIDTH'] = $Width.ToString()
    $start.Environment['ARGUS_HEIGHT'] = $Height.ToString()
    $start.Environment['ARGUS_PROBE'] = ([int]$isProbe).ToString()
    $start.Environment['ARGUS_ALL'] = ([int]$AllSizes.IsPresent).ToString()
    $start.Environment['ARGUS_PAGES_RUN'] = $run
    $phases = if ($isProbe) { 'exercise', 'restart' } else { 'manual' }
    foreach ($phase in $phases) {
        $start.Environment['ARGUS_PAGES_PHASE'] = $phase
        $demo = [Diagnostics.Process]::Start($start)
        $demo.WaitForExit()
        if ($demo.ExitCode) { throw "Demo $phase exited with $($demo.ExitCode)" }
    }
} finally { Pop-Location }
