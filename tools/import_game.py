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
    errors=[]
    for name,expected in manifest['files'].items():
        path=Path(directory)/name
        if not path.is_file():errors.append(f'Missing {name}')
        elif path.stat().st_size!=expected['size'] or hashlib.sha256(path.read_bytes()).hexdigest()!=expected['sha256']:errors.append(f'Different edition or damaged file: {name}')
    return errors
def import_game(source):
    source=Path(source).resolve();target=(ROOT/'game_data/vga').resolve()
    if source==target:
        errors=validate(source)
        if errors:raise ValueError('\n'.join(errors))
        return target
    stage=(ROOT/'.local'/('import-'+uuid.uuid4().hex)).resolve()
    assert stage.is_relative_to(ROOT.resolve()) and target.is_relative_to(ROOT.resolve())
    stage.mkdir(parents=True)
    names=json.loads((ROOT/'asset-manifest.json').read_text())['files']
    try:
        if source.is_file() and zipfile.is_zipfile(source):
            with zipfile.ZipFile(source) as archive:
                entries={}
                for item in archive.infolist():
                    name=Path(item.filename.replace('\\','/')).name.upper()
                    if not item.is_dir() and name in names:
                        if name in entries:raise ValueError(f'ZIP has ambiguous duplicate {name}; choose one extracted game folder')
                        entries[name]=item
                for name,item in entries.items():(stage/name).write_bytes(archive.read(item))
        elif source.is_dir():
            entries={p.name.upper():p for p in source.iterdir() if p.is_file()}
            for name in names:
                if name in entries:shutil.copyfile(entries[name],stage/name)
        else:raise ValueError('Choose the original game folder or its ZIP archive')
        errors=validate(stage)
        if errors:raise ValueError('This needs the shaded VGA package containing MICKPVGA.EXE, not MICKEY.EXE.\n'+'\n'.join(errors[:12]))
        target.parent.mkdir(exist_ok=True)
        backup=None
        if target.exists():
            backup=ROOT/'.local'/('game-backup-'+uuid.uuid4().hex)
            os.replace(target,backup)
        try:os.replace(stage,target)
        except BaseException:
            if backup:os.replace(backup,target)
            raise
        return target
    finally:
        if stage.exists():shutil.rmtree(stage)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('source');ap.add_argument('--check',action='store_true');a=ap.parse_args()
    try:
        if a.check:
            errors=validate(a.source)
            if errors:raise ValueError('\n'.join(errors))
            print('All 102 original game files match the supported edition.')
        else:print('Imported verified game files to',import_game(a.source))
    except (ValueError,OSError,zipfile.BadZipFile) as e:print(f'Setup stopped: {e}');return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
