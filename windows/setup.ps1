param(
    [switch]$InstallDrivers,
    [switch]$BuildExes,
    [switch]$RunTests,
    [switch]$ForceReinstall
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir
Set-Location $RepoRoot

function Write-Step([string]$Message) {
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

function Find-SupportedPython {
    foreach ($ver in @('3.14', '3.13', '3.12', '3.11')) {
        $pyExe = & py "-$ver" -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $pyExe) {
            return $pyExe.Trim()
        }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        $verText = & $cmd.Source -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')" 2>$null
        if ($verText -in @('3.11', '3.12', '3.13', '3.14')) {
            return $cmd.Source
        }
    }
    throw "Python 3.11 - 3.14 is required. Install Python from https://www.python.org/downloads/windows/ and ensure it is on PATH."
}

Write-Step "Checking Python installation"
$PythonExe = Find-SupportedPython
$PythonVersion = & $PythonExe --version
Write-Host "Using $PythonExe ($PythonVersion)"

Write-Step "Checking ArgyllCMS 3.5.0"
$ArgyllBase = Join-Path $RepoRoot "argyllcms"
$ArgyllVersionDir = Join-Path $ArgyllBase "Argyll_V3.5.0"
$DispcalExe = Join-Path $ArgyllVersionDir "bin\dispcal.exe"

if (-not (Test-Path $DispcalExe)) {
    New-Item -ItemType Directory -Force -Path $ArgyllBase | Out-Null
    $arch = $env:PROCESSOR_ARCHITECTURE
    $archiveName = if ($arch -eq 'ARM64') { 'Argyll_V3.5.0_win_arm64_exe.zip' } else { 'Argyll_V3.5.0_win64_exe.zip' }
    $zipPath = Join-Path $RepoRoot $archiveName
    $url = "https://www.argyllcms.com/$archiveName"
    Write-Host "Downloading $url ..."
    curl.exe -fSL $url -o $zipPath
    if ($LASTEXITCODE -ne 0) { throw "Failed to download ArgyllCMS from $url" }
    Write-Host "Extracting $archiveName ..."
    tar.exe -xf $zipPath -C $ArgyllBase
    if ($LASTEXITCODE -ne 0) { throw "Failed to extract $archiveName" }
    Remove-Item $zipPath -Force
}

if (-not (Test-Path $DispcalExe)) {
    throw "ArgyllCMS dispcal.exe not found at $DispcalExe"
}
Write-Host "ArgyllCMS ready at $ArgyllVersionDir"

Write-Step "Setting up Python virtual environment (.venv)"
$VenvDir = Join-Path $RepoRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if ($ForceReinstall -and (Test-Path $VenvDir)) {
    Remove-Item -Recurse -Force $VenvDir
}
if (-not (Test-Path $VenvPython)) {
    & $PythonExe -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create virtual environment at $VenvDir" }
}

& $VenvPython -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) { throw "Failed to upgrade pip/setuptools/wheel" }

Write-Step "Installing DisplayCAL dependencies"
& $VenvPython -m pip install -r (Join-Path $RepoRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Failed to install DisplayCAL requirements" }

Write-Step "Installing DisplayCAL-py3 (editable)"
& $VenvPython -m pip install --no-build-isolation --no-deps -e $RepoRoot
if ($LASTEXITCODE -ne 0) { throw "Failed to install displaycal-py3" }

if ($RunTests) {
    Write-Step "Installing test and lint tools (pytest, ruff)"
    & $VenvPython -m pip install pytest ruff
    if ($LASTEXITCODE -ne 0) { throw "Failed to install pytest/ruff" }
}

if ($BuildExes) {
    Write-Step "Building native Windows EXEs"
    & (Join-Path $ScriptDir "build-exes.ps1")
}

Write-Step "Verifying DisplayCAL + ArgyllCMS + ColorMunki Smile integration"
$env:ARGYLL_DIR = Join-Path $ArgyllVersionDir "bin"
& $VenvPython -c "
import os
from DisplayCAL.argyll import check_argyll_bin, get_argyll_util
from DisplayCAL.usb_drivers import COLORMUNKI_SMILE_PID, COLORMUNKI_SMILE_VID, find_argyll_usb_dir, inf_supports_usb_id

assert check_argyll_bin(), 'ArgyllCMS binaries not detected'
dispcal = get_argyll_util('dispcal')
usb_dir = find_argyll_usb_dir()
assert usb_dir, 'ArgyllCMS usb directory not found'
inf_path = os.path.join(usb_dir, 'ArgyllCMS.inf')
assert inf_supports_usb_id(inf_path, COLORMUNKI_SMILE_VID, COLORMUNKI_SMILE_PID), 'ColorMunki Smile missing from ArgyllCMS.inf'
print('DisplayCAL detected dispcal:', dispcal)
print('DisplayCAL detected USB drivers:', usb_dir)
"
if ($LASTEXITCODE -ne 0) { throw "DisplayCAL integration check failed" }

Write-Step "Checking ColorMunki Smile USB status"
& (Join-Path $ScriptDir "install-colormunki-smile-driver.ps1") -CheckOnly

if ($InstallDrivers) {
    Write-Step "Installing ArgyllCMS USB drivers (requires elevation)"
    & (Join-Path $ScriptDir "install-colormunki-smile-driver.ps1")
}

Write-Host "`nSetup complete!" -ForegroundColor Green
Write-Host "  Launch DisplayCAL:    .\windows\launch-displaycal.bat (or build EXEs with .\windows\build-exes.ps1)"
Write-Host "  Install Smile driver: .\windows\install-colormunki-smile-driver.bat"
