using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using NovelDownloader.Services;
using NovelDownloader.Services.Backend;
using NovelDownloader.ViewModels;
using NovelDownloader.Views;

namespace NovelDownloader
{
    public partial class App : Application
    {
        public static MainWindow Window { get; private set; } = null!;
        public static BackendClient? Backend => null;
        public static bool MotionAllowed { get; set; } = new Windows.UI.ViewManagement.UISettings().AnimationsEnabled;
        public static bool Restart => Environment.GetEnvironmentVariable("ARGUS_SETTINGS_PHASE") == "restart";
        public static SettingsStore Settings { get; } = CreateStore();
        private static SettingsStore CreateStore()
        {
            var root = new DirectoryInfo(AppContext.BaseDirectory);
            while (root.Name!="argus1227-a")
                root = root.Parent ?? throw new InvalidOperationException("Missing demo session");
            if (root.Parent?.Name!=".argus-ui-demo" || !Guid.TryParseExact(Environment.GetEnvironmentVariable("ARGUS_SETTINGS_RUN"),"N",out var run))
                throw new InvalidOperationException("Missing demo identity");
            var path = Path.Combine(root.FullName, "data", "settings", run.ToString("N"));
            if (File.Exists(Path.Combine(path, "settings.json"))!=Restart)
                throw new InvalidOperationException("Unexpected settings state");
            Console.WriteLine($"Settings run {run:N} pid={Environment.ProcessId} restart={Restart}");
            return new SettingsStore(path);
        }
        public static LogSettingsViewModel LogSettingsVM { get; } = new(Settings);
        public static ProcessesViewModel ProcessesVM { get; } = new();
        public static Options LogVM { get; } = new();
        public static Options MainVM { get; } = new();
        public static void ApplyTheme(ElementTheme theme) => ((Grid)Window.Content).RequestedTheme = theme;
        public static void Demo() => Console.WriteLine("仅演示，操作已阻止");
        public App()
        {
            UnhandledException += (_, e) => { Console.WriteLine(e.Exception); Environment.Exit(3); };
            InitializeComponent();
        }
        protected override async void OnLaunched(LaunchActivatedEventArgs args)
        {
            try
            {
                Window = new MainWindow();
                Window.Activate();
                await Window.Exercise();
            }
            catch(Exception e)
            {
                Console.WriteLine(e);
                Environment.ExitCode = 2;
            }
            Window?.Close();
        }
    }
    public class Options
    {
        public string Level { get; set; } = "std";
        public string ExportFormat { get; set; } = "TXT";
    }
    public sealed partial class MainWindow : Window
    {
        public void StartTour() => App.Demo();
        public MainWindow()
        {
            InitializeComponent();
            BindTaskSummary();
            AppWindow.Resize(new Windows.Graphics.SizeInt32(580,540));
            ContentFrame.Loaded += Loaded;
        }
        private void Loaded(object sender, RoutedEventArgs args)
        {
            ContentFrame.Loaded -= Loaded;
            RootGrid.SizeChanged += (_, _) => FitPageToViewport(RootGrid);
            if (TextSizeIndex != 0) ApplyTextSize();
            RootGrid.RequestedTheme = App.Settings.Theme switch
            {
                ThemeMode.Light => ElementTheme.Light,
                ThemeMode.Dark => ElementTheme.Dark,
                _ => ElementTheme.Default,
            };
            RootGrid.ActualThemeChanged += (_, _) => ApplyAccent();
            if (AccentIndex != 0) ApplyAccent();
        }
    }
}
namespace NovelDownloader.Services
{
    public static class UiGuard
    {
        public static Task Run(string title, Func<Task> command)
        {
            if (title == "管理分类") return command();
            App.Demo();
            return Task.CompletedTask;
        }
    }
}
namespace NovelDownloader.Services.Backend
{
    public class BackendClient
    {
        public bool IsRunning => false;
        public event Action<string> LineReceived { add {} remove {} }
        public Task SendAsync(string line) => throw new InvalidOperationException("仅演示");
    }
}
