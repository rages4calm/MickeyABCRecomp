"""Exercise SDL's actual output queue on an invisible desktop at 44.1 kHz.

The SDL disk driver writes to a local named pipe. A clock-paced reader acts
as a silent audio device and saves exactly what it received for comparison
with the native mix. Requires the SDL build with the disk driver enabled.
"""
import argparse
from array import array
import ctypes
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import re
from threading import Thread
import time
import wave

from hidden_run import run

ROOT = Path(__file__).resolve().parents[1]
RATE = 44100
PACKET = 512 * 2
KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)
KERNEL.CreateNamedPipeW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, W.DWORD,
                                   W.DWORD, W.DWORD, W.DWORD, ctypes.c_void_p]
KERNEL.CreateNamedPipeW.restype = W.HANDLE
KERNEL.ConnectNamedPipe.argtypes = [W.HANDLE, ctypes.c_void_p]
KERNEL.ReadFile.argtypes = [W.HANDLE, ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD), ctypes.c_void_p]
KERNEL.CloseHandle.argtypes = [W.HANDLE]


def capture_pipe(handle, destination, errors):
    try:
        if not KERNEL.ConnectNamedPipe(handle, None) and ctypes.get_last_error() != 535:
            raise ctypes.WinError(ctypes.get_last_error())
        buffer = ctypes.create_string_buffer(PACKET)
        count = W.DWORD()
        total = 0
        origin = None
        with destination.open("wb") as out:
            while KERNEL.ReadFile(handle, buffer, PACKET, ctypes.byref(count), None):
                if origin is None:
                    origin = time.monotonic()
                out.write(buffer.raw[:count.value])
                total += count.value
                delay = origin + total/(RATE*2) - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
        # ERROR_BROKEN_PIPE indicates that SDL closed its end during shutdown.
        if ctypes.get_last_error() != 109:
            raise ctypes.WinError(ctypes.get_last_error())
    except Exception as exc:
        errors.append(str(exc))
    finally:
        KERNEL.CloseHandle(handle)


def summarize(folder):
    with wave.open(str(folder / "mix.wav")) as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (RATE, 1, 2):
            raise ValueError("Unexpected format of the native recording")
        mix = audio.readframes(audio.getnframes())
    output = (folder / "device.raw").read_bytes()
    # Use the exact bytes of non-silent 50ms windows, including speech and music.
    # Startup priming and shutdown can add or truncate silence at the endpoints.
    count = matched = cursor = 0
    for start in range(RATE, len(mix)-RATE, RATE//2*2):
        probe = mix[start:start+RATE//20*2]
        samples = array("h", probe)
        if max(samples)-min(samples) < 256:
            continue
        count += 1
        hit = output.find(probe, cursor)
        if hit >= 0:
            matched += 1
            cursor = hit+len(probe)
    log = (folder / "isolation/process.log").read_text(errors="replace")
    resets = re.search(r"device=disk queue_resets=(\d+)", log)
    pcm = re.search(r"PCM: buffers=(\d+) samples=(\d+) rate=(\d+) Hz", log)
    words = [json.loads(x) for x in (folder / "events.jsonl").read_text().splitlines()]
    completed = [x["letter"] for x in words if x["event"] == "complete"]
    native = array("h", mix)
    return {
        "passed": bool(completed == ["w","r"] and count >= 10 and matched == count
                       and resets and int(resets[1]) == 0 and pcm and int(pcm[3]) == 13888),
        "mixSeconds": round(len(mix)/(RATE*2), 3), "deviceSeconds": round(len(output)/(RATE*2), 3),
        "referenceWindows": count, "exactOutputMatches": matched,
        "queueResets": int(resets[1]) if resets else None,
        "peak": max(max(native), -min(native)),
        "clipped": native.count(-32768)+native.count(32767),
        "pcmSamples": int(pcm[2]) if pcm else None,
        "completed": completed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "Game/MickeyABC.exe")
    parser.add_argument("--music-volume", type=int, choices=(0,25,50,75,100), default=100)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    pipe = rf"\\.\pipe\MickeyABC.AudioTest.{os.getpid()}"
    handle = KERNEL.CreateNamedPipeW(pipe, 1, 0, 1, 0, PACKET, 0, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    errors = []
    reader = Thread(target=capture_pipe, args=(handle, folder/"device.raw", errors), daemon=True)
    reader.start()
    exe = args.exe.resolve()
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    command = [exe, "--hidden", "--window", "640x400", "--widescreen", "--speed", "1",
               "--keys", " u", "--activities", "wr", "--seconds", "100",
               "--music-volume", str(args.music_volume), "--scenario-dir", folder,
               "--screenshot", folder/"last.bmp", "--record-audio", folder/"mix.wav"]
    # SDL 2.32's Windows environment reads can share one scratch buffer.
    # The pipe name parses as a zero delay and preserves that buffer's filename.
    env = {"SDL_VIDEODRIVER": "windows", "SDL_AUDIODRIVER": "disk",
           "SDL_DISKAUDIOFILE": pipe, "SDL_DISKAUDIODELAY": pipe}
    status = run(command, ROOT, folder/"isolation", 120, env)
    reader.join(timeout=3)
    if status or errors or reader.is_alive():
        raise RuntimeError(f"Audio device probe failed: exit {status}, reader errors {errors}")
    receipt = summarize(folder)
    receipt.update(executableSha256=digest, musicVolume=args.music_volume)
    (folder/"receipt.json").write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
