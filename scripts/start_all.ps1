<#
Arranca Cozmo Companion en segundo plano, al estilo de BrainBets:
- elige un puerto libre a partir de 8010 (80 y 8000 los usa BrainBets),
- lanza un supervisor oculto que reinicia el servidor si se cae,
- espera a que /api/health responda y registra todo en data\logs\startup.log.

Uso:
  powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1
  powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1 -Sim   # arrancar en gemelo
#>
param(
    [int]$Port = 8010,
    [switch]$Sim,
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Continue"
$ProjectDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $ProjectDir ".venv\Scripts\python.exe"
$Supervisor = Join-Path $PSScriptRoot "run_service.ps1"
$LogDir = Join-Path $ProjectDir "data\logs"
$StartupLog = Join-Path $LogDir "startup.log"
$Runtime = Join-Path $ProjectDir "data\runtime.json"
$StopFlag = Join-Path $ProjectDir "data\cozmo.stop"

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

function Write-Log([string]$msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $StartupLog -Value $line -Encoding UTF8
}

function Test-PortOpen([int]$p) {
    $client = $null
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $iar = $client.BeginConnect("127.0.0.1", $p, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne(150)) {
            $client.EndConnect($iar)
            $client.Close()
            return $true
        }
        $client.Close()
        return $false
    } catch {
        if ($client) { try { $client.Close() } catch {} }
        return $false
    }
}

function Test-CozmoHealth([int]$p) {
    if (-not (Test-PortOpen $p)) { return $false }
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$p/api/health" -UseBasicParsing -TimeoutSec 2
        if ($resp.StatusCode -eq 200 -and $resp.Content -match '"app"\s*:\s*"cozmo-companion"') {
            return $true
        }
    } catch {}
    return $false
}

function Test-PortFree([int]$p) {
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

Write-Log "=== Inicio solicitado de Cozmo Companion (sim=$([bool]$Sim)) ==="

# 1. Si ya está corriendo, no duplicar.
if (Test-Path $Runtime) {
    try {
        $rt = Get-Content $Runtime -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($rt.port -and (Test-CozmoHealth ([int]$rt.port))) {
            Write-Log "Ya estaba corriendo en http://127.0.0.1:$($rt.port) (PID $($rt.server_pid)); no se duplica."
            Write-Host "Cozmo Companion ya estaba corriendo en http://127.0.0.1:$($rt.port)"
            if ($OpenBrowser) { Start-Process "http://127.0.0.1:$($rt.port)" }
            exit 0
        }
    } catch {}
}
for ($p = $Port; $p -lt $Port + 10; $p++) {
    if (Test-CozmoHealth $p) {
        Write-Log "Ya estaba corriendo en http://127.0.0.1:$p; no se duplica."
        Write-Host "Cozmo Companion ya estaba corriendo en http://127.0.0.1:$p"
        if ($OpenBrowser) { Start-Process "http://127.0.0.1:$p" }
        exit 0
    }
}

if (-not (Test-Path $Python)) {
    Write-Log "ERROR: no existe el entorno virtual $Python. Ejecuta install-windows.bat primero."
    exit 1
}

# 2. Elegir puerto libre (BrainBets usa 80 y 8000).
$chosen = $null
for ($p = $Port; $p -lt $Port + 10; $p++) {
    if ((Test-PortFree $p) -and -not (Test-CozmoHealth $p)) {
        $chosen = $p
        break
    }
}
if (-not $chosen) {
    Write-Log "ERROR: no hay puerto libre entre $Port y $($Port + 9)."
    exit 1
}
Write-Log "Puerto elegido: $chosen"

# 3. Ollama (opcional, solo se registra si responde; su acceso directo de Inicio lo arranca).
try {
    Invoke-WebRequest -Uri "http://127.0.0.1:11434/api/tags" -UseBasicParsing -TimeoutSec 2 | Out-Null
    Write-Log "Ollama responde en 127.0.0.1:11434."
} catch {
    Write-Log "Aviso: Ollama no responde ahora mismo; la app arranca igual y lo usará cuando esté disponible."
}

# 4. Lanzar supervisor oculto (mantiene el servidor vivo y lo reinicia si falla).
if (Test-Path $StopFlag) { Remove-Item $StopFlag -Force -ErrorAction SilentlyContinue }
$supArgs = @(
    "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
    "-File", $Supervisor, "-ProjectDir", $ProjectDir, "-Port", "$chosen"
)
if ($Sim) { $supArgs += "-Sim" }
$sup = Start-Process -FilePath "powershell.exe" -ArgumentList $supArgs -WorkingDirectory $ProjectDir -WindowStyle Hidden -PassThru
Write-Log "Supervisor lanzado (PID $($sup.Id))."

# 5. Esperar a que el servidor responda.
$deadline = (Get-Date).AddSeconds(120)
$ready = $false
while ((Get-Date) -lt $deadline) {
    if (Test-CozmoHealth $chosen) { $ready = $true; break }
    Start-Sleep -Seconds 1
}
if ($ready) {
    $url = "http://127.0.0.1:$chosen"
    Write-Log "Cozmo Companion listo en $url"
    Write-Host "Cozmo Companion listo en $url"
    if ($OpenBrowser) { Start-Process $url }
    exit 0
}

Write-Log "ERROR: el servidor no respondió en 120 s. Revisa data\logs\service.log, server.out.log y server.err.log."
Write-Host "ERROR: Cozmo Companion no respondió en 120 s. Revisa data\logs\."
exit 1
