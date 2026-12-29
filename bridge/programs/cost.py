import sys,os,re,json,sqlite3,pickle; sys.path.insert(0,os.path.expandvars('$WP_WORK'))
from collections import defaultdict
o=json.load(open(os.path.expandvars('$WP_WORK/sar.json'))); B=pickle.load(open(os.path.expandvars('$WP_WORK/b1.pkl'),'rb')); files=B['files']
R=os.path.expandvars('$KH_AI_DATA/data/reference/'); g=sqlite3.connect('file:'+R+'gold.sqlite?mode=ro',uri=True)
num=lambda s: (lambda t: float(t) if re.fullmatch(r'-?\d+(\.\d+)?',t) else None)(str(s).replace(',','').replace('$','').replace('%','').strip())
ORD={'PB_2027_MSARs':9,'June_2025_MSARs':8,'June_2024_MSARs':7,'FY_2023_SARS':6,'FY_2022_SARS':5,'FY_2021_SARS':4,'FY_2019_SARS':3,'FY_2018_SARS':2,'FY_2017_SARS':1,'FY_2016_SARS':0}
AS={'PB_2027_MSARs':'2026-04','June_2025_MSARs':'2025-06','June_2024_MSARs':'2024-06','FY_2023_SARS':'2023-12','FY_2022_SARS':'2022-12','FY_2021_SARS':'2021-12','FY_2019_SARS':'2019-12','FY_2018_SARS':'2018-12','FY_2017_SARS':'2017-12','FY_2016_SARS':'2016-12'}
STOP=re.compile(r'(?i)^(m?sar|dec|jun|fy\d*|pb\d*|final|edited|initial|mdap|updates|v\d.*|unclassified|full|20\d\d.*|as|pps|cao)$')
def base(k):
    n=re.sub(r'^\d\d-F-\d+_(DOC_)?\d+_','',re.sub(r'^Army_','',k.split('/')[-1])).replace('.pdf',''); t=[]
    for w in re.split(r'[_\- ]+',n):
        if STOP.match(w): break
        t.append(w)
    return re.sub(r'[^A-Z0-9]','',''.join(t).upper())
SAME={'OASUWINC1':'LRASM','OASUWINC1LRASM':'LRASM','CVN78':'CVN78','UH1NREPLACEMENT':'MH139A','C130J':'C130J','LRASM':'LRASM','B52RMPPPS':'B52RMP','AH64ENEWBUILD':'AH64ENEW','JASSMER':'JASSM','PRSMINC1':'PRSM','CRH':'HH60W','APT':'T7APT','TRIDENTIIMISSILE':'TRIDENT','GMLRSGMLRSAW':'GMLRS','F15EX':'F15EX','ACVFOV':'ACV','ACV11':'ACV','F15EXI':'F15EX','MPF':'BOOKER','AMDRFOR':'AMDR','TAO205CLASS':'TAO205','NEXTGENOPIRGEO':'OPIRGEO','P8APOSEIDON':'P8A','GPSIIIFO':'GPSIIIF','MGUEINC1':'MGUE','GATORUNCLASSIFIED':'GATOR','CVN78':'CVN78','MQ4CTRITON':'MQ4C','AGM88EAARGM':'AARGM','GPSIIIF':'GPSIIIF','EELV':'NSSL','RIDENTLLMISSILE':'TRIDENT'}
P=defaultdict(dict)
for k,r in o.items():
    p=files.get(k)
    if not p: continue
    b=base(k); b=SAME.get(b,b); x=P[p].get(b)
    if x is None or ORD[r['dir']]>ORD[o[x]['dir']]: P[p][b]=k
out={}
gp={}
for (paper,) in g.execute("select distinct paper from gold where kind in('SAR','MSAR')"): gp[paper.split('/')[-1]]=paper
miss=[]
for p,m in P.items():
    for b,k in m.items():
        r=o[k]; f=k.split('/')[-1]; paper=gp.get(f); e=dict(paper=k,asof=AS[r['dir']],sub=b)
        if paper:
            G=g.execute("select part,dollars,stage,appn,value,qty,ref from gold where paper=? and measure='acquisition cost'",(paper,)).fetchall()
            t=defaultdict(dict)
            for part,dol,st,ap,v,q,ref in G: t[(part or '',dol if dol=='TY' else 'BY',st)][ap]=(v,ref,dol)
            tot=lambda part,dol,st: (lambda z: None if not z else (z['Total'][0] if 'Total' in z else sum(v[0] for v in z.values()),next(iter(z.values()))[1]))(t.get((part,dol,st)))
            parts=sorted({a for a,_,_ in t}); e['parts']=[]
            for a in parts:
                ty,by,ob,ms=tot(a,'TY','current estimate'),tot(a,'BY','current estimate'),tot(a,'BY','objective'),tot(a,'BY','milestone baseline')
                if ty or by: e['parts'].append(dict(part=a,ty=ty and ty[0],by=by and by[0],obj=ob and ob[0],ms=ms and ms[0],dol=next((v[2] for (x,d,s),z in t.items() if x==a and d=='BY' for v in z.values()),''),ref=(ty or by)[1].split('::')[-1]))
            F=g.execute("select fy,stage,appn,sum(value) from gold where paper=? and measure='funding by budget year' and appn<>'Total' group by 1,2,3",(paper,)).fetchall()
            e['fund']=[list(x) for x in F]
            for me in('funding, prior years','funding, to complete','funding, all years'):
                v=g.execute("select sum(value) from gold where paper=? and measure=? and appn<>'Total'",(paper,me)).fetchone()[0]; e[me]=v
        else: miss.append(f)
        # what is spent
        sub=defaultdict(dict)
        for pg,s,w,v in r['exp']:
            if w=='old': 
                e['exp_page']=pg; t=v
                N=r'([\d,]+\.\d+|[\d,]{3,})'
                L=lambda w:(lambda z: num(z[1]) if z else None)(re.search(w+r':? *[a-z]? ?([\d,]+\.?\d*)',t))
                sk=f"part {len(sub)+1}" if '' in sub else ''; T_=L('Total Acquisition Cost'); ap,sp=L('Appropriated as Percentage of Total Acquisition Estimate'),L('Expended as Percentage of Total Acquisition Estimate'); a2,s2=L('Appropriated to Date'),L('Expended to Date'); q=re.search(r'Quantity Delivered (\d[\d,]*) (\d[\d,]*) (\d[\d,]*) ([\d.]+)%',t)
                if T_ and T_>50 and (ap or a2) and (sp or s2):
                    sub[sk]=dict(total=T_,appn=a2 if a2 and a2>1 and a2<=T_*1.01 else round(T_*ap/100,1) if ap else None,spent=s2 if s2 and s2>1 and s2<=T_*1.01 else round(T_*sp/100,1) if sp else None,years=L('Total Funding Years') or L(r'Appropriated Funding \(Current Baseline\)'),yrs=L('Years Appropriated to date') or L('Years Appropriated'),**(dict(deliv=num(q[2]),req=num(q[3])) if q else {})); continue
                m=re.search(r'(\d+) (\d+) ([\d.]+)% ([\d.]+)% ([\d.]+)% '+N,t)
                if m and 'Then-Year Funding' in t: T_=num(m[6]); sub['']=dict(total=T_,years=num(m[1]),yrs=num(m[2]),appn=round(T_*num(m[3])/100,1),spent=round(T_*num(m[5])/100,1),how='from the printed percentages')
                else:
                    m=re.search(N+r' '+N+r' ([\d.]+)% (\d+)\b',t); q=re.search(r'\b(\d+) ([\d.]+)% '+N+r' ([\d.]+)%',t[m.end():] if m else '')
                    if m: 
                        T_,S_=num(m[1]),num(m[2]); 
                        if T_ and abs(S_/T_-num(m[3])/100)<.002: sub['']=dict(total=T_,spent=S_,years=num(m[4]),**(dict(yrs=num(q[1]),appn=num(q[3])) if q else {}))
                if '' not in sub: e['old']=v[:300]
            else:
                n=[num(x) for x in v]; e['exp_page']=pg
                if w.startswith('Appropriations'): sub[s].update(total=n[0],appn=n[1] if len(n)>1 else None)
                elif w.startswith('Expenditures'): sub[s].update(spent=n[1] if len(n)>1 else None)
                elif w.startswith('Years'): sub[s].update(years=n[0],yrs=n[1] if len(n)>1 else None)
                elif w=='Items': sub[s].update(req=n[0],deliv=n[2] if len(n)>2 else None)
        e['spent']={s:v for s,v in sub.items()}
        out.setdefault(p,[]).append(e)
print('missing in gold',len(miss),miss[:10]); json.dump(out,open(os.path.expandvars('$WP_WORK/cost.json'),'w'),default=str)
print([(p,e['sub'],e['old'][:200]) for p,v in out.items() for e in v if 'old' in e][:30]);print({p:[(e['sub'],e['asof'],[(q['part'][:14],round((q['ty'] or 0)/1e6)) for q in e.get('parts',[])],[(s[:12],v.get('total'),v.get('appn'),v.get('spent'),v.get('req'),v.get('deliv')) for s,v in e['spent'].items()] or ('old' in e)) for e in v] for p,v in list(out.items()) if any(e['asof']<'2023' for e in v) or len(v)>1})
