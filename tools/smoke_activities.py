"""Run original alphabet activities only when the original input loop is ready.

Every process uses dummy video/audio, below-normal priority, a deadline,
keyboard acknowledgements, completion events, and before/after captures.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
import hashlib
from pathlib import Path
import re
import string
import subprocess
import os
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]

def compress_captures(folder):
    # Native captures are BMP. Keep the same display pixels and reduce the
    # disk cost of a rendered sweep from several gigabytes to a few hundred MB.
    for bmp in folder.rglob('*.bmp'):
        png=bmp.with_suffix('.png')
        with Image.open(bmp) as image:
            original=image.copy()
        original.save(png,compress_level=1)
        with Image.open(png) as saved:
            if saved.size!=original.size or saved.mode!=original.mode or saved.tobytes()!=original.tobytes():
                raise ValueError(f'Lossless capture verification failed for {bmp}')
        bmp.unlink()

def same_scene(actual,area,rendered=False):
    # Compare an original 320-pixel background band inside either viewport.
    # Only irreversible hashes are published; no original pixels are bundled.
    expected=json.loads((ROOT/'profiles/activity-scenes.json').read_text())[area]['sha256']
    with Image.open(actual) as capture:
        if rendered and capture.size!=(1280,720):
            return False,None
        image=capture.convert('RGB')
    if rendered:
        size=(392,184) if area=='house' else (426,200)
        image=image.resize(size,Image.Resampling.NEAREST)
    for x in range(image.width-320+1):
        if hashlib.sha256(image.crop((x,0,x+320,32)).tobytes()).hexdigest()==expected:return True,x
    return False,None

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--area',choices=['house','fair','all'],default='all')
    ap.add_argument('--letters',default='abcdefghijklmnopqrstuvwxyz')
    ap.add_argument('--jobs',type=int,default=4)
    ap.add_argument('--seconds',type=int,default=180)
    ap.add_argument('--exe',default='Game/MickeyABC.exe')
    ap.add_argument('--speed',default='2')
    ap.add_argument('--widescreen',action='store_true')
    ap.add_argument('--rendered',action='store_true',help='Capture expanded 1280x720 SDL software output on the dummy video driver')
    ap.add_argument('--letter-case',choices=['upper','lower'],default='upper')
    ap.add_argument('--output',default='work/activities-ready')
    a=ap.parse_args()
    if not a.letters or any(ch not in string.ascii_lowercase for ch in a.letters) or len(set(a.letters))!=len(a.letters):
        ap.error('--letters needs distinct lowercase letters a through z')
    if a.jobs<1 or a.seconds<1:
        ap.error('--jobs and --seconds must be positive')
    if a.rendered and not a.widescreen:
        ap.error('--rendered checks expanded presentation and requires --widescreen')
    out=ROOT/a.output
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        ap.error('Choose an empty output directory so evidence from separate runs cannot mix')
    exe=ROOT/a.exe
    exe_hash=hashlib.sha256(exe.read_bytes()).hexdigest()
    areas=['house','fair'] if a.area=='all' else [a.area]
    def run(case):
        area,letter=case;folder=out/area/letter;folder.mkdir(parents=True,exist_ok=True)
        frames=folder/'frames';frames.mkdir(exist_ok=True)
        sequence=('w' if area=='house' else 'wf')+letter
        presentation=['--hidden','--window','1280x720'] if a.rendered else ['--headless']
        cmd=[str(exe),*presentation,'--seconds',str(a.seconds),'--speed',a.speed,'--activities',sequence,'--scenario-dir',str(folder),'--capture-dir',str(frames),'--screenshot',str(folder/'final.bmp')]
        cmd+=['--keys',' u' if a.letter_case=='upper' else ' l']
        if a.widescreen:cmd.append('--widescreen')
        env=dict(os.environ,SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy',SDL_RENDER_DRIVER='software')
        env['PATH']=str(ROOT/'Game')+os.pathsep+env.get('PATH','')
        if a.rendered and (area,letter)==(areas[0],a.letters[0]):
            resources=out/'font-reference'
            resources.mkdir()
            env['MICKEY_ASSET_DUMP']=str(resources)
        try:
            r=subprocess.run(cmd,cwd=ROOT,env=env,creationflags=(0x08004000 if os.name=='nt' else 0),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=a.seconds+20)
            status=r.returncode;log=r.stdout
        except subprocess.TimeoutExpired as e:
            status=124;log=(e.stdout or b'').decode(errors='replace') if isinstance(e.stdout,bytes) else (e.stdout or '')
        (folder/'run.log').write_text(log)
        events=[json.loads(s) for s in (folder/'events.jsonl').read_text().splitlines()] if (folder/'events.jsonl').exists() else []
        complete=[x['letter'] for x in events if x['event']=='complete']
        acknowledged=[x['letter'] for x in events if x['event']=='ack']
        prelude='01-complete-w.bmp' if area=='house' else '02-complete-f.bmp'
        scene_ok,offset=same_scene(folder/prelude,area,a.rendered) if (folder/prelude).exists() else (False,None)
        expanded=False
        if (folder/prelude).exists():
            with Image.open(folder/prelude) as image:
                expanded=scene_ok if a.rendered else image.width>=392
        misses=[list(map(lambda x:int(x,16),m)) for m in re.findall(r'STATIC MISS ([0-9A-F]+):([0-9A-F]+)',log)]
        fallback=re.search(r'gameplay_fallback_frames=(\d+)',log)
        fallback_frames=int(fallback[1]) if fallback else None
        picture_ok=not a.widescreen or (expanded and fallback_frames==0)
        passed=status==0 and not misses and complete==list(sequence) and acknowledged==list(sequence) and scene_ok and picture_ok
        if a.rendered:
            compress_captures(folder)
        return dict(area=area,letter=letter,letterCase=a.letter_case,passed=passed,status=status,acknowledged=acknowledged,completed=complete,preludeSceneVerified=scene_ok,nativeImageOffset=offset,expandedView=expanded,gameplayFallbackFrames=fallback_frames,misses=misses,elapsedMs=events[-1]['time_ms'] if events else None,binarySha256=exe_hash,speed=float(a.speed),rendered=a.rendered)
    results=[]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for future in as_completed([pool.submit(run,(area,letter)) for area in areas for letter in a.letters]):
            r=future.result();results.append(r);print(json.dumps(r),flush=True)
            (out/'report.json').write_text(json.dumps(sorted(results,key=lambda x:(x['area'],x['letter'])),indent=2))
    return any(not r['passed'] for r in results)
if __name__=='__main__':raise SystemExit(main())
