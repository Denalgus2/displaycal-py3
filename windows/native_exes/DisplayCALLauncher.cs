using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Windows.Forms;

internal static class DisplayCALLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string pythonw = Path.Combine(root, ".venv", "Scripts", "pythonw.exe");
        if (!File.Exists(pythonw))
        {
            string setupExe = Path.Combine(root, "DisplayCAL-Setup.exe");
            DialogResult choice = MessageBox.Show(
                "DisplayCAL is not set up yet (.venv not found).\n\nWould you like to run DisplayCAL-Setup.exe now?",
                "DisplayCAL",
                MessageBoxButtons.YesNo,
                MessageBoxIcon.Information
            );
            if (choice == DialogResult.Yes && File.Exists(setupExe))
            {
                Process.Start(new ProcessStartInfo
                {
                    FileName = setupExe,
                    WorkingDirectory = root,
                    UseShellExecute = true
                });
            }
            return 1;
        }

        string argyllBin = FindArgyllBin(root);
        bool hasUiFlag = args != null && args.Any(
            a => string.Equals(a, "--qt", StringComparison.OrdinalIgnoreCase)
              || string.Equals(a, "--wx", StringComparison.OrdinalIgnoreCase)
        );
        bool hasUiEnv = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("DISPLAYCAL_UI"));
        string argLine = "-m DisplayCAL";
        if (!hasUiFlag && !hasUiEnv)
        {
            argLine += " --qt";
        }
        if (args != null && args.Length > 0)
        {
            argLine += " " + string.Join(" ", args.Select(QuoteArg).ToArray());
        }

        var psi = new ProcessStartInfo
        {
            FileName = pythonw,
            Arguments = argLine,
            WorkingDirectory = root,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        if (!string.IsNullOrEmpty(argyllBin))
        {
            psi.EnvironmentVariables["ARGYLL_DIR"] = argyllBin;
        }

        try
        {
            Process.Start(psi);
            return 0;
        }
        catch (Exception ex)
        {
            MessageBox.Show(
                "Failed to launch DisplayCAL:\n\n" + ex.Message,
                "DisplayCAL",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return 1;
        }
    }

    private static string FindArgyllBin(string root)
    {
        string argyllRoot = Path.Combine(root, "argyllcms");
        if (!Directory.Exists(argyllRoot))
        {
            return null;
        }
        var dirs = Directory.GetDirectories(argyllRoot, "Argyll*")
            .OrderByDescending(d => d, StringComparer.OrdinalIgnoreCase);
        foreach (string dir in dirs)
        {
            string bin = Path.Combine(dir, "bin");
            if (File.Exists(Path.Combine(bin, "dispcal.exe")))
            {
                return bin;
            }
        }
        return null;
    }

    private static string QuoteArg(string arg)
    {
        if (string.IsNullOrEmpty(arg))
        {
            return "\"\"";
        }
        if (arg.IndexOfAny(new[] { ' ', '\t', '"' }) >= 0)
        {
            return "\"" + arg.Replace("\"", "\\\"") + "\"";
        }
        return arg;
    }
}
