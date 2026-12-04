"""Package tracked source, pinned toolkit source, and the owned Companion only.

No original files, native game executable, or generated translations are copied.
The package supports Companion-first import/build without a Git installation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile
ROOT=Path(__file__).resolve().parents[1]

def tracked(repo):
    return subprocess.check_output(['git','ls-files','-z'],cwd=repo).decode().split('\0')[:-1]

def main():
    ap=argparse.ArgumentParser();ap.add_argument('output');ap.add_argument('--allow-dirty',action='store_true');a=ap.parse_args()
    dirty=bool(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip())
    if dirty and not a.allow_dirty:raise SystemExit('Commit the source before packaging a public build')
    output=Path(a.output).resolve();output.parent.mkdir(parents=True,exist_ok=True)
    if not (ROOT/'Companion/mickey-abc.Companion.exe').is_file():raise SystemExit('Publish Companion first')
    forbidden={v['sha256'] for v in json.loads((ROOT/'asset-manifest.json').read_text())['files'].values()}
    forbidden.add('3efb943390b86e4b5974b6745b247399d96448881384823781b24acf9652f74f')
    members={}
    for relative in tracked(ROOT):
        p=ROOT/relative
        if p.is_file():members[relative]=p
    for submodule in ['tools/pcrecomp','third_party/companion_launcher']:
        for relative in tracked(ROOT/submodule):
            p=ROOT/submodule/relative
            if p.is_file():members[submodule+'/'+relative]=p
    for p in (ROOT/'Companion').rglob('*'):
        if p.is_file() and p.suffix.lower()!='.pdb':members[p.relative_to(ROOT).as_posix()]=p
    for name,p in members.items():
        if name.split('/')[0].lower() in {'game','game_data','generated','work','.local'}:raise SystemExit('Forbidden package path '+name)
        if hashlib.sha256(p.read_bytes()).hexdigest() in forbidden:raise SystemExit('Original game material: '+name)
        if p.suffix.lower() in {'.exe','.dll'} and not name.startswith('Companion/'):raise SystemExit('Unexpected executable '+name)
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,p in sorted(members.items()):archive.write(p,name)
    receipt=dict(dirtySource=dirty,file=output.name,sha256=hashlib.sha256(output.read_bytes()).hexdigest(),files=len(members),bytes=output.stat().st_size,sourceCommit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),originalGameFiles=0,generatedGameFiles=0,nativeGameExecutables=0)
    output.with_suffix('.receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
if __name__=='__main__':main()
