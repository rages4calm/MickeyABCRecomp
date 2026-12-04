"""Bounded developer bring-up: rebuild static code for observed missing targets.

Never interprets a missing instruction. Every new target requires a fresh C
compile and a new process. Stops on success, a repeated miss, or 40 rebuilds.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import hashlib
import os
ROOT=Path(__file__).resolve().parents[1]
def run(args):
    return subprocess.run(args,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=dict(os.environ,SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy'))
def main():
    seedfile=ROOT/'work/seeds.json'
    seeds={tuple(x) for x in json.loads(seedfile.read_text())} if seedfile.exists() else set()
    for iteration in range(40):
        for cmd in ([sys.executable,'tools/lift_mickey.py'],['cmake','--build','build','-j','8']):
            r=run(cmd)
            if r.returncode:print(r.stdout);return r.returncode
        r=run(['build/MickeyABC.exe','--headless','--seconds','8']+sys.argv[1:])
        print(f'Pass {iteration+1}: {r.stdout}',flush=True)
        (ROOT/'work/last-run.log').write_text(r.stdout)
        profile_path=ROOT/'recomp.json';profile=json.loads(profile_path.read_text())
        for file,load,reloc in re.findall(r'\[DOS load\].*file=(\S+) params=\S+ load=([0-9A-F]+) reloc=([0-9A-F]+)',r.stdout):
            source=ROOT/file
            desc=dict(file=source.name,load_segment=int(load,16),relocation_segment=int(reloc,16),sha256=hashlib.sha256(source.read_bytes()).hexdigest())
            if desc not in profile['drivers']:profile['drivers'].append(desc)
        profile['indirect_targets']=sorted(seeds)
        profile_path.write_text(json.dumps(profile,indent=2))
        if r.returncode!=2:return r.returncode
        m=re.search(r'STATIC MISS ([0-9A-F]+):([0-9A-F]+)',r.stdout)
        if not m:return r.returncode
        seed=tuple(int(x,16) for x in m.groups())
        if seed[0]<0x110 or seed[0]>=0xa000:raise SystemExit(f'Invalid code target {seed}; fix the owning service')
        if seed in seeds:raise SystemExit(f'Repeated static miss {seed}')
        seeds.add(seed);seedfile.write_text(json.dumps(sorted(seeds),indent=2))
        profile['indirect_targets']=sorted(seeds);profile_path.write_text(json.dumps(profile,indent=2))
    raise SystemExit('40 rebuild bound reached')
if __name__=='__main__':sys.exit(main())
