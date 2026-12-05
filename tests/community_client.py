"""Exercise a release through the real community client on a disposable Windows runner.

WebView2 requires the runner's regular desktop. This process-level launch check
is restricted to GitHub-hosted Windows. Forms page checks run on a second,
invisible desktop through tools/hidden_run.py. No original game files are needed.
"""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import time
import urllib.request
import zipfile


def check_easy_setup(game, game_id, command, call, manifest, client_data):
    def invoke(action, **args):
        return command(action, id=game_id, **args)

    setup = invoke('game_setup')
    if setup['inputs_error'] or setup['status']['ready'] or not setup['rebuilds']:
        raise RuntimeError(f'Unexpected fresh Easy Setup state: {setup}')
    if setup['kind'] != 'iso_or_folder' or not {'zip','7z'}.issubset(setup['copy_extensions']):
        raise RuntimeError(f'Wrong file picker formats: {setup}')
    settings = manifest['settings']
    if {item['id'] for item in settings} != {item['id'] for item in setup['settings']}:
        raise RuntimeError('Game-page controls do not match the release manifest.')
    prefs = game / 'recompdata/companion/mickey-abc/vga-1992-en/original/unseeded/settings.json'
    prefs.parent.mkdir(parents=True, exist_ok=True)
    prefs.write_text(json.dumps({'qa.unrelated': 'keep'}))
    expected = {'qa.unrelated': 'keep'}
    for item in settings:
        choice = len(item['choices'])-1
        invoke('set_game_setting', setting=item['id'], choice=choice)
        for key, value in item['choices'][choice]['set'].items():
            expected[key] = json.loads(value)
    if json.loads(prefs.read_text(encoding='utf-8-sig')) != expected:
        raise RuntimeError('Game-page settings did not preserve Companion JSON values and types.')

    shots = game / 'work/screenshots'
    shots.mkdir(parents=True, exist_ok=True)
    shot = shots / 'installer-test.bmp'
    # One authored black pixel in a 24-bit BMP; no original game image is used.
    shot_bytes = bytes.fromhex('424d3a000000000000003600000028000000010000000100000001001800'
                               '00000000040000000000000000000000000000000000000000000000')
    shot.write_bytes(shot_bytes)
    spots = {Path(s['path']).resolve() for s in invoke('saves_info')['spots']}
    if spots != {prefs.resolve(), shots.resolve()}:
        raise RuntimeError(f'Unexpected backup paths: {spots}')
    backed_up = invoke('saves_backup')
    if not backed_up or backed_up['files'] != 2:
        raise RuntimeError(f'Expected two player files in backup: {backed_up}')
    before = prefs.read_bytes()
    prefs.write_text('{"qa.modified":true}')
    shot.write_bytes(b'changed')
    restored = invoke('saves_restore', name=backed_up['name'])
    if not restored or prefs.read_bytes() != before or shot.read_bytes() != shot_bytes:
        raise RuntimeError('Local RecompLauncher restore did not restore both player files.')

    wrong = game.parent / 'wrong edition with spaces.zip'
    with zipfile.ZipFile(wrong, 'w') as archive:
        archive.writestr('README.txt', 'Authored invalid input for first-install validation.')
    seq = call('recent_events')['last']
    invoke('setup_copy', path=str(wrong))
    deadline = time.monotonic()+100
    while time.monotonic()<deadline:
        events = call('recent_events', {'since': seq})
        seq = events['last']
        for event in events['events']:
            if event['name'] != 'setup':
                continue
            try:
                progress = json.loads(event['payload'])
            except json.JSONDecodeError:
                # The client's event bridge shortens long error messages to 1,500 characters.
                if f'"id":"{game_id}"' not in event['payload'] or '"step":"error"' not in event['payload']:
                    continue
                progress = {'id': game_id, 'step': 'error', 'text': 'See verified prepare output'}
            if progress.get('id') != game_id:
                continue
            if progress.get('step') == 'done':
                raise RuntimeError('Client accepted the invalid game ZIP.')
            if progress.get('step') == 'error':
                if invoke('game_setup')['status']['ready'] or (game/'.local/native-build.id').exists():
                    raise RuntimeError('An unsuccessful setup left the game playable.')
                setup_output = (client_data/'setup-output'/f'{game_id}.log').read_text(errors='replace')
                if 'MICKPVGA.EXE' not in setup_output or 'Checking original files' not in setup_output:
                    raise RuntimeError(f'Could not confirm the actual importer rejected the ZIP: {setup_output[-1400:]}')
                if 'WRONG_INPUT|game|' not in progress['text'] or 'MICKPVGA.EXE' not in progress['text']:
                    raise RuntimeError(f'The Easy Setup error did not identify the correct edition: {progress}')
                return dict(settings=len(settings), backedUp=2, restored=restored,
                            prepareRejected=progress['text'], launchWithoutOriginal=False)
        time.sleep(0.5)
    raise RuntimeError('Client did not report the result of preparation.')


def process_image(pid):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        size = wintypes.DWORD(32768)
        path = ctypes.create_unicode_buffer(size.value)
        if not kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        return Path(path.value)
    finally:
        kernel.CloseHandle(handle)


def verify(client, game):
    if (os.environ.get('GITHUB_ACTIONS') != 'true' or
            os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            os.environ.get('RUNNER_OS') != 'Windows'):
        raise RuntimeError('Run this integration check on a disposable GitHub-hosted Windows runner.')
    if not (client.parent / 'portable').is_file() or (client.parent / 'data').exists():
        raise ValueError('Use a fresh portable client directory.')
    if (game / 'Game/MickeyABC.exe').exists():
        raise ValueError('Expected the public release before original-game import.')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    token = secrets.token_hex(32)
    env = dict(os.environ, RECOMPLAUNCHER_TEST_CONTROL=token,
               RECOMPLAUNCHER_TEST_CONTROL_PORT=str(port),
               WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--disable-gpu',
               WEBVIEW2_USER_DATA_FOLDER=str(client.parent / 'webview'))
    p = subprocess.Popen([client], cwd=client.parent, env=env, creationflags=subprocess.CREATE_NO_WINDOW)

    def call(tool, arguments=None):
        body = dict(jsonrpc='2.0', id=1, method='tools/call',
                    params=dict(name=tool, arguments=arguments or {}))
        request = urllib.request.Request(f'http://127.0.0.1:{port}/mcp', json.dumps(body).encode(),
                                         headers={'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=65) as response:
            result = json.load(response)['result']
        if result.get('isError'):
            raise RuntimeError(result['structuredContent'])
        return result['structuredContent']

    def command(action, **kwargs):
        return call('launcher_command', dict(name=action, args=kwargs))['result']

    try:
        deadline = time.monotonic() + 75
        while True:
            if p.poll() is not None:
                raise RuntimeError(f'Client exited with status {p.returncode}')
            try:
                state = call('launcher_status')
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)
        if Path(state['data_folder']).resolve() != (client.parent / 'data').resolve():
            raise RuntimeError('Client is not using its portable data folder.')
        added = command('dev_add', path=str(game))
        game_id = added['id']
        report = command('dev_check', id=game_id)
        if report['source'] != 'folder' or report['error'] or any(i['level']=='err' for i in report['items']):
            raise RuntimeError(report)
        manifest = json.loads((game/'recomplauncher.json').read_text(encoding='utf-8-sig'))
        if 'prepare' in manifest:
            return dict(client=state['version'], manifest=report['source'], gameId=game_id,
                        easySetup=check_easy_setup(game, game_id, command, call, manifest, Path(state['data_folder'])))
        command('play', id=game_id)
        for _ in range(30):
            running = next((row for row in call('launcher_status')['running'] if row['id']==game_id), None)
            if running and running.get('pid'):
                break
            time.sleep(0.5)
        else:
            raise RuntimeError('Client did not start Companion.')
        expected = game / 'Companion/mickey-abc.Companion.exe'
        if process_image(running['pid']).resolve() != expected.resolve():
            raise RuntimeError('Client started a different executable.')
        command('stop', id=game_id)
        return dict(client=state['version'], manifest=report['source'], launch=expected.name,
                    developerChecks=report['items'], gameId=game_id, portable=True)
    finally:
        if p.poll() is None:
            subprocess.run(['taskkill', '/T','/F','/PID',str(p.pid)], capture_output=True,
                           timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('client', type=Path)
    parser.add_argument('game', type=Path)
    parser.add_argument('receipt', type=Path)
    args = parser.parse_args()
    args.receipt.write_text(json.dumps(verify(args.client.resolve(), args.game.resolve()), indent=2))
