#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ ! -f uninstall.py ] && [ -f Source/uninstall.py ]; then cd Source; fi
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
for python in python3.13 python3.12 python3; do
  if "$python" -I -c 'import sys; assert sys.version_info >= (3, 10) and sys.prefix == sys.base_prefix' 2>/dev/null; then
    exec "$python" -I -B uninstall.py "$@"
  fi
done
echo "Python 3.10 or newer is required. Use the Python installation used for setup."
exit 1
