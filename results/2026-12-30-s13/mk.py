import sys
blk={16:66,17:74,18:98,21:110,22:82,20:144}  # bytes per 256 weights (iq2_s 82, iq4_nl 8*18)
out=[]
def src(t,k,m,e):
    b=blk[t]; row=k//256*b if t!=20 else k//32*18
    unit=b if t!=20 else 18
    return f"{t} {k} {m} {e} 1 {unit} {row} {row*m} {row*m*e}"
def f32(a,b,c,d,): return f"0 {a} {b} {c} {d} 4 {4*a} {4*a*b} {4*a*b*c}"
z="16 "+"0 "*16
for t in (20,21,22,17):
  for n in (1,2,4,8):
    k=2304;m=2304
    out.append(f"28 0 {m} {n} 1 1 {z}2 {src(t,k,m,1)} {f32(k,n,1,1)} dense-t{t}-n{n}")
    out.append(f"29 0 {m} 8 {n} 1 {z}3 {src(t,k,m,8)} {f32(k,1,n,1)} 26 8 {n} 1 1 4 32 {32*n} {32*n} moe-t{t}-n{n}")
open(sys.argv[1],'w').write('\n'.join(out)+'\n')
