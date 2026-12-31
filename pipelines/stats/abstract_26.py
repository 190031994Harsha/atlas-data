import re,json,pymupdf,sys
sys.path.insert(0,'/home/user/atlas-data/pipelines/stats')
import abstract
P=open('abs.txt').read().split('\f'); doc=pymupdf.open(__import__('glob').glob('/home/user/raw/des_ap/des_ap/abstract/*.pdf')[0])
want={t[0] for t in abstract.TABLES.values()}|{'18.8'}; out={w:[] for w in want}
for i,t in enumerate(P[:-1]):
    nos={a for a in re.findall(r'(?i)table\s*[-–:.]*\s*(\d+\.\d+)(?!\d)',t[:1500])}
    if len(nos)>4: continue
    for w in nos&want: out[w].append((i+1,[x.extract() for x in doc[i].find_tables().tables]))
print({k:[p for p,_ in v] for k,v in out.items()})
json.dump(out,open('abstract.json','w'))
r=abstract.read(out); json.dump(r,open('abs26.json','w'))
