import tempfile,subprocess,os
from pathlib import Path
from recorder import command,PROFILES
with tempfile.TemporaryDirectory() as tmp:
    for quality in PROFILES:
        args=command('demo',quality,60,quality)
        args.remove('-re')
        args[args.index('testsrc2=size=1280x720:rate=15')]='testsrc2=size=1920x1080:rate=15:duration=8'
        subprocess.run(args,cwd=tmp,stdout=subprocess.DEVNULL,check=True)
        path=next(Path(tmp).glob(quality+'*.mp4'))
        print(quality,path.stat().st_size,flush=True)
        subprocess.run(['ffprobe','-v','error','-show_entries','stream=width,height,avg_frame_rate',str(path)])
