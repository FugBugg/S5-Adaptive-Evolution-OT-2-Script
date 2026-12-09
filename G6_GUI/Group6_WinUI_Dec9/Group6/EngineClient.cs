using System.Diagnostics;
using System.Text.Json.Nodes;
using System.Text;
namespace Group6;
internal static class EngineClient
{
    public static async Task<JsonObject> Call(JsonObject request)
    {
        var dir = Path.Combine(AppContext.BaseDirectory, "Engine");
        var psi = new ProcessStartInfo { FileName = "py.exe", WorkingDirectory = dir,
            UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true,
            StandardInputEncoding = new UTF8Encoding(false), StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8 };
        psi.Environment["PYTHONUTF8"] = "1";
        psi.ArgumentList.Add("-3"); psi.ArgumentList.Add(Path.Combine(dir,"engine.py"));
        using var p = Process.Start(psi) ?? throw new InvalidOperationException("Could not start the calculation engine.");
        var stdout = p.StandardOutput.ReadToEndAsync(); var stderr = p.StandardError.ReadToEndAsync();
        await p.StandardInput.WriteAsync(request.ToJsonString()); p.StandardInput.Close();
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(45));
        try { await p.WaitForExitAsync(timeout.Token); } catch (OperationCanceledException) { p.Kill(true); throw new InvalidOperationException("Calculation engine timed out."); }
        string text = await stdout; string errors = await stderr;
        if (p.ExitCode != 0) throw new InvalidOperationException("Calculation engine failed: " + errors);
        var response = JsonNode.Parse(text)?.AsObject() ?? throw new InvalidOperationException("Invalid engine response.");
        if (response["ok"]?.GetValue<bool>() != true) throw new InvalidOperationException(response["error"]?.GetValue<string>() ?? "Engine error");
        return response["data"]!.AsObject();
    }
}
