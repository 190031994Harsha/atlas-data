"""Prints what the skyline shows around well-known towns: python pipelines/solid/look.py grid.npz"""
import sys
import numpy as np
import skyline as S
g={k:v for k,v in np.load(sys.argv[1]).items()}; p,size=S.places(g["x"],g["y"],g["a"])
def at(lon,lat): 
    n=2**18; return int((lon+180)/360*n), int((1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)/2*n)
T=dict(Vijayawada=(80.63,16.51),Vizag=(83.30,17.72),Guntur=(80.44,16.30),Kurnool=(78.04,15.83),Anantapur=(77.60,14.68),Ongole=(80.05,15.50),Machilipatnam=(81.13,16.18),Tenali=(80.64,16.24),Srikakulam=(83.90,18.30),Nuzvid=(80.85,16.79),Araku=(82.87,18.33),Kuppam=(78.34,12.75))
for z in (7,8,9,10,11,12,13):
    s=2**18//2**z//S.ZOOMS[z][0]; c=S.cells(g,z,p,size,np.zeros(len(size),bool)); print('z',z)
    for t,(lo,la) in T.items():
        x,y=at(lo,la); d=np.hypot((c[:,0]+.5)*s-x,(c[:,1]+.5)*s-y)*.147; k=c[d<6]; 
        if len(k): i=k[:,4].argmax(); print('  ',t,'cells',len(k),'top r,h,n',k[i,2:],'max h',k[:,3].max(),'mean r',k[:,2].mean().round())
