"""Exercise the 20 additional context-dependent words through real keyboard routes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from PIL import Image

from review_activity_words import WORDS, display_reference, load_font, locate_sign, reference_sign

ROOT = Path(__file__).resolve().parents[1]
# Repeated letters advance the original four-turn cycle. Other words depend
# on Mickey's current room or his position at the fair. No game state is set.
ROUTES = {
    "wabbbmmppjj": ("brush", "mickey", "pluto", "jump"),
    "wddddekwssu": ("door", "ear", "key", "water", "sit", "up"),
    "wfccddqqssyy": ("cow", "duck", "quail", "sheep", "yolk"),
    "wfzh": ("horse",),
    "wftujjp": ("upside-down", "joke", "pies"),
    "wws": ("soap",),
}
# In lowercase the original M and P dispatchers select these words on the
# same turns that uppercase can introduce character names (0110:125B/12F8).
PROPER_NAMES = {"mickey": (7,"mirror"), "pluto": (9,"plant")}


def word_inventory():
    # In the supported executable every direct call of the word-card routine
    # pushes a near pointer to its text. Check all call sites, including the
    # blank, pause and attract-mode cards that are outside the alphabet.
    image = (ROOT/"generated/image.bin").read_bytes()
    data_segment = 0x25800
    code = image[:data_segment]
    far_call = bytes.fromhex("9a 46 14 4a 09")
    strings = set()
    sites = list(re.finditer(re.escape(far_call),code))
    for call in sites:
        argument = code[call.start()-4:call.start()]
        if len(argument) != 4 or argument[0] != 0xb8 or argument[3] != 0x50:
            raise ValueError(f"Unrecognized word-card argument at {call.start():#x}")
        pointer = data_segment+int.from_bytes(argument[1:3],"little")
        word = image[pointer:pointer+32].split(b"\0",1)[0].decode("ascii").lower()
        strings.add(word)
    vocabulary = strings-{"", "demo mode", "pause"}
    conventional = set().union(*WORDS.values())
    alternates = set().union(*ROUTES.values())
    if vocabulary != conventional | alternates or conventional & alternates:
        raise ValueError("The route vocabulary differs from the original word-card calls")
    return {"callSites": len(sites), "distinctActivityWords": len(vocabulary),
            "defaultWords": len(conventional), "additionalWords": len(alternates)}


def run_route(exe, out, case, sequence, speed, export_font):
    folder = out/sequence
    frames = folder/"frames"
    frames.mkdir(parents=True)
    command = [
        str(exe), "--hidden", "--window", "1280x720", "--speed", str(speed), "--widescreen",
        "--keys", " "+case[0], "--activities", sequence, "--scenario-dir", str(folder),
        "--capture-dir", str(frames), "--capture-ms", "900" if speed==1 else "600", "--trace-input",
        "--seconds", "360", "--screenshot", str(folder/"last.bmp"),
    ]
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")
    env["PATH"] = str(ROOT/"Game")+os.pathsep+env.get("PATH", "")
    if export_font:
        (out/"font-reference").mkdir()
        env["MICKEY_ASSET_DUMP"] = str(out/"font-reference")
    with (folder/"run.log").open("wb") as log:
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                creationflags=0x08004000, timeout=380)
    return result.returncode


def review_route(out, sequence, case, shapes, status):
    folder = out/sequence
    log = (folder/"run.log").read_text(errors="replace")
    events = [json.loads(s) for s in (folder/"events.jsonl").read_text().splitlines()]
    completed = [e for e in events if e["event"] == "complete"]
    acknowledged = [e["letter"] for e in events if e["event"] == "ack"]
    words = [(int(t), int(index), word.lower()) for t,index,word in
             re.findall(r"WORD t=(\d+) input=(\d+).*? text=([A-Z -]+)", log)]
    required = set(ROUTES[sequence])
    substitutions = {}
    if case == "lower":
        for name in sorted(required & PROPER_NAMES.keys()):
            required.remove(name)
            step, replacement = PROPER_NAMES[name]
            substitutions[replacement] = step
    spoken = {word for _,i,word in words if 0 < i <= len(completed)}
    targets = required | substitutions.keys()
    original = {word: reference_sign(shapes,word,case) for word in targets}
    pictures = {}
    shots = sorted((folder/"frames").glob("*.bmp"))
    for start, index, word in words:
        if word not in targets or word in pictures or not 0 < index <= len(completed):
            continue
        if word in substitutions and substitutions[word] != index:
            continue
        end = completed[index-1]["time_ms"]
        for shot in shots:
            if not start <= int(shot.stem) <= end:
                continue
            with Image.open(shot) as bitmap:
                if bitmap.size != (1280,720):
                    raise ValueError(f"Unexpected presentation size: {bitmap.size}")
                screenshot = bitmap.convert("RGB")
                for size in ((392,184),(426,200)):
                    reduced = screenshot.resize(size,Image.Resampling.NEAREST)
                    x = locate_sign(reduced, original[word])
                    if x is None:
                        continue
                    box, expected = display_reference(original[word],x,size)
                    if screenshot.crop(box).tobytes() != expected:
                        continue
                    target = out/"verified-pictures"/(word+".png")
                    screenshot.save(target)
                    pictures[word] = {"capture": target.relative_to(out).as_posix(),
                                     "timeMs": int(shot.stem), "input": index,
                                     "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
                    break
            if word in pictures:
                break
    # The raw timeline remains available for any route that needs investigation.
    passed = (status == 0 and "STATIC MISS" not in log and "gameplay_fallback_frames=0" in log
              and [e["letter"] for e in completed] == list(sequence)
              and acknowledged == list(sequence) and targets <= spoken and targets <= pictures.keys()
              and (not substitutions or not (spoken & PROPER_NAMES.keys())))
    if passed:
        for shot in shots:
            shot.unlink()
    return {"passed": passed, "sequence": sequence, "exitCode": status, "words": sorted(spoken),
            "required": sorted(required), "verified": {w: pictures[w] for w in required if w in pictures},
            "lowercaseSubstitutions": {w: pictures[w] for w in substitutions if w in pictures},
            "completed": len(completed)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT/"Game/MickeyABC.exe")
    parser.add_argument("--case", choices=("upper","lower"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1,7), default=3)
    parser.add_argument("--speed", type=int, choices=(1,2,4), default=1)
    args = parser.parse_args()
    exe = args.exe.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    (out/"verified-pictures").mkdir()
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    inventory = word_inventory()
    sequences = list(ROUTES)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = [pool.submit(run_route,exe,out,args.case,s,args.speed,i==0) for i,s in enumerate(sequences)]
        statuses = [r.result() for r in results]
    shapes = load_font(out/"font-reference", args.case)
    routes = [review_route(out,s,args.case,shapes,status) for s,status in zip(sequences,statuses)]
    passed = all(r["passed"] for r in routes)
    receipt = {"passed": passed, "executableSha256": digest, "case": args.case, "speed": args.speed,
               "inventory": inventory, "routes": routes}
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2))
    verified = sum(len(r["verified"]) for r in routes)
    reachable = sum(len(r["required"]) for r in routes)
    print(f"{verified} of {reachable} complete alternate signs verified; passed={passed}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
