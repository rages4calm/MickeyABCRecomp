"""Exercise the player's F2 and F10 keys on a private Windows desktop."""
import argparse
import ctypes
from ctypes import wintypes as W
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from hidden_run import run
from PIL import Image


def verify_music_label(screenshot):
    # Read the numeric glyphs actually drawn by the SDL renderer. The other
    # menu text and a successful F12 alone cannot establish a volume change.
    source = (ROOT / "src/recomp/platform/font8x8.h").read_text(encoding="utf-8")
    glyphs = re.findall(r"/\* 0x[0-9A-Fa-f]{2} .*?\*/\s*\{([^}]+)\}", source)
    with Image.open(screenshot) as picture:
        width, height = picture.size
        scale = min(width / 640, height / 400)
        left = (width - 520 * scale) / 2 + (50 + 16 * len("Music volume: ")) * scale
        top = (height - 370 * scale) / 2 + (80 + 4 * 27) * scale
        for index, letter in enumerate("75%"):
            bitmap = [int(row, 16) for row in glyphs[ord(letter)].split(",")]
            for y, row in enumerate(bitmap):
                for x in range(8):
                    px = int(left + (index * 8 + x + 0.5) * 2 * scale)
                    py = int(top + (y + 0.5) * 2 * scale)
                    foreground = picture.getpixel((px, py))[0] > 220
                    if foreground != bool(row & (128 >> x)):
                        raise RuntimeError("Music did not render as 75% after pressing Left")


def probe(exe, folder, tour_case):
    user = ctypes.WinDLL("user32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    user.GetThreadDesktop.argtypes = [W.DWORD]
    user.GetThreadDesktop.restype = W.HANDLE
    user.GetUserObjectInformationW.argtypes = [W.HANDLE, ctypes.c_int, W.LPVOID, W.DWORD, ctypes.POINTER(W.DWORD)]
    desktop = user.GetThreadDesktop(kernel.GetCurrentThreadId())
    name = ctypes.create_unicode_buffer(256)
    size = W.DWORD()
    if not user.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name), ctypes.byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not name.value.startswith("MickeyABC.Tests."):
        raise RuntimeError("A private test desktop is required")

    (folder / "generated").mkdir()
    shutil.copyfile(ROOT / "generated/image.bin", folder / "generated/image.bin")
    shutil.copyfile(ROOT / "generated/indoor-rooms.bin", folder / "generated/indoor-rooms.bin")
    log = folder / "game.log"
    args = [str(exe), "--data", str(ROOT / "game_data/vga"), "--seconds", "1800" if tour_case else "70",
            "--speed", "1" if tour_case else "2", "--widescreen", "--trace-input",
            "--screenshot", str(folder / "final.bmp")]
    if tour_case:
        args.extend(["--record-audio", str(folder / "tour.wav")])
    else:
        args.extend(["--keys", " uw"])
    hwnd = None
    visit_type = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    user.EnumDesktopWindows.argtypes = [W.HANDLE, visit_type, W.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
    user.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]

    with log.open("wb") as output, subprocess.Popen(args, cwd=folder, stdin=subprocess.DEVNULL,
            stdout=output, stderr=output, creationflags=subprocess.CREATE_NO_WINDOW) as game:
        def wait(check, description, timeout=22):
            expires = time.monotonic() + timeout
            while not check():
                if game.poll() is not None or time.monotonic() > expires:
                    raise RuntimeError("Timed out waiting for " + description)
                time.sleep(0.05)

        @visit_type
        def visit(candidate, unused):
            nonlocal hwnd
            pid = W.DWORD()
            user.GetWindowThreadProcessId(candidate, ctypes.byref(pid))
            if pid.value == game.pid:
                window_class = ctypes.create_unicode_buffer(128)
                user.GetClassNameW(W.HWND(candidate), window_class, len(window_class))
                if window_class.value == "SDL_app":
                    hwnd = candidate
            return True

        def find_game_window():
            user.EnumDesktopWindows(desktop, visit, 0)
            return hwnd is not None

        def press(vk):
            scan = user.MapVirtualKeyW(vk, 0)
            for msg, bits in [(0x100, 1), (0x101, 0xC0000001)]:
                if vk in (0x25, 0x28):
                    bits |= 1 << 24  # Dedicated arrow keys, outside the number pad
                if not user.PostMessageW(hwnd, msg, vk, bits | (scan << 16)):
                    raise ctypes.WinError(ctypes.get_last_error())

        def letters():
            return [line.split(": ")[-1] for line in log.read_text(errors="replace").splitlines()
                    if line.startswith("Alphabet accepted: ")]

        def play_tour():
            from playthrough import itinerary
            time.sleep(1.6)
            press(0x20)
            time.sleep(0.8)
            press(ord(tour_case[0].upper()))
            def ready(number):
                return f"Alphabet ready: {number}" in log.read_text(errors="replace").splitlines()
            sent = []
            for index, (area, letter, destination) in enumerate(itinerary(), 1):
                wait(lambda: ready(index), f"original input prompt {index}", 90)
                press(ord(letter.upper()))
                sent.append(letter)
                wait(lambda: letters() == sent, f"Windows keyboard input {index} ({letter})")
                if area != destination:
                    wait(lambda: ready(index+1), f"arrival at {destination}", 90)
                    press(0x7B)
            wait(lambda: ready(len(sent)+1), "the final return to the original game prompt", 90)
            return {"case": tour_case, "letters": letters(), "speed": 1, "completed": len(sent)}

        def check_shortcuts():
            press(0x71)  # F2 before any letter
            wait(lambda: letters() == ["w"], "the first original alphabet input")
            press(0x71)
            press(0x71)  # Requests within the same animation coalesce.
            wait(lambda: letters() == ["w", "w"], "one repeat after the animation")
            press(0x79)  # F10
            for _ in range(4):
                press(0x28)  # Down to Music volume
            press(0x25)  # Left
            press(0x7B)  # F12
            shots = folder / "work/screenshots"
            wait(lambda: shots.exists() and any(shots.glob("*.bmp")), "the settings screenshot")
            press(0x71)  # Resume from the menu and repeat.
            wait(lambda: letters() == ["w", "w", "w"], "the repeat requested from the menu")
            screenshot = next(shots.glob("*.bmp"))
            verify_music_label(screenshot)
            return {"letters": letters(), "musicPercent": 75, "menuScreenshot": str(screenshot)}

        try:
            wait(find_game_window, "the test game's SDL window", 10)
            receipt = play_tour() if tour_case else check_shortcuts()
            user.PostMessageW(hwnd, 0x10, 0, 0)  # WM_CLOSE, only to our process
            if game.wait(timeout=10) != 0:
                raise RuntimeError("Game exited with a failure")
        finally:
            if game.poll() is None:
                game.kill()

    receipt.update(desktop=name.value, exitCode=game.returncode,
                   executableSha256=hashlib.sha256(exe.read_bytes()).hexdigest())
    (folder / "receipt.json").write_text(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", type=Path, default=ROOT / "Game/MickeyABC.exe")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tour", choices=("upper", "lower"), help="Play a full 1x tour through the Windows keyboard path")
    parser.add_argument("--private-child", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    output = options.output.resolve()
    if options.private_child:
        probe(options.exe.resolve(), output, options.tour)
    else:
        command=[sys.executable, __file__, "--private-child", "--exe", options.exe.resolve(), "--output", output]
        if options.tour:
            command.extend(["--tour", options.tour])
        sys.exit(run(command, ROOT, output, 1820 if options.tour else 85, {"SDL_VIDEODRIVER": "windows"}))
