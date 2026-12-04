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
import subprocess
import os
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]

def same_scene(actual,area):
    # Compare an original 320-pixel background band inside either viewport.
    # Only irreversible hashes are published; no original pixels are bundled.
    expected=json.loads((ROOT/'profiles/activity-scenes.json').read_text())[area]['sha256']
    image=Image.open(actual).convert('RGB')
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
    ap.add_argument('--letter-case',choices=['upper','lower'],default='upper')
    ap.add_argument('--output',default='work/activities-ready')
    a=ap.parse_args();out=ROOT/a.output;out.mkdir(parents=True,exist_ok=True)
    areas=['house','fair'] if a.area=='all' else [a.area]
    def run(case):
        area,letter=case;folder=out/area/letter;folder.mkdir(parents=True,exist_ok=True)
        frames=folder/'frames';frames.mkdir(exist_ok=True)
        sequence=('w' if area=='house' else 'wf')+letter
        cmd=[str(ROOT/a.exe),'--headless','--seconds',str(a.seconds),'--speed',a.speed,'--activities',sequence,'--scenario-dir',str(folder),'--capture-dir',str(frames),'--screenshot',str(folder/'final.bmp')]
        cmd+=['--keys',' u' if a.letter_case=='upper' else ' l']
        if a.widescreen:cmd.append('--widescreen')
        env=dict(os.environ,SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy')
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
        scene_ok,offset=same_scene(folder/prelude,area) if (folder/prelude).exists() else (False,None)
        expanded=Image.open(folder/prelude).width>=392 if (folder/prelude).exists() else False
        misses=[list(map(lambda x:int(x,16),m)) for m in re.findall(r'STATIC MISS ([0-9A-F]+):([0-9A-F]+)',log)]
        passed=status==0 and complete==list(sequence) and acknowledged==list(sequence) and scene_ok and (expanded or not a.widescreen)
        return dict(area=area,letter=letter,letterCase=a.letter_case,passed=passed,status=status,acknowledged=acknowledged,completed=complete,preludeSceneVerified=scene_ok,nativeImageOffset=offset,expandedView=expanded,misses=misses,elapsedMs=events[-1]['time_ms'] if events else None)
    results=[]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for future in as_completed([pool.submit(run,(area,letter)) for area in areas for letter in a.letters]):
            r=future.result();results.append(r);print(json.dumps(r),flush=True)
            (out/'report.json').write_text(json.dumps(sorted(results,key=lambda x:(x['area'],x['letter'])),indent=2))
    return any(not r['passed'] for r in results)
if __name__=='__main__':raise SystemExit(main())
