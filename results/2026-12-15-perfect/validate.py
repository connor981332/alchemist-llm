"""Cross-check raw tokens, bonus accounting, forced stops, MTP length replay."""
from summarize import runs, json
for depth in (512,16384,32768):
    ref=json.load(open(f'ref{depth}.json'))
    assert len(json.load(open(f'prompt{depth}.json')))==depth
    examples={}
    for r in runs:
        if r['depth']!=depth or r['arm']=='warm': continue
        key=r['mode'],r['arm']
        examples.setdefault(key,[]).append(r)
        if r['mode'] not in ('matched','prefix','plain','serial'): continue
        assert r['ids']==ref[:len(r['ids'])],key
        t=r['timing']
        assert t['cache_n']==depth-4 and t['prompt_n']==4
        bs=r.get('blocks',[])
        offset=1
        for rows,dt,i,c,replay,rm in bs:
            assert i==offset and not replay and 1<=c<=rows
            offset+=c
            if r['mode']=='prefix' and r['arm']!='dist':
                w,_,stop=r['arm'].partition(':')
                assert rows==min(int(w)+1,len(r['ids'])-i)
                assert c==min(rows,int(stop or rows)),(key,c,rows)
        if bs:
            assert offset in (len(r['ids']),len(r['ids'])-1)
            assert sum(b[0]-1 for b in bs)==t['draft_n']
            assert sum(b[3]-1 for b in bs)==t['draft_n_accepted']
    def trace(r):return [(n-1,c) for n,dt,i,c,rep,rm in r['blocks']]
    control=examples['matched','matched'][0]
    for r in examples['prefix','dist']:
        assert trace(r)==trace(control)
    for w in ('1','2','3','4','7','8','16','dist'):
        assert len(examples['prefix',w])==3
    print(depth,'exact through tested prefix. (proposed, committed) and one serial tail',trace(control))
