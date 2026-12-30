"""Nine of DoD's weapon books (FY2019 to FY2027) and the money lines of the same nine budgets, side by side. -> years.pkl
For each book: every system with its three years, split by research or procurement and by service, as its own page prints it.
For each budget: every line of the P-1 and R-1 with all kinds of money together, and every project, item and spares entry of the justification books."""
import glob,json,os,pickle,re,sqlite3,sys
import openpyxl,pymupdf
from collections import defaultdict
W=os.path.expandvars('$WP_WORK/'); ROOT=os.path.expandvars('$KH_AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification/'); YEARS=range(2019,2028)
J=sqlite3.connect('file:'+os.environ['KH_JBOOK']+'?mode=ro',uri=True); ACC={k[0][4:]:k[0] for k in pickle.load(open(W+'b1.pkl','rb'))['L']}
N=r'-|\(?[\d,]+\.\d\)?'; num=lambda x:0. if x=='-' else float(re.sub(r'[(),]','',x)); PG=r'\d+ ?- ?\d+'
DEP={'USN':'017','USMC':'017','NAVY':'017','USAF':'057','USSF':'057','AF':'057','SF':'057','USA':'021','ARMY':'021','SOCOM':'097','DW':'097','OSW':'097','OSD':'097','MDA':'097','DEFW':'097','DWIDE':'097'}
def listed(D):
    """The summary list: short name, full name, three years, page."""
    out={}
    for i in range(1,24):
        L=[x for x in (re.sub(r'\s+',' ',x).strip() for x in D[i].get_text().split('\n')) if x]
        if sum(bool(re.fullmatch(PG,x)) for x in L)<3: continue
        buf=[]; j=0
        while j<len(L):
            if j+3<len(L) and all(re.fullmatch(N,x) for x in L[j:j+3]) and re.fullmatch(PG,L[j+3]) and buf:
                out.setdefault(buf[0],dict(name=' '.join(buf[1:]) or buf[0],v=[num(x) for x in L[j:j+3]],page=L[j+3].replace(' ',''))); buf=[]; j+=4; continue
            buf=[] if re.search(r'Introduction|Overview|^FY 20|in Millions|^Page$|Summary$|^i+$|^i?[vx]+$|^\d+ ?- ?\d+$| – ',L[j]) else buf+[L[j]]; j+=1
    return out
PLAN={3:lambda v:v,5:lambda v:(v[0],v[1],v[4]),7:lambda v:(v[0],v[3] or v[1]+v[2],v[6] or v[4]+v[5])}      # which columns are the three years
def page(p,raw=False):
    """The table on a system's page: rows (research or procurement, services, three years). Numbers are placed by their column. raw: every column of money as printed, so that the kinds of money (discretionary, mandatory) stay apart."""
    W_=defaultdict(list); R=[]
    for x0,y0,x1,y1,w,*_ in p.get_text('words'): W_[round((y0+y1)/2)].append((x0,x1,w))
    for y in sorted(W_):
        if R and y-R[-1][0]<=3: R[-1][1].extend(W_[y])
        else: R.append([y,list(W_[y])])
    h=next((i for i,(y,r) in enumerate(R) if sum(w=='$M' for *_,w in r)>=3),None)
    if h is None: return None
    C=sorted((a+b)/2 for a,b,w in R[h][1] if w=='$M'); Q=sorted((a+b)/2 for a,b,w in R[h][1] if w=='Qty')
    if len(C) not in PLAN: return None
    sec=''; leaf=[]; tot=None; sub={}
    for y,r in R[h+1:]:
        r=sorted(r); lab=' '.join(w for a,b,w in r if b<min(Q+C)-8 and not re.fullmatch(r'[-\d,.()]+',w)).strip(); v=[0.]*len(C); n=0
        for a,b,w in r:
            if re.fullmatch(r'\(?[\d,]+(\.\d+)?\)?',w) and a>min(Q+C)-30:
                m=(a+b)/2; i=min(range(len(C)),key=lambda i:abs(C[i]-m))
                if abs(C[i]-m)<min((abs(z-m) for z in Q),default=99): v[i]=num(w); n+=1
        u=lab.upper()
        if 'NUMBERS MAY' in u or u.startswith('NOTE'): break
        if re.match(r'RDT',u): sec='R'
        elif u.startswith('PROC'): sec='P'
        if not n: continue
        x=list(v if raw else PLAN[len(C)](v))
        if u.startswith('TOTAL'): tot=x
        elif u.startswith('SUBTOTAL') or not u and leaf: sub[sec]=x
        elif u.startswith(('RDT','PROC')): sub[sec]=x
        elif sec: leaf.append((sec,tuple(sorted({DEP[t] for t in re.split(r'[^A-Z]+',u) if t in DEP})),x))
    out=[]; n_=len(C) if raw else 3; add=lambda L:[round(sum(q[i] for q in L),1) for i in range(n_)]; same=lambda a,b:all(abs(p-q)<=.01*max(abs(q),1)+1.5 for p,q in zip(a,b))
    for s in('R','P'):
        l=[q for q in leaf if q[0]==s]; g=sub.get(s); w=[q for q in l if q[1]]
        if l and len(w)==len(l) and (not g or same(add([q[2] for q in l]),g)):
            m=defaultdict(list)
            for q in l: m[q[1]].append(q[2])
            out+=[(s,d,add(x)) for d,x in m.items()]
        else:
            t=add([q[2] for q in l]) if l else [0]*n_; x=t if not g or sum(t)>sum(g) and not same(t,g) else g       # modifications stand below the subtotal
            if any(x): out.append((s,(),x))
    if not out or not tot or not same(add([q[2] for q in out]),tot): return None
    return dict(rows=out,v=tot)
def kinds(q,y):
    """Each row in the kinds of money of the book: the year before last, last year discretionary and mandatory, this year discretionary and mandatory. Only when the page's own totals agree."""
    n=len(q['rows'][0][2]); out=[]
    for s,d,v in q['rows']:
        if n==7: w=[v[0],v[1],v[2],v[4],v[5]]; ok=abs(v[1]+v[2]-v[3])<=1.2 and abs(v[4]+v[5]-v[6])<=1.2
        elif n==5 and y>=2026: w=[v[0],v[1],0.,v[2],v[3]]; ok=abs(v[2]+v[3]-v[4])<=1.2
        else: return None
        out.append((s,d,[float(z) for z in w],ok))
    return out
def loose(t,rows):
    """A page whose columns are shifted in print. The numbers of its two rows still say which kind of money they are: two of them add up to the third."""
    if not rows or any(d for _,d,_ in rows) or len(rows)>2: return None
    out=[]
    for sec,_,v in rows:
        m=re.search((r'RDT&E' if sec=='R' else r'Procurement')+r'((?:\s+(?:-|[\d,]+\.\d))+)',t); N=[num(w) for w in re.findall(r'[\d,]+\.\d',m[1])] if m else []
        if len(N)<4: return None
        w=[N[0],N[1],0.]; r=N[3:]
        if len(N)>4 and abs(N[1]+N[2]-N[3])<=1.2: w[2]=N[2]; r=N[4:]
        elif abs(N[1]-N[2])>.2: return None
        if not r: return None
        w+=[r[0],r[1]] if len(r)>2 and abs(r[0]+r[1]-r[2])<=1.2 else [r[0],0.]
        if any(abs(a-b)>1.2 for a,b in zip((w[0],w[1]+w[2],w[3]+w[4]),v)): return None
        out.append((sec,(),w,True))
    return out
def lines(y):
    """P-1 and R-1 of one budget: every line, base, overseas, emergency and mandatory money of a year together."""
    out=defaultdict(lambda:[0.,0.,0.]); title={}; mods=set(); mand=defaultdict(lambda:[0.,0.,0.])
    for x in('p1','r1'):
        f=[g for g in glob.glob(ROOT+f'FY{y}/01*/01*/*.xlsx') if re.search(rf'-{x}[-_]display\.xlsx$',g)]
        if not f: print('no workbook',y,x); continue
        R=openpyxl.load_workbook(f[0],read_only=True).worksheets[0].iter_rows(values_only=True)
        h=next([re.sub(r'\s+',' ',str(c or '')).strip() for c in r] for r in R if r and str(r[0]).strip()=='Account')
        li=next(i for i,c in enumerate(h) if re.search(r'^(Budget )?Line Item$|PE ?/ ?BLI|^BLI$|^Program Element$',c,re.I)); add=next((i for i,c in enumerate(h) if re.search(r'Add ?/ ?Non|Include in TOA',c,re.I)),None); col=[]; rec=[]
        for fy in(y-2,y-1,y):
            c=[i for i,q in enumerate(h) if str(fy) in q and 'quantity' not in q.lower()]; t=[i for i in c if 'total' in h[i].lower() and not re.search(r'total oco',h[i],re.I)]; col.append(t[-1:] or c); rec.append([i for i in c if re.search(r'(?i)reconcil|mandatory|119-21',h[i])])
        for r in R:
            if not r or not r[0] or not r[li] or add is not None and str(r[add]).strip().lower() in('non-add','n','no'): continue
            k=('line',ACC.get(str(r[0])[:4]),str(r[li]).strip(),''); title[k]=str(r[li+1] or '')
            if any(re.search(r'(?i)modif',str(c or '')) for c in r[2:li]): mods.add(k)                  # the budget activity says that the line pays for modifications
            if k[1]:
                for j in range(3):
                    out[k][j]+=sum(float(r[i]) for i in col[j] if isinstance(r[i],(int,float)))/1e3; mand[('mandatory',*k[1:])][j]+=sum(float(r[i]) for i in rec[j] if isinstance(r[i],(int,float)))/1e3
    return {k:tuple(v) for k,v in out.items() if any(v)},title,mods,{k:tuple(v) for k,v in mand.items() if any(v)}      # the mandatory money of a line, printed only here
def parts(y):
    """Projects, items and spares by weapon, from the XML of the justification books."""
    ids={i:(ACC.get(a[:4]),l.strip()) for i,a,l in J.execute("select id,appn,line from item where pb=?",(y,))}; q=f"item in(select id from item where pb={y}) and fy between {y-2} and {y}"; V=defaultdict(lambda:[0.,0.,0.]); T={}
    for i,p,fy,v in J.execute(f"select item,project,fy,value from money where project<>'' and measure='ProjectFunding' and {q}"): V[('project',*ids[i],p)][fy-y+2]=v or 0
    for i,p,t in J.execute(f"select item,number,title from project where item in(select id from item where pb={y})"): T[('project',*ids[i],p)]=t
    for i,n,fy,v in J.execute(f"select item,name,fy,value from part where {q}"): V[('item',*ids[i],n)][fy-y+2]=v or 0; T[('item',*ids[i],n)]=n
    for i,l,n,fy,v in J.execute(f"select item,line,name,fy,sum(value) from spare where {q} group by 1,2,3,4"): V[('spares',*ids[i],f'{l} {n}')][fy-y+2]+=v or 0; T[('spares',*ids[i],f'{l} {n}')]=n
    return {k:tuple(v) for k,v in V.items() if k[1] and any(v)},T
AIR=[('F-35C',r'F-35C|JSF CV'),('F-35B',r'F-35B|JSF STOVL'),('CH-53K',r'CH-53K'),('CMV-22',r'CMV-22'),('MV-22',r'\bMV-22|\bV-22'),('E-2D',r'E-2D|E-2C/D|E-2 Series|E-2 AHE'),('MQ-25',r'MQ-25'),('MQ-9',r'MQ-9|Marine Group 5'),('MQ-4C',r'MQ-4|BAMS'),('P-8A',r'\bP-8'),('KC-130J',r'KC-130J'),('F/A-18 IRST',r'F/?A-18.*IRST'),('F/A-18 A-D',r'F/?A-18 ?A'),('F/A-18E/F',r'F/?A-18 ?E|F-18 Series'),('EA-18G',r'E/?A-18G'),('H-1',r'AH-1|\bH-1\b'),('VH-92A',r'VH-92'),('MH-60R',r'MH-60R'),('MH-60S',r'MH-60S'),('E-6B',r'\bE-6'),('NGJ',r'NGJ|Next Generation Jammer')]
def by_aircraft(y):
    """Spares by aircraft from the running text of the Navy's spares exhibit. Each year stands in the book of its own request, so the two older years are requests, not what was used."""
    try: R=json.load(open(W+'listed.json'))
    except OSError: return {},{}
    V=defaultdict(lambda:[0.,0.,0.]); T={}
    for r in R:
        if r['pb']==r['fy'] and y-2<=r['fy']<=y and (r['code'][:1]=='9' or r['code']=='0930') and r['adds'] is not None:
            a=next((n for n,x in AIR if re.search(x,r['name'],re.I)),None)
            if a: k=('listed',r['account'],r['line'],f"{r['code']} {a}"); V[k][r['fy']-y+2]+=r['value']; T[k]=f"{a}, {r['section'].title()[:60]}"
    return {k:tuple(v) for k,v in V.items() if v[2] or v[1]},T
if __name__=='__main__':
    KEY={};V={};MODS={};NAME=defaultdict(set);TITLE={}
    for y in YEARS:
        f=glob.glob(ROOT+f'FY{y}/01*/00*/*Program-Acquisition-Costs-by-Weapons-System.pdf')
        if not f: print('no book',y); continue
        D=pymupdf.open(f[0]); K=listed(D); no={}; good=0
        for i,p in enumerate(D):
            m=re.findall(r'(?m)^\s*(\d+-\d+)\s*$',p.get_text())
            if i>=8 and len(m)==1: no.setdefault(m[0],i)
        for x in K.values():
            x['text']=' '.join(D[no[x['page']]].get_text().split()) if x['page'] in no else ''
            t=page(D[no[x['page']]]) if x['page'] in no else None; x['rows']=t['rows'] if t else None; x['list']=x['v']; good+=bool(t)
            if t: x['v']=t['v']
            q=page(D[no[x['page']]],True) if t else None; x['kinds']=(kinds(q,y) if q else None) or (loose(x.get('text') or '',x.get('rows')) if y>=2026 else None)
        L,t,MODS[y],Q=lines(y); X,t2=parts(y); Z,t3=by_aircraft(y); V[y]={**L,**X,**Q,**Z}; KEY[y]=K; TITLE[y]={k[1:3]:n for k,n in t.items()}
        for k,n in (*t.items(),*t2.items(),*t3.items()): NAME[k].add(n)
        NAME.update({k:{'mandatory money'} for k in Q}); print(y,len(K),'systems,',good,'pages read as tables,',len(L),'lines,',len(X),'parts, total',[round(sum(v[j] for v in L.values())/1e3,1) for j in range(3)])
    pickle.dump(dict(KEY=KEY,V=V,NAME=dict(NAME),TITLE=TITLE,MODS=MODS),open(W+'years.pkl','wb'))
