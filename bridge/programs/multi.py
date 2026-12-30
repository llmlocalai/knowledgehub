"""Learn from all of DoD's weapon books at once which lines, projects, items and spares make up a system. -> multi.json, exam2.json
A change is kept when it brings the sum nearer to DoD's figures over all books and all rows of their tables, not when it fits one year.
The test never uses the book it is asked about: learned on the others, and, harder, learned on the older ones only, as it would be next February."""
import json,os,pickle,re,sqlite3,sys,time
import numpy as np
from collections import defaultdict
W=os.path.expandvars('$WP_WORK/'); sys.path.insert(0,W)
from seed import seeds
Z=pickle.load(open(W+'years.pkl','rb')); KEY,V,NAME,TITLE,MODS=Z['KEY'],Z['V'],Z['NAME'],Z['TITLE'],Z['MODS']; B=pickle.load(open(W+('b1.link.pkl' if os.path.exists(W+'b1.link.pkl') else 'b1.pkl'),'rb')); own=B['own']; S={s['name']:s for s in seeds()}; FIT={e['short']:e for e in json.load(open(W+'fit.json'))}; K27=json.load(open(W+'key.json'))
OURS={x['short']:x['ours'] for x in K27 if x['ours']}
OURS.update({'P-8A':['P-8A Poseidon'],'VH-92A':['VH-92A presidential helicopter'],'H-1':['H-1 upgrades (AH-1Z, UH-1Y)'],'WIN-T':['WIN-T'],'Chem-Demil':['Chemical weapons demilitarization'],'B61':['B61-12 tail kit'],'LCS':['Littoral combat ship and mission modules'],'SSC':['Ship to Shore Connector'],'ESB':['Expeditionary Sea Base'],'FFG(X)':['FFG 62 frigate'],'E-7A':['E-7A Wedgetail'],'M10':['M10 Booker']})
ALIAS={'MQ-1B / MQ-1C':'MQ-1C','Armed Overwatch / Targeting':'OA-1K','AO':'OA-1K','PAR':'VC-25B','CRH':'HH-60W','T-X Program':'T-7A','M1A2':'M-1','Patriot / PAC–3':'PATRIOT / PAC–3','PAC-3 / MSE':'PATRIOT / PAC–3','Hellfire':'JAGM','Standard':'SM-6','GBSD':'LGM-35A','EELV':'Launch','NSSL':'Launch','Launch Vehicles':'Launch','NSSL & RSLP':'Launch','GPS':'PNT','GPS III':'PNT','GPS III & Projects':'PNT','SBIRS':'MW/MT','OPIR':'MW/MT','SATCOM Projects':'SATCOM','AARGM-ER':'AARGM-ER and','OMFV':'XM30','LPD':'LPD 17','Auxiliary':'Support'}
RD={'017-1319','021-2040','057-3600','057-3620','097-0400','097-0390'}; where=lambda k:('R' if k[1] in RD else 'P',k[1][:3])
def note(t):
    """What the page says about its own figure: are modifications, spares and support equipment in it? Without a word they are not."""
    no=bool(re.search(r'(?i)(?:does|do) not include[^.]{0,40}spares',t)); m=[x for x in re.findall(r'(?i)(?<!not )\bincludes? ([^.;]{0,110})',t) if re.search(r'(?i)modif|spares|\bmods\b',x)]; x=' '.join(m)
    return dict(mods=bool(re.search(r'(?i)modif|\bmods\b',x)),spares=bool(re.search(r'(?i)spares',x)) and not no,support=bool(re.search(r'(?i)support equipment|post production|production support|ground.based training',x)))
# ---- what DoD says: for each system and book the rows of its table, and the total
D=defaultdict(dict); FULL=defaultdict(set); SAID=defaultdict(list)
for y,K in KEY.items():
    G=defaultdict(list)
    for s,x in K.items():
        if ALIAS.get(s,s) in OURS: G[ALIAS.get(s,s)].append(x); FULL[ALIAS.get(s,s)].add(x['name']); SAID[ALIAS.get(s,s)].append(x.get('text') or '')
    for s,X in G.items():
        one=lambda x:np.array(x['v'],float) if x['rows'] or y>2021 else np.array([np.nan,np.nan,x['list'][2]])
        v=sum(one(x) for x in X)
        if not np.nansum(v)>0: continue
        R=[]
        if all(x['rows'] for x in X):
            m=defaultdict(lambda:np.zeros(3))
            for x in X:
                for sec,dep,q in x['rows']: m[(sec,tuple(dep))]+=q
            R=[(*k,q) for k,q in m.items()]
            for sec in('R','P'):                              # one row without a service makes the whole kind of money one row
                q=[r for r in R if r[0]==sec]
                if len(q)>1 and any(not r[1] for r in q): R=[r for r in R if r[0]!=sec]+[(sec,(),sum(r[2] for r in q))]
        D[s][y]=dict(v=v,rows=R,note=note(' '.join(x.get('text') or '' for x in X)))
for s in D:                                                    # a page without the note: the word of the year before still holds
    for y in sorted(D[s]):
        if not any(D[s][y]['note'].values()):
            p=next((D[s][z]['note'] for z in(y-1,y-2) if z in D[s] and any(D[s][z]['note'].values())),None)
            if p: D[s][y]['note']=p
KL=sorted({k for y in V for k in V[y]},key=str); IX={k:i for i,k in enumerate(KL)}; MAT={y:np.zeros((len(KL),3)) for y in V}
for y in V:
    for k,v in V[y].items(): MAT[y][IX[k]]=v
kids=defaultdict(list)
for k in KL:
    if k[0]!='line': kids[k[1:3]].append(k)
vec=lambda y,k:MAT[y][IX[k]] if k in IX else np.zeros(3)
base=defaultdict(set)
for k,o in own.items():
    if o[1]!='DoD figure': base[o[0]].add(('line',*k,''))     # what an earlier run learned from DoD's figures stays out of the test
for q in json.load(open(W+'link.json'))['shares']:             # projects that print the code of the program
    k=('project',q['a'],q['l'],q['part'][8:])
    if 'spares' not in q['part'] and k in IX and ('line',*k[1:3],'') not in base[q['program']]: base[q['program']].add(k)
SPK={y:[k for k in V[y] if k[0]=='spares'] for y in V}; memo={}
def begin(s,y,plain=False):
    """What we would say without DoD's figures: lines by title and code, their spares, and lines of that budget whose title names the program."""
    if (s,y,plain) not in memo:
        b=set().union(*(base.get(p,set()) for p in OURS[s])); t=[S[p]['title'] for p in OURS[s] if p in S and S[p].get('title')]; t=re.compile('|'.join(f'(?:{x})' for x in t) or 'zzzz',re.I)
        b|={('line',*k,'') for k,n in TITLE[y].items() if k[0] and k not in own and t.search(n)}; b={k for k in b if k in IX}
        q=D[s][y]['note']; sp={k for k in SPK[y] if ('line',k[1],k[3].split(' ')[0],'') in b and ('line',*k[1:3],'') not in b}
        if not plain: sp=sp if q['spares'] else set(); b=b if q['mods'] else {k for k in b if k not in MODS[y]}
        memo[s,y,plain]=b|sp
    return memo[s,y,plain]
hit={}; near={}; COMMON=set('RDT USN USAF USSF USMC USA DoD DOD SOF IOC FOC CDR PDR MYP OCO TBD FRP LRIP EMD SLEP SLE CONUS NATO FMS MDA SOCOM DARPA NDAA FYDP COTS AESA GPS EMI SV SVs LEO GEO MEO'.split())
def names(s):
    """Units whose own name speaks of the system: our patterns and the words of DoD's own name for it."""
    if s not in hit:
        P=[p for q in OURS[s] for p in (S.get(q,{}).get('text'),S.get(q,{}).get('title')) if p]+[re.escape(t) for t in re.split(r'[ /,]+',s) if len(t)>3 and re.search(r'\d',t)]+[r'(?<![\w-])'+re.escape(t)+r'[A-Z]?(?![\w-])' for t in re.split(r'[ /,]+',s) if re.fullmatch(r'[A-Z]-\d',t)]      # B-1, B-2, M-1: too short to look for inside other words
        for n in FULL[s]:
            P+=[re.escape(x) for x in re.findall(r'\(([A-Z][A-Za-z0-9/+-]{2,})\)',n)]+[r'\b'+r'\s+'.join(re.escape(w) for w in q)+r'\b' for q in [[w for w in re.sub(r'\(.*?\)','',n).split()][:3]] if len(q)>=2 and len(' '.join(q))>9]
        near[s]=re.compile('|'.join(f'(?:{p})' for p in P),re.I) if P else None
        for t in SAID[s]:                                     # the names that the page itself uses: "Protected Tactical Enterprise Service (PTES)"
            t=t.split('Prime Contractor')[0]
            for m in re.finditer(r'((?:[A-Z][\w/-]+[ -]+(?:(?:and|of|the|for) )?){1,6})\(([A-Z][A-Za-z0-9/-]{2,9})s?\)',t):
                if m[2] not in COMMON: P+=[r'\b'+re.escape(m[2])+r'\b']; w=m[1].split(); P+=[r'\b'+r'\s+'.join(map(re.escape,w))+r'\b'] if len(w)>1 and len(m[1])>11 else []
        r=re.compile('|'.join(f'(?:{p})' for p in dict.fromkeys(P)),re.I) if P else None; hit[s]=[k for k in KL if r and any(r.search(n) for n in NAME.get(k,()))]
    return hit[s]
def hear():
    """Which lines and projects speak of a system in their own text, in the books of nine years: how often its name stands there. -> said.pkl"""
    J=sqlite3.connect('file:'+os.environ['KH_JBOOK']+'?mode=ro',uri=True); ACC={k[0][4:]:k[0] for k in B['L']}; W_=[]; out={}
    for a,l,p,w in J.execute("select i.appn,i.line,w.project,w.words from words w join item i on i.id=w.item where i.pb>=2019"):
        k=('project' if p else 'line',ACC.get(a[:4]),l.strip(),p or '')
        if k in IX: W_.append((k,w))
    for s in D:
        A=[s] if len(s)>2 else []; A+=[t for t in re.split(r'\s*/\s*|, ',s) if len(t)>4]; A+=[t for t in re.split(r'[ /,]+',s) if len(t)>2 and re.search(r'\d',t)]
        for n in FULL[s]: A+=[x for x in re.findall(r'\(([A-Z][A-Za-z0-9/+-]{2,})\)',n)]+[' '.join(q) for q in [re.sub(r'\(.*?\)','',n).split()[:3]] if len(q)>=2 and len(' '.join(q))>9]
        A=[a for a in dict.fromkeys(A) if a not in COMMON and a not in('Launch','Support','Standard')]; rx=re.compile('|'.join(rf'(?<![A-Za-z0-9]){re.escape(a)}(?![A-Za-z0-9])' for a in A)) if A else None; c={}
        for k,w in W_:
            if any(a in w for a in A):
                n=len(rx.findall(w))
                if n>c.get(k,0): c[k]=n
        out[s]=c
    pickle.dump(out,open(W+'said.pkl','wb')); return out
_said=None
def said(s):
    global _said
    if _said is None:
        f=W+'said.pkl'; _said=pickle.load(open(f,'rb')) if os.path.exists(f) and os.path.getmtime(f)>max(os.path.getmtime(W+'years.pkl'),os.path.getmtime(__file__)) else hear()
    return _said.get(s,{})
SET={**(json.load(open(W+'settings.json')) if os.path.exists(W+'settings.json') else {}),**{k:float(os.environ['WP_'+k]) for k in('FAR','LAM','WT','SAY','LIST','MOST') if os.environ.get('WP_'+k)}}      # what the improvement loop chose on older books (kh_loop.py)
SAY=int(SET.get('SAY',2)); LIST=int(SET.get('LIST',0)); MOST=int(SET.get('MOST',8)); HALF=float(os.environ.get('WP_HALF') or 0)
def member(s,y,T,plain=False):
    """The units that count for the system in the budget of year y, each once, with a sign for parts taken out of a line."""
    b=begin(s,y,plain)|{k for q,k in T if q>0}; drop={k for q,k in T if q<0}; out={}
    L={k[1:3] for k in b if k[0]=='line' and k not in drop}
    for k in b:
        if k not in drop and (k[0]=='line' or k[1:3] not in L or k[0]=='mandatory'): out[k]=1
    for k in drop:
        if k not in b and k[0]!='line' and (k[1:3] in L or any(p[0]=='item' and p[1:3]==k[1:3] and k[3].startswith(p[3]+' / ') and q>0 for p,q in list(out.items()))): out[k]=-1      # a part of a counted line, or of a counted item
    return out
def rows(s,y): return D[s][y]['rows'] or []
def sums(s,y,M):
    R=rows(s,y); t=np.zeros(3); r=[np.zeros(3) for _ in R]; rest=np.zeros(3)
    for k in sorted(M,key=IX.get):                             # a fixed order, so that two runs round the same way
        q=M[k]; v=q*vec(y,k); t+=v; sec,dep=where(k); j=next((j for j,x in enumerate(R) if x[0]==sec and (not x[1] or dep in x[1])),None)
        if j is None: rest+=v
        else: r[j]+=v
    return t,r,rest
def f(r,d,m): 
    e=np.abs(r)/m; e=np.where(np.isnan(d),0,e); return float((.6*np.minimum(1,e/.05)+.4*np.minimum(1,e)).sum())
def loss(s,y,T):
    d=D[s][y]['v']; t,r,rest=sums(s,y,member(s,y,T)); a=f(t-d,d,np.maximum(np.nan_to_num(d),5)); R=rows(s,y)
    if not R: return 1.5*a
    big=np.maximum(.1*np.nan_to_num(d),5); b=sum(f(q-x[2],d,np.maximum(x[2],big)) for q,x in zip(r,R))+f(rest,d,np.maximum(big,np.abs(rest))*1.0)*(1 if np.abs(rest).sum()>1 else 0); return a+.5*b
def gap(s,y,T):
    """The open amounts: of each row and of the total."""
    t,r,rest=sums(s,y,member(s,y,T)); return [x[2]-q for q,x in zip(r,rows(s,y))]+[D[s][y]['v']-t]
def cands(s,Y,T):
    b=set().union(*(begin(s,y) for y in Y))|{k for q,k in T if q>0}; C=set(); L={k[1:3] for k in b if k[0]=='line'}
    for k in b:
        C.add((-1,k))
        if k[0]=='line': C|={(-1,c) for c in kids[k[1:3]]}
    C|={(1,k) for k in names(s) if k not in b and (k[1:3] not in L or k[0]=='mandatory') and (k[0]!='listed' or LIST and any(D[s][y]['note']['spares'] for y in Y))}      # the lists that the exhibits print by aircraft made the test on hidden books worse as free parts (84.6 to 83.6, 88.1 to 87.7). They come in through the loop, where the page says that spares are in the figure
    C|={(1,k) for k,n in said(s).items() if n>=SAY and k not in b and k[1:3] not in L}
    C|={(1,m) for m in {('mandatory',*k[1:3],'') for k in (*b,*names(s)) if k[0] in('spares','item')} if m in IX and m not in b and m[1:3] not in L}      # the mandatory money of a line that names the system for a part of its other money
    n=np.zeros(len(KL),int)                                   # a unit of any name whose numbers are the open amount itself, in several years
    for y in Y:
        v=MAT[y]; h=np.zeros(v.shape,bool)
        for g in gap(s,y,T): h|=np.abs(np.nan_to_num(g,nan=1e12)-v)<=np.maximum(.6,.002*np.abs(v))
        n+=(h&(np.abs(v)>3)).sum(1)
    for i in np.where(n>=4)[0]:
        k=KL[i]
        if k not in b and k[1:3] not in L: C.add((1,k))
        elif k[0]=='line' and k in b: C.add((-1,k))
    return [c for c in C if c not in T and (-c[0],c[1]) not in T and any(c[1] in V[y] for y in Y)]
# ---- sets whose names say nothing: any lines, projects or ship entries of the same service and kind of money that together are the open amount in all three years
def pairs(X):
    i,j=np.triu_indices(len(X),1); return X[i]+X[j],i,j
def meet(A,G,tol):
    """Rows of A (sorted by the first year) that equal a row of G in all three years."""
    lo=np.searchsorted(A[:,0],G[:,0]-tol); hi=np.searchsorted(A[:,0],G[:,0]+tol); n=hi-lo; m=int(n.sum())
    if not m or m>6e7: return np.zeros(0,int),np.zeros(0,int)
    g=np.repeat(np.arange(len(G)),n); a=np.arange(m)-np.repeat(np.cumsum(n)-n,n)+np.repeat(lo,n); ok=(np.abs(A[a]-G[g])<=tol).all(1); return a[ok],g[ok]
_c={}
def closers(s,y,T):
    out=[]; M=member(s,y,T); t,r,rest=sums(s,y,M); R=rows(s,y); d=D[s][y]['v']
    for q,x in zip(r,R):
        g=x[2]-q
        if np.isnan(g).any() or (np.abs(g)>20).sum()<2 and not((np.abs(g)>3).all() or np.abs(g).max()>50): continue
        key=(s,y,x[0],x[1],tuple(np.round(g,1)))
        if key not in _c: _c[key]=closed(s,y,x,g,M)+single(s,y,x,g,M)
        out+=_c[key]
    return out
def single(s,y,x,g,M):
    """One unit that is the open amount of one year to the last digit and takes nothing wrong in the others: a line that is new, or that DoD counts from that year on."""
    dep=x[1] or tuple({where(k)[1] for k in M}); L={k[1:3] for k in M if k[0]=='line'}; U=[k for k in V[y] if where(k)[0]==x[0] and (not dep or where(k)[1] in dep) and k not in M and k[1:3] not in L and k[0] in('line','project','mandatory')]
    if not U: return []
    X=np.array([vec(y,k) for k in U]); out=[]
    for j in range(3):
        if not abs(g[j])>50: continue
        tol=max(.15,.0002*abs(g[j])); near_=((X[:,j]>.5*g[j])&(X[:,j]<2*g[j])).sum(); chance=float(near_*2*tol/(1.5*abs(g[j]))); hit_=np.where(np.abs(X[:,j]-g[j])<=tol)[0]
        if chance<.05 and len(hit_)==1 and (np.abs(g-X[hit_[0]])<=np.abs(g)+max(1,.01*abs(g[j]))).all(): out.append((((1,U[hit_[0]]),),chance))
    return out
def closed(s,y,x,g,M):
    sec=x[0]; dep=x[1] or tuple({where(k)[1] for k in M}); L={k[1:3] for k in M if k[0]=='line'}; fits=lambda k:where(k)[0]==sec and (not dep or where(k)[1] in dep); big=np.abs(g).max()
    U=[(1,k) for k in V[y] if fits(k) and k not in M and k[1:3] not in L and (k[0]=='line' or k[0]=='mandatory' or k[0]=='item' and k[2] in('5110','5300')) and np.abs(vec(y,k)).max()>max(3,.004*big)]
    U+=[(-1,k) for k,z in M.items() if z>0 and fits(k) and np.abs(vec(y,k)).max()>3]
    if len(U)<2 or len(U)>900: return []
    X=np.array([q*vec(y,k) for q,k in U]); o=np.argsort(X[:,0]); X=X[o]; U=[U[i] for i in o]; tol=max(.25,.0003*big); wide=30*tol; out=[]
    P,i,j=pairs(X) if len(X)<=900 else (None,)*3; p=np.argsort(P[:,0]); P,i,j=P[p],i[p],j[p]
    for n in(1,2,3,4):
        if n==4 and len(X)>130: break
        A,Q={1:(X,g[None]),2:(P,g[None]),3:(X,g-P),4:(P,g-P)}[n]
        w=len(meet(A,Q,wide)[0]) if n<4 else None; a,b=meet(A,Q,tol)
        S_=set()
        for u,v in zip(a,b):
            z={1:(u,),2:(i[u],j[u]) if n==2 else (),3:(u,i[v],j[v]) if n==3 else (),4:(i[u],j[u],i[v],j[v]) if n==4 else ()}[n]
            if len(set(z))==n: S_.add(tuple(sorted(z)))
        S_={z for z in S_ if (np.abs(X[list(z)]).max(1)>5*tol).all()}
        if n==4: w=max(1,len(S_))*1e9 if len(S_)>1 else 0; chance=.5 if len(S_)>1 else len(A)*len(Q)*float(np.prod([2*tol/max(1,(P[:,c].max()-P[:,c].min())) for c in range(3)]))*50
        else: chance=max(w-len(S_)*({1:1,2:1,3:3}[n]),0)*(tol/wide)**3+.0005
        if S_ and chance<.02 and len(S_)<=3: out+=[(tuple(U[c] for c in z),chance) for z in S_]; break
    return out
FT={s:[(1 if c['do']=='+' else -1,(c['kind'],c['account'],c['line'],c['part'])) for c in FIT[s]['changes']] for s in FIT}
FAR,LAM,WT=SET.get('FAR',2.5),SET.get('LAM',.6),SET.get('WT',.8)
def learn(s,Y,near=None,most=MOST,lam=LAM,wt=WT,far=FAR):
    Y=[y for y in Y if y in D[s]]; T=[]
    if not Y: return T,{}
    kin=set(names(s)); near=near or max(Y); w={y:wt**abs(near-y) for y in Y}; A=lambda T:sum(w[y]*loss(s,y,T) for y in Y); now=A(T); first=now; why={}
    if 2027 in Y and FT.get(s):
        n=A(FT[s])
        if n<now-lam/2: T=list(FT[s]); why={c:round(now-n,2) for c in T}; now=n
    for _ in range(most):
        best=max(((round(now-A(T+[c]),6)-(0 if c[0]<0 or c[1] in kin or c[1][0]=='mandatory' else HALF if said(s).get(c[1],0)>=SAY else far),str(c),c) for c in cands(s,Y,T)),default=None)
        if not best or best[0]<=lam: break
        T=T+[best[2]]; n=A(T); why[best[2]]=round(now-n,2); now=n
    for _ in range(0 if os.environ.get('WP_NOSETS') else 3):   # then whole sets that close a row of some year to the last digit, kept when they help over all books
        G={c for y in Y for c,_c in closers(s,y,T)}; best=max(((round(now-A(T+[x for x in c if x not in T]),6),str(c),c) for c in G),default=None)
        if not best or best[0]<=lam: break
        T=T+[x for x in best[2] if x not in T]; n=A(T); why.update({c:round(now-n,2) for c in best[2]}); now=n
    for c in list(T):
        q=[x for x in T if x!=c]; n=A(q)
        if n<=now+lam/3: T=q; now=n; why.pop(c,None)
    return T,why
def right(s,y,T,plain=False):
    d=D[s][y]['v']; t=sums(s,y,member(s,y,T,plain))[0]; g=np.nan_to_num(d)>5; return int(g.sum()),int((np.abs(t-d)[g]<=.05*d[g]).sum())
YS=list(range(2020,2028)); WAYS=('titles and codes','with the notes','one book','all other books','older books only')
def exam(y):
    """How many of DoD's figures (each system, three years) are within 5 percent in the book of year y, for each way to learn."""
    R={k:[0,0] for k in WAYS}; miss=[]
    for s in D:
        if y not in D[s]: continue
        o=[x for x in D[s] if x!=y]; P=dict(zip(WAYS,([],[],FT.get(s,[]),learn(s,o,y)[0],learn(s,[x for x in o if x<y],y)[0])))
        for k,T in P.items():
            a,b=right(s,y,T,k in('titles and codes','one book')); R[k][0]+=a; R[k][1]+=b
            if k=='all other books' and b<a: miss.append(s)
    return y,{**{k:round(b/max(1,a),3) for k,(a,b) in R.items()},'figures':R['one book'][0],'systems':sum(y in D[s] for s in D),'open':sorted(miss)}
def title(k):
    n=sorted(NAME.get(k,{''}),key=lambda t:(len(t),t))[-1]; t=TITLE[2027].get(k[1:3]) or next((TITLE[y][k[1:3]] for y in sorted(TITLE,reverse=True) if k[1:3] in TITLE[y]),''); return t if k[0]=='line' else f'{t}: {n}'
FOUND=json.load(open(W+'found.json')) if os.path.exists(W+'found.json') else []; HELD=[]
def tell(x):
    """One system of the FY2027 book: what is learned from all books, and for each change the books that speak for it."""
    s=x['short']; s=s if s in D else ALIAS.get(s,s); Y=sorted(D[s]); T,why=learn(s,Y,2027); many=set(T); spoken=lambda k:any(said(s).get(q,0) for q in (k,('line',*k[1:3],''),*[z for z in kids[k[1:3]] if z[0]=='project']))
    fit_=[(c,p) for c,p in closers(s,2027,T) if not set(c)<=set(T)]; sure_=[c for c,p in fit_ if p<.005 and len(c)==1 and c[0][0]>0 and spoken(c[0][1])]; last={c[0][1] for c in sure_}; T=T+[c[0] for c in sure_]      # what only the newest page shows: its open row is one line to the last digit, and the text of that line names the system
    def open_(T):                                              # what stays open on the page of FY2027, all rows together
        t,r_,rest=sums(s,2027,member(s,2027,T)); return float(sum(np.abs(q[2]-a).sum() for q,a in zip(rows(s,2027),r_))+np.abs(rest).sum()) if rows(s,2027) else float(np.abs(D[s][2027]['v']-t).sum())
    one=[c for c in FT.get(s,[]) if any(vec(2027,c[1]))]; told={(1 if c['do']=='+' else -1,(c['kind'],c['account'],c['line'],c['part'])):c['proof'] for c in FIT.get(s,{}).get('changes',[])}
    if open_(one)<open_(T)-1 and open_(one)<open_([c for c in T if c not in one]+one)-1: T=one+[c for c in T if (-c[0],c[1]) not in one and c not in one and open_(one+[c])<open_(one)-.5]
    for _ in range(12):                                        # the page itself has the last word for its own year: a change that makes it worse goes out, one that the loop proved on it comes in
        z=open_(T); O=[(open_([x_ for x_ in T if x_!=c]),str(c),[x_ for x_ in T if x_!=c]) for c in T]+[(open_(T+[c]),str(c),T+[c]) for c in one if c not in T and (-c[0],c[1]) not in T]; q=min(O,default=None,key=lambda o:(round(o[0],3),o[1]))
        if not q or q[0]>z-.5: break
        T=q[2]
    late={}                                                   # what the improvement loop found and kept (kh_loop.py). It is tested again at every build and falls out when it no longer helps
    for z in FOUND:
        if z['system'] in(x['short'],s):
            N=list(T)
            for u in z['units']:
                q,k=(1 if u['do']=='+' else -1),(u['kind'],u['account'],u['line'],u['part'])
                if k[0]=='regular': N=[c for c in N if c[1]!=('line',*k[1:])]+[(q,('line',*k[1:])),(-q,('mandatory',*k[1:]))]; continue
                if (-q,k) in N: N.remove((-q,k))
                elif (q,k) not in N: N.append((q,k))
            if open_(N)<open_(T)-.3: T=N; late.update({(1 if u['do']=='+' else -1,(u['kind'],u['account'],u['line'],u['part'])):z for u in z['units']}); HELD.append(z['id'])
    b=begin(s,2027,True); M=member(s,2027,T); R=rows(s,2027); d=D[s][2027]['v']; C=[]; f3=lambda v:[round(round(float(a),4),1) for a in v]
    def equal(y,k):                                            # does the row that holds the unit fit in all three years of that book?
        t,r,rest=sums(s,y,member(s,y,T)); sec,dep=where(k); j=next((j for j,q in enumerate(rows(s,y)) if q[0]==sec and (not q[1] or dep in q[1])),None); g=(rows(s,y)[j][2]-r[j],rows(s,y)[j][2]) if j is not None else (D[s][y]['v']-t,D[s][y]['v'])
        return bool((np.abs(np.nan_to_num(g[0]))<=np.maximum(1.2,.004*np.abs(np.nan_to_num(g[1])))).all())
    learned={k:(q,k) for q,k in T}
    for k in sorted(set(M)|b,key=str):
        q=M.get(k,0); do='+' if q>0 and k not in b else '-' if q<0 or k in b and q<=0 else None
        if not do or not any(vec(2027,k)): continue
        c=learned.get(k); e=dict(do=do,kind=k[0],account=k[1],line=k[2],part=k[3],name=title(k)[:140],value=f3(vec(2027,k)),chance=None,row=next((f"{'research' if z[0]=='R' else 'procurement'} {'/'.join(z[1]) or 'all services'}" for z in R if z[0]==where(k)[0] and (not z[1] or where(k)[1] in z[1])),''))
        if k in last: e.update(proof="DoD's page FY2027: its open row is this line in all three years, and the text of the line names the system",sure='High')
        elif c in late: z=late[c]; e.update(proof=f"found by the improvement loop on {z['day']}, {z['way']}: {z['text']}",sure=z['sure'])
        elif c in told and c not in many: e.update(proof=f"DoD's page FY2027: {told[c]}",sure='High' if told[c]=='three years equal' else 'Medium')
        elif c:
            H=[y for y in Y if any(vec(y,k))]; A=[x_ for x_ in T if x_!=c]; good=[y for y in H if loss(s,y,A)-loss(s,y,T)>.02]; eq=[y for y in H if equal(y,k)]
            e['proof']=f"learned from several books of DoD (FY{min(H)} to FY{max(H)}): nearer with it in {len(good)} of {len(H)}, its row is equal in {len(eq)}" if len(H)>1 else 'learned from one book, FY2027: nearer with it'+(', its row is equal' if eq else '')
            e['sure']='High' if len(eq)>=2 and 2*len(good)>=len(H) or eq==[2027]==H else 'Medium' if 2*len(good)>=len(H) and good else 'Low'
        elif do=='+': e.update(proof='the title names the program' if k[0]=='line' else "spares of its own line, and DoD's page says that spares are in the figure",sure='High' if equal(2027,k) else 'Medium')
        elif k in MODS[2027]: e.update(proof="DoD's page does not say that modifications are in its figure",sure='Medium')
        elif k[0]=='spares': e.update(proof="DoD's page does not say that spares are in its figure",sure='Medium')
        else: e.update(proof='a part of it is counted in another way',sure='Medium')
        C.append(e)
    B_={k:1 for k in b if k[0]=='line' or ('line',*k[1:3],'') not in b}; t0,r0,rest0=sums(s,2027,B_); t1,r1,rest1=sums(s,2027,M); G=lambda r,rest,t:float(sum(np.abs(q[2]-a).sum() for q,a in zip(R,r))+np.abs(rest).sum()) if R else float(np.abs(d-t).sum())
    ok_=[bool((np.abs(q[2]-a)<=np.maximum(1.2,.004*q[2])).all()) for q,a in zip(R,r1)]; closed_=all(ok_) and np.abs(rest1).max()<=1.2 if R else bool((np.abs(d-t1)<=np.maximum(1.2,.004*d)).all())
    maybe=[dict(units=[dict(do='+' if q>0 else '-',kind=k[0],account=k[1],line=k[2],part=k[3],name=title(k)[:140],value=f3(vec(2027,k))) for q,k in c],chance=float(f'{p:.2g}')) for c,p in fit_ if not set(c)<=set(T)]
    return dict(units=[[q,*k] for k,q in sorted(M.items(),key=lambda z:IX.get(z[0],0))],maybe=maybe,short=x['short'],name=x['name'],page=x['page'],ours=x['ours'],dod=[x['fy25'],x['fy26'],x['fy27']],before=f3(t0),after=f3(t1),changes=C,rows=len(R),rows_equal=sum(ok_) if R else None,summary=x.get('summary'),row_gap=[round(G(r0,rest0,t0),1),round(G(r1,rest1,t1),1)],outside=f3(rest1),books=len(Y),figures=list(np.sum([right(s,y,T) for y in Y],0).tolist()),open=[dict(row=f"{'research' if q[0]=='R' else 'procurement'} {'/'.join(q[1]) or 'all services'}",left=f3(q[2]-a)) for q,a,o in zip(R,r1,ok_) if not o],state='equal' if closed_ and not any(c['do']=='+' or c.get('sure')=='High' for c in C) else 'closed by the loop' if closed_ else 'open')
if __name__=='__main__':
    from multiprocessing import Pool
    t0=time.time(); KX=[x for x in K27 if x['ours']]
    if len(sys.argv)>1:
        for y in sys.argv[1].split(','): print(*exam(int(y)),round(time.time()-t0),flush=True)
        sys.exit()
    said('')
    with Pool(min(8,os.cpu_count() or 4)) as p: out=p.map(tell,KX,chunksize=2); EXAM=dict(p.map(exam,sorted(YS,reverse=True),chunksize=1))
    book=[]; row=lambda q:q['row']                              # what DoD's own book may have wrong: rows changed, money of one system printed at another, a line of another kind
    for i,e in enumerate(out):
        o=e['open']
        for a,b in ((a,b) for a in o for b in o if a['row'].startswith('research') and b['row'].startswith('procurement')):
            for j in range(3):
                if abs(a['left'][j])>10 and abs(a['left'][j]+b['left'][j])<=1: book.append(dict(kind='rows changed',system=e['short'],page=e['page'],year=2025+j,amount=abs(a['left'][j]),text=f"The page prints ${abs(a['left'][j]):,.1f} million {'more' if a['left'][j]>0 else 'less'} research and as much {'less' if a['left'][j]>0 else 'more'} procurement than the R-1 and the P-1. The total is equal."))
        for e2 in out[i+1:]:
            for a,b in ((a,b) for a in o for b in e2['open'] if a['row']==b['row'] and max(map(abs,a['left']))>8 and all(abs(x+z)<=.35 for x,z in zip(a['left'],b['left']))):
                m,l=(e,e2) if sum(a['left'])>0 else (e2,e); v=max(map(abs,a['left'])); at=2025+[abs(x) for x in a['left']].index(v); sl,sm=(q['short'] if q['short'] in D else ALIAS.get(q['short'],q['short']) for q in(l,m)); W1=[k for k in member(sl,2027,[]) if k[0]=='line' and said(sm).get(k)]
                if W1: book.append(dict(kind='money inside another line',system=m['short'],page=m['page'],other=l['short'],other_page=l['page'],year=at,amount=v,text=f"${v:,.1f} million of {m['short']} stands inside the line {W1[0][1]} {W1[0][2]} \"{title(W1[0])}\". The text of that line names {m['short']}, and DoD's page counts it there.")); continue
                book.append(dict(kind='between two systems',system=m['short'],page=m['page'],other=l['short'],other_page=l['page'],year=at,amount=v,text=f"${v:,.1f} million ({a['row']}) stands at {m['short']}. By the lines of the P-1 it belongs to {l['short']}."))
        for c in e['maybe']:
            if len(c['units'])==1 and c['chance']<.005: u=c['units'][0]; book.append(dict(kind='row equals another line',system=e['short'],page=e['page'],year=2027,amount=max(u['value']),text=f"A row of the page is the line {u['account']} {u['line']} \"{u['name']}\" in all three years ({', '.join(f'{v:,.1f}' for v in u['value'])}). Neither its title nor its text names {e['short']}: DoD counts it on purpose, or it is another line by mistake.",chance=c['chance']))
    json.dump(book,open(W+'book.json','w'),indent=0,ensure_ascii=False); [print('BOOK',b) for b in book]
    json.dump(out,open(W+'multi.json','w'),indent=0,ensure_ascii=False); json.dump({str(y):EXAM[y] for y in YS},open(W+'exam2.json','w'),indent=1); near=lambda e,f:abs(e[f][2]-e['dod'][2])<=.05*max(1,e['dod'][2])
    print(len(out),'systems, FY2027 within 5 percent: before',sum(near(e,'before') for e in out),'after',sum(near(e,'after') for e in out),'| all rows and years equal:',sum(e['state']!='open' for e in out),'| rows equal',sum(e['rows_equal'] or 0 for e in out),'of',sum(e['rows'] for e in out),'| figures of all books',sum(e['figures'][1] for e in out),'of',sum(e['figures'][0] for e in out),'|',round(time.time()-t0),'s')
    for y in YS: print(y,EXAM[y])
    for e in out:
        if e['state']=='open': print(e['short'],'DoD',e['dod'],'ours',e['after'],e['open'][:3])
