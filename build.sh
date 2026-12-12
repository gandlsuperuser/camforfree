#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYINSTALLER_CONFIG_DIR="$PWD/build/cache"
.venv/bin/python -m PyInstaller --noconfirm --windowed --name CamForFree --paths relay --add-data 'index.html:.' --add-data 'relay/certificates:relay/certificates' --collect-all imageio_ffmpeg --copy-metadata aiohttp --osx-bundle-identifier org.camforfree.monitor main.py
