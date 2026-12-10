#!/bin/sh
# Cozmo Companion one-click installer for macOS (double-click in Finder may
# need right-click > Open the first time because it is unsigned).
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
  echo "Instálalo con:  brew install python   (o desde https://www.python.org/downloads/)"
  echo "Después vuelve a abrir este instalador."
  exit 1
fi

exec "$PYTHON" install.py --yes "$@"
