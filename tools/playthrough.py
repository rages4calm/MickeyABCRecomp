"""Play every house and fair letter in one continuous, silent 1x session.

Run once per letter case, in a fresh private output directory. The keyboard
driver waits for the original input loop between activities. At the entrance
H returns home. The tour then travels back to the fair for its other activities.
"""
import argparse
from array import array
import hashlib
import json
from pathlib import Path
import re
import sys
import wave

from PIL import Image

from hidden_run import run

ROOT = Path(__file__).resolve().parents[1]
LETTERS = "abcdefghijklmnopqrstuvwxyz"


def itinerary():
    # The first W wakes Mickey. W while awake is a separate house activity.
    yield "house", "w", "house"
    for letter in LETTERS:
        if letter != "f":
            yield "house", letter, "house"
    yield "house", "f", "fair"
    yield "fair", "h", "house"
    yield "house", "f", "fair"
    for letter in LETTERS:
        if letter != "h":
            yield "fair", letter, "fair"


def view(path):
    with Image.open(path) as image:
        sizes = {(392, 184): "house", (426, 200): "fair"}
        return sizes.get(image.size)


def analyze_audio(path, start_ms, end_ms):
    with wave.open(str(path)) as audio:
        rate = audio.getframerate()
        if (audio.getnchannels(), audio.getsampwidth(), rate) != (1, 2, 44100):
            raise ValueError("Expected a 44.1 kHz mono signed PCM recording")
        start = min(audio.getnframes(), start_ms * rate // 1000)
        end = min(audio.getnframes(), end_ms * rate // 1000)
        audio.setpos(start)
        samples = array("h", audio.readframes(end - start))
        if sys.byteorder == "big":
            samples.byteswap()
    return {
        "samples": len(samples),
        "nonzero": len(samples) - samples.count(0),
        "peak": max(max(samples), -min(samples)) if samples else 0,
        "clipped": samples.count(-32768) + samples.count(32767),
    }


def summarize(folder, case, exe_sha256):
    log = (folder / "isolation/process.log").read_text(errors="replace")
    isolation = json.loads((folder / "isolation/isolation.json").read_text())
    events = [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()]
    planned = list(itinerary())
    checks = []
    for i, (origin, letter, destination) in enumerate(planned):
        triplet = events[3*i:3*i+3]
        order = [(event["event"], event["letter"]) for event in triplet]
        expected = [(name, letter) for name in ("inject", "ack", "complete")]
        if order != expected:
            raise ValueError(f"Activity {i+1} has incomplete or reordered events: {order}")
        before = folder / f"{i+1:02d}-inject-{letter}.bmp"
        after = folder / f"{i+1:02d}-complete-{letter}.bmp"
        # Only the wake-up prelude may still be in the original 320px view.
        before_ok = i == 0 or view(before) == origin
        after_ok = view(after) == destination
        audio = analyze_audio(folder / "all.wav", triplet[0]["time_ms"], triplet[2]["time_ms"])
        wait_ok = triplet[0]["wait_id"] == triplet[1]["wait_id"] < triplet[2]["wait_id"]
        times_ok = triplet[0]["time_ms"] <= triplet[1]["time_ms"] < triplet[2]["time_ms"]
        checks.append({
            "index": i+1, "from": origin, "letter": letter, "to": destination,
            "viewsMatch": before_ok and after_ok, "waitAdvanced": wait_ok,
            "timesOrdered": times_ok,
            "durationMs": triplet[2]["time_ms"] - triplet[0]["time_ms"],
            "audio": audio,
        })
    pcm = re.search(r"PCM: buffers=(\d+) samples=(\d+) rate=(\d+) Hz", log)
    frames = re.search(r"expanded_frames=(\d+) gameplay_fallback_frames=(\d+)", log)
    with wave.open(str(folder / "all.wav")) as audio:
        length = audio.getnframes() / audio.getframerate()
    passed = (
        len(events) == 3*len(checks) and isolation["exit_code"] == 0
        and isolation["switched_input_desktop"] is False and isolation["audio_driver"] == "dummy"
        and "STATIC MISS" not in log and "speed=1.00" in log
        and pcm and int(pcm[2]) > 0 and int(pcm[3]) == 13888
        and frames and int(frames[1]) > 0 and int(frames[2]) == 0
        and all(c["viewsMatch"] and c["waitAdvanced"] and c["timesOrdered"]
                and c["audio"]["nonzero"] > 0 and c["audio"]["clipped"] == 0 for c in checks)
    )
    return {
        "passed": bool(passed), "case": case, "executableSha256": exe_sha256,
        "audioSeconds": round(length, 3),
        "pcmSamples": int(pcm[2]) if pcm else None,
        "clippedSamplesDuringActivities": sum(c["audio"]["clipped"] for c in checks),
        "isolation": isolation, "steps": checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "Game/MickeyABC.exe")
    parser.add_argument("--case", choices=("upper", "lower"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seconds", default=1750, type=int)
    args = parser.parse_args()
    exe = args.exe.resolve()
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    sequence = "".join(letter for _, letter, _ in itinerary())
    command = [
        exe, "--headless", "--data", ROOT / "game_data/vga", "--speed", "1",
        "--widescreen", "--keys", " " + args.case[0], "--activities", sequence, "--trace-input",
        "--record-audio", folder / "all.wav", "--scenario-dir", folder,
        "--screenshot", folder / "last.bmp", "--seconds", str(args.seconds),
    ]
    status = run(command, ROOT, folder / "isolation", args.seconds + 30)
    if status:
        return status
    receipt = summarize(folder, args.case, digest)
    (folder / "receipt.json").write_text(json.dumps(receipt, indent=2))
    print(f"{len(receipt['steps'])} inputs; {receipt['audioSeconds']} s; passed={receipt['passed']}")
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
