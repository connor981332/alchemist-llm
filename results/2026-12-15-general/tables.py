from collections import defaultdict
d=defaultdict(dict)
for line in open('report.txt'):
    a=line.split()
    if a[0]=='phase':
        d[a[1]][a[3]]=float(a[5])
sizes='cold 36 64 128 256 512 768 1024 2048'.split()
print('mode',*sizes)
for name,row in d.items():
    if not set(sizes)<=row.keys(): continue
    print(name,*[round(row[s]) for s in sizes])
