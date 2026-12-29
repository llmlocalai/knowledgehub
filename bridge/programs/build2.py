import sys,os,re,json,pickle,duckdb,sqlite3; sys.path.insert(0,os.path.expandvars('$WP_WORK')); from seed import seeds
from collections import defaultdict,Counter
H=os.path.expandvars('$WP_WORK/'); B=pickle.load(open(H+'b1.pkl','rb')); L,own,T,shared=B['L'],B['own'],B['T'],B['shared']; RC=pickle.load(open(H+'recon.pkl','rb')); CO=json.load(open(H+'cost.json')); CN=pickle.load(open(H+'con.pkl','rb')); S=seeds()
d=duckdb.connect(H+'w.duckdb',read_only=True)
def bucket(fa,b,e): return 'RA' if b==2025 and e==2029 and fa not in('017-1611','017-1612','017-1205','017-1613') else b
O=defaultdict(lambda:[0,0]); TT=defaultdict(lambda:[0,0])
for fa,b,e,ba,ob,de,ou in d.execute("select fa,b,e,ba,sum(obl),sum(deob),sum(outl) from ex where b>=2021 group by all").fetchall():
    if ba in('0801','0802','0803','00RB') : continue
    y=bucket(fa,b,e); n=(ob or 0)+(de or 0); O[(fa,y,ba[-2:] if re.fullmatch(r'00\d\d',ba) and ba not in('0099','0000') else '??')][0]+=n; O[(fa,y,ba[-2:] if re.fullmatch(r'00\d\d',ba) and ba not in('0099','0000') else '??')][1]+=ou or 0; TT[(fa,y)][0]+=n; TT[(fa,y)][1]+=ou or 0
# File A: what the money of a year is now
FA={}
for fa,b,e,ob,de,sp,un in d.execute("select fa,b,e,sum(obl),sum(deob),sum(spend),sum(unob) filter(fy=2026) from fa0 where b>=2021 group by all").fetchall():
    k=(fa,bucket(fa,b,e)); x=FA.setdefault(k,[0,0]); x[0]+=(ob or 0)-(de or 0)-(sp or 0)+(un or 0); x[1]+=un or 0
rows=[]
for (a,l,fy,tas),x in L.items():
    r=RC.get((a,l),{}); bk=x['actual'] if x['actual'] is not None else x['enacted']
    if fy<=2026:
        use=bk if a in('017-1611','017-1612') or fy==2025 or x['net'] is None else x['net']; src='book' if use is bk else 'DD 1416'
        if fy==2025 and r.get('act25') is not None: use=r['act25']; src='book'
        chk=None
        if bk is not None and x['net'] is not None and fy!=2025: chk=abs(x['net']-bk)<=max(1e6,.01*abs(bk))
        elif bk is not None and x['net'] is not None and fy==2025: chk=min(abs(x['net']-bk),abs(x['net']-bk-r.get('rec25',0)-r.get('sp26',0)))<=max(1e6,.01*abs(bk))
        rows.append(dict(a=a,l=l,y=fy,tas=tas,x=x,req=x['request'],ndaa=x['ndaa'],en=x['enacted'],fund=use or 0,src=src,chk=chk))
    else: rows.append(dict(a=a,l=l,y=2027,tas=tas,x=x,req=x['request'],ndaa=None,en=None,fund=0,src='',chk=None,mand=r.get('mand27',0)))
have={(r['a'],r['l'],r['y']) for r in rows}
for (a,l),r in RC.items():
    v=r.get('rec25',0)+r.get('sp26',0)
    x=next((q for (aa,ll,f,t),q in L.items() if aa==a and (ll==l or ll.startswith(l+'/'))),None)
    if v and x: 
        same=a in('017-1611','017-1612'); rows.append(dict(a=a,l=l,y='RA',tas=f"{a[:3]}-2025/2029-{a[4:]}-000",x=x,req=None,ndaa=None,en=v,fund=v,src='P.L. 119-21 spend plan',chk=None,mand=0))
    if r.get('mand27') and (a,l,2027) not in have and x: rows.append(dict(a=a,l=l,y=2027,tas='',x=x,req=0,ndaa=None,en=None,fund=0,src='',chk=None,mand=r['mand27']))
A=defaultdict(float); key=lambda r:(r['a'],2025 if r['y']=='RA' and r['a'] in('017-1611','017-1612') else r['y'],sorted(r['x']['b2'])[0])
for r in rows:
    if r['y']!=2027: A[key(r)]+=r['fund']
tot=defaultdict(float)
for k,v in A.items(): tot[k[:2]]+=v
NS=9279.594e6; A[('017-1611',2026,'01')]-=0
kc=next(k for k in A if k[:2]==('017-1611',2026) and any(key(r)==k and r['l']=='1045' for r in rows)); A[kc]-=NS; tot[('017-1611',2026)]-=NS; o12,u12=O.get(('017-1612',2026,'01'),[0,0])
mis={}
for k,v in tot.items():
    o={z[2]:q[0] for z,q in O.items() if z[:2]==k}; a_={z[2]:q for z,q in A.items() if z[:2]==k}; t=sum(o.values()); mis[k]=sum(max(0,o[b]-a_.get(b,0)) for b in o if b not in('20','??'))/t if t>0 else 0
print('activity split not usable:',sorted((k,round(v,2)) for k,v in mis.items() if v>.03 and tot[k]>1e9 and k[1]!='RA'),[k for k,v in mis.items() if v>.03 and k[1]=='RA'])
for r in rows:
    if r['y']==2027 or not r['fund']: r.update(ob=0,lo=0,hi=0,ou=0,olo=0,ohi=0); continue
    if r['a']=='017-1611' and r['y']==2026 and r['l']=='1045': r.update(ob=o12,lo=o12,hi=min(r['fund'],o12+max(0,r['fund']-NS)),ou=u12,olo=u12,ohi=u12,share=1,tas='017-2026/2030-1612-000 (moved from 017-1611)'); continue
    k=key(r); a=A[k]; p=r['fund']; o,u=O.get(k,[0,0]); U=O.get((k[0],k[1],'??'),[0,0]); Un=O.get((k[0],k[1],'20'),[0,0]) if k[2]!='20' else [0,0]; t=TT.get(k[:2],[0,0]); tb=tot[k[:2]]; big=abs(U[0]+Un[0])>.05*max(1,abs(t[0])) or mis.get(k[:2],0)>.03; r['level']='account' if big else 'activity'
    if big: o,u=t; a=tb; U=Un=[0,0]
    def est(o,u,t):
        rate=(t/tb if tb else 0) if big or a<=0 else o/a; rate=max(0,min(1,rate)); hi=min(p,max(0,o+max(0,u))); lo=max(0,min(p,o-(a-p))); e=min(max(p*rate,lo),max(hi,lo)); return e,min(lo,e),max(hi,e)
    if p<0: r.update(ob=p,lo=p,hi=p,ou=0,olo=0,ohi=0); continue
    r['ob'],r['lo'],r['hi']=est(o,U[0]+Un[0],t[0]); r['ou'],r['olo'],r['ohi']=est(u,U[1]+Un[1],t[1]); r['ou']=min(r['ou'],r['ob']); r['share']=p/a if a else 0
pickle.dump(dict(rows=rows,FA=FA,tot=dict(tot),A=dict(A),O=dict(O)),open(H+'b2.pkl','wb'))
chk=Counter()
for k,v in tot.items():
    if k in FA and FA[k][0]>5e8:
        q=v/FA[k][0]; chk['within 2%' if abs(q-1)<=.02 else 'within 5%' if abs(q-1)<=.05 else 'more']+=1
        if abs(q-1)>.05: print(k,round(v/1e6),round(FA[k][0]/1e6),round(q,2))
print(chk)
E_=defaultdict(float)
for r in rows: E_[(r['a'],r['y'])]+=r['ob']
print('gap',[(k,round(E_[k]/1e6),round(TT.get(k,[0])[0]/1e6)) for k in sorted(E_,key=str) if k[1] in(2021,2022,2025,'RA') and abs(E_[k]-TT.get(k,[0])[0])>5e8])
P=defaultdict(lambda:defaultdict(lambda:defaultdict(float)))
for r in rows:
    o=own.get((r['a'],r['l'])); n=o[0] if o else ('Classified, not split in public papers' if r['l'].startswith('9999999999') or 'classified' in (r['x']['title'] or '').lower() else 'Other lines')
    z=P[n][r['y']]
    for f in('req','ndaa','en','fund','ob','lo','hi','ou','mand'): z[f]+=r.get(f) or 0
al=defaultdict(lambda:defaultdict(float))
for n,q in P.items():
    for y,z in q.items():
        for f,v in z.items(): al[y][f]+=v
for y in(2021,2022,2023,2024,2025,'RA',2026,2027): print(y,{f:round(v/1e9,1) for f,v in al[y].items()})
W=lambda n:{y:tuple(round(P[n][y][f]/1e6) for f in('req','en','fund','ob','lo','hi','ou','mand')) for y in(2023,2024,2025,'RA',2026,2027) if y in P[n]}
for n in('F-35 Lightning II','Ford class carrier (CVN 78)','Virginia class submarine (SSN 774)','B-21 Raider','Armored Multi-Purpose Vehicle'): print(n,W(n))
