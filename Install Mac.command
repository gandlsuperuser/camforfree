#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
PY=""
for candidate in python3.13 python3.12 python3; do
  if "$candidate" -c 'import sys; assert (3,12)<=sys.version_info[:2]<=(3,13)' 2>/dev/null; then
    PY="$candidate"
    break
  fi
done
if [ -z "$PY" ]; then
  echo "Install Python 3.13 from https://www.python.org/downloads/macos/ and retry."
  exit 1
fi
"$PY" -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt pyinstaller==6.22.3
sh build.sh
mkdir -p "$HOME/Applications"
DEST="$HOME/Applications/CamForFree.app"
if test -e "$DEST"; then
  echo "Existing install kept. Opening the new build in dist."
  DEST="$PWD/dist/1.2/CamForFree.app"
else
  ditto dist/1.2/CamForFree.app "$DEST"
fi
open "$DEST"
