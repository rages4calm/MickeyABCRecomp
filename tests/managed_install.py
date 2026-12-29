"""Privately prepare a public player ZIP and verify its managed setup and Companion commands."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from hidden_run import run


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def companion_play(profile, install, data, out):
    """Start the profile's program as the client does and press Play in Companion."""
    def fill(value):
        return value.replace('{data}', str(data)).replace('{install}', str(install))

    spec = profile['start']
    if '--no-launcher' in spec['args'] or 'settings' in profile or 'config' in profile:
        raise RuntimeError('The managed launch must open Companion, the only place for settings.')
    prefs = Path(fill(profile['saves'][0]))
    prefs.parent.mkdir(parents=True, exist_ok=True)
    # The format the client's own settings page wrote before Companion took over.
    saved = json.dumps({'game.speed': '1.5', 'display.window': '960x720', 'audio.music_volume': '50',
                        'display.widescreen': False, 'qa.unrelated': 'keep'}, indent=2).encode()
    prefs.write_bytes(saved)
    program = next(install/p for p in spec['program'] if (install/p).is_file())
    env = dict(LOCALAPPDATA=str(out.parent/'Local AppData'), RECOMPLAUNCHER='1', RECOMPLAUNCHER_DATA=str(data))
    env.update({k: fill(v) for k,v in spec.get('env', {}).items()})
    receipt = out/'companion.json'
    code = run([sys.executable, ROOT/'tests/companion_play.py', receipt, program, *map(fill, spec['args'])],
               program.parent, out, 90, env)
    if code:
        raise RuntimeError(f'Companion check exited {code}: ' + (out/'process.log').read_text(errors='replace')[-1800:])
    result = json.loads(receipt.read_text())
    expected = ('--speed 1.5', '--window 960x720', '--music-volume 50', str(install/'game_data/vga'))
    if any(value not in result['game'] for value in expected) or '--widescreen' in result['game']:
        raise RuntimeError(f'Play did not use the existing preferences: {result}')
    if prefs.read_bytes() != saved:
        raise RuntimeError('Opening Companion changed the existing preferences.')
    return result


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

    def prepare(label, use_source=True):
        spec = profile['prepare']
        program = next(install/p for p in spec['program'] if (install/p).is_file())
        args = [fill(arg) for arg in spec['args'] if use_source or '{input:game}' not in arg]
        system = Path(os.environ['SYSTEMROOT'])/'System32'
        env = dict(LOCALAPPDATA=str(out/'Local AppData'), RECOMPLAUNCHER='1',
                   RECOMPLAUNCHER_DATA=str(data), PATH=str(system)+';'+str(system/'WindowsPowerShell/v1.0'))
        env.update({k: fill(v) for k,v in spec.get('env', {}).items()})
        code = run([program, *args], program.parent, out/label, 600, env)
        log = (out/label/'process.log').read_text(errors='replace')
        if code:
            raise RuntimeError(f'{label} exited {code}: {log[-1800:]}')
        return log

    setup_log = prepare('setup')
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
    prepare('repeat', use_source=False)
    if [p.stat().st_mtime_ns for p in done] != old_times:
        raise RuntimeError('An unchanged managed build was rebuilt.')

    opened = companion_play(profile, install, data, out/'companion')

    # The SDK asks for preparation again if a declared output goes missing.
    atlas = install/'generated/indoor-rooms.bin'
    expected = sha(atlas)
    atlas.rename(out/'previous atlas.bin')
    prepare('repair', use_source=False)
    if sha(atlas) != expected or not all(p.is_file() for p in done):
        raise RuntimeError('Missing native output did not recover using the retained game.')
    receipt = dict(package=sha(package), retained=len(manifest), companion=opened,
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
