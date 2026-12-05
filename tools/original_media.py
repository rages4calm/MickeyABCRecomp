"""Read the player's installed files or original two-disk installer, without running it.

Only manifest-named files are returned. Archive paths are never extracted to disk.
Windows' built-in bsdtar reads 7z; FAT12 and installer DCL decoding run locally.
"""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
import zipfile

from dcl import decompress

MAX_ARCHIVE = 64 * 1024 * 1024
MAX_IMAGE = 2 * 1024 * 1024
MAX_ENTRIES = 4096
CONTAINERS = {'DISK1.CN_', 'DISK2.CN_'}
IMAGES = {'DISK1.IMG', 'DISK2.IMG'}


def _basename(name):
    return name.replace('\\', '/').rstrip('/').rsplit('/', 1)[-1].upper()


def _unique(entries, wanted):
    result = {}
    for name, value in entries:
        key = _basename(name)
        if key in wanted:
            if key in result:
                raise ValueError(f'This source has more than one {key}. Select one game copy.')
            result[key] = value
    return result


def _tar(arguments, limit):
    program = (str(Path(os.environ['SYSTEMROOT'])/'System32/tar.exe') if os.name == 'nt'
               else shutil.which('bsdtar') or shutil.which('tar'))
    if not program or not Path(program).is_file():
        raise ValueError('Windows archive support is missing. Update Windows, then run Setup again.')
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        process = subprocess.Popen([program, *arguments], stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=errors, creationflags=flags)
        try:
            deadline = time.monotonic() + 60
            while process.poll() is None:
                if (time.monotonic() > deadline or os.fstat(output.fileno()).st_size > limit
                        or os.fstat(errors.fileno()).st_size > 65536):
                    raise ValueError('The archive is too large or could not be read. Select the supported download.')
                time.sleep(.025)
            if process.returncode or os.fstat(output.fileno()).st_size > limit:
                raise ValueError('The archive could not be unpacked. Download the supported 7Z file again.')
            output.seek(0)
            return output.read(limit + 1)
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()


def _archive(path, names):
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError('This archive is too large for Mickey’s ABC’s. Select the original game download.')
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            items = archive.infolist()
            if len(items) > MAX_ENTRIES:
                raise ValueError('Too many files in this archive. Select one game copy.')
            entries = _unique(((i.filename, i) for i in items if not i.is_dir()), names)
            result = {}
            for name, item in entries.items():
                limit = names[name]['size'] if name in names else MAX_IMAGE
                if item.file_size > limit:
                    raise ValueError(f'Different edition or damaged file: {name}')
                result[name] = archive.read(item)
            return result
    if path.suffix.lower() != '.7z':
        raise ValueError('Select the original .7z download, a game ZIP or the installed game folder.')
    listing = _tar(['-tf', str(path)], 1024 * 1024).decode('utf-8', errors='strict').splitlines()
    if len(listing) > MAX_ENTRIES:
        raise ValueError('Too many files in this archive. Select one game copy.')
    entries = _unique(((n, n) for n in listing if not n.endswith('/')), names)
    return {name: _tar(['-xOf', str(path), '--', original],
                       names[name]['size'] if name in names else MAX_IMAGE)
            for name, original in entries.items()}


def _disk_files(image):
    """Read the root's two installer-container names from a bounded FAT12 floppy."""
    if len(image) < 512 or len(image) > MAX_IMAGE or image[510:512] != b'\x55\xaa':
        raise ValueError('This is not a supported DOS floppy image.')
    sector = struct.unpack_from('<H', image, 11)[0]
    cluster_sectors = image[13]
    reserved = struct.unpack_from('<H', image, 14)[0]
    fats = image[16]
    root_entries, total = struct.unpack_from('<HH', image, 17)
    fat_sectors = struct.unpack_from('<H', image, 22)[0]
    if (sector != 512 or cluster_sectors not in (1, 2, 4, 8) or not reserved
            or fats not in (1, 2) or not fat_sectors or not root_entries
            or root_entries > 512 or not total or total * sector != len(image)):
        raise ValueError('Unsupported or damaged floppy image layout.')
    root_start = (reserved + fats * fat_sectors) * sector
    data_start = root_start + ((root_entries * 32 + sector - 1) // sector) * sector
    cluster_bytes = sector * cluster_sectors
    count = (len(image) - data_start) // cluster_bytes
    if not 0 < count < 4085:
        raise ValueError('This floppy image is not FAT12.')
    fat = image[reserved * sector:(reserved + fat_sectors) * sector]
    if (count + 2) * 3 // 2 + 1 > len(fat):
        raise ValueError('The floppy allocation table is truncated.')
    result = {}
    for offset in range(root_start, root_start + root_entries * 32, 32):
        entry = image[offset:offset + 32]
        if entry[0] == 0:
            break
        if entry[0] == 0xe5 or entry[11] & 0x18 or entry[11] == 0x0f:
            continue
        name = (entry[:8].decode('ascii', errors='replace').rstrip() + '.'
                + entry[8:11].decode('ascii', errors='replace').rstrip()).upper()
        if name not in CONTAINERS:
            continue
        if name in result:
            raise ValueError(f'The floppy contains duplicate {name}.')
        size = struct.unpack_from('<I', entry, 28)[0]
        cluster = struct.unpack_from('<H', entry, 26)[0]
        if not 0 < size <= MAX_IMAGE:
            raise ValueError('Invalid installer container size.')
        content, seen = bytearray(), set()
        while len(content) < size:
            if cluster < 2 or cluster >= count + 2 or cluster in seen:
                raise ValueError('The floppy image is damaged or incomplete.')
            seen.add(cluster)
            start = data_start + (cluster - 2) * cluster_bytes
            content.extend(image[start:start + min(cluster_bytes, size - len(content))])
            position = cluster * 3 // 2
            value = int.from_bytes(fat[position:position + 2], 'little')
            cluster = (value >> 4 if cluster & 1 else value) & 0xfff
        if cluster < 0xff8:
            raise ValueError('The floppy file has an invalid ending.')
        result[name] = bytes(content)
    return result


def _installer(containers, names):
    if set(containers) != CONTAINERS:
        raise ValueError('Both original disks are needed. Select the complete 7Z download.')
    result = {}
    for data in containers.values():
        if data[:4] != bytes.fromhex('05 00 00 b0'):
            raise ValueError('Unsupported or damaged DOS installer data.')
        position = 4
        records = 0
        while position < len(data):
            end = data.find(b'\0', position, position + 13)
            if end < 0 or end + 13 > len(data):
                raise ValueError('The DOS installer directory is damaged.')
            name = data[position:end].decode('ascii')
            compressed = struct.unpack_from('<H', data, end + 1)[0]
            size = struct.unpack_from('<I', data, end + 9)[0]
            start = end + 13
            if compressed not in (0, 1) or start + size > len(data) or not size:
                raise ValueError('The DOS installer data is truncated or damaged.')
            position = start + size
            records += 1
            if records > 512:
                raise ValueError('Too many records in the DOS installer.')
            candidates = [n for n in names if n == name or (compressed and name.endswith('_') and n[:-1] == name[:-1])]
            if len(candidates) != 1:
                continue
            target = candidates[0]
            if target in result:
                raise ValueError(f'The installer contains duplicate {target}.')
            raw = data[start:position]
            result[target] = decompress(raw[4:], names[target]['size']) if compressed else raw
    return result


def read_source(source, manifest):
    """Return installed game bytes from a folder, ZIP, 7z, disk pair or containers."""
    source = Path(source)
    wanted = dict(manifest)
    wanted.update({name: {'size': MAX_IMAGE} for name in IMAGES | CONTAINERS})
    if source.is_dir():
        # Also accept the single wrapper folder produced by common archive extractors.
        entries = list(source.iterdir())
        if len(entries) == 1 and entries[0].is_dir():
            source = entries[0]
        entries = _unique(((p.name, p) for p in source.iterdir() if p.is_file()), wanted)
        content = {}
        for name, path in entries.items():
            if path.stat().st_size > wanted[name]['size']:
                raise ValueError(f'Different edition or damaged file: {name}')
            content[name] = path.read_bytes()
    elif source.is_file() and source.suffix.lower() == '.img':
        entries = _unique(((p.name, p) for p in source.parent.iterdir() if p.is_file()), IMAGES)
        content = {}
        for name, path in entries.items():
            if path.stat().st_size > MAX_IMAGE:
                raise ValueError('This floppy image is too large.')
            content[name] = path.read_bytes()
    elif source.is_file():
        content = _archive(source, wanted)
    else:
        raise ValueError('Select the original .7z download, a game ZIP or the installed game folder.')
    installed = {name: raw for name, raw in content.items() if name in manifest}
    if installed:
        return installed
    containers = {name: raw for name, raw in content.items() if name in CONTAINERS}
    for name, image in content.items():
        if name not in IMAGES:
            continue
        for item, raw in _disk_files(image).items():
            if item in containers:
                raise ValueError(f'This source has duplicate {item}. Select one game copy.')
            containers[item] = raw
    return _installer(containers, manifest)
