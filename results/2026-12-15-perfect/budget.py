"""Measured whole-window budgets and equal-width rollback diagnostics."""
from summarize import data, med,speed,csv
with open('budgets.csv','w') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow('depth arm commits evaluations ms spare_serial spare_mtp spare_1.5x_serial spare_2x_serial spare_1.5x_mtp spare_2x_mtp same_mtp_memory_MiB'.split())
    for (d,m,a),rs in data.items():
        if m!='prefix': continue
        s=med(speed(data[d,'plain','plain']))
        mtp=data[d,'matched','matched']
        t=med(speed(mtp))
        n=len(rs[0]['ids'])-1
        def nevals(r):
            return n-sum(b[3]-1 for b in r['blocks'])
        assert len(set(map(nevals,rs)))==1
        k=nevals(rs[0])
        ms=n*1000/med(speed(rs))
        def peak(xs):return max(x[7] for r in xs for x in r['samples'])/1024
        writer.writerow([d,a,n,k,round(ms,3),*[round((1000*n/base-ms)/k,3) for base in [s,t,1.5*s,2*s,1.5*t,2*t]],round(peak(mtp)-peak(rs),2)])
with open('rollback.csv','w') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow('depth arm rows commits blocks median_decode_ms median_remove_us'.split())
    for (d,m,a),rs in data.items():
        if m!='prefix' or a=='dist': continue
        w=int(a.split(':')[0])
        # Exclude the first block, where there was no previous rejection, and reduced tails.
        bs=[b for r in rs for b in r['blocks'][1:] if b[0]==w+1]
        if bs:writer.writerow([d,a,w+1,bs[0][3],len(bs),round(med(b[1] for b in bs),3),med(b[5] for b in bs)])
