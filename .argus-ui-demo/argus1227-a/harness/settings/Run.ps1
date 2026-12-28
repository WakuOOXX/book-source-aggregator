$ErrorActionPreference = 'Stop'
$src = Resolve-Path "$PSScriptRoot/../../../../frontends/winui/src/NovelDownloader"
$env:ARGUS_SETTINGS_RUN = [Guid]::NewGuid().ToString('N')
$env:NUGET_PACKAGES = (Get-Content "$src/obj/project.assets.json" -Raw | ConvertFrom-Json -AsHashtable).packageFolders.Keys | Select-Object -First 1
$env:DOTNET_CLI_TELEMETRY_OPTOUT = "1"
Push-Location $PSScriptRoot
try {
    New-Item -ItemType Directory -Force -Path Themes,Views,Services,ViewModels,Converters | Out-Null
    Copy-Item "$src/app.manifest","$src/App.xaml" .
    Copy-Item "$src/Themes/Colors.xaml" Themes
    Copy-Item "$src/Views/ReadingRulesPage.xaml*","$src/Views/LogSettingsPage.xaml" Views
    Copy-Item "$src/Converters/*.cs" Converters -Exclude VerifyStateToBrushConverter.cs
    Copy-Item "$src/ViewModels/LogSettingsViewModel.cs","$src/ViewModels/ObservableObject.cs" ViewModels
    Copy-Item "$src/ViewModels/ProcessesViewModel.cs" ViewModels
    $option = Get-Content "$src/ViewModels/ReviewViewModel.cs" | Where-Object { $_.StartsWith('public sealed record OptionItem(') }
    "namespace NovelDownloader.ViewModels; $option" | Set-Content ViewModels/OptionItem.cs
    Copy-Item "$src/Services/Backend/BackendEvents.cs" Services
    Copy-Item "$src/Services/SettingsStore.cs" Services
    $settings = (Get-Content "$src/Views/LogSettingsPage.xaml.cs" -Raw) -replace '(?s)    private void OpenDataDirButton_Click.*$', @'
    private void OpenDataDirButton_Click(object sender, RoutedEventArgs e) => App.Demo();
    private void ChangeDataDirButton_Click(object sender, RoutedEventArgs e) => App.Demo();
    private void ClearCacheButton_Click(object sender, RoutedEventArgs e) => App.Demo();
    private void ClearDataButton_Click(object sender, RoutedEventArgs e) => App.Demo();
    private void OnDirMigrated(DataSetDirResult result) => App.Demo();
    private void OnClearFinished(string cmd, ClearResult result) => App.Demo();
}
'@
    $settings.Replace('new Windows.UI.ViewManagement.UISettings().AnimationsEnabled', 'App.MotionAllowed') | Set-Content Views/LogSettingsPage.xaml.cs
    $window = Get-Content "$src/MainWindow.xaml.cs" -Raw
    # Keep production bindings and event handlers, with only the task footer mounted.
    $xaml = Get-Content "$src/MainWindow.xaml" -Raw
    $header = $xaml.Substring(0, $xaml.IndexOf('            <NavigationView.MenuItems>')).Replace('ItemInvoked="NavPane_ItemInvoked"', 'Visibility="Collapsed"')
    $item = [regex]::Match($xaml,'(?s)<NavigationViewItem x:Name="TasksNavItem".*?</NavigationViewItem>').Value
    if (!$item) { throw "Missing TasksNavItem" }
    @"
$header
            <NavigationView.FooterMenuItems>
                $item
            </NavigationView.FooterMenuItems>
        </NavigationView>
        <Frame x:Name="ContentFrame"/>
    </Grid>
</Window>
"@ | Set-Content MainWindow.xaml
    $begin = $window.IndexOf('        if (App.ProcessesVM is { } tasks)')
    $subscribe = $window.Substring($begin,$window.IndexOf('        NavigateTo("search");') - $begin)
    $begin = $window.IndexOf('    private void OnTaskSummaryChanged')
    $handlers = $window.Substring($begin,$window.IndexOf('    private const string TextSizeKey') - $begin)
    @"
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
namespace NovelDownloader;
public sealed partial class MainWindow
{
    private void BindTaskSummary()
    {
$subscribe
    }
$handlers
}
"@ | Set-Content TaskBindings.cs
    $window.Substring($window.IndexOf('    private const string TextSizeKey'), $window.IndexOf('    private void TrySetMicaBackdrop') - $window.IndexOf('    private const string TextSizeKey')) | ForEach-Object {
        "using Microsoft.UI; using Microsoft.UI.Xaml; using Microsoft.UI.Xaml.Controls; using Microsoft.UI.Xaml.Media; namespace NovelDownloader; public sealed partial class MainWindow { $_ }" | Set-Content TextSize.cs
    }
    (Get-Content "$src/NovelDownloader.csproj" -Raw).Replace('<OutputType>WinExe','<OutputType>Exe').Replace('<AssemblyName>NovelDownloader','<AssemblyName>ArgusSettings') | Set-Content ArgusSettings.csproj
    $out = [IO.Path]::GetFullPath("$PSScriptRoot/../../output/settings")
    dotnet build ArgusSettings.csproj -c Debug -p:Platform=x64 -p:NuGetAudit=false --source $env:NUGET_PACKAGES -m:1 -v:q "-p:BaseOutputPath=$out/bin/" "-p:BaseIntermediateOutputPath=$out/obj/"
    if ($LASTEXITCODE -ne 0) { throw 'Demo build failed' }
    foreach ($phase in 'exercise','restart') {
        $env:ARGUS_SETTINGS_PHASE = $phase
        & "$out/bin/x64/Debug/net8.0-windows10.0.19041.0/win-x64/ArgusSettings.exe"
        if ($LASTEXITCODE -ne 0) { throw "Demo verification failed: $phase" }
    }
} finally {
    Pop-Location
}
