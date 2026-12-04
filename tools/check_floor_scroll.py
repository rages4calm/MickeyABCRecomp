"""Verify the fire-pole side strip against the original panels on a silent native run."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT/"Game/MickeyABC.exe")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    exe = args.exe.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    frames, resources = out/"frames", out/"resources"
    frames.mkdir()
    resources.mkdir()
    command = [exe, "--headless", "--widescreen", "--speed", "1", "--keys", " u",
               "--activities", "wdu", "--scenario-dir", out, "--capture-dir", frames,
               "--capture-ms", "50", "--seconds", "60"]
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
               MICKEY_ASSET_DUMP=str(resources), PATH=str(ROOT/"Game")+os.pathsep+os.environ["PATH"])
    with (out/"run.log").open("wb") as log:
        subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=log, check=True,
                       creationflags=0x08004000 if os.name=="nt" else 0, timeout=70)

    palette = (resources/"palette.bin").read_bytes()
    room = Image.frombytes("P", (576, 368), (ROOT/"generated/indoor-rooms.bin").read_bytes())
    room.putpalette(b"".join(palette[i:i+3] for i in range(0, 1024, 4)))
    room = room.convert("RGB")
    # Identify the camera row independently from the native 320-column center.
    # This wardrobe strip is unobscured in both directions at the pole.
    locations = {room.crop((307, y+48, 320, y+176)).tobytes(): y for y in range(185)}
    events = [json.loads(line) for line in (out/"events.jsonl").read_text().splitlines()]
    results = {}
    for letter in ("d", "u"):
        time = {e["event"]: e["time_ms"] for e in events if e["letter"]==letter}
        seen = []
        for path in sorted(frames.glob("*.bmp")):
            tick = int(path.stem)
            if not time["ack"] <= tick <= time["complete"]:
                continue
            with Image.open(path) as capture:
                if capture.size != (392, 184):
                    continue
                frame = capture.convert("RGB")
            offset = locations.get(frame.crop((307, 48, 320, 176)).tobytes())
            if offset is None or offset in (0, 184):
                continue
            actual = frame.crop((320, 0, 392, 184))
            expected = room.crop((320, offset, 392, offset+184))
            difference = ImageChops.difference(actual, expected)
            wrong = sum(n for n, color in difference.getcolors(72*184) if any(color))
            seen.append(dict(timeMs=tick, worldTop=offset, mismatchedSidePixels=wrong))
        positions = len({row["worldTop"] for row in seen})
        results[letter] = dict(positions=positions, frames=seen,
                               passed=positions>=6 and all(not row["mismatchedSidePixels"] for row in seen))
    receipt = dict(executableSha256=hashlib.sha256(exe.read_bytes()).hexdigest(), results=results)
    (out/"pole-review.json").write_text(json.dumps(receipt, indent=2))
    for direction, result in results.items():
        print(f'{direction}: {result["positions"]} intermediate positions, passed={result["passed"]}')
    return not all(result["passed"] for result in results.values())


if __name__ == "__main__":
    raise SystemExit(main())
