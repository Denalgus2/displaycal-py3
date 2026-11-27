using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

internal sealed class SmileDriverForm : Form
{
    private readonly string _root;
    private readonly TextBox _logBox;
    private readonly Button _installBtn;
    private readonly Button _uninstallBtn;
    private readonly Button _testBtn;
    private readonly Button _refreshBtn;
    private readonly Label _statusLabel;

    public SmileDriverForm()
    {
        _root = AppDomain.CurrentDomain.BaseDirectory;
        Text = "ColorMunki Smile USB Driver Manager";
        ClientSize = new Size(640, 380);
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;

        try
        {
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        }
        catch { }

        var title = new Label
        {
            Text = "X-Rite ColorMunki Smile (USB\\VID_0765&PID_6003)",
            Font = new Font(Font.FontFamily, 11f, FontStyle.Bold),
            Location = new Point(16, 14),
            AutoSize = true
        };

        _statusLabel = new Label
        {
            Text = "Checking device status...",
            Location = new Point(16, 42),
            Size = new Size(608, 22)
        };

        _logBox = new TextBox
        {
            Location = new Point(16, 72),
            Size = new Size(608, 244),
            Multiline = true,
            ReadOnly = true,
            ScrollBars = ScrollBars.Vertical,
            Font = new Font("Consolas", 9f)
        };

        _installBtn = new Button
        {
            Text = "Install Driver (Admin)",
            Location = new Point(16, 330),
            Size = new Size(155, 34)
        };
        _installBtn.Click += async (s, e) => await RunDriverActionAsync(false);

        _uninstallBtn = new Button
        {
            Text = "Uninstall (Admin)",
            Location = new Point(180, 330),
            Size = new Size(135, 34)
        };
        _uninstallBtn.Click += async (s, e) => await RunDriverActionAsync(true);

        _testBtn = new Button
        {
            Text = "Test Meter (Argyll)",
            Location = new Point(324, 330),
            Size = new Size(160, 34)
        };
        _testBtn.Click += async (s, e) => await TestMeterWithArgyllAsync();

        _refreshBtn = new Button
        {
            Text = "Refresh",
            Location = new Point(494, 330),
            Size = new Size(130, 34)
        };
        _refreshBtn.Click += async (s, e) => await RefreshStatusAsync();

        Controls.AddRange(new Control[]
        {
            title, _statusLabel, _logBox, _installBtn, _uninstallBtn, _testBtn, _refreshBtn
        });

        Shown += async (s, e) => await RefreshStatusAsync();
    }

    private string FindArgyllSubdir(string subdir, string probeFile)
    {
        string argyllRoot = Path.Combine(_root, "argyllcms");
        if (!Directory.Exists(argyllRoot))
        {
            return null;
        }
        foreach (string dir in Directory.GetDirectories(argyllRoot, "Argyll*")
            .OrderByDescending(d => d, StringComparer.OrdinalIgnoreCase))
        {
            string target = Path.Combine(dir, subdir);
            if (File.Exists(Path.Combine(target, probeFile)))
            {
                return target;
            }
        }
        return null;
    }

    private static bool? IsHvciEnabled()
    {
        try
        {
            using (RegistryKey key = Registry.LocalMachine.OpenSubKey(
                @"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity"
            ))
            {
                if (key == null)
                {
                    return null;
                }
                object val = key.GetValue("Enabled");
                if (val == null)
                {
                    return null;
                }
                return Convert.ToInt32(val) != 0;
            }
        }
        catch
        {
            return null;
        }
    }

    private void SetBusy(bool busy)
    {
        _installBtn.Enabled = !busy;
        _uninstallBtn.Enabled = !busy;
        _testBtn.Enabled = !busy;
        _refreshBtn.Enabled = !busy;
        UseWaitCursor = busy;
    }

    private async Task RefreshStatusAsync()
    {
        SetBusy(true);
        _statusLabel.Text = "Checking ColorMunki Smile USB status...";
        _logBox.Clear();
        try
        {
            string script = Path.Combine(_root, "windows", "install-colormunki-smile-driver.ps1");
            if (!File.Exists(script))
            {
                _logBox.Text = "Missing script: " + script;
                _statusLabel.Text = "Setup files incomplete.";
                return;
            }
            string output = await Task.Run(() => RunCaptured(
                "powershell.exe",
                "-NoProfile -ExecutionPolicy Bypass -File \"" + script + "\" -CheckOnly",
                _root
            ));
            bool? hvci = IsHvciEnabled();
            if (hvci == true)
            {
                output += Environment.NewLine +
                    "Note: Windows Memory Integrity (HVCI) is ENABLED. If libusb0 fails to load, " +
                    "temporarily disable Memory Integrity in Windows Security -> Device security -> Core isolation.";
            }
            _logBox.Text = output.Trim();
            if (output.IndexOf("OK (libusb0)", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                _statusLabel.Text = "ColorMunki Smile is connected and bound to libusb0 (click Test Meter to verify).";
            }
            else if (output.IndexOf("Needs ArgyllCMS", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                _statusLabel.Text = "ColorMunki Smile detected — click Install Driver.";
            }
            else
            {
                _statusLabel.Text = "Connect your ColorMunki Smile or install the driver in advance.";
            }
        }
        finally
        {
            SetBusy(false);
        }
    }

    private async Task TestMeterWithArgyllAsync()
    {
        string binDir = FindArgyllSubdir("bin", "dispcal.exe");
        if (string.IsNullOrEmpty(binDir))
        {
            MessageBox.Show(
                "ArgyllCMS dispcal.exe not found. Run DisplayCAL-Setup.exe first.",
                Text,
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return;
        }

        string dispcal = Path.Combine(binDir, "dispcal.exe");
        SetBusy(true);
        _statusLabel.Text = "Querying ArgyllCMS (dispcal -?) for connected instruments...";
        try
        {
            string output = await Task.Run(() => RunCaptured(dispcal, "-?", binDir));
            _logBox.AppendText(
                Environment.NewLine + Environment.NewLine +
                "--- ArgyllCMS dispcal -? probe ---" + Environment.NewLine
            );
            var portLines = output
                .Split(new[] { "\r\n", "\n" }, StringSplitOptions.RemoveEmptyEntries)
                .Where(l =>
                    l.IndexOf("ColorMunki", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    l.IndexOf("Smile", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    l.IndexOf("usb:", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    l.IndexOf("Version ", StringComparison.OrdinalIgnoreCase) >= 0
                )
                .ToArray();

            foreach (string line in portLines)
            {
                _logBox.AppendText(line.Trim() + Environment.NewLine);
            }

            bool foundSmile = output.IndexOf("ColorMunki Smile", StringComparison.OrdinalIgnoreCase) >= 0;
            if (foundSmile)
            {
                _statusLabel.Text = "SUCCESS: ArgyllCMS detected ColorMunki Smile!";
                MessageBox.Show(
                    "ArgyllCMS detected your ColorMunki Smile end-to-end!\n\nYou are ready to launch DisplayCAL.exe.",
                    Text,
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Information
                );
            }
            else
            {
                _statusLabel.Text = "ArgyllCMS did not detect a ColorMunki Smile.";
                _logBox.AppendText("No ColorMunki Smile enumerated by ArgyllCMS." + Environment.NewLine);
                MessageBox.Show(
                    "ArgyllCMS did not detect a ColorMunki Smile.\n\n" +
                    "Check that the meter is plugged in (prefer a USB 2.0 port), " +
                    "click 'Install Driver (Admin)', then unplug and re-plug the meter.",
                    Text,
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning
                );
            }
        }
        finally
        {
            SetBusy(false);
        }
    }

    private async Task RunDriverActionAsync(bool uninstall)
    {
        string usbDir = FindArgyllSubdir("usb", "ArgyllCMS.inf");
        if (string.IsNullOrEmpty(usbDir))
        {
            MessageBox.Show(
                "ArgyllCMS USB driver folder was not found. Run DisplayCAL-Setup.exe first.",
                Text,
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return;
        }

        string exeName = uninstall ? "ArgyllCMS_uninstall_USB.exe" : "ArgyllCMS_install_USB.exe";
        string exePath = Path.Combine(usbDir, exeName);
        string infPath = Path.Combine(usbDir, "ArgyllCMS.inf");
        string args = uninstall ? "-v 2" : "--noprompt --verbose";

        if (!File.Exists(exePath))
        {
            MessageBox.Show(
                "Missing executable: " + exePath,
                Text,
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return;
        }

        SetBusy(true);
        _statusLabel.Text = uninstall ? "Uninstalling driver..." : "Installing ArgyllCMS libusb0 driver...";
        try
        {
            int exitCode = await Task.Run(() => RunElevated(exePath, args, usbDir));
            if (!uninstall && exitCode != 0 && File.Exists(infPath))
            {
                _logBox.AppendText(
                    Environment.NewLine + "Installer exited with code " + exitCode +
                    ". Trying pnputil /add-driver fallback..." + Environment.NewLine
                );
                exitCode = await Task.Run(() => RunElevated(
                    "pnputil.exe",
                    "/add-driver \"" + infPath + "\" /install",
                    usbDir
                ));
            }

            if (exitCode == 0 || exitCode == 3010)
            {
                MessageBox.Show(
                    uninstall
                        ? "ArgyllCMS USB driver uninstalled."
                        : "ArgyllCMS libusb0 driver installed successfully.\n\nUnplug and re-plug your ColorMunki Smile, then click 'Test Meter (Argyll)'.",
                    Text,
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Information
                );
            }
            else if (exitCode == -1223)
            {
                _statusLabel.Text = "Elevation cancelled by user.";
            }
            else
            {
                string hvciHint = IsHvciEnabled() == true
                    ? "\n\nWindows Memory Integrity (HVCI) is currently enabled and may block libusb0.sys."
                    : "";
                MessageBox.Show(
                    "Driver operation failed (exit code " + exitCode + ")." + hvciHint + "\n\n" +
                    "If Windows blocked an unsigned catalog, reboot into Advanced Startup -> Startup Settings -> Disable Driver Signature Enforcement (F7) and try again.",
                    Text,
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning
                );
            }
        }
        finally
        {
            SetBusy(false);
        }

        await RefreshStatusAsync();
    }

    private static int RunElevated(string fileName, string arguments, string workingDir)
    {
        try
        {
            var psi = new ProcessStartInfo
            {
                FileName = fileName,
                Arguments = arguments,
                WorkingDirectory = workingDir,
                UseShellExecute = true,
                Verb = "runas"
            };
            using (Process proc = Process.Start(psi))
            {
                proc.WaitForExit();
                return proc.ExitCode;
            }
        }
        catch (System.ComponentModel.Win32Exception ex)
        {
            if (ex.NativeErrorCode == 1223)
            {
                return -1223;
            }
            return ex.NativeErrorCode != 0 ? ex.NativeErrorCode : 1;
        }
    }

    private static string RunCaptured(string fileName, string arguments, string workingDir)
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
        using (Process proc = Process.Start(psi))
        {
            Task<string> stdoutTask = proc.StandardOutput.ReadToEndAsync();
            Task<string> stderrTask = proc.StandardError.ReadToEndAsync();
            proc.WaitForExit();
            string stdout = stdoutTask.GetAwaiter().GetResult();
            string stderr = stderrTask.GetAwaiter().GetResult();
            return stdout + (string.IsNullOrWhiteSpace(stderr) ? "" : Environment.NewLine + stderr);
        }
    }
}

internal static class SmileDriverTool
{
    [STAThread]
    private static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new SmileDriverForm());
    }
}
