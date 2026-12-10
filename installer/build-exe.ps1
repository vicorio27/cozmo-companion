# Builds CozmoCompanionSetup.exe (launcher) with the .NET Framework compiler
# that ships with Windows. Run from the repo root:  .\installer\build-exe.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) { $csc = "$env:WINDIR\Microsoft.NET\Framework\v4.0.30319\csc.exe" }
if (-not (Test-Path $csc)) { throw "csc.exe not found (needs .NET Framework 4.x)" }

& $csc /nologo /target:exe /platform:anycpu `
    /out:"$root\CozmoCompanionSetup.exe" `
    /reference:System.Windows.Forms.dll `
    "$PSScriptRoot\CozmoSetup.cs"
if ($LASTEXITCODE -ne 0) { throw "csc failed with $LASTEXITCODE" }
Write-Host "Built: $root\CozmoCompanionSetup.exe"
