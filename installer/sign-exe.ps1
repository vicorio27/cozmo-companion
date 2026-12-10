# Signs CozmoCompanionSetup.exe with Authenticode (signtool from Windows SDK).
# Usage:
#   .\installer\sign-exe.ps1 -Thumbprint <SHA1-thumbprint-from-your-cert>
#   .\installer\sign-exe.ps1 -CertPath .\my.pfx -CertPassword 'secret'
# Get your cert thumbprint with:
#   Get-ChildItem Cert:\CurrentUser\My | Where-Object { $_.EnhancedKeyUsageList -match 'Code Signing' }
param(
    [string]$Thumbprint,
    [string]$CertPath,
    [string]$CertPassword,
    [string]$File = "$PSScriptRoot\..\CozmoCompanionSetup.exe"
)
$ErrorActionPreference = 'Stop'

if (-not (Test-Path $File)) { throw "File not found: $File" }

$signtool = Get-Command signtool.exe -ErrorAction SilentlyContinue
if (-not $signtool) {
    $cand = $null
    foreach ($base in @("$env:ProgramFiles\Windows Kits\10\bin", "${env:ProgramFiles(x86)}\Windows Kits\10\bin")) {
        if (Test-Path $base) {
            $cand = Get-ChildItem $base -Recurse -Filter signtool.exe -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -match '\\x64\\' } | Sort-Object FullName -Descending | Select-Object -First 1
            if ($cand) { break }
        }
    }
    if (-not $cand) { throw "signtool.exe not found. Install the Windows SDK." }
    $signtool = $cand.FullName
} else {
    $signtool = $signtool.Source
}
Write-Host "signtool: $signtool"

$common = @('sign', '/fd', 'SHA256', '/td', 'SHA256', '/tr', 'http://timestamp.digicert.com')
if ($Thumbprint) {
    & $signtool @common /sha1 $Thumbprint $File
} elseif ($CertPath) {
    & $signtool @common /f $CertPath /p $CertPassword $File
} else {
    throw "Pass -Thumbprint <thumbprint> or -CertPath <pfx> (-CertPassword ...)."
}
if ($LASTEXITCODE -ne 0) { throw "signtool failed ($LASTEXITCODE)" }

Get-AuthenticodeSignature $File | Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate
