#!/usr/bin/env python3
"""Print GGUF metadata keys matching patterns, plus the block (layer) range.

Usage: scripts/gguf_meta.py MODEL.gguf [pattern ...]
Example: scripts/gguf_meta.py Inkling-2-Mini-UD-IQ4_XS.gguf loop expert sliding
"""
import struct,sys
f=open(sys.argv[1],"rb"); pat=sys.argv[2:]
assert f.read(4)==b"GGUF"; ver,nt,nkv=struct.unpack("<IQQ",f.read(20))
def s(): n=struct.unpack("<Q",f.read(8))[0]; return f.read(n).decode(errors="replace")
SZ={0:"B",1:"b",2:"H",3:"h",4:"I",5:"i",6:"f",7:"?",10:"Q",11:"q",12:"d"}
def val(t):
    if t==8: return s()
    if t==9:
        et,n=struct.unpack("<IQ",f.read(12))
        if n>64:
            if et==8: [s() for _ in range(n)]
            else: f.seek(struct.calcsize("<"+SZ[et])*n,1)
            return f"[{n} items]"
        return [val(et) for _ in range(n)]
    c="<"+SZ[t]; return struct.unpack(c,f.read(struct.calcsize(c)))[0]
names=[]
for _ in range(nkv):
    k=s(); t=struct.unpack("<I",f.read(4))[0]; v=val(t)
    if any(p in k for p in pat): print(k,"=",v)
for _ in range(nt):
    n=s(); nd=struct.unpack("<I",f.read(4))[0]; dims=struct.unpack("<"+"Q"*nd,f.read(8*nd)); tt,off=struct.unpack("<IQ",f.read(12)); names.append((n,dims,tt))
import re
blks=sorted({int(m.group(1)) for n,_,_ in names if (m:=re.match(r"blk\.(\d+)\.",n))})
print("blocks:",blks[0],"-",blks[-1], "count",len(blks))
