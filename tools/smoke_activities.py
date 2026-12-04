"""Bounded concurrent native smoke runs. Successful runs prove no static miss,
not that every animation was visually approved or every input was acted on.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
import re
import subprocess
import os
ROOT=Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--area',choices=['house','fair'],default='house');ap.add_argument('--letters',default='abcdefghijklmnopqrstuvwxyz');ap.add_argument('--jobs',type=int,default=4);ap.add_argument('--seconds',type=int,default=180);ap.add_argument('--exe',default='Game/MickeyABC.exe');ap.add_argument('--wake-wait',type=float,default=60);ap.add_argument('--fair-wait',type=float,default=90);ap.add_argument('--speed',default='1');a=ap.parse_args()
    minimum=3+a.wake_wait+(a.fair_wait+.6 if a.area=='fair' else 0)+10
    if a.seconds<minimum:ap.error(f'--seconds must be at least {minimum:.0f} for this input schedule')
    out=ROOT/'work/activity-scan'/a.area;out.mkdir(parents=True,exist_ok=True)
    def run(letter):
        sequence=' uw'+'~'*int(a.wake_wait/.6)+(('f'+'~'*int(a.fair_wait/.6)) if a.area=='fair' else '')+letter.lower()
        cmd=[str(ROOT/a.exe),'--headless','--seconds',str(a.seconds),'--speed',a.speed,'--keys',sequence,'--screenshot',str(out/(letter+'.bmp'))]
        env=dict(os.environ,SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy')
        r=subprocess.run(cmd,cwd=ROOT,env=env,creationflags=(0x08004000 if os.name=="nt" else 0),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=a.seconds+20)
        (out/(letter+'.log')).write_text(r.stdout)
        misses=[list(map(lambda x:int(x,16),m)) for m in re.findall(r'STATIC MISS ([0-9A-F]+):([0-9A-F]+)',r.stdout)]
        return dict(letter=letter,status=r.returncode,misses=misses)
    results=[]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for future in as_completed([pool.submit(run,x) for x in a.letters]):
            r=future.result();results.append(r);print(json.dumps(r),flush=True)
    (out/'report.json').write_text(json.dumps(sorted(results,key=lambda x:x['letter']),indent=2))
    return any(r['status'] for r in results)
if __name__=='__main__':raise SystemExit(main())
