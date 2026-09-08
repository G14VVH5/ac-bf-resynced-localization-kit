#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch02_toolkit.py — dump & pack text for a standalone AC:BF Resynced patch_02
==============================================================================
Works directly on the provided standalone shell (DataPC_boot_patch_02.forge).
The text resources inside the shell are stored UNCOMPRESSED, so you do NOT need
the ResHax tool or any Oodle decoder for the text workflow.

Two commands:

  dump  — read a text resource (FD8 = UI, FD9 = dialogue) out of the forge and
          write a TSV you can translate.  key = <hash>:<delta>, then the text.
            python patch02_toolkit.py dump DataPC_boot_patch_02.forge --fd8 -o ui_en.tsv
            python patch02_toolkit.py dump DataPC_boot_patch_02.forge --fd9 -o dlg_en.tsv

  pack  — put your translated FD8/FD9 .bin files back INTO the shell (atlases and
          metadata stay untouched) and write the final mod forge.
            python patch02_toolkit.py pack DataPC_boot_patch_02.forge \
                   --fd8 ui_gr.bin --fd9 dlg_gr.bin -o MyMod_patch_02.forge

To turn a translated TSV back into a .bin you need a LocalizationPackage builder
that can rebuild the grammar dictionary (Re-Pair) so long lines don't overflow
the 65535-byte block limit. Ask G14VVH5 for `locpkg_rebuild.py` if your language
needs it (accented Latin usually does).

Font atlases: for a Latin-alphabet language you do NOT touch them — the base
game font already covers Latin. Just translate the two text resources.
"""
import argparse, struct, sys

CNT_OFF=0x41a; TOC_PTR_OFF=0x41e; HDR_END=0x42e; ALIGN=0x10000
MAGIC=bytes.fromhex("33AAFB5799FA0410"); DB_VER,DB_COMP,DB_UNK=3,4,0x80040000; CHUNK=262144
LOC_MARK=bytes.fromhex("b58983d2")
FD8=0x0000020446537FD8; FD9=0x0000020446537FD9

# ---------- forge ----------
def adler0(b):
    MOD=65521; a=0; s=0
    for x in b: a=(a+x)%MOD; s=(s+a)%MOD
    return (s<<16)|a
def parse_forge(d):
    if d[:8]!=b'scimitar': raise SystemExit("not a scimitar forge")
    count=struct.unpack_from('<I',d,CNT_OFF)[0]; toc=struct.unpack_from('<Q',d,TOC_PTR_OFF)[0]
    rows=[]
    for k in range(count):
        o=toc+24*k
        rows.append(dict(off=struct.unpack_from('<Q',d,o)[0],rid=struct.unpack_from('<Q',d,o+8)[0],
                         size=struct.unpack_from('<I',d,o+16)[0],typ=struct.unpack_from('<I',d,o+20)[0]))
    return count,toc,rows
def parse_db(d,p):
    o=p+8; o+=3; o+=4
    n=struct.unpack_from('<I',d,o)[0]; o+=4
    sizes=[struct.unpack_from('<II',d,o+i*8) for i in range(n)]; o+=8*n
    ch=[]
    for u,c in sizes: o+=4; ch.append((u,c,d[o:o+c])); o+=c
    return o,ch
def encode_db(payload):
    chunks=[payload[i:i+CHUNK] for i in range(0,len(payload),CHUNK)] or [b'']
    out=bytearray(MAGIC)+struct.pack('<HB',DB_VER,DB_COMP)+struct.pack('<I',DB_UNK)+struct.pack('<I',len(chunks))
    for c in chunks: out+=struct.pack('<II',len(c),len(c))
    for c in chunks: out+=struct.pack('<I',adler0(c))+c
    return bytes(out)
def hdr_payload(d,off):
    _,ch=parse_db(d,off); return ch[0][2]
def decoded_payload(d,off):
    end1,_=parse_db(d,off); _,ch=parse_db(d,end1)
    if not all(u==c for u,c,_ in ch):
        raise SystemExit("this resource is compressed; use the shell provided by G14VVH5 (text is stored raw there)")
    return b''.join(dc for u,c,dc in ch)
def build_resource_bytes(orig_hdr_payload, rid, decoded):
    hp=bytearray(orig_hdr_payload)
    struct.pack_into('<Q',hp,2,rid); struct.pack_into('<I',hp,10,len(decoded))
    return encode_db(bytes(hp))+encode_db(decoded)

# ---------- LocalizationPackage decode (read-only, for dump) ----------
def loc_read_strings(data):
    m=data.find(LOC_MARK)
    if m<0: raise SystemExit("no LocalizationPackage marker")
    p=m+8
    u16=lambda o: struct.unpack_from(">H",data,o)[0]
    u32=lambda o: struct.unpack_from(">I",data,o)[0]
    i=p
    A=u16(i); i+=2; B=u16(i); i+=2
    ent=[(u16(i+k*4),u16(i+k*4+2)) for k in range(B)]; i+=B*4
    C=u16(i); i+=2
    recs=[]
    for k in range(C):
        o=i+k*16
        recs.append((struct.unpack_from(">Q",data,o)[0],u32(o+8),u32(o+12)))
    blocks=[]
    for (h,offA,offB) in recs:
        bo=p+offB; N=u16(bo); bo+=2
        lim=[u16(bo)]; bo+=2; dl=[0]
        for _ in range(N):
            dl.append(u16(bo)); bo+=2; lim.append(u16(bo)); bo+=2
        blocks.append((dl,lim))
    sys.setrecursionlimit(1000000)
    cache={}
    def ex(k,d=0):
        if k in cache: return cache[k]
        if d>400 or not (0<=k<len(ent)): return ""
        a,b=ent[k]
        s="" if (a==0 and b==0) else (chr(a) if b==0 else ex(b,d+1)+ex(a,d+1))
        cache[k]=s; return s
    K=A*255; out=[]
    for (h,offA,offB),(dl,lim) in zip(recs,blocks):
        q=p+offA; cnt=0
        for j,dlt in enumerate(dl):
            frag=[]
            while cnt<lim[j] and q<len(data):
                b=data[q]; q+=1; cnt+=1
                if b<A: idx=b
                elif b==0xFF: idx=struct.unpack_from(">H",data,q)[0]; q+=2; cnt+=2
                else: b2=data[q]; q+=1; cnt+=1; idx=((b<<8)|b2)-K
                frag.append(ex(idx+1))
            out.append((h,dlt,"".join(frag)))
    return out

def esc(t): return t.replace('\\','\\\\').replace('\n','\\n').replace('\r','\\r').replace('\t','\\t')

# ---------- commands ----------
def cmd_dump(a):
    d=open(a.forge,'rb').read(); _,_,rows=parse_forge(d)
    rid=FD8 if a.fd8 else FD9
    row=next(r for r in rows if r['rid']==rid)
    payload=decoded_payload(d,row['off'])
    rows_txt=loc_read_strings(payload)
    with open(a.out,'w',encoding='utf-8') as f:
        f.write("key\ttext\n")
        for h,dlt,t in rows_txt:
            f.write(f"{h:016X}:{dlt}\t{esc(t)}\n")
    print(f"dumped {len(rows_txt):,} strings -> {a.out}")

def cmd_pack(a):
    d=open(a.forge,'rb').read(); count,toc,rows=parse_forge(d)
    repl={}
    if a.fd8: repl[FD8]=open(a.fd8,'rb').read()
    if a.fd9: repl[FD9]=open(a.fd9,'rb').read()
    if not repl: raise SystemExit("give --fd8 and/or --fd9")
    header=bytearray(d[:HDR_END]); body=bytearray(); new_rows=[]
    for r in rows:
        start=HDR_END+len(body)
        if r['rid'] in repl:
            rb=build_resource_bytes(hdr_payload(d,r['off']), r['rid'], repl[r['rid']])
            print(f"  replace 0x{r['rid']:016X} <- {len(repl[r['rid']]):,}b")
        else:
            rb=d[r['off']:r['off']+r['size']]
        body+=rb
        new_rows.append(dict(off=start,rid=r['rid'],size=len(rb),typ=r['typ']))
    toc_off=HDR_END+len(body)
    struct.pack_into('<I',header,CNT_OFF,len(new_rows))
    struct.pack_into('<Q',header,TOC_PTR_OFF,toc_off)
    tb=bytearray()
    for r in new_rows: tb+=struct.pack('<QQII',r['off'],r['rid'],r['size'],r['typ'])
    out=bytearray(header)+body+tb; out+=b'\x00'*((-len(out))%ALIGN)
    open(a.out,'wb').write(out)
    print(f"-> {a.out} ({len(out):,} bytes)")

def main():
    ap=argparse.ArgumentParser()
    sp=ap.add_subparsers(dest='cmd',required=True)
    dp=sp.add_parser('dump'); dp.add_argument('forge')
    g=dp.add_mutually_exclusive_group(required=True)
    g.add_argument('--fd8',action='store_true'); g.add_argument('--fd9',action='store_true')
    dp.add_argument('-o','--out',required=True)
    pp=sp.add_parser('pack'); pp.add_argument('forge')
    pp.add_argument('--fd8'); pp.add_argument('--fd9'); pp.add_argument('-o','--out',required=True)
    a=ap.parse_args()
    (cmd_dump if a.cmd=='dump' else cmd_pack)(a)

if __name__=='__main__':
    main()
