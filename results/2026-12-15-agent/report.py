import csv,statistics as st,gzip,json,collections
tasks=list(csv.DictReader(open('tasks.csv')))
qs=list(map(json.loads,gzip.open('requests.gz')))
for label,modes,arm in [
 ('held base',['agentA','agentD'],'file'),('held host',['agenthostB','agenthostC'],'fast'),
 ('guided base',['agentGuideA','agentGuideD'],'file'),('guided host',['agenthostGuideB','agenthostGuideC'],'fast'),
 ('ref',['agentGuideRef1','agentGuideRef4'],'fast'),('candidate',['agenthostGuideRef2','agenthostGuideRef3'],'fast')]:
    rows=[r for r in tasks if r['mode'] in modes and r['arm']==arm]
    if not rows: continue
    def vals(k): return [float(r[k]) for r in rows if r[k]]
    def total(k): return sum(vals(k))
    print(label,len(rows),'median [range]',*[round(f(vals('wall')),3) for f in [st.median,min,max]])
    print({k:round(total(k),4) for k in 'wall ok n pp decode generated cached new tools parse apply validation badedit retry repeat samples pl1 pl2 thermal'.split()})
    print('medians',{k:round(st.median(vals(k)),3) for k in 'useful first passed recovery cores render mhz floor'.split() if vals(k)})
    print('successful paired',round(sum(float(r['wall']) for r in rows if r['name']!='grace'),3))
    reqs=[q for q in qs if len(q['label'])==6 and q['label'][0] in modes and q['label'][2]==arm]
    print('restores',sum('restored context checkpoint' in e for q in reqs for e in q['events']))
    print('first prompts',sum(len(q['prompt']) for q in reqs if q['label'][-1]==0))
for d in (16384,32768,61440):
    print(d,*[round(float(r['pp']),3) for r in csv.DictReader(open('probes.csv')) if r['mode']=='stockDeep' and int(r['depth'])==d and r['phase'] in '16 64 128 256 512 1024 2048'.split()])
