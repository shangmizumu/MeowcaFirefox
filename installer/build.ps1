# Builds the tiny single-file MeowcaFirefox installer using Windows' in-box
# .NET Framework 4.8 C# compiler (no SDK, no third-party dependencies).
param(
    [string]$Version = '0.1.0'
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { throw "csc.exe not found: $csc" }

$dist = Join-Path $root 'dist'
New-Item -ItemType Directory -Force -Path $dist | Out-Null
$out = Join-Path $dist "MeowcaFirefox-$Version-installer.exe"
$chrome = Join-Path $root 'chrome'

& $csc /nologo /target:winexe /optimize+ /codepage:65001 /utf8output "/out:$out" `
    /reference:System.dll /reference:System.Core.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll `
    "/resource:$chrome\userChrome.css,MeowcaFirefox.chrome.userChrome.css" `
    "/resource:$chrome\pure-mica-config.css,MeowcaFirefox.chrome.pure-mica-config.css" `
    "/resource:$chrome\pure-mica.css,MeowcaFirefox.chrome.pure-mica.css" `
    (Join-Path $PSScriptRoot 'MeowcaInstaller.cs')

if ($LASTEXITCODE -ne 0) { throw "csc failed with exit code $LASTEXITCODE" }

Write-Host "Built $out ($((Get-Item $out).Length) bytes)"
