// Cozmo Companion setup launcher (Windows).
// Double-click CozmoCompanionSetup.exe next to install.py: it confirms with
// the user, makes sure Python 3.10+ exists (installing it via winget if
// needed), then runs install.py which does the full installation.
// Build: installer\build-exe.ps1  (or csc directly, see installer/README.md)
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class Program
{
    private static bool TryRun(string file, string arguments)
    {
        try
        {
            var psi = new ProcessStartInfo(file, arguments)
            {
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true,
            };
            using (var p = Process.Start(psi))
            {
                p.StandardOutput.ReadToEnd();
                p.StandardError.ReadToEnd();
                p.WaitForExit(15000);
                return p.ExitCode == 0;
            }
        }
        catch
        {
            return false;
        }
    }

    private static string FindPython(out string prefixArgs)
    {
        prefixArgs = "";
        var candidates = new[]
        {
            new Tuple<string, string>("py", "-3.12"),
            new Tuple<string, string>("py", "-3.11"),
            new Tuple<string, string>("py", "-3.10"),
            new Tuple<string, string>("py", ""),
            new Tuple<string, string>("python", ""),
        };
        foreach (var cand in candidates)
        {
            if (TryRun(cand.Item1, (cand.Item2 + " --version").Trim()))
            {
                prefixArgs = cand.Item2;
                return cand.Item1;
            }
        }
        return null;
    }

    [STAThread]
    private static int Main(string[] args)
    {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string installPy = Path.Combine(dir, "install.py");
        bool dryRun = Array.Exists(args, a => a == "--dry-run");

        if (!File.Exists(installPy))
        {
            MessageBox.Show(
                "No encontré install.py junto a este instalador.\n\n" +
                "Descarga el paquete completo de Cozmo Companion (ZIP de GitHub) y ejecuta el instalador desde esa carpeta.",
                "Cozmo Companion — Instalador", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }

        if (!dryRun)
        {
            var confirm = MessageBox.Show(
                "Esto instalará Cozmo Companion en este PC:\n\n" +
                "• Entorno virtual (.venv) y dependencias (requirements.txt)\n" +
                "• Animaciones de Cozmo (varios cientos de MB)\n" +
                "• Modelo de voz Vosk (~40 MB)\n" +
                "• Ollama + modelo de IA phi3 (~2.2 GB)\n\n" +
                "Necesita internet y unos minutos. ¿Continuar?",
                "Cozmo Companion — Instalador", MessageBoxButtons.YesNo, MessageBoxIcon.Information);
            if (confirm != DialogResult.Yes) return 0;
        }

        Console.WriteLine("🤖 Instalador de Cozmo Companion");
        string prefixArgs;
        string exe = FindPython(out prefixArgs);
        if (exe == null)
        {
            Console.WriteLine("Python 3.10+ no encontrado; intentando con winget…");
            TryRun("winget", "install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements");
            exe = FindPython(out prefixArgs);
        }
        if (exe == null)
        {
            MessageBox.Show(
                "No se encontró Python 3.10+.\n\nInstálalo desde https://www.python.org/downloads/ marcando «Add python.exe to PATH» y vuelve a ejecutar el instalador.",
                "Cozmo Companion — Instalador", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }

        string forwarded = string.Join(" ", args);
        var start = new ProcessStartInfo(exe, (prefixArgs + " install.py --yes --lang es " + forwarded).Trim())
        {
            WorkingDirectory = dir,
            UseShellExecute = false,
        };
        Console.WriteLine("Ejecutando: " + start.FileName + " " + start.Arguments);
        using (var proc = Process.Start(start))
        {
            proc.WaitForExit();
            return proc.ExitCode;
        }
    }
}
