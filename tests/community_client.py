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

    def command(name, **kwargs):
        return call('launcher_command', dict(name=name, args=kwargs))['result']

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
