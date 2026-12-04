"""Check complete word signs on full-size native SDL captures.

Run after smoke_activities.py --widescreen --rendered. The first run in each
sweep privately dumps the original font resources and the game's active palette.
These references and the exported review pictures belong in the ignored QA folder.
"""
import argparse
from bisect import bisect_left
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct
from PIL import Image, ImageChops


WORDS = {
    "house": (
        "apple", "bed", "cookie", "down", "earmuffs", "fair", "glass", "hot dog",
        "insect", "juice", "kitchen", "light", "mirror", "newspaper", "oven", "plant",
        "quilt", "radio", "sleep", "television", "umbrella", "violin", "window",
        "xylophone", "yo-yo", "zipper",
    ),
    "fair": (
        "airplane", "barn", "chicken", "dog", "egg", "frog", "gopher", "home",
        "ice cream", "jelly", "kitten", "ladder", "milk", "nest", "owl", "pig",
        "quiet", "ribbon", "sack race", "tree", "unicycle", "vane", "watermelon",
        "x-ray", "yell", "zucchini",
    ),
}


def load_font(folder, letter_case):
    palette = (folder / "palette.bin").read_bytes()
    resource, = folder.glob("*-" + letter_case.upper() + ".PVS.bin")
    data = resource.read_bytes()
    count, = struct.unpack_from("<H", data, 4)
    if count != 30 or len(palette) != 256 * 4:
        raise ValueError("Incomplete original font or palette")
    shapes = {}
    for i in range(count):
        name = data[6 + 4*i:10 + 4*i].decode("ascii")
        offset, = struct.unpack_from("<I", data, 6 + 4*count + 4*i)
        start = 6 + 8*count + offset
        stride, height, ax, ay, _, _, _, pitch = struct.unpack_from("<8H", data, start)
        pitch = pitch or stride * height
        indices = (data[start + 16 + (x % 4)*pitch + y*stride + x//4]
                   for y in range(height) for x in range(4*stride))
        rgb = b"".join(palette[4*i:4*i+3] for i in indices)
        shapes[name] = Image.frombytes("RGB", (4*stride, height), rgb), ax, ay
    return shapes


def reference_sign(shapes, word, letter_case):
    # The original positions each letter on a 24-pixel grid, using its
    # individual sprite anchor. Both caps and the original tile are included.
    end_x = 24 * (len(word) + 1)
    left, right, tile = (shapes[k][0] for k in ("endl", "endr", "sign"))
    sign = Image.new("RGB", (end_x + right.width, left.height))
    sign.paste(left)
    for x in range(left.width, end_x, tile.width):
        sign.paste(tile, (x, 0))
    sign.paste(right, (end_x, 0))
    for i, letter in enumerate(word):
        if letter == " ":
            continue
        name = "dash" if letter == "-" else letter_case[0] + letter + "00"
        glyph, ax, ay = shapes[name]
        sign.paste(glyph, (28 + 24*i - ax, 21 - ay))
    return sign


def find_top_edge(view, template, anchor_y):
    anchor = template.crop((0, anchor_y, template.width, anchor_y+1)).tobytes()
    row = view.crop((0, anchor_y, view.width, anchor_y+1)).tobytes()
    index = row.find(anchor)
    while index >= 0:
        x = index // 3
        if index % 3 == 0 and view.crop((x, 0, x+template.width, template.height)).tobytes() == template.tobytes():
            yield x
        index = row.find(anchor, index + 1)


def locate_sign(view, sign):
    return next(find_top_edge(view, sign, 21), None)


@lru_cache(maxsize=4)
def sample_positions(source_size, display_size):
    # The pinned SDL2 software renderer samples destination-pixel centers with
    # a 16.16 step. Exact floating-point nearest can differ by a pixel at edges.
    step = (source_size << 16) // display_size
    return tuple((step//2 + i*step) >> 16 for i in range(display_size))


def display_reference(sign, x, size):
    xs = sample_positions(size[0], 1280)
    ys = sample_positions(size[1], 720)
    first = bisect_left(xs, x)
    end = bisect_left(xs, x+sign.width)
    height = bisect_left(ys, sign.height)
    offsets = [3*(sx-x) for sx in xs[first:end]]
    rows = []
    for sy in range(sign.height):
        source = sign.crop((0, sy, sign.width, sy+1)).tobytes()
        rows.append(b"".join(source[i:i+3] for i in offsets))
    return (first, 0, end, height), b"".join(rows[sy] for sy in ys[:height])


def displaced_sign(view, sign, cap_slices):
    # Reject the earlier downstairs bug even if a later frame has a good word.
    # Prove that each column comes from either the correct sign or that exact
    # sign shifted up by the floor crop. Native fades and partial draws may
    # differ for other reasons and do not establish this defect.
    for shift, cap in cap_slices:
        for cap_x in find_top_edge(view, cap, cap.height-3):
            x = cap_x + cap.width - sign.width
            if x < 0:
                continue
            height = sign.height - shift
            actual = view.crop((x, 0, x+sign.width, height))
            normal = ImageChops.difference(actual, sign.crop((0, 0, sign.width, height)))
            shifted = ImageChops.difference(actual, sign.crop((0, shift, sign.width, sign.height)))
            if normal.getbbox() is None:
                continue
            for col in range(sign.width):
                band = (col, 0, col+1, height)
                if normal.crop(band).getbbox() and shifted.crop(band).getbbox():
                    break
            else:
                return shift
    return None


def card_at_word_width(view, sign, shapes):
    left, right = (shapes[name][0] for name in ("endl", "endr"))
    for x in find_top_edge(view, left, 4):
        end = x + sign.width - right.width
        if end+right.width <= view.width and view.crop((end, 0, end+right.width, right.height)).tobytes() == right.tobytes():
            return True
    return False


def review_route(suite, route, shapes, pictures):
    area, letter, case = route["area"], route["letter"], route["letterCase"]
    folder = suite / area / letter
    events = [json.loads(line) for line in (folder/"events.jsonl").read_text().splitlines()]
    ack, done = events[-2:]
    if [(e["event"], e["letter"]) for e in (ack, done)] != [("ack", letter), ("complete", letter)]:
        raise ValueError(f"Missing target input acknowledgement or completion for {area} {letter}")
    word = WORDS[area][ord(letter) - ord("a")]
    sign = reference_sign(shapes, word, case)
    single = reference_sign(shapes, letter, case)
    cap = shapes["endr"][0]
    cap_slices = [(n, cap.crop((0, n, cap.width, cap.height))) for n in range(1, 17)]
    matches, faults, changed, scaling_faults = [], [], [], []
    display_references = {}
    count = 0
    sources = sorted(p for p in (folder/"frames").iterdir() if p.suffix.lower() in {".png", ".bmp"})
    for p in sources:
        if not ack["time_ms"] <= int(p.stem) <= done["time_ms"]:
            continue
        count += 1
        with Image.open(p) as screenshot:
            if screenshot.size != (1280, 720):
                raise ValueError(f"Expected full display capture, got {screenshot.size}: {p}")
            for size in ((392, 184), (426, 200)):
                view = screenshot.resize(size, Image.Resampling.NEAREST).convert("RGB")
                x = locate_sign(view, sign)
                if x is not None:
                    key = size, x
                    if key not in display_references:
                        display_references[key] = display_reference(sign, x, size)
                    box, expected = display_references[key]
                    if screenshot.crop(box).convert("RGB").tobytes() == expected:
                        matches.append((p, size, x))
                    else:
                        scaling_faults.append(int(p.stem))
                    break
                # Once the word is fully on screen, both unchanged frame caps
                # on a same-width sign must continue enclosing the correct text.
                if matches and size==matches[-1][1] and card_at_word_width(view, sign, shapes):
                    changed.append(int(p.stem))
                if size == (392, 184):
                    for label, template in ((word, sign), (letter, single)):
                        shift = displaced_sign(view, template, cap_slices)
                        if shift is not None:
                            faults.append(dict(timeMs=int(p.stem), word=label, displacedRows=shift))
                            break
    result = dict(area=area, letter=letter, letterCase=case, word=word.upper() if case=="upper" else word,
                  sampledTargetFrames=count, exactSignFrames=len(matches), displacedSigns=faults,
                  alteredWordFrames=changed, scalingMismatchFrames=scaling_faults,
                  passed=bool(route["passed"] and matches and not (faults or changed or scaling_faults)))
    if matches:
        p, (w, h), x = matches[len(matches)//2]
        path = pictures/f"{area}-{letter}.png"
        with Image.open(p) as image:
            image.convert("RGB").save(path)
        result.update(capture=path.relative_to(suite).as_posix(), timeMs=int(p.stem), sourceSize=[w,h],
                      signBounds=[x, 0, x+sign.width, sign.height],
                      sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    args = parser.parse_args()
    suite = args.suite.resolve()
    routes = json.loads((suite/"report.json").read_text())
    case, = {r["letterCase"] for r in routes}
    digest, = {r["binarySha256"] for r in routes}
    if not all(r["rendered"] for r in routes):
        parser.error("This check uses full-size captures made with --rendered")
    shapes = load_font(suite/"font-reference", case)
    pictures = suite/"reviewed-words"
    pictures.mkdir(exist_ok=True)
    rows = [review_route(suite, route, shapes, pictures) for route in routes]
    receipt = dict(binarySha256=digest, letterCase=case, routes=len(rows),
                   exactSigns=sum(row["passed"] for row in rows), results=rows)
    (suite/"word-review.json").write_text(json.dumps(receipt, indent=2))
    print(f'{receipt["exactSigns"]}/{len(rows)} complete {case} signs match original pixels')
    return not all(row["passed"] for row in rows)


if __name__ == "__main__":
    raise SystemExit(main())
