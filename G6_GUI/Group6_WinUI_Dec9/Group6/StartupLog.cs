using System.IO;
namespace Group6;
internal static class StartupLog
{
    internal static readonly string FilePath = Path.Combine(Path.GetTempPath(), "Group6_startup.log");
    internal static void Write(string message)
    {
        try { File.AppendAllText(FilePath, DateTimeOffset.Now.ToString("O") + " " + message + Environment.NewLine); }
        catch { /* Logging must not cause another startup failure. */ }
    }
}
