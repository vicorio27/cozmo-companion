<#
Mantiene vivo Cozmo Companion en segundo plano (equivalente al "restart: unless-stopped"
de los contenedores de BrainBets). Lo lanza scripts\start_all.ps1 de forma oculta.
#>
param(
    [Parameter(Mandatory = $true)][string]$ProjectDir,
    [int]$Port = 8010,
    [switch]$Sim
)

$ErrorActionPreference = "Continue"
$Python = Join-Path $ProjectDir ".venv\Scripts\python.exe"
$LogDir = Join-Path $ProjectDir "data\logs"
$Runtime = Join-Path $ProjectDir "data\runtime.json"
$StopFlag = Join-Path $ProjectDir "data\cozmo.stop"
$OutLog = Join-Path $LogDir "server.out.log"
$ErrLog = Join-Path $LogDir "server.err.log"
$ServiceLog = Join-Path $LogDir "service.log"

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
if (Test-Path $StopFlag) { Remove-Item $StopFlag -Force -ErrorAction SilentlyContinue }
# En segundo plano se abre un solo stream de micrófono (el doble modelo Vosk en
# paralelo puede hacer crashear a PortAudio/PyAudio en Windows al iniciar).
if (-not $env:COZMO_DUAL_LISTEN) { $env:COZMO_DUAL_LISTEN = "0" }

function Write-ServiceLog([string]$msg) {
    $line = "[{0}] [supervisor {1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $PID, $msg
    Add-Content -Path $ServiceLog -Value $line -Encoding UTF8
}

if (-not (Test-Path $Python)) {
    Write-ServiceLog "ERROR: no existe $Python"
    exit 1
}

function Test-ServicePortFree([int]$p) {
    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $p)
        $listener.Start()
        $listener.Stop()
        return $true
    } catch {
        if ($listener) { try { $listener.Stop() } catch {} }
        return $false
    }
}

# Si ya hay otro Cozmo Companion en el puerto pedido, no duplicar.
function Test-ServiceHealth([int]$p) {
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$p/api/health" -UseBasicParsing -TimeoutSec 2
        if ($resp.StatusCode -eq 200 -and $resp.Content -match '"app"\s*:\s*"cozmo-companion"') { return $true }
    } catch {}
    return $false
}
$basePort = $Port
while ($Port -lt $basePort + 10) {
    if (Test-ServiceHealth $Port) {
        Write-ServiceLog "Ya hay un Cozmo Companion respondiendo en http://127.0.0.1:$Port; este supervisor no duplica."
        exit 0
    }
    if (Test-ServicePortFree $Port) { break }
    $Port += 1
}
if ($Port -ge $basePort + 10) {
    Write-ServiceLog "ERROR: no hay puerto libre entre $basePort y $($basePort + 9)."
    exit 1
}
Write-ServiceLog "Puerto asignado: $Port"

$restarts = 0
while (-not (Test-Path $StopFlag)) {
    $runArgs = @("run.py", "--host", "127.0.0.1", "--port", "$Port", "--no-browser")
    if ($Sim) { $runArgs += "--sim" }
    Write-ServiceLog ("Iniciando: {0} {1}" -f $Python, ($runArgs -join " "))
    $proc = Start-Process -FilePath $Python -ArgumentList $runArgs `
        -WorkingDirectory $ProjectDir -WindowStyle Hidden `
        -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog -PassThru
    $state = [ordered]@{
        supervisor_pid = $PID
        server_pid     = $proc.Id
        port           = $Port
        sim            = [bool]$Sim
        url            = "http://127.0.0.1:$Port"
        started_at     = (Get-Date).ToString("o")
        restarts       = $restarts
    }
    try {
        $state | ConvertTo-Json | Set-Content -Path $Runtime -Encoding UTF8
    } catch {
        Write-ServiceLog "No se pudo escribir runtime.json: $_"
    }
    Write-ServiceLog "Servidor PID $($proc.Id) en http://127.0.0.1:$Port (sim=$([bool]$Sim))"
    $proc.WaitForExit()
    $code = "desconocido"
    try { $code = $proc.ExitCode } catch {}
    if ($null -eq $code -or "$code" -eq "") { $code = "desconocido" }
    Write-ServiceLog "Servidor terminó con código $code"
    if (Test-Path $StopFlag) { break }
    $restarts += 1
    Start-Sleep -Seconds 3
}

if (Test-Path $StopFlag) { Remove-Item $StopFlag -Force -ErrorAction SilentlyContinue }
if (Test-Path $Runtime) { Remove-Item $Runtime -Force -ErrorAction SilentlyContinue }
Write-ServiceLog "Supervisor detenido"
