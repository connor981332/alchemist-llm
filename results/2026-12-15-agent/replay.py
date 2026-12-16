from repo import *
def replay(name,kind):
    start=clock()
    r=Repo(name)
    trace=[]
    def call(a):
        t=clock()
        try: out=r.tool(a)
        except ValueError as e: out=str(e)
        trace.append([a,out,clock()-t])
        return out
    call(['list'])
    call(['search','ready'])
    assert call(['test'])!='pass'
    for p in sorted(r.allowed & r.files.keys()): call(['read',p])
    if name=='twins':
        assert 'ambiguous' in call(['edit',['replace',A,'t > 0','t >= 0']])
    if name=='stale':
        assert 'stale' in call(['edit',['replace',A,'10','12']])
        call(['read',A])
    edits=[]
    for p in sorted(r.allowed):
        s=r.files.get(p,'')
        new=s
        for (path,a),(_,b) in zip(r.old,r.new):
            if p==path:
                new=new.replace(a,b,1)
                if kind=='replace' and s: edits.append(['replace',p,a,b])
        if kind=='file' or not s: edits.append(['file',p,new])
        elif kind=='diff':
            edits.append(['diff',p,''.join(difflib.unified_diff(s.splitlines(True),new.splitlines(True),p,p))])
        elif kind in ('range','block'):
            for i,(a,b) in enumerate(zip(s.splitlines(True),new.splitlines(True)),1):
                if a!=b:
                    if kind=="block" and s.count(a)>1:
                        a=s.splitlines(True)[i-2]+a
                        b=new.splitlines(True)[i-2]+b
                    edits.append(['range',p,i,a,b] if kind=='range' else
                       ['block',p,f'<<<<<<< SEARCH\n{a.rstrip(chr(10))}\n=======\n{b.rstrip(chr(10))}\n>>>>>>> REPLACE'])
    assert call(['edit',*edits])=='edited',trace[-1]
    call(['diff'])
    assert call(['test'])=='pass' and call(['done'])=='done' and r.evaluate(), name
    print(json.dumps(dict(name=name,kind=kind,trace=trace,wall=clock()-start)))
if __name__=='__main__':
    for name in cases:
        for kind in ['file','replace','diff','range','block']: replay(name,kind)
    for op,args in [('replace',['aa','b']),('range',[1,'aaa','x']),('block',['bad'])]:
        try: apply('aaaa',op,args)
        except (ValueError,AttributeError): continue
        raise AssertionError
    assert apply(src,'function',['ready','def ready(now, due):\n    return now >= due'])==src.replace('now >','now >=')
    assert apply(apply(src,'insert',['def ready','# new\n']),'delete',['# new\n'])==src
