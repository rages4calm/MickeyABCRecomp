"""Open Companion as a launcher would, press Play, and report the game it starts.

Only run this through tools/hidden_run.py: the windows and the button press then
stay on a separate, invisible desktop with silent SDL drivers.
"""
import ctypes
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import subprocess
import sys
import time

U = ctypes.WinDLL('user32', use_last_error=True)
CALLBACK = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
U.EnumWindows.argtypes = [CALLBACK, W.LPARAM]
U.EnumChildWindows.argtypes = [W.HWND, CALLBACK, W.LPARAM]
U.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
U.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int]
U.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
U.IsWindowVisible.argtypes = U.IsWindowEnabled.argtypes = [W.HWND]
BM_CLICK, WM_CLOSE = 0x00F5, 0x0010


def text(hwnd):
    buffer = ctypes.create_unicode_buffer(512)
    U.GetWindowTextW(hwnd, buffer, 512)
    return buffer.value


def windows(pid):
    found = []
    def visit(hwnd, _):
        owner = W.DWORD()
        U.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and U.IsWindowVisible(hwnd) and text(hwnd):
            found.append(hwnd)
        return True
    U.EnumWindows(CALLBACK(visit), 0)
    return found


def children(hwnd):
    found = []
    def visit(child, _):
        found.append(child)
        return True
    U.EnumChildWindows(hwnd, CALLBACK(visit), 0)
    return found


def games(pid):
    shell = Path(os.environ['SYSTEMROOT'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    query = (f'Get-CimInstance Win32_Process -Filter "ParentProcessId = {pid} AND Name = \'MickeyABC.exe\'" | '
             'ForEach-Object { "$($_.ProcessId)`t$($_.CommandLine)" }')
    result = subprocess.run([shell, '-NoProfile', '-Command', query], capture_output=True, text=True,
                            timeout=20, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    return [line.split('\t', 1) for line in result.stdout.splitlines() if '\t' in line]


def main(receipt, command):
    companion = subprocess.Popen(command, cwd=Path(command[0]).parent)
    started = []
    try:
        deadline = time.monotonic()+30
        while not (shown := windows(companion.pid)):
            if companion.poll() is not None:
                raise RuntimeError(f'Companion exited with {companion.returncode} without opening a window.')
            if time.monotonic() > deadline:
                raise RuntimeError('Companion did not open a window.')
            time.sleep(0.2)
        title = text(shown[0])
        time.sleep(2)
        if games(companion.pid):
            raise RuntimeError('The game started before Play was pressed.')
        # The page link and the action share this label. The link only reopens the
        # page, and the action is disabled once a game is running.
        for index in range(4):
            plays = [c for c in children(shown[0]) if text(c).replace('&', '') == 'Play'
                     and U.IsWindowVisible(c) and U.IsWindowEnabled(c)]
            if index < len(plays):
                U.PostMessageW(plays[index], BM_CLICK, 0, 0)
                time.sleep(2)
                if started := games(companion.pid):
                    break
        if len(started) != 1:
            labels = [text(c) for c in children(shown[0]) if text(c)]
            raise RuntimeError(f'Expected one game after pressing Play, got {started}. Window text: {labels}')
        time.sleep(2)
        if [g[0] for g in games(companion.pid)] != [started[0][0]]:
            raise RuntimeError('The game did not keep running.')
        game = started[0][1]
        subprocess.run(['taskkill', '/F', '/PID', started[0][0]], capture_output=True, check=True)
        started = []
        time.sleep(1)
        U.PostMessageW(shown[0], WM_CLOSE, 0, 0)
        code = companion.wait(15)
        if code:
            raise RuntimeError(f'Companion closed with {code}.')
        receipt.write_text(json.dumps(dict(window=title, game=game), indent=2))
    finally:
        for pid, _ in started:
            subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True)
        if companion.poll() is None:
            companion.kill()


if __name__ == '__main__':
    main(Path(sys.argv[1]), sys.argv[2:])
