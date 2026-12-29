import sys,os,re,pickle; sys.path.insert(0,os.path.expandvars('$WP_WORK'))
import duckdb; from seed import seeds
from collections import defaultdict,Counter
S=seeds(); C={c:s['name'] for s in S for c in s['codes']}; RX=[(s['name'],re.compile(s['text'],re.I)) for s in S if s['text']]
d=duckdb.connect(os.path.expandvars('$WP_WORK/w.duckdb'))
R=d.execute("select fy,piid,parent,code,base,txt,mp,tas,acts,who,office,fund,usd,n from ct order by all").fetchall()
V=defaultdict(lambda:defaultdict(float)); how={}; memo={}
def names(t):
    if t not in memo: memo[t]=tuple(n for n,r in RX if r.search(t))
    return memo[t]
for fy,p,par,code,base,txt,mp,tas,acts,who,off,fund,usd,n in R:
    k=(p,par)
    if code in C: V[k][('code',C[code])]+=abs(usd)+1
    for m in names(' '.join(x for x in(base,txt,mp) if x)): V[k][('text',m)]+=abs(usd)+1
A={}
for k,v in V.items():
    co={n:x for (h,n),x in v.items() if h=='code'}; tx={n:x for (h,n),x in v.items() if h=='text'}
    if co:
        b=max(co,key=co.get); 
        # a contract coded for one program whose own words name only another one
        A[k]=(b,'code and text' if b in tx else 'code' if not tx else 'code, text names '+max(tx,key=tx.get))
    elif tx:
        top=max(tx.values()); c=[n for n,x in tx.items() if x>=.9*top]
        A[k]=(c[0],'text' if len(c)==1 else 'text, several')
kind=lambda t: 'none' if not t else '+'.join(sorted({('FMS' if '-8242' in x else 'O&M' if re.search(r'-(1804|2020|3400|0100|1106|2065|3410|1806|2080|3740|3840|0107|0130|3430)-',x) else 'WCF' if re.search(r'-4\d\d\d-|-X-49',x) else 'P,R&D' if re.search(r'-(1506|1507|1508|1611|1612|1810|1109|203\d|2040|1319|30\d\d|3600|3620|0300|0400|0360|0390)-',x) else 'other') for x in t.split(';') if x.strip()}))
Y=defaultdict(lambda:defaultdict(lambda:defaultdict(float))); X=defaultdict(lambda:dict(usd=0,usd21=0,who='',base='',fund='',how=''))
for fy,p,par,code,base,txt,mp,tas,acts,who,off,fund,usd,n in R:
    a=A.get((p,par)); 
    if not a: continue
    Y[a[0]][fy][(kind(tas),a[1].split(',')[0])]+=usd; x=X[(a[0],p,par)]; x['usd']+=usd; x['usd21']+=usd if fy>=2021 else 0; x['who']=who or x['who']; x['base']=base or x['base']; x['how']=a[1]; x['fund']=fund or x['fund']; x['off']=off
pickle.dump(dict(Y={k:{f:dict(v) for f,v in q.items()} for k,q in Y.items()},X=dict(X)),open(os.path.expandvars('$WP_WORK/con.pkl'),'wb'))
for k in ('N0002417C2117','N0002416C2116','N0002417C2100'): print(k,[(a,v) for (p,par),(a,v) in A.items() if p==k],[ (r[3],round(sum(q[12] for q in R if q[1]==k)/1e6)) for r in R if r[1]==k][:1])
T=[(n,sum(sum(v.values()) for v in q.values()),sum(sum(v.values()) for f,v in q.items() if f>=2021),sum(u for f,v in q.items() if f>=2021 for (t,h),u in v.items() if h=='text'),sum(u for f,v in q.items() if f>=2021 for (t,h),u in v.items() if 'FMS' in t)) for n,q in Y.items()]
for n,a,b,c,e in sorted(T,key=lambda x:-x[2]): print(f"{n[:38]}|{a/1e9:.1f}|{b/1e9:.1f}|text {c/1e9:.1f}|FMS {e/1e9:.1f}")
print('no contract:',[s['name'] for s in S if s['name'] not in Y])
