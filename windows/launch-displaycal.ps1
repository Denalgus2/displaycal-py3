param(
    [switch]$Console
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir

$ArgyllBin = Get-ChildItem -Path (Join-Path $RepoRoot "argyllcms") -Directory -Filter "Argyll*" -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending |
    ForEach-Object { Join-Path $_.FullName "bin" } |
    Where-Object { Test-Path (Join-Path $_ "dispcal.exe") } |
    Select-Object -First 1

if ($ArgyllBin) {
    $env:ARGYLL_DIR = $ArgyllBin
}

$ExeName = if ($Console) { "python.exe" } else { "pythonw.exe" }
$VenvPy = Join-Path $RepoRoot ".venv\Scripts\$ExeName"
if (-not (Test-Path $VenvPy)) {
    Write-Error "Virtual environment not found at $VenvPy. Run .\windows\setup.bat first."
    exit 1
}

$LaunchArgs = @("-m", "DisplayCAL")
$HasUiFlag = ($args -contains "--qt") -or ($args -contains "--wx")
if (-not $HasUiFlag -and -not $env:DISPLAYCAL_UI) {
    $LaunchArgs += "--qt"
}
$LaunchArgs += $args

if ($Console) {
    & $VenvPy @LaunchArgs
    exit $LASTEXITCODE
} else {
    Start-Process -FilePath $VenvPy -ArgumentList $LaunchArgs -WorkingDirectory $RepoRoot
}
