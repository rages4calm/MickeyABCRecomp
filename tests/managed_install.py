"""Privately prepare a public player ZIP and verify its managed direct-play commands."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from hidden_run import run


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(package, originals, out):
    out = out.resolve()
    if not any(out.is_relative_to(ROOT / name) for name in ('.local', 'work')):
        raise ValueError('Use a fresh directory under .local or work for private game evidence.')
    out.mkdir(parents=True, exist_ok=False)
    install = out/'Game installation'
    with zipfile.ZipFile(package) as archive:
        archive.extractall(install)
    profile = json.loads((install/'recomplauncher.json').read_text(encoding='utf-8-sig'))
    data = install/'recompdata'
    media = out/'Player media'
    media.mkdir()
    if originals.is_file():
        source = media/('My original game'+originals.suffix)
        shutil.copyfile(originals, source)
    else:
        source = media/'My original game folder'
        source.mkdir()
        files = json.loads((install/'asset-manifest.json').read_text())['files']
        for name in files:
            shutil.copyfile(originals/name, source/name)

    def fill(value):
        return value.replace('{data}', str(data)).replace('{install}', str(install)).replace('{input:game}', str(source))

    def launch(section, label, extra=(), use_source=True):
        spec = profile[section]
        program = next(install/p for p in spec['program'] if (install/p).is_file())
        args = [fill(arg) for arg in spec['args'] if use_source or '{input:game}' not in arg]
        system = Path(os.environ['SYSTEMROOT'])/'System32'
        env = dict(LOCALAPPDATA=str(out/'Local AppData'), RECOMPLAUNCHER='1',
                   RECOMPLAUNCHER_DATA=str(data), PATH=str(system)+';'+str(system/'WindowsPowerShell/v1.0'))
        env.update({k: fill(v) for k,v in spec.get('env', {}).items()})
        code = run([program, *args, *extra], program.parent, out/label, 600 if section=='prepare' else 20, env)
        log = (out/label/'process.log').read_text(errors='replace')
        if code:
            raise RuntimeError(f'{label} exited {code}: {log[-1800:]}')
        return log

    setup_log = launch('prepare', 'setup')
    progress = [float(line.split()[1]) for line in setup_log.splitlines() if line.startswith('progress ')]
    if len(set(progress)) < 5 or progress != sorted(progress) or progress[-1] != 1:
        raise RuntimeError(f'Managed setup did not report its build stages: {progress}')
    done = [Path(fill(p)) for p in profile['prepare']['done']]
    old_times = [p.stat().st_mtime_ns for p in done]
    retained = Path(fill(profile['folders']['game'][0]['path']))
    manifest = json.loads((install/'asset-manifest.json').read_text())['files']
    if any(sha(retained/name)!=f['sha256'] for name,f in manifest.items()):
        raise RuntimeError('The retained game files do not match the supported edition.')
    # Simulate removing external media. All subsequent reads must use the retained import.
    source.rename(media/'Removed source')
    launch('prepare', 'repeat', use_source=False)
    if [p.stat().st_mtime_ns for p in done] != old_times:
        raise RuntimeError('An unchanged managed build was rebuilt.')

    prefs = Path(fill(profile['config'][0]['file'][0]['path']))
    prefs.parent.mkdir(parents=True, exist_ok=True)
    settings = {key: json.loads(value) for setting in profile['settings']
                for key,value in setting['defaults'].items()}
    settings['game.speed'] = '1.5'
    prefs.write_text(json.dumps(settings))
    screenshot = out/'native title.bmp'
    log = launch('start', 'direct-play', ['--headless','--seconds','3','--screenshot',str(screenshot)])
    bitmap = screenshot.read_bytes()
    pixels = bitmap[struct.unpack_from('<I', bitmap, 10)[0]:]
    title = hashlib.sha256(pixels).hexdigest()
    if title != 'e507f0029c6f2c679b012cd7c0a2381b70989b1eeddb26918478fcf247d2ca93':
        raise RuntimeError('Direct Play did not show the reviewed shaded title.')
    if 'status=0' not in log or 'speed=1.50' not in log:
        raise RuntimeError('The native process did not receive managed settings.')

    # The SDK asks for preparation again if a declared output goes missing.
    atlas = install/'generated/indoor-rooms.bin'
    expected = sha(atlas)
    atlas.rename(out/'previous atlas.bin')
    launch('prepare', 'repair', use_source=False)
    if sha(atlas) != expected or not all(p.is_file() for p in done):
        raise RuntimeError('Missing native output did not recover using the retained game.')
    receipt = dict(package=sha(package), retained=len(manifest), title=title, speed=1.5,
                   repeatPreservedOutputs=True, repairFromRetained=True,
                   scope='Release manifest commands on an invisible Windows desktop with privately supplied originals')
    (out/'receipt.json').write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('package', type=Path)
    ap.add_argument('originals', type=Path)
    ap.add_argument('output', type=Path)
    a = ap.parse_args()
    verify(a.package.resolve(), a.originals.resolve(), a.output)
