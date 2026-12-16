<#
Registra Cozmo Companion para que se inicie solo al iniciar sesión en Windows,
igual que BrainBets-Startup:
- crea la tarea programada "CozmoCompanion-Startup" (trigger AtLogOn),
- si no hay permisos para crear tareas, crea un acceso directo en la carpeta Inicio,
- y lo arranca ahora mismo en segundo plano.

Uso:
  powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1
  powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1 -Sim   # gemelo por defecto
#>
param(
    [int]$Port = 8010,
    [switch]$Sim
)

$ErrorActionPreference = "Continue"
$ProjectDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$StartScript = Join-Path $ProjectDir "scripts\start_all.ps1"
$Supervisor = Join-Path $ProjectDir "scripts\run_service.ps1"
$TaskName = "CozmoCompanion-Startup"
$UserId = "$env:USERDOMAIN\$env:USERNAME"

# La tarea ejecuta el supervisor directamente (tarea de larga duración, como los
# contenedores de BrainBets): así Windows no mata al servidor al terminar la tarea.
$taskArgs = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Supervisor`" -ProjectDir `"$ProjectDir`" -Port $Port"
if ($Sim) { $taskArgs += " -Sim" }

$registered = $false
try {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $taskArgs -WorkingDirectory $ProjectDir
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $UserId
    $principal = New-ScheduledTaskPrincipal -UserId $UserId -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -Hidden
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings `
        -Description "Arranca Cozmo Companion en segundo plano al iniciar sesion (estilo BrainBets-Startup)" -Force | Out-Null
    $registered = $true
    Write-Host "Tarea programada '$TaskName' registrada (inicio de sesion de $UserId)."
} catch {
    Write-Warning "No se pudo registrar la tarea programada: $_"
}

if (-not $registered) {
    try {
        $startupDir = [Environment]::GetFolderPath("Startup")
        $lnkPath = Join-Path $startupDir "CozmoCompanion.lnk"
        $shell = New-Object -ComObject WScript.Shell
        $sc = $shell.CreateShortcut($lnkPath)
        $sc.TargetPath = "powershell.exe"
        $sc.Arguments = $taskArgs
        $sc.WorkingDirectory = $ProjectDir
        $sc.WindowStyle = 7
        $sc.Description = "Arranca Cozmo Companion en segundo plano"
        $sc.Save()
        Write-Host "Acceso directo de inicio creado: $lnkPath"
    } catch {
        Write-Warning "Tampoco se pudo crear el acceso directo de inicio: $_"
    }
}

if ($Sim) {
    & $StartScript -Port $Port -Sim
} else {
    & $StartScript -Port $Port
}
exit $LASTEXITCODE
