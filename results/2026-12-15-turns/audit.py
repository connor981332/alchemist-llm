"""Run after quality.py, oracle.py and summarize.py."""
from collections import Counter,defaultdict
import gzip,csv,json,statistics
from pathlib import Path
from fixtures import tasks
from oracle import score
records=[json.loads(l) for l in gzip.open('runs.jsonl.gz')]
rs=list(csv.DictReader(open('requests.csv')))
blocks=list(csv.DictReader(open('blocks.csv')))
short=set(list(tasks)[:12])
def total(group,key): return sum(float(r[key]) for r in group)
for arm in ('serial','mtp','hybrid','span','lookup','map','trace','gate'):
    group=[r for r in rs if r['arm']==arm]
    if not group: continue
    print(arm,'min/median clock, median floor, PL1/PL2/thermal, samples, max VRAM/RSS',
          min(float(r['MHz']) for r in group),statistics.median(float(r['MHz']) for r in group),
          statistics.median(float(r['floor']) for r in group),
          *[int(total(group,k)) for k in ['PL1','PL2','thermal','samples']],
          *[max(int(r[k]) for r in group) for k in ['VRAM','RSS']])
    for phase in ('cold','cached'):
        g=[r for r in group if r['name'] in short and r['depth']=='0' and r['phase']==phase and r['passed']=='1']
        if g: print('  passing short',phase,len(g),'wall pp decode ms, commits',*[round(total(g,k),2) for k in ('wall','pp_ms','gen_ms','commits')])
    g=[r for r in group if r['name']=='adapt' and r['phase']=='cached']
    if g: print('  adapt cached tps',[r['tps'] for r in g])
    for copy in ('0','1'):
        b=[r for r in blocks if r['arm']==arm and r['copy']==copy and r['depth']=='0' and r['name'] in short and int(r['width'])]
        if not b: continue
        print('  copy',copy,'width, accepted histogram',Counter((r['width'],r['accepted']) for r in b),
              'us/proposal',round(total(b,'us')/total(b,'width'),2),'commits/block',round(total(b,'committed')/len(b),3))
        if arm=='trace':
            failed=[r for r in b if int(r['width'])>int(r['accepted'])]
            print('  failed blocks',len(failed),'cross-source wins',sum(int(r['lookup'])>int(r['accepted']) for r in failed),
                  'lookup>=7',sum(int(r['lookup'])>=7 for r in failed),'draft ms failed',total(failed,'us')/1000)
for d in (0,16384,32768):
    g=[r for r in blocks if r['arm']=='gate' and r['update_us'] and int(r['depth'])==d]
    if g:
        print('gate',d,'build median us',statistics.median(int(r['update_us']) for r in g if r['pos']=='1'),
              'update median us',statistics.median(int(r['update_us']) for r in g if r['pos']!='1'),
              'lookup median, p99 us',statistics.median(int(r['lookup_us']) for r in g),statistics.quantiles([int(r['lookup_us']) for r in g],n=100)[98],
              'copy outcomes',Counter(int(r['accepted']) for r in g if r['copy']=='1'))
for r in records:
    if r['arm']=='forced':
        print('teacher',r['name'],[e[1:] for e in r['events'] if e[0]=='DIFF'])
    if r['arm']=='gate' and r['name']=='snapshot' and r['phase']!='cached':
        print('index',r['depth'],next(e for e in r['events'] if e[0]=='SPAN'))
for label in ('novel','mixed','copy','all','passing'):
    passed={r['name'] for r in rs if r['arm']=='serial' and r['phase']=='cold' and r['passed']=='1' and r['depth']=='0'}
    g=[r for r in csv.DictReader(gzip.open('matches.csv.gz','rt')) if r['case'] in short and r['depth']=='0'
       and (label=='all' or label==tasks[r['case']][0] or label=='passing' and r['case'] in passed)]
    print(label,len(g),'ge7 retrospective causal practical, ambiguous',*[sum(int(r[k])>=7 for r in g) for k in ['retrospective','causal','practical']],sum(int(r['branches'])>1 for r in g))
for name in ['new','rewrite','adapt','merge','snapshot','boiler']:
    g=[r for r in csv.DictReader(gzip.open('matches.csv.gz','rt')) if r['case']==name and r['depth']=='0']
    if g: print(name,'ge7 first/second half',*[round(sum(int(r['practical'])>=7 for r in h)/len(h),3) for h in [g[:len(g)//2],g[len(g)//2:]]])
g=[r for r in rs if r['arm']=='forced' and r['forced_errors']=='0']
print('matched teacher cases, commits, ms, rate',len(g),total(g,'commits'),total(g,'gen_ms'),1000*total(g,'commits')/total(g,'gen_ms'))
for arm in ('serial','mtp','hybrid'):
    g=[r for r in rs if r['arm']==arm and (r['phase']=='incremental' or (r['name']=='fix' and r['phase']=='cached'))]
    print('fix cached plus incremental',arm,total(g[:2],'wall'))
for r in rs:
    if r['arm']=='mtp' and r['name']=='snapshot':
        print('snapshot MTP depth,phase,wall,decode,pp,render pct,cores',*[r[k] for k in ('depth','phase','wall','gen_ms','pp_ms','render_pct','cores')])
