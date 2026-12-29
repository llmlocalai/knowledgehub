import pickle,json,os
from collections import defaultdict
H=os.path.expandvars('$WP_WORK/'); b=pickle.load(open(H+'b2.pkl','rb')); own=pickle.load(open(H+'b1.pkl','rb'))['own']; C=json.load(open(H+'cost.json'))
P=defaultdict(lambda:defaultdict(lambda:defaultdict(float)))
for r in b['rows']:
    o=own.get((r['a'],r['l'])); 
    if o:
        z=P[o[0]][r['y']]; cl='R' if r['x']['ex']=='R-1' else 'P'
        z['en'+cl]+=(r['en'] if r['en'] is not None else r['fund']) or 0; z['req'+cl]+=r['req'] or 0; z['mand'+cl]+=r.get('mand') or 0
for p,v in C.items():
    M=defaultdict(float); n=0
    for e in v:
        if e['asof']!='2026-04': continue
        n+=1
        for fy,st,ap,x in e.get('fund',[]):
            if fy in(2026,2027) and ap in('Procurement','RDT&E'): M[(fy,ap[0])]+=x
    if n and M:
        q=P[p]; print(f"{p[:34]:34}|FY26 P {q[2026]['enP']/1e6:7.0f} paper {M[(2026,'P')]/1e6:7.0f}|R {q[2026]['enR']/1e6:6.0f} paper {M[(2026,'R')]/1e6:6.0f}|FY27 P {q[2027]['reqP']/1e6:7.0f}+{q[2027]['mandP']/1e6:.0f} paper {M[(2027,'P')]/1e6:7.0f}|R {q[2027]['reqR']/1e6:6.0f}+{q[2027]['mandR']/1e6:.0f} paper {M[(2027,'R')]/1e6:6.0f}")
