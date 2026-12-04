"""Identify the sources and outputs of a completed local native build."""
import hashlib
import json
from pathlib import Path
import sys
import os
ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build_state():
    inputs = [ROOT / name for name in ("CMakeLists.txt","recomp.json","asset-manifest.json",
              "tools/lift_mickey.py","tools/indoor_art.py","tools/close_targets.py","tools/toolchains.json")]
    inputs.extend((ROOT / "src").rglob("*"))
    inputs.extend((ROOT / "tools/pcrecomp").rglob("*.py"))
    inputs.extend((ROOT / "tools/pcrecomp/third_party/ymfm").rglob("*"))
    identity = hashlib.sha256()
    for path in sorted(p for p in inputs if p.is_file() and ".git" not in p.parts):
        identity.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + sha(path).encode())
    names = ["Game/MickeyABC.exe","Game/SDL2.dll","Game/libc++.dll","Game/libunwind.dll",
             "Game/libwinpthread-1.dll","generated/image.bin","generated/indoor-rooms.bin"]
    return dict(sources=identity.hexdigest(),outputs={name:sha(ROOT/name) for name in names})


if __name__ == "__main__":
    stamp=ROOT/".local/native-build.id"
    if sys.argv[1:]==["--write"]:
        pending=stamp.with_suffix(".tmp")
        pending.write_text(json.dumps(build_state()),encoding="utf-8")
        os.replace(pending,stamp)
    elif sys.argv[1:]==["--check"]:
        try:
            valid=json.loads(stamp.read_text(encoding="utf-8"))==build_state()
        except (OSError,ValueError):
            valid=False
        sys.exit(0 if valid else 1)
    else:
        sys.exit("Expected --check or --write")
