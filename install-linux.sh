#!/bin/sh
# Cozmo Companion one-click installer for Linux.
set -eu
cd "$(dirname "$0")"

PYTHON=""
for v in 3.12 3.11 3.10; do
  if command -v "python$v" >/dev/null 2>&1; then
    PYTHON="python$v"
    break
  fi
done
if [ -z "$PYTHON" ] && command -v python3 >/dev/null 2>&1; then
  PYTHON="python3"
fi

if [ -z "$PYTHON" ]; then
  echo "❌ Python 3.10+ no encontrado."
  echo "Ubuntu/Debian:  sudo apt update && sudo apt install -y python3 python3-venv python3-pip"
  echo "Fedora:         sudo dnf install python3"
  echo "Arch:           sudo pacman -S python"
  echo "Después vuelve a ejecutar este instalador."
  exit 1
fi

exec "$PYTHON" install.py --yes "$@"
