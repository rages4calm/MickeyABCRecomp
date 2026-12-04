"""Verify the launcher-free game and the managed Stop action with silent drivers."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import time

TITLE = "e507f0029c6f2c679b012cd7c0a2381b70989b1eeddb26918478fcf247d2ca93"


def verify(install, out):
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
               MICKEY_COMPANION_DATA=str(out / "preferences"))
    launch = dict(cwd=out, env=env, creationflags=subprocess.CREATE_NO_WINDOW,
                  stdin=subprocess.DEVNULL)
    exe = install / "Game/MickeyABC.exe"
    shim = install / "Companion/mickey-abc.Companion.exe"
    cmd = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
    if "Mickey's ABC's native game" not in subprocess.check_output(
            [exe, "--help"], **launch, text=True):
        raise ValueError("The native executable did not show its options.")
    for label, prefix in [("native", [exe]), ("batch", [cmd, "/d", "/c", "Play.cmd"]),
                          ("managed", [shim])]:
        shot = out / (label + ".bmp")
        opts = ["--no-launcher", "--headless", "--seconds", "3", "--music-volume", "50",
                "--original", "--screenshot", str(shot)]
        # cmd's /c parser must see the script path as one quoted command,
        # including when an installation and its caller both contain spaces.
        args = prefix + opts if label != "batch" else (
            f'"{cmd}" /d /s /c "' + subprocess.list2cmdline([str(install / "Play.cmd"), *opts]) + '"')
        result = subprocess.run(args, **launch, capture_output=True, timeout=25)
        log = result.stdout + result.stderr
        (out / (label + ".log")).write_bytes(log)
        if result.returncode or b"status=0" not in log:
            raise ValueError(f"{label} failed: {log[-1024:]!r}")
        bmp = shot.read_bytes()
        pixels = bmp[struct.unpack_from("<I", bmp, 10)[0]:]
        if hashlib.sha256(pixels).hexdigest() != TITLE:
            raise ValueError(f"{label} showed different title pixels.")

    with (out / "managed-stop.log").open("wb") as stream, subprocess.Popen(
            [shim, "--no-launcher", "--headless", "--seconds", "60"], **launch,
            stdout=stream, stderr=stream) as wrapper:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        child = None
        try:
            ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
            query = (f'(Get-CimInstance Win32_Process -Filter "ParentProcessId = {wrapper.pid} '
                     'AND Name = \'MickeyABC.exe\'").ProcessId')
            for _ in range(8):
                pid = subprocess.check_output([ps, "-NoProfile", "-Command", query],
                                              **launch, text=True, timeout=12).strip()
                if pid:
                    child = kernel.OpenProcess(0x100000, False, int(pid))
                    break
                time.sleep(0.15)
            if not child or kernel.WaitForSingleObject(child, 0) != 258:
                raise ValueError("A running native child was required for the Stop check.")
            wrapper.terminate()
            wrapper.wait(5)
            if kernel.WaitForSingleObject(child, 5000) != 0:
                raise ValueError("Stopping the managed wrapper left its game running.")
        finally:
            if wrapper.poll() is None:
                wrapper.kill()
            if child:
                kernel.CloseHandle(child)
    receipt = dict(native=True, batch=True, managed=True, title=TITLE, stopClosedNativeChild=True)
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--install", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    verify(args.install.resolve(), args.output.resolve())
