"""Validate and transactionally import a folder/ZIP containing the shaded edition."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import uuid
import zipfile
ROOT=Path(__file__).resolve().parents[1]
def validate(directory):
    manifest=json.loads((ROOT/'asset-manifest.json').read_text())
    if Path(directory).is_file() and zipfile.is_zipfile(directory):
        with zipfile.ZipFile(directory) as archive:
            entries=zip_entries(archive,manifest['files'])
            return [f'Missing or different edition: {name}' for name,meta in manifest['files'].items()
                    if name not in entries or entries[name].file_size!=meta['size']
                    or hashlib.sha256(archive.read(entries[name])).hexdigest()!=meta['sha256']]
    errors=[]
    for name,expected in manifest['files'].items():
        path=Path(directory)/name
        if not path.is_file():errors.append(f'Missing {name}')
        elif path.stat().st_size!=expected['size'] or hashlib.sha256(path.read_bytes()).hexdigest()!=expected['sha256']:errors.append(f'Different edition or damaged file: {name}')
    return errors
def zip_entries(archive,names):
    entries={}
    for item in archive.infolist():
        name=Path(item.filename.replace('\\','/')).name.upper()
        if not item.is_dir() and name in names:
            if name in entries:raise ValueError(f'ZIP has ambiguous duplicate {name}; choose one extracted game folder')
            entries[name]=item
    return entries

def import_game(source,target=None):
    source=Path(source).resolve()
    target=(target or ROOT/'game_data/vga').resolve()
    if source==target:
        errors=validate(source)
        if errors:raise ValueError('\n'.join(errors))
        return target
    target.parent.mkdir(parents=True,exist_ok=True)
    stage=target.parent/('.mickey-import-'+uuid.uuid4().hex)
    stage.mkdir(parents=True)
    names=json.loads((ROOT/'asset-manifest.json').read_text())['files']
    try:
        if source.is_file() and zipfile.is_zipfile(source):
            with zipfile.ZipFile(source) as archive:
                for name,item in zip_entries(archive,names).items():
                    if item.file_size!=names[name]['size']:raise ValueError(f'Different edition or damaged file: {name}')
                    (stage/name).write_bytes(archive.read(item))
        elif source.is_dir():
            entries={p.name.upper():p for p in source.iterdir() if p.is_file()}
            for name in names:
                if name in entries:shutil.copyfile(entries[name],stage/name)
        else:raise ValueError('Choose the original game folder or its ZIP archive')
        errors=validate(stage)
        if errors:raise ValueError('This needs the shaded VGA package containing MICKPVGA.EXE, not MICKEY.EXE.\n'+'\n'.join(errors[:12]))
        if target.is_dir() and not validate(target):return target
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
    except (ValueError,zipfile.BadZipFile) as e:
        print(f'Setup stopped: {e}')
        reason='Choose the complete shaded DOS game folder or .zip containing MICKPVGA.EXE and SB15.DRV.'
        if os.environ.get('RECOMPLAUNCHER')=='1':print('wrong-input game '+reason)
        else:print(reason)
        return 1
    except OSError as e:print(f'Setup stopped: {e}');return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
