"""Named objects of the open map that dossier.py does not list: health centres, bus stops, public buildings.   python pipelines/towns/cities/more.py AP.OSM.PBF [slug ...]"""
import osmium,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT))
from pipelines.common.no_label import NoLabel
R=NoLabel();T={k:v for k,v in json.load(open(ROOT/'pipelines/towns/cities/towns.json')).items() if not sys.argv[2:] or k in sys.argv[2:]}
B={s:json.load(open(ROOT/f'out/towns/{c[2:]}.json'))['bbox'] for s,c in T.items()}
found={s:[] for s in T}
for o in osmium.FileProcessor(sys.argv[1]).with_locations().with_filter(osmium.filter.KeyFilter('name','name:en')):
    if o.is_relation() or (o.is_way() and 'highway' in o.tags): continue
    t=dict(o.tags)
    if o.is_node(): x,y,i=o.location.lon,o.location.lat,f'o:n{o.id}'
    else:
        p=[(n.lon,n.lat) for n in o.nodes if n.location.valid()]
        if not p: continue
        x=(min(a for a,_ in p)+max(a for a,_ in p))/2;y=(min(b for _,b in p)+max(b for _,b in p))/2;i=f'o:w{o.id}'
    for s,(w,so,e,n) in B.items():
        if w-.012<=x<=e+.012 and so-.012<=y<=n+.012:
            nm=t.get('name:en') or t.get('name')
            if not R.name_ok(nm,**{k:v for k,v in t.items() if k!='name'}): continue
            k=next((f'{k}={t[k]}' for k in('healthcare','highway','office','building','landuse','place','amenity','shop','railway','public_transport','man_made','boundary') if k in t),'?')
            found[s].append((k,nm,t.get('name:te',''),round(x,5),round(y,5),i,t.get('source','')[:40]))
for s,r in found.items():
    r=[q for q in r if q[0].startswith(('healthcare','highway=bus','office=gov','landuse=rel','public_transport','building=')) and not re.search('clinic|dentist|laboratory|doctor|pharmacy',q[0])]
    print('##',s); [print(*q,sep=' | ') for q in sorted(r)[:14]]
