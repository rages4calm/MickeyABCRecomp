"""Validate and transactionally import installed files or original archival disks."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import sys
import uuid
import zipfile
ROOT=Path(__file__).resolve().parents[1]
# The portable embedded Python deliberately excludes the script folder from sys.path.
sys.path.insert(0,str(ROOT/'tools'))
from original_media import read_source
def validate(directory):
    names=json.loads((ROOT/'asset-manifest.json').read_text())['files']
    return validate_files(read_source(directory,names),names)

def validate_installed(directory):
    manifest=json.loads((ROOT/'asset-manifest.json').read_text())
    errors=[]
    for name,expected in manifest['files'].items():
        path=Path(directory)/name
        if not path.is_file():errors.append(f'Missing {name}')
        elif path.stat().st_size!=expected['size'] or hashlib.sha256(path.read_bytes()).hexdigest()!=expected['sha256']:errors.append(f'Different edition or damaged file: {name}')
    return errors
def validate_files(files,names):
    return [f'Missing or different edition: {name}' for name,meta in names.items()
            if name not in files or len(files[name])!=meta['size']
            or hashlib.sha256(files[name]).hexdigest()!=meta['sha256']]

def import_game(source,target=None):
    source=Path(source).resolve()
    target=(target or ROOT/'game_data/vga').resolve()
    if source==target:
        errors=validate_installed(source)
        if errors:raise ValueError('\n'.join(errors))
        return target
    target.parent.mkdir(parents=True,exist_ok=True)
    stage=target.parent/('.mickey-import-'+uuid.uuid4().hex)
    stage.mkdir(parents=True)
    names=json.loads((ROOT/'asset-manifest.json').read_text())['files']
    try:
        files=read_source(source,names)
        errors=validate_files(files,names)
        if errors:raise ValueError('This needs the complete shaded DOS edition containing MICKPVGA.EXE and SB15.DRV.\n'+'\n'.join(errors[:12]))
        for name,raw in files.items():(stage/name).write_bytes(raw)
        if target.is_dir() and not validate_installed(target):return target
        backup=None
        if target.exists():
            backup=target.parent/('.mickey-backup-'+uuid.uuid4().hex)
            os.replace(target,backup)
        try:os.replace(stage,target)
        except BaseException:
            if backup:os.replace(backup,target)
            raise
        return target
    finally:
        if stage.exists():shutil.rmtree(stage)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('source');ap.add_argument('--check',action='store_true')
    ap.add_argument('--keep-managed',action='store_true',help='Retain verified originals for managed updates')
    a=ap.parse_args()
    try:
        if a.check:
            errors=validate(a.source)
            if errors:raise ValueError('\n'.join(errors))
            print('All 102 original game files match the supported edition.')
        else:
            target=None
            if a.keep_managed:
                data=os.environ.get('RECOMPLAUNCHER_DATA')
                if not data:raise ValueError('Managed data directory is missing')
                target=Path(data)/'original-vga'
            print('Imported verified game files to',import_game(a.source,target))
    except (ValueError,zipfile.BadZipFile,RuntimeError,UnicodeError) as e:
        print(f'Setup stopped: {e}')
        reason='Select the complete original .7z download, a game ZIP or the shaded DOS folder containing MICKPVGA.EXE and SB15.DRV.'
        if os.environ.get('RECOMPLAUNCHER')=='1':print('wrong-input game '+reason)
        else:print(reason)
        return 1
    except OSError as e:print(f'Setup stopped: {e}');return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
