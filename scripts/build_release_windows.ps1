#Requires -Version 5.1
<#
.SYNOPSIS
  Local Windows release build (mirrors .github/workflows/release.yml build-windows).

.DESCRIPTION
  Produces the same artifacts as the GitHub release pipeline, without tagging:
    dist/KeyManager-<version>.exe
    dist/KeyManager-<version>-setup.exe   (unless -SkipInstaller)

.PARAMETER Version
  Semver like 1.2.3 or v1.2.3 (default: 0.0.1).

.PARAMETER SkipInstaller
  Build only the portable EXE (skips Inno Setup).

.EXAMPLE
  .\scripts\build_release_windows.ps1
  .\scripts\build_release_windows.ps1 -Version 1.2.3
  .\scripts\build_release_windows.ps1 -Version 0.1.0 -SkipInstaller
#>
[CmdletBinding()]
param(
    [Parameter()]
    [string]$Version = "0.0.1",

    [Parameter()]
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Resolve-Python {
    $candidates = @("python", "py")
    foreach ($name in $candidates) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        if ($name -eq "py") {
            return @{ Exe = $cmd.Source; Args = @("-3") }
        }
        return @{ Exe = $cmd.Source; Args = @() }
    }
    throw "Python not found. Install Python 3.11+ and ensure it is on PATH."
}

function Invoke-Python {
    param(
        [Parameter(Mandatory)]
        [hashtable]$Python,
        [Parameter(Mandatory)]
        [string[]]$Arguments
    )
    & $Python.Exe @($Python.Args + $Arguments)
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed ($LASTEXITCODE): $($Arguments -join ' ')"
    }
}

function Resolve-Iscc {
    $cmd = Get-Command "iscc" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $paths = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 7\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 5\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 5\ISCC.exe"
    )
    foreach ($path in $paths) {
        if (Test-Path -LiteralPath $path) { return $path }
    }
    return $null
}

# Strip leading v to match CI: VERSION="${GITHUB_REF_NAME#v}"
$Version = $Version.Trim().TrimStart("v", "V")
if ($Version -notmatch '^\d+\.\d+\.\d+') {
    throw "Invalid -Version '$Version'. Expected format like 1.2.3 or v1.2.3"
}

Write-Host "==> Local Windows release build (CI-equivalent)" -ForegroundColor Cyan
Write-Host "    Root:    $Root"
Write-Host "    Version: $Version"
Write-Host ""

$Python = Resolve-Python

# --- Same steps as release.yml job build-windows ---

Write-Host "==> Write version metadata" -ForegroundColor Cyan
Invoke-Python -Python $Python -Arguments @("scripts/set_version.py", $Version)

Write-Host "==> Install dependencies" -ForegroundColor Cyan
Invoke-Python -Python $Python -Arguments @("-m", "pip", "install", "--upgrade", "pip")
Invoke-Python -Python $Python -Arguments @(
    "-m", "pip", "install",
    "-r", "requirements.txt",
    "-r", "requirements-build.txt"
)

Write-Host "==> Build Windows icon" -ForegroundColor Cyan
Invoke-Python -Python $Python -Arguments @("scripts/build_icons.py")

Write-Host "==> Build executable (PyInstaller)" -ForegroundColor Cyan
$env:APP_VERSION = $Version
try {
    Invoke-Python -Python $Python -Arguments @(
        "-m", "PyInstaller",
        "packaging/KeyManager.spec",
        "--noconfirm",
        "--clean"
    )
}
finally {
    Remove-Item Env:APP_VERSION -ErrorAction SilentlyContinue
}

$portable = Join-Path $Root "dist\KeyManager-$Version.exe"
if (-not (Test-Path -LiteralPath $portable)) {
    throw "Expected portable EXE was not created: $portable"
}

$setup = Join-Path $Root "dist\KeyManager-$Version-setup.exe"

$builtSetup = $false

if ($SkipInstaller) {
    Write-Host "==> Skipping installer (-SkipInstaller)" -ForegroundColor Yellow
}
else {
    Write-Host "==> Build installer (Inno Setup)" -ForegroundColor Cyan
    $iscc = Resolve-Iscc
    if (-not $iscc) {
        Write-Host @"
Inno Setup (iscc) not found — portable EXE is ready; setup EXE was skipped.
Install Inno Setup from https://jrsoftware.org/isinfo.php (or: choco install innosetup -y),
then re-run this script to also build the installer.
"@ -ForegroundColor Yellow
    }
    else {
        # Matches CI: iscc installer/KeyManager.iss /DAppVersion=<version>
        # SourceDir defaults to ..\dist in the .iss script.
        & $iscc "installer\KeyManager.iss" "/DAppVersion=$Version"
        if ($LASTEXITCODE -ne 0) {
            throw "Inno Setup failed with exit code $LASTEXITCODE"
        }
        if (-not (Test-Path -LiteralPath $setup)) {
            throw "Expected setup EXE was not created: $setup"
        }
        $builtSetup = $true
    }
}

Write-Host ""
Write-Host "Build complete." -ForegroundColor Green
Write-Host "  Portable: $portable"
if ($builtSetup) {
    Write-Host "  Setup:    $setup"
    Write-Host ""
    Write-Host "Install for yourself by running the setup EXE (or just launch the portable EXE)."
}
else {
    Write-Host ""
    Write-Host "Run the portable EXE to use the app (no installer needed)."
}
