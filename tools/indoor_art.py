"""Build the private indoor scroll artwork from the verified original files."""
from functools import lru_cache
import hashlib
import struct
import tempfile
from pathlib import Path

PANELS = (("UP0.PNS", "br00", 0, 0, 320), ("UP1.PNS", "wr00", 320, 0, 256),
          ("DN0.PNS", "kt00", 0, 184, 320), ("DN1.PNS", "lr00", 320, 184, 256))


def unpack(packed):
    if packed[:2] != b"\x44\xfb":
        raise ValueError("Unsupported room resource encoding")
    size = int.from_bytes(packed[2:5], "big")
    escape, count = packed[5:7]
    start = 7 + 3*count
    pairs = {packed[i]: packed[i+1:i+3] for i in range(7, start, 3)}

    @lru_cache(maxsize=256)
    def expansion(code):
        if code in pairs:
            return b"".join(map(expansion, pairs[code]))
        return bytes([code])

    source = iter(packed[start:])
    decoded = b"".join(bytes([next(source)]) if code == escape else expansion(code) for code in source)
    if len(decoded) != size:
        raise ValueError("Incomplete room resource")
    return decoded


def write_rooms(data_dir, output, manifest):
    pixels = bytearray(576*368)
    for name, tile, dest_x, dest_y, width in PANELS:
        packed = (data_dir/name).read_bytes()
        if hashlib.sha256(packed).hexdigest() != manifest["files"][name]["sha256"]:
            raise ValueError(f"Unexpected room file: {name}")
        data = unpack(packed)
        count, = struct.unpack_from("<H", data, 4)
        directory = [data[6+4*i:10+4*i].decode("ascii") for i in range(count)]
        offset, = struct.unpack_from("<I", data, 6+4*(count+directory.index(tile)))
        pos = 6+8*count+offset
        stride, height, _, _, _, _, fmt, pitch = struct.unpack_from("<8H", data, pos)
        pitch = pitch or stride*height
        if (stride*4, height, fmt) != (width, 184, 0x0201) or pos+16+3*pitch+stride*height > len(data):
            raise ValueError(f"Invalid planar tile in {name}")
        for y in range(height):
            dst = (dest_y+y)*576+dest_x
            for plane in range(4):
                src = pos+16+plane*pitch+y*stride
                pixels[dst+plane:dst+width:4] = data[src:src+stride]
    if hashlib.sha256(pixels).hexdigest() != "5e83bbc03b5850e8da483109937923f912836c301d9828d9ec585ed496e5a760":
        raise ValueError("Decoded room artwork does not match the supported edition")
    if output.is_file() and output.read_bytes() == pixels:
        return
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        temporary.write_bytes(pixels)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
