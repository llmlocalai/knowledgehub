import json,os,sqlite3
H=os.path.expandvars('$WP_WORK/'); D=json.load(open(H+'programs.json')); C=json.load(open(H+'cost.json')); E=[]
# reports that cover only a part of the program as it is named here (read in the papers, 2026-12-29): no test, and the total is not the whole program
PART={'Trident II (D5) missile':'the new D5LE2 missile','Patriot and PAC-3 MSE':'the PAC-3 MSE missile','F-22 Raptor':'the Increment 3.2B upgrade','CH-47F Chinook':'Block II','B-2 Spirit':'the defensive management system upgrade',
    'Standard Missile (SM-2, SM-6)':'SM-6','JAGM and Hellfire':'JAGM','Tomahawk':'the Maritime Strike kits and the navigation and communication upgrade'}
for p in D['programs']:
    if p['n'] in PART: continue
    e=[x for x in C.get(p['n'],[]) if x['asof']=='2026-04']; c=[x for x in p['cost'] if x['asof']=='2026-04']
    if not e or not c or not c[0]['spent'] or len(e)!=len(p['cost']): continue
    pr=sum(x.get('funding, prior years') or 0 for x in e)/1e6
    if not pr: continue
    reg=sum((p['y'].get(str(y),{}).get('fund') or 0) for y in range(2021,2026)); ou=sum((p['y'].get(y,{}).get('ou') or 0) for y in('2021','2022','2023','2024','2025','RA','2026'))
    old=max(0,pr-reg); est=old*.98+ou; sp=sum(x['spent'] or 0 for x in c); r=[x for x in p['rat'].values() if x]; ok=r and max(abs(x-1) for x in r)<=.3
    E.append((round(est/sp-1,2),p['n'][:30],round(sp),round(est),round(old),round(ou),ok))
E.sort(); print(len(E)); [print(x) for x in E]
import statistics as st
g=[abs(x[0]) for x in E if x[-1]]; print('scope ok',len(g),'median off',st.median(g),'all',st.median(abs(x[0]) for x in E))
