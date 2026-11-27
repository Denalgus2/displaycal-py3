param(
    [switch]$Uninstall,
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir

$UsbDir = Get-ChildItem -Path (Join-Path $RepoRoot "argyllcms") -Directory -Filter "Argyll*" -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending |
    ForEach-Object { Join-Path $_.FullName "usb" } |
    Where-Object { Test-Path (Join-Path $_ "ArgyllCMS.inf") } |
    Select-Object -First 1

if (-not $UsbDir) {
    Write-Error "ArgyllCMS usb driver directory not found under $RepoRoot\argyllcms. Run .\windows\setup.ps1 first."
    exit 1
}

$InfPath = Join-Path $UsbDir "ArgyllCMS.inf"
$InstallerExe = Join-Path $UsbDir "ArgyllCMS_install_USB.exe"
$UninstallerExe = Join-Path $UsbDir "ArgyllCMS_uninstall_USB.exe"

if (-not (Select-String -Path $InfPath -Pattern "VID_0765&PID_6003" -Quiet)) {
    Write-Error "ArgyllCMS.inf at $InfPath does not contain ColorMunki Smile (USB\VID_0765&PID_6003)."
    exit 1
}

Write-Host "ArgyllCMS USB driver folder: $UsbDir"

$devices = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -match "VID_0765&PID_6003" })
if ($devices.Count -eq 0) {
    Write-Host "ColorMunki Smile (USB\VID_0765&PID_6003): Not currently connected." -ForegroundColor Yellow
} else {
    foreach ($dev in $devices) {
        $svcProp = Get-PnpDeviceProperty -InstanceId $dev.InstanceId -KeyName "DEVPKEY_Device_Service" -ErrorAction SilentlyContinue
        $service = if ($svcProp -and $svcProp.Data) { [string]$svcProp.Data } else { "<none>" }
        $stateMsg = if ($service -ieq "libusb0") { "OK (libusb0)" } else { "Needs ArgyllCMS libusb0 driver (current service: $service)" }
        $color = if ($service -ieq "libusb0") { "Green" } else { "Yellow" }
        Write-Host ("ColorMunki Smile: {0} | Status={1} | {2}" -f $dev.InstanceId, $dev.Status, $stateMsg) -ForegroundColor $color
    }
}

$xriteServices = @(Get-Service -ErrorAction SilentlyContinue | Where-Object {
    ($_.Name -match "xrite|xrd|colormunki" -or $_.DisplayName -match "X-Rite|ColorMunki") -and $_.Status -eq "Running"
})
if ($xriteServices.Count -gt 0) {
    Write-Warning ("Running X-Rite service(s) detected ({0}). If instrument access fails, stop them before calibrating." -f (($xriteServices | ForEach-Object { $_.Name }) -join ", "))
}

if ($CheckOnly) {
    exit 0
}

if ($Uninstall) {
    if (-not (Test-Path $UninstallerExe)) {
        Write-Error "ArgyllCMS_uninstall_USB.exe not found at $UninstallerExe"
        exit 1
    }
    Write-Host "Running ArgyllCMS_uninstall_USB.exe (elevated)..." -ForegroundColor Cyan
    $proc = Start-Process -FilePath $UninstallerExe -ArgumentList @("-v", "2") -WorkingDirectory $UsbDir -Verb RunAs -Wait -PassThru
    if ($proc.ExitCode -ne 0) {
        Write-Error "ArgyllCMS_uninstall_USB.exe exited with code $($proc.ExitCode)."
        exit $proc.ExitCode
    }
    Write-Host "Uninstalled ArgyllCMS USB drivers." -ForegroundColor Green
    exit 0
}

if (-not (Test-Path $InstallerExe)) {
    Write-Error "ArgyllCMS_install_USB.exe not found at $InstallerExe"
    exit 1
}

Write-Host "Installing ArgyllCMS libusb0 driver for ColorMunki Smile (elevated)..." -ForegroundColor Cyan
$proc = Start-Process -FilePath $InstallerExe -ArgumentList @("--noprompt", "--verbose") -WorkingDirectory $UsbDir -Verb RunAs -Wait -PassThru
if ($proc.ExitCode -eq 0) {
    Write-Host "ArgyllCMS driver installation succeeded. Unplug and re-plug the ColorMunki Smile if it was already connected." -ForegroundColor Green
    exit 0
}

Write-Warning "ArgyllCMS_install_USB.exe exited with code $($proc.ExitCode). Attempting fallback via pnputil..."
$pnpProc = Start-Process -FilePath "pnputil.exe" -ArgumentList @("/add-driver", "`"$InfPath`"", "/install") -WorkingDirectory $UsbDir -Verb RunAs -Wait -PassThru
if ($pnpProc.ExitCode -eq 0 -or $pnpProc.ExitCode -eq 3010) {
    Write-Host "Driver installed via pnputil (exit code $($pnpProc.ExitCode))." -ForegroundColor Green
    exit 0
}

Write-Error @"
Driver installation failed (installer exit code: $($proc.ExitCode), pnputil exit code: $($pnpProc.ExitCode)).
If Windows blocked the driver due to Driver Signature Enforcement or Memory Integrity (HVCI):
  1. Check Windows Security -> Device security -> Core isolation -> Memory integrity.
  2. Or reboot into Advanced Startup -> Troubleshoot -> Advanced options -> Startup Settings -> Disable driver signature enforcement (F7).
  3. Re-run .\windows\install-colormunki-smile-driver.bat.
"@
exit 1
