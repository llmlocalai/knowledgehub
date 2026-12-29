import duckdb,os,pickle
from collections import defaultdict
B=pickle.load(open(os.path.expandvars('$WP_WORK/b1.pkl'),'rb')); L=B['L']
d=duckdb.connect(os.path.expandvars('$WP_WORK/w.duckdb'),read_only=True)
A={}
for fa,b,ob,de,sp,ap,out in d.execute("select fa,b,sum(obl),sum(deob),sum(spend),sum(appn),sum(outl) from fa0 where b>=2021 group by 1,2").fetchall(): A[(fa,b)]=[ob,de,sp,ap,out,0]
for fa,b,un in d.execute("select fa,b,sum(unob) from fa0 where fy=2026 and b>=2021 group by 1,2").fetchall(): A[(fa,b)][5]=un
S=defaultdict(lambda:[0,0,0,0]); 
for x in L.values():
    k=(x['account'],x['fy']); v=x['actual'] if x['actual'] is not None else x['enacted'] if x['enacted'] is not None else 0
    S[k][0]+=v; S[k][1]+=x['net'] if x['net'] is not None else v; S[k][2]+=x['net'] is not None; S[k][3]+=1
for k in sorted(S):
    if k[1]<2027 and k in A:
        ob,de,sp,ap,out,un=A[k]; now=ob-de+un-sp
        if S[k][0]>3e9: print(k,'book',round(S[k][0]/1e6),'lines net',round(S[k][1]/1e6),f"{S[k][2]}/{S[k][3]}",'fileA now',round(now/1e6),'appn',round(ap/1e6),'ratio',round(S[k][1]/now,3) if now else None,'obl%',round((ob-de-sp)/now,3) if now else None,'out%',round((out-sp)/now,2) if now else None)
