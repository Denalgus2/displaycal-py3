using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class SetupForm : Form
{
    private const string RepoZipUrl = "https://github.com/Denalgus2/displaycal-py3/archive/refs/heads/develop.zip";
    private const string RepoGitUrl = "https://github.com/Denalgus2/displaycal-py3.git";

    private readonly string _exeDir;
    private readonly string _installRoot;
    private readonly bool _isLocalRepo;
    private readonly CheckBox _desktopShortcutCb;
    private readonly CheckBox _startMenuShortcutCb;
    private readonly CheckBox _installDriverCb;
    private readonly ProgressBar _progressBar;
    private readonly TextBox _logBox;
    private readonly Button _installBtn;
    private readonly Button _launchBtn;
    private readonly Label _statusLabel;

    public SetupForm()
    {
        _exeDir = AppDomain.CurrentDomain.BaseDirectory;
        _isLocalRepo = File.Exists(Path.Combine(_exeDir, "windows", "setup.ps1"));
        _installRoot = _isLocalRepo
            ? _exeDir
            : Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "DisplayCAL-ColorMunki"
            );

        Text = "DisplayCAL + ColorMunki Smile Setup";
        ClientSize = new Size(640, 445);
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;

        try
        {
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        }
        catch { }

        var header = new Label
        {
            Text = "DisplayCAL-py3 & ArgyllCMS 3.5.0 Setup",
            Font = new Font(Font.FontFamily, 12f, FontStyle.Bold),
            Location = new Point(16, 14),
            AutoSize = true
        };

        var pathLabel = new Label
        {
            Text = "Install location: " + _installRoot,
            Location = new Point(16, 42),
            Size = new Size(608, 20)
        };

        _desktopShortcutCb = new CheckBox
        {
            Text = "Create Desktop shortcut (DisplayCAL)",
            Checked = true,
            Location = new Point(18, 68),
            AutoSize = true
        };

        _startMenuShortcutCb = new CheckBox
        {
            Text = "Create Start Menu shortcuts (DisplayCAL + ColorMunki Smile Driver)",
            Checked = true,
            Location = new Point(18, 92),
            AutoSize = true
        };

        _installDriverCb = new CheckBox
        {
            Text = "Open ColorMunki Smile USB driver manager after setup (requires Admin)",
            Checked = false,
            Location = new Point(18, 116),
            AutoSize = true
        };

        _statusLabel = new Label
        {
            Text = _isLocalRepo
                ? "Click Install / Repair to configure Python environment, ArgyllCMS 3.5.0, and shortcuts."
                : "Standalone installer: will download DisplayCAL-py3 + ArgyllCMS 3.5.0 and create shortcuts.",
            Location = new Point(16, 146),
            Size = new Size(608, 20)
        };

        _progressBar = new ProgressBar
        {
            Location = new Point(16, 170),
            Size = new Size(608, 18),
            Style = ProgressBarStyle.Blocks
        };

        _logBox = new TextBox
        {
            Location = new Point(16, 196),
            Size = new Size(608, 188),
            Multiline = true,
            ReadOnly = true,
            ScrollBars = ScrollBars.Vertical,
            Font = new Font("Consolas", 8.5f)
        };

        _installBtn = new Button
        {
            Text = "Install / Repair",
            Location = new Point(16, 396),
            Size = new Size(160, 34)
        };
        _installBtn.Click += async (s, e) => await RunSetupAsync();

        _launchBtn = new Button
        {
            Text = "Launch DisplayCAL",
            Location = new Point(464, 396),
            Size = new Size(160, 34),
            Enabled = File.Exists(Path.Combine(_installRoot, ".venv", "Scripts", "pythonw.exe"))
        };
        _launchBtn.Click += (s, e) => LaunchDisplayCal();

        Controls.AddRange(new Control[]
        {
            header, pathLabel, _desktopShortcutCb, _startMenuShortcutCb,
            _installDriverCb, _statusLabel, _progressBar, _logBox,
            _installBtn, _launchBtn
        });
    }

    private void AppendLog(string line)
    {
        if (InvokeRequired)
        {
            BeginInvoke(new Action<string>(AppendLog), line);
            return;
        }
        _logBox.AppendText(line + Environment.NewLine);
    }

    private async Task RunSetupAsync()
    {
        _installBtn.Enabled = false;
        _launchBtn.Enabled = false;
        _logBox.Clear();
        _statusLabel.Text = "Running setup...";
        _progressBar.Style = ProgressBarStyle.Marquee;

        int exitCode = await Task.Run(() =>
        {
            if (!_isLocalRepo)
            {
                int fetchRc = EnsureRepoInInstallRoot();
                if (fetchRc != 0)
                {
                    return fetchRc;
                }
            }

            string script = Path.Combine(_installRoot, "windows", "setup.ps1");
            if (!File.Exists(script))
            {
                AppendLog("Error: windows\\setup.ps1 not found in " + _installRoot);
                return 1;
            }

            return RunProcess(
                "powershell.exe",
                "-NoProfile -ExecutionPolicy Bypass -File \"" + script + "\" -BuildExes",
                _installRoot
            );
        });

        _progressBar.Style = ProgressBarStyle.Blocks;
        _progressBar.Value = exitCode == 0 ? 100 : 0;

        if (exitCode != 0)
        {
            _statusLabel.Text = "Setup failed (exit code " + exitCode + "). See log above.";
            _installBtn.Enabled = true;
            return;
        }

        try
        {
            CreateShortcuts();
        }
        catch (Exception ex)
        {
            AppendLog("Warning: Shortcut creation failed: " + ex.Message);
        }

        if (_installDriverCb.Checked)
        {
            string driverExe = Path.Combine(_installRoot, "ColorMunki-Smile-Driver.exe");
            if (File.Exists(driverExe))
            {
                AppendLog("Launching ColorMunki-Smile-Driver.exe...");
                Process.Start(new ProcessStartInfo
                {
                    FileName = driverExe,
                    WorkingDirectory = _installRoot,
                    UseShellExecute = true
                });
            }
        }

        _statusLabel.Text = "Setup completed successfully!";
        _installBtn.Enabled = true;
        _launchBtn.Enabled = true;
    }

    private int EnsureRepoInInstallRoot()
    {
        Directory.CreateDirectory(_installRoot);
        string setupScript = Path.Combine(_installRoot, "windows", "setup.ps1");
        if (File.Exists(setupScript))
        {
            AppendLog("Existing installation found at " + _installRoot);
            return 0;
        }

        AppendLog("Downloading Denalgus2/displaycal-py3 into " + _installRoot + " ...");
        string psCmd =
            "$ErrorActionPreference='Stop'; " +
            "if (Get-Command git -ErrorAction SilentlyContinue) { " +
            "  git clone --depth 1 -b develop '" + RepoGitUrl + "' '" + _installRoot + "'; " +
            "} else { " +
            "  $zip = Join-Path $env:TEMP 'displaycal-py3-develop.zip'; " +
            "  $tmp = Join-Path $env:TEMP 'displaycal-py3-extract'; " +
            "  if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }; " +
            "  curl.exe -fSL '" + RepoZipUrl + "' -o $zip; " +
            "  tar.exe -xf $zip -C $env:TEMP; " +
            "  $src = Join-Path $env:TEMP 'displaycal-py3-develop'; " +
            "  Copy-Item -Path (Join-Path $src '*') -Destination '" + _installRoot + "' -Recurse -Force; " +
            "  Remove-Item $zip -Force; Remove-Item -Recurse -Force $src; " +
            "}";
        return RunProcess(
            "powershell.exe",
            "-NoProfile -ExecutionPolicy Bypass -Command \"" + psCmd.Replace("\"", "\\\"") + "\"",
            _exeDir
        );
    }

    private int RunProcess(string fileName, string arguments, string workingDir)
    {
        var psi = new ProcessStartInfo
        {
            FileName = fileName,
            Arguments = arguments,
            WorkingDirectory = workingDir,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true
        };

        using (Process proc = new Process { StartInfo = psi })
        {
            proc.OutputDataReceived += (s, e) => { if (e.Data != null) AppendLog(e.Data); };
            proc.ErrorDataReceived += (s, e) => { if (e.Data != null) AppendLog("[stderr] " + e.Data); };
            proc.Start();
            proc.BeginOutputReadLine();
            proc.BeginErrorReadLine();
            proc.WaitForExit();
            return proc.ExitCode;
        }
    }

    private void CreateShortcuts()
    {
        string displayCalExe = Path.Combine(_installRoot, "DisplayCAL.exe");
        string driverExe = Path.Combine(_installRoot, "ColorMunki-Smile-Driver.exe");
        string iconPath = Path.Combine(
            _installRoot, "DisplayCAL", "theme", "icons", "DisplayCAL.ico"
        );
        if (!File.Exists(iconPath))
        {
            iconPath = displayCalExe;
        }

        if (_desktopShortcutCb.Checked && File.Exists(displayCalExe))
        {
            string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            WriteShortcut(
                Path.Combine(desktop, "DisplayCAL.lnk"),
                displayCalExe,
                _installRoot,
                iconPath,
                "DisplayCAL Display Calibration"
            );
            AppendLog("Created Desktop shortcut: DisplayCAL.lnk");
        }

        if (_startMenuShortcutCb.Checked)
        {
            string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
            string menuDir = Path.Combine(programs, "DisplayCAL");
            Directory.CreateDirectory(menuDir);
            if (File.Exists(displayCalExe))
            {
                WriteShortcut(
                    Path.Combine(menuDir, "DisplayCAL.lnk"),
                    displayCalExe,
                    _installRoot,
                    iconPath,
                    "DisplayCAL Display Calibration"
                );
            }
            if (File.Exists(driverExe))
            {
                WriteShortcut(
                    Path.Combine(menuDir, "ColorMunki Smile Driver.lnk"),
                    driverExe,
                    _installRoot,
                    iconPath,
                    "Install or check ArgyllCMS ColorMunki Smile USB driver"
                );
            }
            AppendLog("Created Start Menu shortcuts in " + menuDir);
        }
    }

    private static void WriteShortcut(
        string linkPath, string targetPath, string workingDir, string iconPath, string description
    )
    {
        Type shellType = Type.GetTypeFromProgID("WScript.Shell");
        object shell = Activator.CreateInstance(shellType);
        object shortcut = shellType.InvokeMember(
            "CreateShortcut",
            BindingFlags.InvokeMethod,
            null,
            shell,
            new object[] { linkPath }
        );
        Type scType = shortcut.GetType();
        scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, shortcut, new object[] { targetPath });
        scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, shortcut, new object[] { workingDir });
        scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, shortcut, new object[] { iconPath });
        scType.InvokeMember("Description", BindingFlags.SetProperty, null, shortcut, new object[] { description });
        scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, shortcut, null);
    }

    private void LaunchDisplayCal()
    {
        string displayCalExe = Path.Combine(_installRoot, "DisplayCAL.exe");
        if (File.Exists(displayCalExe))
        {
            Process.Start(new ProcessStartInfo
            {
                FileName = displayCalExe,
                WorkingDirectory = _installRoot,
                UseShellExecute = true
            });
            Close();
        }
    }
}

internal static class DisplayCALSetup
{
    [STAThread]
    private static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new SetupForm());
    }
}
