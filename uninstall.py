"""CamForFree uninstaller. Only the confirmed plan is applied."""
import argparse
import contextlib
import hashlib
import http.client
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import stat
import sys
import time


def linked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def safe(path, base):
    # Never follow a symlink or a Windows junction below an installation root.
    if not path.is_relative_to(base) or '..' in path.parts:
        return False
    while path != base:
        if linked(path):
            return False
        path = path.parent
    return True


def matches(path, digest):
    if not path.is_file() or path.stat().st_size > 2_000_000:
        return False
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == digest


def is_app(path):
    info = path/'Contents/Info.plist'
    if not safe(info,path) or not info.is_file():
        return False
    with info.open('rb') as handle:
        metadata = plistlib.load(handle)
    return (metadata.get('CFBundleIdentifier') == 'org.camforfree.monitor'
            and (path/'Contents/MacOS/CamForFree').is_file())


def plan(root, home, mac):
    items = []
    def add(path,base,digest=None):
        if safe(path,base) and path.exists():
            items.append((path,base,digest))

    # Only recognize the portable parent layout when the app identity matches.
    if mac:
        apps = [(home/'Applications/CamForFree.app',home),
                (root/'dist/1.2/CamForFree.app',root),
                (root/'dist/CamForFree.app',root),
                (root/'CamForFree.app',root)]
        if root.name=='Source' and root.parent.name=='CamForFree':
            apps.append((root.parent/'CamForFree.app',root.parent))
        for path,base in apps:
            if safe(path,base) and is_app(path):
                add(path,base)
        shortcut = home/'Desktop/CamForFree.command'
        if safe(shortcut,home) and shortcut.is_file() and shortcut.stat().st_size<2048:
            text = shortcut.read_text(errors='replace')
            if ('app="$HOME/Documents/ChatGPT/Mobot/CamForFree/CamForFree.app"' in text
                    and 'link="$HOME/.camforfree/dashboard.url"' in text
                    and 'exec /usr/bin/open "$app"' in text):
                add(shortcut,home)
        for folder in (root/'dist/1.2/CamForFree',root/'dist/CamForFree'):
            if safe(folder,root) and (folder/'CamForFree').is_file() and (folder/'_internal').is_dir():
                add(folder,root)
        if safe(root/'build/CamForFree',root) and (root/'build/CamForFree/Analysis-00.toc').is_file():
            add(root/'build/CamForFree',root)
        spec = root/'CamForFree.spec'
        if safe(spec,root) and spec.is_file() and "name='CamForFree'" in spec.read_text(errors='replace'):
            add(spec,root)
    env = root/('.venv' if mac else '.venv-win')
    if not mac:
        shortcut = home/'Desktop/CamForFree.lnk'
        marker = env/'shortcut.sha256'
        if safe(marker,root) and marker.is_file() and marker.stat().st_size == 64:
            digest = marker.read_text(errors='replace')
            if safe(shortcut,home) and matches(shortcut,digest):
                add(shortcut,home,digest)
    if safe(env/'pyvenv.cfg',root) and (env/'pyvenv.cfg').is_file():
        marker = env/('bin/python' if mac else 'Scripts/python.exe')
        if marker.is_file():
            add(env,root)
    for name in ('session.json','settings.json','dashboard.url','running','share-helper.bin'):
        path = home/'.camforfree'/name
        if safe(path,home) and path.is_file():
            add(path,home)
    # Remove only bytecode for known modules, never arbitrary cache contents.
    for directory in (root,root/'relay',root/'blinkpy',root/'blinkpy/helpers'):
        cache = directory/'__pycache__'
        if safe(cache,root) and cache.is_dir():
            for source in directory.glob('*.py'):
                if source.stem in ('main','uninstall','recorder','smoke','compare') or directory!=root or source.name.startswith('test_'):
                    for compiled in cache.glob(source.stem+'.cpython-*.pyc'):
                        if compiled.is_file():
                            add(compiled,root)
    # A developer checkout is never treated as a disposable extracted release.
    manifest = root/'uninstall-files.txt'
    if not (root/'.git').exists() and safe(manifest,root) and manifest.is_file():
        for line in manifest.read_text(encoding='utf-8').splitlines():
            digest, name = line.split('  ',1)
            path = root/name
            if (re.fullmatch('[a-f0-9]{64}',digest) and
                    re.fullmatch(r'[A-Za-z0-9_. -]+(?:/[A-Za-z0-9_. -]+)*',name)
                    and safe(path,root) and matches(path,digest)):
                add(path,root,digest)
        add(manifest,root)
    return items


def running(state):
    lock = state/'running'
    if not lock.is_file():
        return False
    with lock.open('r+b') as file:
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
                msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(file,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError,PermissionError):
            return True
    return False


def stop(state):
    if not running(state):
        return
    url = (state/'dashboard.url').read_text(encoding='utf-8').strip()
    m = re.fullmatch(r'http://127\.0\.0\.1:([0-9]{1,5})/([A-Za-z0-9_-]{43})/',url)
    if not m:
        raise RuntimeError('Choose Quit app in CamForFree and try again.')
    port, key = m.groups()
    with contextlib.closing(http.client.HTTPConnection('127.0.0.1',int(port),timeout=10)) as c:
        c.request('GET',f'/{key}/status')
        response = c.getresponse()
        if response.status!=200 or not {'clips','phase','record','demo'} <= json.load(response).keys():
            raise RuntimeError('Cannot identify CamForFree. Quit the app and retry.')
        c.request('POST',f'/{key}/action',b'{"op":"quit"}',
                  {'Origin':'http://127.0.0.1:'+port,'Content-Type':'application/json'})
        if c.getresponse().status!=200:
            raise RuntimeError('Quit CamForFree manually and retry.')
    for _ in range(100):
        time.sleep(.25)
        if not running(state):
            time.sleep(.6)
            return
    raise RuntimeError('CamForFree is still running. Quit it and retry.')


def uninstall(root,home,mac,preview=False):
    if not all((root/n).is_file() for n in ('main.py','recorder.py','locales.txt')):
        raise RuntimeError('Keep the uninstaller with the CamForFree files.')
    state = home/'.camforfree'
    for path in (state,state/'running',state/'dashboard.url'):
        if not safe(path,home):
            raise RuntimeError('Unexpected link in application settings. Nothing removed.')
    items = plan(root,home,mac)
    print('CamForFree | Uninstall\n')
    print('The recorder will stop. Local sign-in and preferences will be removed.')
    print('Recordings and snapshots are kept in',home/'blink')
    print('System Python, your Blink account and unrelated files are kept.')
    print('\nRemoval list:')
    for path,base,digest in items:
        print('  ',path)
    if preview or not items:
        print('No changes made.')
        return
    if input('\nType UNINSTALL to proceed, or press Enter to cancel: ').strip()!='UNINSTALL':
        print('Cancelled. No changes made.')
        return
    stop(state)
    dirs=set()
    remove_launcher = False
    # Leave the uninstall scripts available if earlier cleanup fails.
    last = {'uninstall.py','Uninstall Mac.command','Uninstall Windows.cmd','uninstall-files.txt'}
    for path,base,digest in sorted(items,key=lambda item:item[0].name in last):
        if not safe(path,base) or not path.exists():
            continue
        if digest and not matches(path,digest):
            continue
        if os.name=='nt' and path==root/'Uninstall Windows.cmd':
            # cmd.exe must finish reading the launcher before it can be deleted.
            remove_launcher = True
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        if base==root:
            dirs.update(p for p in path.parents if p!=root and p.is_relative_to(root))
    for folder in sorted(dirs,key=lambda p:len(p.parts),reverse=True):
        if safe(folder,root):
            with contextlib.suppress(OSError):
                folder.rmdir()
    with contextlib.suppress(OSError):
        state.rmdir()
    print('CamForFree removed. Your recordings are still in',home/'blink')
    return remove_launcher


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    try:
        if uninstall(Path(__file__).resolve().parent,Path.home(),sys.platform=='darwin',args.preview):
            sys.exit(10)  # ask the Windows launcher to remove itself as its last action
    except (EOFError,KeyboardInterrupt):
        sys.exit('Stopped.')
    except (OSError,ValueError,RuntimeError,http.client.HTTPException) as exc:
        sys.exit(f'Uninstall incomplete. {exc}')
