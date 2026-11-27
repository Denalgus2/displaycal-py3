$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir
Set-Location $RepoRoot

$Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $Csc)) {
    throw "C# compiler not found at $Csc"
}

$IconPath = Join-Path $RepoRoot "DisplayCAL\theme\icons\DisplayCAL.ico"

$Targets = @(
    @{ Source = "windows\native_exes\DisplayCALSetup.cs"; Out = "DisplayCAL-Setup.exe" },
    @{ Source = "windows\native_exes\DisplayCALLauncher.cs"; Out = "DisplayCAL.exe" },
    @{ Source = "windows\native_exes\SmileDriverTool.cs"; Out = "ColorMunki-Smile-Driver.exe" }
)

foreach ($t in $Targets) {
    $src = Join-Path $RepoRoot $t.Source
    $out = Join-Path $RepoRoot $t.Out
    Write-Host "Building $($t.Out)..." -ForegroundColor Cyan
    $args = @(
        "/nologo",
        "/target:winexe",
        "/optimize+",
        "/r:System.Windows.Forms.dll",
        "/r:System.Drawing.dll",
        "/out:$out"
    )
    if (Test-Path $IconPath) {
        $args += "/win32icon:$IconPath"
    }
    $args += $src
    & $Csc @args
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to build $($t.Out)"
    }
}

Write-Host "Built native EXEs in $RepoRoot :" -ForegroundColor Green
Get-ChildItem DisplayCAL-Setup.exe, DisplayCAL.exe, ColorMunki-Smile-Driver.exe | Select-Object Name, Length, LastWriteTime
