# Cozmo Companion one-click installer for Windows.
# Right-click > "Run with PowerShell", or from a terminal:
#   powershell -ExecutionPolicy Bypass -File .\install-windows.ps1
# This script is plain text: it only locates Python 3.10+ (installing it via
# winget if missing) and then runs install.py, which does the actual setup.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Find-Python {
    foreach ($v in '3.12', '3.11', '3.10') {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            & py "-$v" --version > $null 2>&1
            if ($LASTEXITCODE -eq 0) { return @('py', "-$v") }
        }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) { return @('py') }
    if (Get-Command python -ErrorAction SilentlyContinue) { return @('python') }
    return $null
}

$Py = Find-Python
if (-not $Py) {
    Write-Host 'Python 3.10+ no encontrado. Intentando instalarlo con winget...'
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
        # Refresh PATH for this session (winget installs may not appear yet).
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                    [Environment]::GetEnvironmentVariable('Path', 'User')
        $Py = Find-Python
    }
}

if (-not $Py) {
    Write-Host '❌ No se pudo encontrar/instalar Python 3.10+.'
    Write-Host 'Instálalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH" y vuelve a ejecutar este instalador.'
    exit 1
}

& $Py --version
& $Py install.py --yes --lang es @args
exit $LASTEXITCODE
