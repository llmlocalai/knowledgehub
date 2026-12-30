"""What the first picture left out: the plan and total of every line (budget books), operating and support cost (SAR, MSAR), construction by weapon (C-1),
and the accounting elements that the award file prints: funding office (DoDAAC, for the Navy the unit code), contracting office, object class, vendor (UEI), contract number, funding accounts."""
import os,re,json,pickle,sqlite3,glob,pymupdf,openpyxl,duckdb
from collections import defaultdict,Counter
import sys; sys.path.insert(0,'.'); import kh_tables as KT
from seed import seeds
W=os.path.expandvars('$WP_WORK/'); B=pickle.load(open(W+'b1.pkl','rb')); own=B['own']; S=seeds(); ACC={k[0][4:]:k[0] for k in B['L']}; X=defaultdict(dict)
J=sqlite3.connect('file:'+os.environ['KH_JBOOK']+'?mode=ro',uri=True); P=defaultdict(lambda:defaultdict(float)); word=defaultdict(set); lines={}; FL=defaultdict(lambda:[0.,0,0])
for i,a,l in J.execute("select id,appn,line from item where pb=2027"):
    k=(ACC.get(a[:4]),l.strip())
    if k in lines or k not in own: continue
    lines[k]=1; n=own[k][0]; has=0; FL[n][2]+=1
    for c,fy,v,w in J.execute("select col,fy,value,word from money where item=? and project='' and measure in('TotalObligationAuthority','ProgramElementFunding')",(i,)):
        z='y%d'%fy if fy else c
        if v is not None: P[n][z]+=v; has|=z=='prior' and v>0; FL[n][0]+=v if z=='prior' or fy and 2025<=fy<=2031 else 0
        elif w: word[n].add(w)
    FL[n][1]+=has
for n,z in P.items():
    X[n]['plan']={str(y):round(z.get('y%d'%y,0),1) for y in range(2028,2032)}; X[n]['book_prior']=round(z.get('prior',0),1); X[n]['book_total']=None if 'Continuing' in word[n] or not z.get('total') else round(z['total'],1); X[n]['open_end']='Continuing' in word[n]; X[n]['book_floor']=round(FL[n][0],1) or None; X[n]['book_lines']=[FL[n][1],FL[n][2]]      # what the FY2027 books print from all years before FY2025 to FY2031
# operating and support cost, then-year dollars, newest report of each kind
R=os.path.expandvars('$KH_AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank/_raw/10-Congressional-Direction/Mandated-Reports/Selected-Acquisition-Reports/'); OS=defaultdict(dict); num=lambda s:float(s.replace(',',''))
C=json.load(open(W+'cost.json')); cache=W+'os.json'; done=json.load(open(cache)) if os.path.exists(cache) else {}
for n,E in C.items():
    for e in E:
        f=e['paper']; 
        if f not in done:
            done[f]=None; g=glob.glob(R+f) or glob.glob(R+'**/'+glob.escape(f.split('/')[-1]),recursive=True) or glob.glob(R.replace('/_raw','')+glob.escape(f.split('/')[-1]))
            if g:
                with pymupdf.open(g[0]) as D:
                    for i,p in enumerate(D):
                        t=p.get_text(); m=re.search(r'Total O&S\s*\n((?:\s*(?:[\d,]+\.\d|-|N/A)\s*\n)+)',t)
                        if m:
                            v=[num(x) for x in re.findall(r'[\d,]+\.\d',m[1])]
                            if len(v)>=2 and v[-1]>0: done[f]=[(done[f] or [0,0,0])[0]+v[-2],(done[f] or [0,0,0])[1]+v[-1],(done[f] or [0,0,0])[2] or i+1]
        if done[f]: OS[n].setdefault(e['sub'],(e['asof'],*done[f],f.split('/')[-1])) if e['sub'] not in OS[n] or OS[n][e['sub']][0]>=e['asof'] else OS[n].__setitem__(e['sub'],(e['asof'],*done[f],f.split('/')[-1]))
json.dump(done,open(cache,'w'))
for n,z in OS.items(): X[n]['os']=dict(total=round(sum(v[2] for v in z.values()),1),asof=min(v[0] for v in z.values()),papers=[f'{v[4]}, page {v[3]}' for v in z.values()])
# construction
w=openpyxl.load_workbook(glob.glob(os.path.expandvars('$KH_AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification/FY2027/01*/01*/*c1-display.xlsx'))[0],read_only=True); RX=[(s['name'],re.compile('|'.join(f'(?:{p})' for p in(s['text'],) if p),re.I)) for s in S if s['text']]; M=defaultdict(list)
seen=set()      # the sheets of reconciliation money repeat projects that already stand in the sheet of the year
for sh in w.worksheets:
    for r in sh.iter_rows(min_row=3,values_only=True):
        if r and r[0] and r[11]:
            k=(r[0],str(r[7]),r[10],r[9],r[16] or r[14])
            if k in seen: continue
            seen.add(k)
        if r and r[0] and r[11] and re.fullmatch(r'20\d\d',str(r[7])):
            for n,rx in RX:
                if rx.search(str(r[11])): M[n].append(dict(fy=int(r[7]),account=str(r[0]),project=str(r[10]),title=str(r[11])[:90],place=str(r[9])[:40],value=round((r[16] or r[14] or 0)/1e3,1))); break
for n,m in M.items(): X[n]['construction']=m
# the award file: who holds the money, for what, with whom
A=pickle.load(open(W+'con.pkl','rb'))['X']; d=duckdb.connect(); d.execute("set memory_limit='2GB'; set threads=4"); d.execute("create table a(n varchar,p varchar,q varchar)"); d.executemany("insert into a values(?,?,?)",[k for k,v in A.items() if abs(v['usd21'])>1e5])
f,_=KT.Tables().files('contracts'); f=[x for x in f if int(re.findall(r'/fy=(\d{4})/',x)[0])>=2021]
d.execute(f"create table c as select n,award_id_piid p,parent_award_id_piid q,funding_office_code fo,funding_office_name fn,awarding_office_code ao,awarding_office_name an,recipient_uei u,recipient_name r,product_or_service_code ps,product_or_service_code_description pd,object_classes_funding_this_award oc,treasury_accounts_funding_this_award ta,sum(federal_action_obligation::double) v from read_parquet({f},union_by_name=true) c join a on a.p=c.award_id_piid and a.q=coalesce(c.parent_award_id_piid,'') group by all")
def top(cols,lim,cut=.02):
    out=defaultdict(list)
    for r in d.execute(f"select n,{cols},sum(v) v from c where {cols.split(',')[0]} is not null and {cols.split(',')[0]}<>'' group by all having sum(v)>0 order by round(sum(v)) desc,{cols}").fetchall():
        if len(out[r[0]])<lim: out[r[0]].append([*r[1:-1],round(r[-1]/1e6,1)])
    return out
for nm,cols,lim in(('funding_office','fo,fn',4),('contracting_office','ao,an',4),('vendor','u,r',5),('product','ps,pd',4)):
    for n,z in top(cols,lim).items(): X[n][nm]=z
OC=defaultdict(Counter); FA=defaultdict(Counter); cov=defaultdict(lambda:[0,0,0,0])
for n,oc,ta,v in d.execute("select n,oc,ta,sum(v) from c group by 1,2,3 order by 1,2,3").fetchall():
    cov[n][0]+=v; cov[n][1]+=v if oc else 0; cov[n][2]+=v if ta else 0
    for o in (oc or '').split(';'):
        if o.strip(): OC[n][o.strip()]+=v
    for t in {re.sub(r'^(\d{3})-.*?-(\d{4})-\d{3}$',r'\1-\2',x.strip()) for x in (ta or '').split(';') if x.strip()}: FA[n][t]+=v
for n in cov: X[n]['object_class']=[[k,round(v/1e6,1)] for k,v in sorted(OC[n].items(),key=lambda q:(-round(q[1]),q[0]))[:5] if v>0]; X[n]['funding_accounts']=[[k,round(v/1e6,1)] for k,v in sorted(FA[n].items(),key=lambda q:(-round(q[1]),q[0]))[:8] if v>0]; X[n]['award_cover']=[round(q/1e6,1) for q in cov[n]]
# a floor for obligated: awards since FY2021 whose funding accounts are all this program's own accounts and all of FY2021 or later
acc=defaultdict(set)
for k,o in own.items(): acc[o[0]].add(k[0])
fl=defaultdict(float)
for n,ta,v in d.execute("select n,ta,sum(v) from c where ta is not null and ta<>'' group by 1,2 order by 1,2").fetchall():
    T=[re.match(r'^(\d{3})-(\d{4})/\d{4}-(\d{4})-',x.strip()) for x in ta.split(';') if x.strip()]
    if T and all(t and int(t[2])>=2021 and f'{t[1]}-{t[3]}' in acc[n] for t in T): fl[n]+=v
for n,v in fl.items(): X[n]['floor']=round(v/1e6,1)
json.dump(X,open(W+'extra.json','w'),ensure_ascii=False); print('plan',sum('plan' in x for x in X.values()),'operating',len(OS),'construction',len(M),'offices',sum('funding_office' in x for x in X.values()),'object class',sum(bool(x.get('object_class')) for x in X.values()),'floor',len(fl))
for n in('F-35 Lightning II','Columbia class submarine (SSBN 826)','Ford class carrier (CVN 78)'): print(n,{k:v for k,v in X[n].items() if k not in('vendor','product')})
