"""Reproducible MZ -> native C basic-block lift using pcrecomp (no interpreter).

Original game files and generated translations stay local. Unknown indirect
targets fail closed; add their captured addresses and regenerate ahead of time.
"""
import collections
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import argparse

ROOT = Path(__file__).resolve().parents[1]
PC = ROOT / 'tools/pcrecomp'
sys.path[:0] = [str(ROOT / 'tools'), str(PC / 'tools/disasm'), str(PC / 'tools/lift')]
import decode16
import lift16
from decode16 import Decoder, OpType

LOAD = 0x110
EXPECTED = '3efb943390b86e4b5974b6745b247399d96448881384823781b24acf9652f74f'
DRIVER_HASH = 'efbea7de6fc79dacf51835c1ee6fa60dafb407213973ca84248572051930f7bf'
JCC = dict(jo='of(cpu)', jno='!of(cpu)', jb='cf(cpu)', jae='!cf(cpu)',
           je='zf(cpu)', jne='!zf(cpu)', jbe='cf(cpu)||zf(cpu)', ja='!cf(cpu)&&!zf(cpu)',
           js='sf(cpu)', jns='!sf(cpu)', jp='pf(cpu)', jnp='!pf(cpu)',
           jl='sf(cpu)!=of(cpu)', jge='sf(cpu)==of(cpu)',
           jle='zf(cpu)||(sf(cpu)!=of(cpu))', jg='!zf(cpu)&&(sf(cpu)==of(cpu))')

def image(profile=None):
    global EXPECTED
    profile=profile or {}
    raw = (ROOT / profile.get('data_root','.') / profile.get('executable','MICKEY.EXE')).read_bytes()
    EXPECTED=profile.get('sha256',EXPECTED)
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise SystemExit('Unsupported executable hash for this profile')
    sys.path.insert(0,str(PC/'tools/drm'))
    import unexepack
    if unexepack.is_packed(raw):raw=unexepack.unpack(raw)
    h = struct.unpack_from('<14H', raw)
    size = (h[2]-1)*512+(h[1] or 512)
    mem = bytearray(0x110000)
    module = raw[h[4]*16:size]
    mem[LOAD*16:LOAD*16+len(module)] = module
    for k in range(h[3]):
        off, seg = struct.unpack_from('<HH', raw, h[12]+k*4)
        a = LOAD*16+seg*16+off
        struct.pack_into('<H', mem, a, (struct.unpack_from('<H', mem, a)[0]+LOAD)&65535)
    return mem, (h[11]+LOAD,h[10]), (h[7]+LOAD,h[8]), len(module),raw

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--profile',default='recomp.json');args=ap.parse_args()
    (ROOT/'work').mkdir(exist_ok=True)
    config=ROOT/args.profile
    profile=json.loads(config.read_text()) if config.exists() else {}
    mem, entry, stack, module_size,raw = image(profile)
    out = ROOT / 'generated'
    out.mkdir(exist_ok=True)
    if profile.get('edition')=='vga':
        from indoor_art import write_rooms
        manifest=json.loads((ROOT/'asset-manifest.json').read_text())
        write_rooms(ROOT/profile['data_root'], out/'indoor-rooms.bin', manifest)
    image_path=out/'image.bin'
    if not image_path.exists() or image_path.read_bytes()!=mem:image_path.write_bytes(mem)
    seeds = {entry}
    if config.exists():
        seeds |= {tuple(x) for x in profile['indirect_targets']}
    # The driver's destination is fixed by this MZ build's allocation layout.
    # Rebuild directly from the user-supplied file; no captured game RAM needed.
    for desc in profile.get('drivers',[]):
        driver=(ROOT/profile.get('data_root','.')/desc['file']).read_bytes()
        if hashlib.sha256(driver).hexdigest()!=desc['sha256']:raise SystemExit('Unsupported driver hash')
        if desc.get('format')=='raw':
            db=desc['load_segment']*16;mem[db:db+len(driver)]=driver
            for o in range(0,min(96,len(driver)),3):
                if driver[o] not in (0xe9,0xeb):break
                seeds.add((desc['load_segment'],o))
            continue
        sys.path.insert(0,str(PC/'tools/drm'));import unexepack
        if unexepack.is_packed(driver):driver=unexepack.unpack(driver)
        dh=struct.unpack_from('<14H',driver)
        db=desc['load_segment']*16
        ds=(dh[2]-1)*512+(dh[1] or 512)
        code=driver[dh[4]*16:ds]
        mem[db:db+len(code)]=code
        for k in range(dh[3]):
            o,s=struct.unpack_from('<HH',driver,dh[12]+k*4)
            a=db+s*16+o
            struct.pack_into('<H',mem,a,(struct.unpack_from('<H',mem,a)[0]+desc['relocation_segment'])&65535)
    h=struct.unpack_from('<14H',raw)
    # DOS relocation records in DGROUP name statically stored far pointers.
    dgroup=profile.get('dgroup',0x1b1e)
    code_segs=set(profile.get('code_segments',[LOAD+x for x in (0,0x77,0x228,0x41c,0x744,0xa97,0xced,0xe6f,0x1696,0x16ed,0x18f3)]))
    for k in range(h[3]):
        o,s=struct.unpack_from('<HH',raw,h[12]+k*4)
        a=LOAD*16+s*16+o
        if a>=dgroup*16 and a>=2:
            target_off,target_seg=struct.unpack_from('<HH',mem,a-2)
            if target_seg in code_segs and LOAD*16<=target_seg*16+target_off<dgroup*16:
                seeds.add((target_seg,target_off))
    for table in profile.get('near_jump_tables',[]):
        s,o,n=table['segment'],table['offset'],table['count']
        if not (0<n<=256 and 0<=o<=65536-2*n):raise SystemExit('Invalid near jump table extent')
        targets=struct.unpack_from('<'+'H'*n,mem,s*16+o)
        for target in targets:
            if target:
                if not (LOAD*16<=s*16+target<dgroup*16):raise SystemExit('Near table target outside original code')
                seeds.add((s,target))
    queue = collections.deque(sorted(seeds))
    blocks = {}
    catalog=[]
    errors = []
    switch_tables = {}
    def enqueue(s,o):
        p=(s&65535,o&65535)
        if p not in blocks:
            queue.append(p)
        return p
    while queue:
        seg,off = queue.popleft()
        if (seg,off) in blocks:
            continue
        blocks[seg,off] = None
        a = seg*16+off
        dc = Decoder(bytes(mem[seg*16:seg*16+65536]))
        dc.pos = off
        insns = []
        flow = None
        for _ in range(256):
            ins = dc.decode_one()
            if ins is None:
                errors.append([seg,dc.pos,'decode failure'])
                break
            m = ins.mnemonic
            if m in JCC or m.startswith('loop') or m in ('jcxz','call','call far','jmp','jmp far','ret','retf','iret','hlt'):
                flow = ins
                break
            insns.append(ins)
            if dc.pos >= 65535:
                break
        lf = lift16.Lifter(hdr_size=0)
        lf.far_base=0
        lift16._CODE_SEG = f'{seg:04X}'
        # The pcrecomp arithmetic/string/flags lowering operates directly on
        # CPU state. Flow is lowered below to a bounded, nonrecursive trampoline.
        c = lf.lift_function('block', insns, 0)
        body = c[c.index('{')+1:c.rindex('}')]
        body = '\n'.join(x for x in body.splitlines() if 'RECOMP_ENTER' not in x and '/* fallthrough ' not in x)
        body = body.replace(f'SEG_{seg:04X}',f'0x{seg:04X}')
        if 'UNHANDLED' in body or 'TODO' in body or 'needs dispatch' in body:
            errors.append([seg,off,'unsupported lowering'])
            body = 'unsupported(cpu);'
        nxt = dc.pos & 65535
        tail = f'cpu->ip=0x{nxt:04X};'
        if flow:
            m,op = flow.mnemonic,flow.op1
            fall = (flow.address+flow.length)&65535
            # Bounded 16-bit C switch idiom: CMP AX,max; JBE dispatch;
            # JMP default; SHL AX,1; XCHG AX,BX; JMP CS:[BX+table].
            # The compare proves the table extent; never scan arbitrary data
            # for plausible instruction addresses.
            if m=='jmp' and flow.address>=11:
                guard=bytes(mem[seg*16+flow.address-11:seg*16+flow.address+5])
                if len(guard)==16 and guard[0]==0x3d and guard[3:6]==b'\x76\x03\xe9' and guard[8:14]==b'\xd1\xe0\x93\x2e\xff\xa7':
                    count=struct.unpack_from('<H',guard,1)[0]+1
                    table=struct.unpack_from('<H',guard,14)[0]
                    if table==fall and count<=256:
                        targets=struct.unpack_from('<'+'H'*count,mem,seg*16+table)
                        if all(LOAD*16<=seg*16+t<dgroup*16 for t in targets):
                            for t in targets:enqueue(seg,t)
                            switch_tables[seg,table]=count
            if m in JCC or m.startswith('loop') or m=='jcxz':
                t=op.disp&65535
                enqueue(seg,t);enqueue(seg,fall)
                cond=JCC.get(m)
                if m=='jcxz': cond='cpu->cx==0'
                if m.startswith('loop'):
                    body += '\n    cpu->cx--;'
                    cond='cpu->cx!=0'
                    if m=='loopz': cond+='&&zf(cpu)'
                    if m=='loopnz': cond+='&&!zf(cpu)'
                tail=f'cpu->ip=({cond})?0x{t:04X}:0x{fall:04X};'
                if m=='loop' and t==flow.address and not insns:
                    # A bare LOOP is a hardware-speed delay. Collapse it to a
                    # paced host wait, preserving CX/flags and avoiding a spin.
                    body=''
                    tail=f'native_delay(cpu); cpu->ip=0x{fall:04X};'
                if m=='loop' and len(insns)==1 and insns[0].mnemonic=='in' and t==insns[0].address:
                    body=''
                    tail=f'native_io_delay(cpu); cpu->ip=0x{fall:04X};'
            elif m.startswith('call') or m.startswith('jmp'):
                far = op.type==OpType.FAR or 'far' in m or (op.type==OpType.MEM and op.size==4)
                if op.type==OpType.FAR:
                    s,t=op.far_seg,op.disp
                    target=f'uint16_t ts=0x{s:04X}, ti=0x{t:04X};'
                    enqueue(s,t)
                elif op.type in (OpType.REL8,OpType.REL16):
                    t=op.disp&65535
                    target=f'uint16_t ts=cpu->cs, ti=0x{t:04X};'
                    enqueue(seg,t)
                elif far:
                    s,o=lift16._mem_addr(op)
                    target=f'uint16_t ti=mem_read16(cpu,{s},{o}), ts=mem_read16(cpu,{s},(uint16_t)({o} + 2));'
                else:
                    target=f'uint16_t ts=cpu->cs, ti={lift16._read(op)};'
                tail=target
                if m.startswith('call'):
                    enqueue(seg,fall)
                    if far: tail+=' push16(cpu,cpu->cs);'
                    tail+=f' push16(cpu,0x{fall:04X});'
                tail+=' cpu->cs=ts; cpu->ip=ti;'
            elif m in ('ret','retf','iret'):
                tail='cpu->ip=pop16(cpu);'
                if m in ('retf','iret'): tail+=' cpu->cs=pop16(cpu);'
                if m=='iret': tail+=' cpu->flags=pop16(cpu); cpu->dir=!!(cpu->flags&FLAG_DF);'
                if op: tail+=f' cpu->sp+={op.disp};'
            elif m=='hlt':
                enqueue(seg,fall)
                tail=f'native_halt(cpu); cpu->ip=0x{fall:04X};'
        else:
            enqueue(seg,nxt)
        if profile.get('edition')=='vga':
            if seg==0x094a and off==0x1446:body='native_word_observe(cpu);\n'+body
            if seg==0x1a0d and off in (0x35a,0x361):body='native_asset_begin(cpu);\n'+body
            if seg==0x1a0d and off in (0x528,0x54b,0x568,0x7aa,0x7cd,0x7ea):body='native_bitmap_observe(cpu);\n'+body
            if seg==0x026a and off in (0x2bfa,0x2c8a):body='native_activity_observe(cpu); if(cpu->halted)return 1;\n'+body
            if seg==0x026a and off==0x2c8f:body='native_activity_key(cpu->ax);\n'+body
            if seg==0x026a and off==0x2886:body='native_transition_frame(cpu);\n'+body
            if seg==0x026a and off==0x289c:body+='\nnative_transition_wait(cpu);'
            if flow and seg==0x1a0d and flow.address==0x386 and flow.mnemonic=='retf':tail='native_asset_end(cpu); '+tail
        blocks[seg,off]=(body+'\n    '+tail).replace(f'SEG_{seg:04X}',f'0x{seg:04X}')
        catalog.append(dict(segment=seg,offset=off,instructions=len(insns)+(1 if flow else 0),
                            end=dc.pos,repeats=any(i.prefix in ('rep','repnz') for i in insns),mnemonics=[i.mnemonic for i in insns]+([flow.mnemonic] if flow else [])))
        if len(blocks)>40000: raise SystemExit('Discovery limit exceeded')
    if errors:
        (ROOT/'work/lift-errors.json').write_text(json.dumps(errors,indent=2))
        raise SystemExit('Static lowering failed; see work/lift-errors.json')
    # Each translation unit holds a native switch for a subset of original
    # CS:IP addresses. No original opcode is fetched at runtime.
    rows=sorted(blocks.items())
    for f in out.glob('blocks_*.c'): f.unlink()
    for k in range(0,len(rows),160):
        chunk=rows[k:k+160]
        text=['#include "host.h"',f'int blocks_{k//160}(CPU *cpu, uint32_t key) {{','switch(key) {']
        for (s,o),body in chunk:
            sig=bytes(mem[s*16+o:s*16+o+8])
            literal=''.join(f'\\x{x:02x}' for x in sig)
            text += [f'case 0x{(s<<16|o):08X}u: {{',f'if(memcmp(cpu->mem+0x{s*16+o:X},"{literal}",8)){{changed_code(cpu);return 1;}}',body,'return 1; }']
        text+=['default:return 0;','}}']
        (out/f'blocks_{k//160:03}.c').write_text('\n'.join(text))
    n=(len(rows)+159)//160
    dispatch=['#include "host.h"']+[f'int blocks_{k}(CPU*,uint32_t);' for k in range(n)]
    dispatch+=['int native_step(CPU *cpu) { uint32_t key=((uint32_t)cpu->cs<<16)|cpu->ip;']
    # Balance the static range tree: pixel/decoder loops must not test
    # dozens of unrelated code chunks for every compiled basic block.
    def branch(lo,hi):
        if lo==hi:return [f'return blocks_{lo}(cpu,key);']
        mid=(lo+hi)//2
        last=rows[min((mid+1)*160,len(rows))-1][0]
        bound=(last[0]<<16)|last[1]
        return [f'if(key<=0x{bound:08X}u) {{']+branch(lo,mid)+['}else{']+branch(mid+1,hi)+['}']
    dispatch+=branch(0,n-1)+['}']
    (out/'dispatch.c').write_text('\n'.join(dispatch))
    (out/'entry.h').write_text(f'#define ENTRY_CS {entry[0]}\n#define ENTRY_IP {entry[1]}\n#define ENTRY_SS {stack[0]}\n#define ENTRY_SP {stack[1]}\n')
    with (out/'entry.h').open('a') as f:
        f.write(f'#define EGA_BUILD {int(profile.get("edition","ega")=="ega")}\n')
        f.write('#define DEFAULT_DATA '+json.dumps(profile.get('data_root','.'))+'\n')
        f.write('#define DOS_COMMAND '+json.dumps(profile.get('command_line',''))+'\n')
    report=dict(exe_sha256=EXPECTED,pcrecomp_commit=profile.get('toolkit_commit','c15bbe6280b61a04baa62157c71962578f8f2827'),blocks=len(blocks),lift_errors=errors,seeds=len(seeds),module_bytes=module_size,switch_tables=[dict(segment=s,offset=o,count=n) for (s,o),n in sorted(switch_tables.items())])
    (ROOT/'work/lift-report.json').write_text(json.dumps(report,indent=2))
    (out/'catalog.json').write_text(json.dumps(catalog))
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
