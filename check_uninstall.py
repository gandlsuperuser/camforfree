"""Exercise the actual double-click launcher against an isolated release copy."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp).resolve()
    root = home/'CamForFree Test'
    root.mkdir()
    env = dict(os.environ,HOME=str(home),USERPROFILE=str(home),CI='true')
    base = sys._base_executable
    check = subprocess.check_output([base,'-I','-c','from pathlib import Path;print(Path.home())'],
                                    env=env,text=True)
    assert Path(check.strip()).resolve()==home
    for line in (source/'uninstall-files.txt').read_text().splitlines():
        name=line.split('  ',1)[1]
        assert '..' not in Path(name).parts and not Path(name).is_absolute()
        (root/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source/name,root/name)
    shutil.copy2(source/'uninstall-files.txt',root)
    windows = os.name=='nt'
    shortcut = home/'Desktop/CamForFree.lnk'
    venv = root/('.venv-win' if windows else '.venv')
    subprocess.run([base,'-m','venv','--without-pip',str(venv)],env=env,check=True)
    if windows:
        shortcut.parent.mkdir(exist_ok=True)
        subprocess.run([base,'-I','-B','windows_shortcut.py'],cwd=root,env=env,check=True)
        assert shortcut.is_file() and (venv/'shortcut.sha256').is_file()
    launcher = ['cmd.exe','/d','/c','call "Uninstall Windows.cmd"'] if windows else ['bash','Uninstall Mac.command']
    state=home/'.camforfree'
    state.mkdir()
    (state/'settings.json').write_text('{}')
    video=home/'blink'/'video.mp4'
    video.parent.mkdir()
    video.write_bytes(b'keep')
    (root/'my-file.txt').write_text('preserve')
    def run(text):
        command = 'cmd.exe /d /c call "Uninstall Windows.cmd"' if windows else launcher
        subprocess.run(command,cwd=root,env=env,text=True,input=text+'\n',check=True,timeout=45)
    run('cancel')
    assert venv.is_dir() and (root/'main.py').exists()
    run('UNINSTALL')
    assert not shortcut.exists()
    assert not venv.exists() and not state.exists()
    assert video.read_bytes()==b'keep'
    assert [p.name for p in root.iterdir()]==['my-file.txt'],list(root.iterdir())
    print('Verified cancellation, removal and preservation of unrelated files.')
