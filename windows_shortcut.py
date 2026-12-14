"""Create the optional Windows desktop launcher on first normal launch."""
import hashlib
import os
from pathlib import Path
import subprocess


def install():
    root = Path(__file__).resolve().parent
    shortcut = Path.home()/'Desktop/CamForFree.lnk'
    marker = root/'.venv-win/shortcut.sha256'
    if marker.exists() or not shortcut.parent.is_dir() or os.path.lexists(shortcut):
        return
    script = """
    $ErrorActionPreference = 'Stop'
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut($env:CFF_LINK)
    $link.TargetPath = Join-Path $env:CFF_ROOT 'Start Windows.cmd'
    $link.WorkingDirectory = $env:CFF_ROOT
    $link.IconLocation = (Join-Path $env:CFF_ROOT 'assets\\CamForFree.ico') + ',0'
    if (Test-Path -LiteralPath $env:CFF_LINK) { exit 1 }
    $link.Save()
    $saved = $shell.CreateShortcut($env:CFF_LINK)
    if ($saved.TargetPath -ne $link.TargetPath -or $saved.IconLocation -ne $link.IconLocation) { exit 1 }
    """
    powershell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    subprocess.run([powershell, '-NoProfile', '-NonInteractive', '-Command', script],
                   env=dict(os.environ, CFF_ROOT=str(root), CFF_LINK=str(shortcut)),
                   check=True, timeout=15)
    marker.write_text(hashlib.sha256(shortcut.read_bytes().replace(b'\r\n', b'\n')).hexdigest())


if __name__ == '__main__' and os.name == 'nt':
    try:
        install()
    except (OSError, subprocess.SubprocessError):
        print('Desktop shortcut unavailable. Use Start Windows.cmd to launch.')
