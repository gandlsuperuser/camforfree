#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYINSTALLER_CONFIG_DIR="$PWD/build/cache"
.venv/bin/python -m PyInstaller --distpath dist/1.2 --noconfirm --windowed --icon assets/CamForFree.icns --add-data "assets/CamForFree.png:assets" --name CamForFree --paths relay --add-data "LICENSE:." --add-data "LICENSE-MIT-legacy:." --add-data "relay/LICENSE:relay" --add-data "relay/BlinkPy-LICENSE.md:relay" --add-data "relay/NOTICE:relay" --add-data "locales.txt:." --add-data "index.html:." --add-data 'relay/certificates:certificates' --collect-all imageio_ffmpeg --copy-metadata aiohttp --osx-bundle-identifier org.camforfree.monitor main.py
