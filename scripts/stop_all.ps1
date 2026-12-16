<#
Detiene Cozmo Companion y su supervisor en segundo plano.
#>
param()

$ErrorActionPreference = "Continue"
$ProjectDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Runtime = Join-Path $ProjectDir "data\runtime.json"
$StopFlag = Join-Path $ProjectDir "data\cozmo.stop"
$LogDir = Join-Path $ProjectDir "data\logs"

if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }
Set-Content -Path $StopFlag -Value "stop" -Encoding UTF8

if (Test-Path $Runtime) {
    try {
        $rt = Get-Content $Runtime -Raw -Encoding UTF8 | ConvertFrom-Json
        # taskkill /T kills the venv launcher, its Python child and the supervisor tree.
        foreach ($procId in @($rt.server_pid, $rt.supervisor_pid)) {
            if ($procId) {
                & taskkill.exe /PID ([int]$procId) /T /F *> $null
            }
        }
    } catch {}
    Remove-Item $Runtime -Force -ErrorAction SilentlyContinue
}

Start-Sleep -Milliseconds 400
Remove-Item $StopFlag -Force -ErrorAction SilentlyContinue
$line = "[{0}] Detenido por stop_all.ps1" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss")
Add-Content -Path (Join-Path $LogDir "startup.log") -Value $line -Encoding UTF8
Write-Host "Cozmo Companion detenido."
