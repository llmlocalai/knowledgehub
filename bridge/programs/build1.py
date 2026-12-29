import sys,os,re,json,sqlite3,pickle; sys.path.insert(0,os.path.expandvars('$WP_WORK')); from seed import seeds
from collections import defaultdict
R=os.path.expandvars('$KH_AI_DATA/data/reference/'); ro=lambda f:sqlite3.connect('file:'+R+f+'?mode=ro',uri=True)
S=seeds(auto=False); 
for s in S: s['rx']=re.compile(s['title'],re.I); s['nx']=re.compile(s['no'],re.I) if s['no'] else None
# track to budget of the SARs
sar=json.load(open(os.path.expandvars('$WP_WORK/sar.json'))); T={}
def prog_of_file(k):
    n=re.sub(r'^\d\d-F-\d+_(DOC_)?\d+_','',re.sub(r'^Army_','',k.split('/')[-1])).replace('-','_').replace('/','_')
    n2=re.sub(r'_+','_',n)
    c=[(len(p),s['name']) for s in S for p in s['sar'] if re.search(p,n2,re.I)]
    return max(c)[1] if c else None
files={k:prog_of_file(k) for k in sar}
un=sorted({k.split('/')[-1][:40] for k,v in files.items() if not v and k.split('/')[0] in('PB_2027_MSARs','FY_2023_SARS','FY_2022_SARS')}); print('SAR files with no program:',un)
for k,r in sar.items():
    if files[k]:
        for dep,main,ba,pe,li,nm,shared,sunk,pg in r['track']:
            T.setdefault((f'{dep}-{main}',li),{}).setdefault(files[k],[0,0,'']); t=T[(f'{dep}-{main}',li)][files[k]]; t[0]+=1; t[1]+=shared; t[2]=f'{k}::page {pg}'
            if pe:
                t=T.setdefault((f'{dep}-{main}',pe),{}).setdefault(files[k],[0,0,'']); t[0]+=1; t[1]+=1; t[2]=f'{k}::page {pg}'
c=ro('loa.sqlite'); c.row_factory=sqlite3.Row
rows=[dict(r) for r in c.execute("select * from lines where exhibit in('P-1','R-1') and fy between 2021 and 2027")]
h=ro('held.sqlite'); net={}
for a,l,y,day,v in h.execute("select account,line,fy,asof,sum(value) from facts where means='sum' and line<>'' and asof glob '????-??*' and fy>=2020 group by 1,2,3,4"):
    k=(a,str(l),y)
    if k not in net or day>net[k][0]: net[k]=(day,v)
L={}
for r in rows:
    a=f"{r['A1 department']}-{r['A3 main account']}"; k=(a,str(r['B4 budget line'])+('/'+str(r['B2 budget activity']) if str(r['B4 budget line'])=='9999999999' else ''),r['fy'],r['tas'])
    x=L.setdefault(k,dict(account=a,line=k[1],fy=k[2],tas=k[3],a1=r['A1 department'],a3=r['A3 main account'],a4=r['A4 sub-account'],a27=r['A27 first year'],a28=r['A28 last year'],b2=set(),b3=set(),title='',acct_title=r['account title'],ba_title='',ex=r['exhibit'],org=r['organization'],fund=set(),qty=0,request=None,ndaa=None,enacted=None,actual=None,ap_req=0,ap_en=0,law=r['law'] if 'law' in r else ''))
    x['b2'].add(r['B2 budget activity'] or ''); x['b3'].add(r['B3 sub-activity'] or ''); x['ba_title']=x['ba_title'] or r['budget activity title']
    if r['Navy ERP fund']: x['fund'].add(r['Navy ERP fund'])
    if not r['advance procurement'] or not x['title']: x['title']=r['line title'] or x['title']
    for f,g in(('request','request'),('ndaa','authorized, NDAA'),('enacted','enacted total'),('actual','actual')):
        if r[g] is not None: x[f]=(x[f] or 0)+r[g]
    if r['quantity'] and not r['advance procurement']: x['qty']+=r['quantity']
    if r['advance procurement']: x['ap_req']+=r['request'] or 0; x['ap_en']+=r['actual'] or r['enacted total'] or 0
for k,x in L.items():
    n=net.get((x['account'],x['line'],x['fy'])); x['net'],x['net_day']=(n[1],n[0]) if n else (None,'')
ME=pickle.load(open(os.path.expandvars('$WP_WORK/meta.pkl'),'rb')); add=0
for (a,l),m in ME.items():
    if any((a,l,y,t) in L for y,t in ((2027,f'{a[:3]}-2027/2029-{a[4:]}-000'),)) : continue
    if not any(k[0]==a and k[1].split('/')[0]==l for k in L):
        L[(a,l,2027,'')]=dict(account=a,line=l,fy=2027,tas='',a1=a[:3],a3=a[4:],a4='000',a27=2027,a28='',b2={m['ba']},b3={m['bsa']},title=m['title'],acct_title=m['at'],ba_title=m['bat'],ex=m['ex'],org='',fund=set(),qty=0,request=None,ndaa=None,enacted=None,actual=None,ap_req=0,ap_en=0,law='',net=None,net_day=''); add+=1
print('lines only in the newest exhibit',add)
# who owns a line
GEN=re.compile(r'(?i)spares|items under|radio systems|completion of py|equipment$|equip$|infrastructure'); shared={}; own={}; titles=defaultdict(set)
for x in L.values(): titles[(x['account'],x['line'])].add(x['title'])
for (a,l),ts in titles.items():
    hit=[s['name'] for s in S if any(s['rx'].search(t or '') and not (s['nx'] and s['nx'].search(t or '')) for t in ts)]
    t=T.get((a,l),{}); solo={p:v for p,v in t.items() if v[1]<v[0]}
    if hit:
        p=[h for h in hit if h.startswith(('Israeli','Ground-based','Aegis ball'))] or [h for h in hit if h in t] or hit
        # the narrower name wins
        own[(a,l)]=(p[0] if len(p)==1 else max(p,key=lambda n:(n in t, -len(next(s for s in S if s['name']==n)['title']))), 'paper and title' if p[0] in t else 'title', hit, t.get(p[0],[0,0,''])[2])
    elif any(GEN.search(t or '') for t in ts):
        for p in t: shared.setdefault(p,[]).append((a,l,sorted(ts)[0]))
    elif len(solo)==1: 
        p=next(iter(solo)); own[(a,l)]=(p,'paper',[p],solo[p][2])
    elif solo: own[(a,l)]=(max(solo,key=lambda p:solo[p][0]),'paper, several',list(solo),max(solo.values())[2])
import pickle; pickle.dump(dict(L=L,own=own,shared=shared,S=[{k:v for k,v in s.items() if k not in('rx','nx')} for s in S],T=T,files=files),open(os.path.expandvars('$WP_WORK/b1.pkl'),'wb'))
val=lambda x: x['actual'] if x['actual'] is not None else x['enacted'] if x['enacted'] is not None else x['request'] or 0
al=defaultdict(float); ow=defaultdict(float); ns=defaultdict(float); G=defaultdict(float)
for x in L.values():
    al[(x['ex'],x['fy'])]+=val(x)
    o=own.get((x['account'],x['line']))
    if o: ow[(x['ex'],x['fy'])]+=val(x)
print({k:(round(v/1e9,1),round(ow[k]/v,2)) for k,v in sorted(al.items())}); print(len(L),len(own),len(titles))
from collections import Counter; print(Counter(o[1] for o in own.values()))
print('several names:'); [print('  ',k,list(titles[k])[0][:50],v[2],'->',v[0]) for k,v in own.items() if len(v[2])>1][:0]
P=defaultdict(lambda:[0,0,set()])
for k,v in own.items():
    for x in (x for x in L.values() if False): pass
for x in L.values():
    o=own.get((x['account'],x['line']))
    if o: P[o[0]][0]+=val(x) if x['fy']<2027 else 0; P[o[0]][1]+=(x['request'] or 0) if x['fy']==2027 else 0; P[o[0]][2].add((x['account'],x['line']))
for s in S:
    if s['name'] not in P: print('no line:',s['name'])
print([(k,list(titles[k])[0][:40],v[2]) for k,v in own.items() if len(v[2])>1][:40])
print('ONLY BY PAPER'); print([(v[0][:18],k[0],k[1],list(titles[k])[0][:34]) for k,v in own.items() if v[1].startswith('paper') and v[1]!='paper and title'])
