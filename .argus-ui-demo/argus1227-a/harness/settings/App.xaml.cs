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
        public static SettingsStore Settings { get; } = new(Environment.GetEnvironmentVariable("ARGUS_SETTINGS_DIR") ?? throw new InvalidOperationException("Missing demo directory"));
        public static LogSettingsViewModel LogSettingsVM { get; } = new(Settings);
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
            Window.Close();
        }
    }
    public class Options
    {
        public string Level { get; set; } = "std";
        public string ExportFormat { get; set; } = "TXT";
    }
    public sealed partial class MainWindow : Window
    {
        private Grid RootGrid => (Grid)Content;
        private readonly Frame ContentFrame = new();
        public void StartTour() => App.Demo();
        public MainWindow()
        {
            Content = new Grid { Children = { ContentFrame } };
            AppWindow.Resize(new Windows.Graphics.SizeInt32(580,540));
            ((Grid)Content).SizeChanged += (_, _) => ApplyTextSize();
            ApplyTextSize();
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
