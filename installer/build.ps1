# Builds the MeowcaFirefox installer with PyInstaller (Tkinter, DPI aware).
# Requirements: Python 3.11+ with tkinter (bundled on Windows) and PyInstaller.

param(
    [string]$Version = '0.2.1'
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root 'dist'
$build = Join-Path $root 'build'
New-Item -ItemType Directory -Force -Path $dist, $build | Out-Null

$name = "MeowcaFirefox-$Version-installer"
$icon = Join-Path $PSScriptRoot 'icon.ico'
$iconArgs = @()
if (Test-Path $icon) { $iconArgs = @('--icon', $icon) }

& py -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name $name `
    @iconArgs `
    --distpath $dist --workpath $build --specpath $build `
    --add-data "$root\chrome\userChrome.css;chrome" `
    --add-data "$root\chrome\pure-mica.css;chrome" `
    --add-data "$root\chrome\pure-mica-config.css;chrome" `
    --add-data "$root\chrome\pure-mica-options.css;chrome" `
    (Join-Path $PSScriptRoot 'meowca_installer.py')

if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }

$out = Join-Path $dist ($name + '.exe')
Write-Host "Built $out ($((Get-Item $out).Length) bytes)"
