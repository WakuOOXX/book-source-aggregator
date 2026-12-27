#Requires -Version 7.0
param([switch]$Probe, [int]$Width = 912, [int]$Height = 525)
$ErrorActionPreference = 'Stop'
$source = Resolve-Path "$PSScriptRoot/../../../../frontends/winui/src/NovelDownloader"
$session = Resolve-Path "$PSScriptRoot/../.."
$config = "$session/data/pages"
New-Item -ItemType Directory -Force -Path "$session/output/pages",$config,"$PSScriptRoot/Views","$PSScriptRoot/Themes","$PSScriptRoot/Converters","$PSScriptRoot/ViewModels","$PSScriptRoot/Models" | Out-Null
# 仅复制声明与纯内存依赖。生产 App、页面命令、设置存储和后端客户端均不参与编译。
foreach ($file in 'app.manifest','App.xaml','Themes/Colors.xaml','Views/MainPage.xaml','Views/ProcessesPage.xaml',
    'Views/MarqueeSelection.cs','Models/HitItem.cs','ViewModels/ObservableObject.cs','ViewModels/ProcessesViewModel.cs',
    'Converters/NullToVisibilityConverter.cs','Converters/BoolToVisibilityConverter.cs',
    'Converters/BlockedToForegroundConverter.cs','Converters/PillConverters.cs','Converters/TaskStatusToBrushConverter.cs') {
    Copy-Item -LiteralPath "$source/$file" -Destination "$PSScriptRoot/$file"
}
Copy-Item -LiteralPath "$source/Services/Backend/BackendEvents.cs" -Destination "$PSScriptRoot/BackendEvents.cs"
$project = (Get-Content -Raw "$source/NovelDownloader.csproj").Replace('<AssemblyName>NovelDownloader</AssemblyName>', '<AssemblyName>ArgusDemo</AssemblyName>').Replace('<OutputType>WinExe','<OutputType>Exe')
Set-Content "$PSScriptRoot/Demo.csproj" $project -Encoding utf8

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
    $start.Environment['ARGUS_PROBE'] = ([int]$Probe.IsPresent).ToString()
    $demo = [Diagnostics.Process]::Start($start)
    $demo.WaitForExit()
    if ($demo.ExitCode) { throw "Demo exited with $($demo.ExitCode)" }
} finally { Pop-Location }
