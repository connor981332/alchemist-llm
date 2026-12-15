# Substitute only the tile loader and dot in the fork's one-column MMVQ loop.
from pathlib import Path
import sys
v=Path(sys.argv[1])
src=(v/'mul_mat_vecq.comp').read_text()
raw="""
layout(binding=0) readonly buffer Words { uint words[]; };
struct a_tile {uint hash;};
a_tile load_a_tile(uint ib,uint halfidx){
    uint b=44*(ib/8), j=4*halfidx;
    uint h=words[b]+words[b+1]+words[b+2]+words[b+3];
    [[unroll]] for(uint k=0;k<4;k++){
        h+=words[b+4+j+k]+words[b+12+8*((ib%8)/2)+j+k];
    }
    return a_tile((h^(h>>16))&65535u);
}
float dot_a_tile(a_tile t){return float(t.hash);}
"""
key='#include "mul_mat_vecq_funcs.glsl"'
assert src.count(key)==1
Path('build/order.comp').write_text(src.replace(key,raw))
func=(v/'mul_mat_vecq_funcs.glsl').read_text()
a=func.index('FLOAT_TYPE dot_a_tile',func.index('// 4-byte loads for Q4_K blocks'))
b=func.index('\n}',a)
# Sum all 16 reconstructed weights via a packed dot with ones.
func=func[:a]+"""float dot_a_tile(a_tile t){
    int q=0;
    [[unroll]] for(int i=0;i<4;i++) q+=dotPacked4x8EXT(t.qs[i],0x01010101);
    return t.dm_scale.x*float(q)-16.0*t.dm_scale.y;"""+func[b:]
Path('build/unpack.comp').write_text(src.replace(key,func))
