"""Differential-test whole compiled blocks, including real x86 control flow."""
import hashlib
import argparse
import os
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
from unicorn import Uc,UC_ARCH_X86,UC_MODE_16
from unicorn import x86_const as X
ROOT=Path(__file__).resolve().parents[1]
SIZE=0x110000
NAMES='AX BX CX DX SI DI BP SP CS DS ES SS IP EFLAGS'.split()
REGS=[getattr(X,'UC_X86_REG_'+n) for n in NAMES]
SKIP={'int','in','out','insb','insw','outsb','outsw','hlt','div','idiv','into','cli','sti','popf','iret','les','lds','bound','daa','das','aaa','aas','mul','imul','rcl','rcr','shl','shr','sar','rol','ror'}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--exe');args=ap.parse_args()
    base=(ROOT/'generated/image.bin').read_bytes()
    catalog=json.loads((ROOT/'generated/catalog.json').read_text())
    rng=random.Random(0xabc1992)
    candidates=[b for b in catalog if b['instructions'] and not b.get('repeats') and b['mnemonics']!=['loop'] and b['segment']*16+b['end']<0x25800 and not(set(b['mnemonics'])&SKIP)]
    rng.shuffle(candidates)
    cases=[];expected=[];raw=[]
    for b in candidates:
        if len(cases)>=96:break
        c=Uc(UC_ARCH_X86,UC_MODE_16);c.mem_map(0,SIZE)
        c.mem_write(0,base)
        # Keep random stack-source registers away from 16-bit stack wrapping.
        # Unicorn RETF reads the second word linearly across SS:FFFF; the
        # native 8086 stack correctly wraps SP before popping CS.
        r=[rng.randrange(0x100,0x1000) for _ in range(8)]+[b['segment'],0x5000,0x6000,0x7000,b['offset'],0x202|(rng.randrange(32)&1)]
        r[2]=rng.randrange(1,9);r[4]=0x200;r[5]=0x300;r[6]=0x1000;r[7]=0x8000
        for reg,val in zip(REGS,r):c.reg_write(reg,val)
        try:c.emu_start(b['segment']*16+b['offset'],0,count=b['instructions'])
        except Exception:continue
        rr=[c.reg_read(reg)&65535 for reg in REGS]
        expected.append((rr,bytes(c.mem_read(0,SIZE))))
        cases.append(b);raw.append(struct.pack('<14H',*r)+base)
    engine=ROOT/args.exe if args.exe else ROOT/'Game/MickeyABC.exe'
    if not engine.exists():engine=ROOT/'build/MickeyABC.exe'
    proc=subprocess.run([str(engine),'--verify-batch'],cwd=ROOT,env=dict(os.environ,PATH=str(ROOT/'Game')+os.pathsep+os.environ.get('PATH','')),creationflags=(0x08004000 if os.name=='nt' else 0),input=struct.pack('<I',len(cases))+b''.join(raw),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    stride=4+28+SIZE
    if proc.returncode or len(proc.stdout)!=stride*len(cases):
        raise SystemExit(f'Native verifier failed: {proc.returncode}, bytes={len(proc.stdout)}, {proc.stderr.decode(errors="replace")}')
    failures=[]
    for i,b in enumerate(cases):
        off=i*stride;ok=struct.unpack_from('<I',proc.stdout,off)[0];r=list(struct.unpack_from('<14H',proc.stdout,off+4));mem=proc.stdout[off+32:off+stride]
        rr,rm=expected[i]
        # Reserved/undefined arithmetic flag bits are not architectural output.
        r[-1]&=0xec5;rr[-1]&=0xec5
        bad=[name for name,a,e in zip(NAMES,r,rr) if a!=e]
        if mem!=rm:bad.append('memory')
        if not ok:bad.append('native status')
        if bad:failures.append(dict(segment=b['segment'],offset=b['offset'],mismatches=bad,actual=r,expected=rr,mnemonics=b['mnemonics']))
    report=dict(compared=len(cases),failures=failures,reference='Unicorn x86-16',seed='abc1992')
    (ROOT/'work/block-conformance.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    return bool(failures)
if __name__=='__main__':sys.exit(main())
