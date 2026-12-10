@echo off
setlocal
cd /d "%~dp0"
title Instalador Cozmo Companion

set "PY="
for %%V in (3.12 3.11 3.10) do if not defined PY (
  py -%%V --version >nul 2>nul && set "PY=py -%%V"
)
if not defined PY (
  py --version >nul 2>nul && set "PY=py"
)
if not defined PY (
  python --version >nul 2>nul && set "PY=python"
)

if not defined PY (
  echo Python 3.10+ no encontrado. Intentando instalarlo con winget...
  where winget >nul 2>nul && winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
  set "PY=py -3.12"
)

%PY% --version >nul 2>nul || (
  echo.
  echo ❌ Python 3.10+ no disponible.
  echo Instálalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH"
  echo y vuelve a ejecutar este archivo.
  pause
  exit /b 1
)

echo Instalando Cozmo Companion ^(dependencias, animaciones, voz, IA^)...
%PY% install.py --yes --lang es %*
echo.
echo Instalación terminada. Si el panel no se abrió, ejecuta start-cozmo.bat
pause
