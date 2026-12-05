"""Authored parser regressions, plus optional private end-to-end archive import.

Run: python tests/original_media.py [--archive PATH --installed PATH]
Original game bytes are never fixtures or copied into the repository.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from dcl import decompress
from original_media import _disk_files, _installer, read_source
from import_game import import_game, validate


def container(name,data):
    return bytes.fromhex('05 00 00 b0')+name.encode()+b'\0'+struct.pack('<H6xI',0,len(data))+data


def floppy(name,data,cycle=False):
    image=bytearray(1474560)
    struct.pack_into('<HBHBHHBHHH',image,11,512,1,1,2,224,2880,0xf0,9,18,2)
    image[510:512]=b'\x55\xaa'
    fat=bytearray(4608);fat[:3]=b'\xf0\xff\xff'
    # Cluster 2 either ends here, or cycles back to itself for the damage case.
    struct.pack_into('<H',fat,3,2 if cycle else 0xfff)
    image[512:512+len(fat)]=fat;image[5120:5120+len(fat)]=fat
    stem,ext=name.split('.')
    entry=bytearray(32);entry[:11]=(stem.ljust(8)+ext.ljust(3)).encode();entry[11]=0x20
    struct.pack_into('<H',entry,26,2);struct.pack_into('<I',entry,28,len(data))
    image[9728:9760]=entry;image[16896:16896+min(len(data),512)]=data[:512]
    return bytes(image)


class MediaTests(unittest.TestCase):
    def test_adler_reference_and_bounds(self):
        stream=bytes.fromhex('00 04 82 24 25 8f 80 7f')
        self.assertEqual(decompress(stream,13),b'AIAIAIAIAIAIA')
        for end in range(len(stream)):
            with self.assertRaises(ValueError):decompress(stream[:end],13)
        with self.assertRaises(ValueError):decompress(stream,12)
        with self.assertRaises(ValueError):decompress(b'\x02\x04',100)
        with self.assertRaises(ValueError):decompress(b'\x00\x03',100)

    def test_fat12_container_and_broken_chain(self):
        data=container('TEST.TXT',b'authored fixture')
        self.assertEqual(_disk_files(floppy('DISK1.CN_',data)),{'DISK1.CN_':data})
        with self.assertRaises(ValueError):_disk_files(floppy('DISK1.CN_',b'x'*600,True))
        for size in (0,100,511,512,1474559):
            with self.assertRaises(ValueError):_disk_files(floppy('DISK1.CN_',data)[:size])

    def test_containers_need_both_disks_and_valid_headers(self):
        names={'TEST.TXT':{'size':4}}
        both={'DISK1.CN_':container('TEST.TXT',b'test'),'DISK2.CN_':bytes.fromhex('05 00 00 b0')}
        self.assertEqual(_installer(both,names),{'TEST.TXT':b'test'})
        with self.assertRaises(ValueError):_installer({'DISK1.CN_':both['DISK1.CN_']},names)
        broken=dict(both);broken['DISK1.CN_']=both['DISK1.CN_'][:-1]
        with self.assertRaises(ValueError):_installer(broken,names)

    def test_zip_duplicates_limits_and_no_path_extraction(self):
        names={'TEST.TXT':{'size':4}}
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'source.zip'
            with zipfile.ZipFile(source,'w') as archive:archive.writestr('../../TEST.TXT',b'test')
            self.assertEqual(read_source(source,names),{'TEST.TXT':b'test'})
            self.assertEqual(list(Path(temp).iterdir()),[source])
            with zipfile.ZipFile(source,'a') as archive:archive.writestr('other/test.txt',b'test')
            with self.assertRaisesRegex(ValueError,'more than one'):read_source(source,names)
            with zipfile.ZipFile(source,'w') as archive:archive.writestr('TEST.TXT',b'large')
            with self.assertRaisesRegex(ValueError,'Different edition'):read_source(source,names)

    def test_rejected_import_preserves_existing_game(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/'installed';target.mkdir();(target/'sentinel.txt').write_text('keep')
            source=Path(temp)/'incomplete.zip'
            with zipfile.ZipFile(source,'w') as archive:archive.writestr('MICKPVGA.EXE',b'wrong edition')
            with self.assertRaises(ValueError):import_game(source,target)
            self.assertEqual((target/'sentinel.txt').read_text(),'keep')
            self.assertEqual(sorted(p.name for p in Path(temp).iterdir()),['incomplete.zip','installed'])


def private_check(archive,installed):
    names=json.loads((ROOT/'asset-manifest.json').read_text())['files']
    with tempfile.TemporaryDirectory(prefix='Mickey archive import ') as temp:
        base=Path(temp);target=base/'Imported game'
        import_game(archive,target)
        assert not validate(target)
        for name in names:assert (target/name).read_bytes()==(installed/name).read_bytes(),name
        # Both common re-packaging paths work, including filenames and folders with spaces.
        disk_dir=archive.parent/'disk-images/000668_mickeys_abc'
        if disk_dir.is_dir():
            with zipfile.ZipFile(base/'Original disk pair.zip','w') as zipped:
                for path in disk_dir.glob('*.img'):zipped.write(path,'Disks/'+path.name)
            assert not validate(base/'Original disk pair.zip')
            assert not validate(disk_dir)
        with zipfile.ZipFile(base/'Installed game.zip','w') as zipped:
            for name in names:zipped.write(target/name,'My game/'+name)
        assert not validate(base/'Installed game.zip')
        before={p.name:p.stat().st_mtime_ns for p in target.iterdir()}
        import_game(archive,target)
        assert before=={p.name:p.stat().st_mtime_ns for p in target.iterdir()}
        with zipfile.ZipFile(base/'Wrong copy.zip','w') as zipped:zipped.writestr('MICKPVGA.EXE',b'wrong')
        try:import_game(base/'Wrong copy.zip',target)
        except ValueError:pass
        else:raise AssertionError('An incomplete copy replaced the verified import')
        assert before=={p.name:p.stat().st_mtime_ns for p in target.iterdir()}
        print(json.dumps(dict(archive=str(archive),matchedFiles=len(names),matchesOriginalInstaller=True,
                             zippedDisks=disk_dir.is_dir(),installedZip=True,repeatPreservedFiles=True,
                             rejectedImportPreservedFiles=True)))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--archive',type=Path);parser.add_argument('--installed',type=Path)
    args=parser.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MediaTests))
    if not result.wasSuccessful():raise SystemExit(1)
    if args.archive:
        if not args.installed:parser.error('--installed is required with --archive')
        private_check(args.archive.resolve(),args.installed.resolve())
