using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
namespace Group6;
public partial class App : Application
{
    private Window? _window;
    public App()
    {
        StartupLog.Write("App constructor entered");
        UnhandledException += (_, e) => StartupLog.Write("XAML unhandled: " + e.Message + "\n" + e.Exception);
        AppDomain.CurrentDomain.UnhandledException += (_, e) => StartupLog.Write("CLR unhandled: " + e.ExceptionObject);
        try { InitializeComponent(); StartupLog.Write("App resources initialized"); }
        catch (Exception e) { StartupLog.Write("App resources failed: " + e); throw; }
    }
    protected override void OnLaunched(LaunchActivatedEventArgs args)
    {
        StartupLog.Write("OnLaunched entered");
        try
        {
            if (Environment.GetEnvironmentVariable("GROUP6_SMOKE") == "1")
            {
                _window = new Window { Title = "Group 6 - WinUI startup test", Content = new TextBlock { Text = "WinUI startup test passed. Close this window and launch Group 6 normally.", TextWrapping = TextWrapping.Wrap, Margin = new Thickness(24) } };
            }
            else _window = new MainWindow();
            StartupLog.Write("Window constructed");
            _window.Activate();
            StartupLog.Write("Window.Activate returned");
        }
        catch (Exception e) { StartupLog.Write("OnLaunched failed: " + e); throw; }
    }
}
