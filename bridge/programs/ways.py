"""Ways to close an open row of DoD's weapon book. A way only proposes, with its proof and the chance that luck does the same. kh_loop.py decides, writes down and applies.
The rows are held in five kinds of money: the year before last, last year regular and mandatory, this year regular and mandatory. Three sums can agree while two kinds of money are wrong."""
import random
from multi import *
Y0=2027; MM={e['short']:e for e in json.load(open(W+'multi.json'))} if os.path.exists(W+'multi.json') else {}
def five(k,y=Y0):
    """A unit in the five kinds of money. Projects, items and spares of the justification books hold the regular money only (132 of 132 program elements say so)."""
    v=V[y].get(('line',*k[1:3],'') if k[0]=='regular' else k,(0,0,0)); m=V[y].get(('mandatory',*k[1:3],''),(0,0,0))
    if k[0]=='line': return np.array([v[0],v[1]-m[1],m[1],v[2]-m[2],m[2]])
    if k[0]=='regular': return np.array([v[0]-m[0],v[1]-m[1],0,v[2]-m[2],0])
    if k[0]=='mandatory': return np.array([m[0],0,m[1],0,m[2]])
    return np.array([v[0],v[1],0,v[2],0])
def label(k): return title(('line',*k[1:3],''))+', regular money only' if k[0]=='regular' else title(k)
ALL=[]; 
for k in V[Y0]:
    ALL.append(k)
    if k[0]=='mandatory' and k[1]: ALL.append(('regular',*k[1:3],''))
F5={k:five(k) for k in ALL}
def rows5():
    """Every row of the FY2027 pages with what stays open in each kind of money."""
    out=[]
    for sh,e in MM.items():
        x=KEY[Y0].get(sh); s=sh if sh in D else ALIAS.get(sh,sh)
        if not x: continue
        M={tuple(u[1:]):u[0] for u in e['units']}; X=[q for k,q in KEY[Y0].items() if ALIAS.get(k,k)==s] or [x]; R=[]; three={}      # a system with two pages in the book: both together
        if not all(q['rows'] for q in X): continue
        for q in X:
            R+=q.get('kinds') or [(r[0],r[1],None,True) for r in q['rows']]
            for r in q['rows']: three[r[0],tuple(r[1])]=np.array(three.get((r[0],tuple(r[1])),(0,0,0)))+np.array(r[2],float)
        if not R: continue
        same={}
        for sec,dep,v,ok in R:                                # a row that stands twice on the page is one row here
            q=same.setdefault((sec,tuple(dep)),[np.zeros(5),True,True]); q[1]&=ok; q[2]&=v is not None; q[0]=q[0]+(np.array(v) if v is not None else 0)
        named=set().union(*[set(d) for _,d in same]) if same else set()
        for (sec,dep),(v,ok,full) in same.items():
            mine={k:q for k,q in M.items() if where(k)[0]==sec and (not dep or where(k)[1] in dep)}; t=sum((q*five(k) for k,q in mine.items()),np.zeros(5)); t3=np.array([t[0],t[1]+t[2],t[3]+t[4]]); d3=np.array(three.get((sec,dep),[v[0],v[1]+v[2],v[3]+v[4]]),float)
            g=v-t if full else None; tol=np.maximum(1.2,.004*np.abs(d3)); out.append(dict(system=sh,s=s,page=e['page'],sec=sec,dep=dep,dod=v if full else None,dod3=d3,ours=t,gap=g,gap3=d3-t3,adds=ok,mine=mine,open=bool((np.abs(d3-t3)>tol).any()),name=f"{'research' if sec=='R' else 'procurement'} {'/'.join(dep) or 'all services'}"))
    return out
def pool(r,wide=False):
    """What could belong to the row: units of the same service and kind of money that are not counted yet, and counted ones that could go out."""
    dep=r['dep'] or tuple({where(k)[1] for k in r['mine']}) or ('017','021','057','097'); L={k[1:3] for k in r['mine'] if k[0] in('line','regular')}; acc={k[1] for k in r['mine']}; big=max(1.,np.abs(r['gap']).max()); U=[]
    for k in ALL:
        if not k[1] or where(k)[0]!=r['sec'] or where(k)[1] not in dep or k in r['mine'] or k[1:3] in L: continue
        if k[0] in('item','project','spares') and not(k[1] in acc or wide): continue
        v=F5[k]
        if np.abs(v).max()>.004*big+.3 and (np.abs(v)<=1.6*np.abs(r['gap']).max()+2).all(): U.append((1,k,v))
    for k,q in r['mine'].items():
        if q>0:
            U.append((-1,k,-five(k)))
            if k[0]=='line':                                   # a part of a counted line can go out alone: its mandatory money, a project, an item
                U+=[(-1,c,-F5[c]) for c in (('mandatory',*k[1:3],''),*kids[k[1:3]]) if c in F5 and np.abs(F5[c]).max()>.3]
            if k[0]=='item': U+=[(-1,c,-F5[c]) for c in kids[k[1:3]] if c in F5 and c[3].startswith(k[3]+' / ') and np.abs(F5[c]).max()>.3]      # and a part of a counted item
    return U
def fits(X,g,tol,most=3):
    """Sets of one to three rows of X whose sum is g in every kind of money."""
    ax=int(np.abs(g).argmax()); o=np.argsort(X[:,ax]); A=X[o]; out=[]
    hit=np.where((np.abs(X-g)<=tol).all(1))[0]
    if len(hit): return [(int(i),) for i in hit]
    if len(X)>4000: return []
    for i in range(len(X)):                                    # pairs
        lo,hi=np.searchsorted(A[:,ax],[g[ax]-X[i,ax]-tol,g[ax]-X[i,ax]+tol])
        if hi>lo:
            for j in o[lo:hi][(np.abs(A[lo:hi]+X[i]-g)<=tol).all(1)]:
                if j>i: out.append((i,int(j)))
    if out or most<3 or len(X)>420: return out
    P,i,j=pairs(X); p=np.argsort(P[:,ax]); P,i,j=P[p],i[p],j[p]
    for c in range(len(X)):
        lo,hi=np.searchsorted(P[:,ax],[g[ax]-X[c,ax]-tol,g[ax]-X[c,ax]+tol])
        if hi>lo:
            for z in np.where((np.abs(P[lo:hi]+X[c]-g)<=tol).all(1))[0]+lo:
                if c not in(i[z],j[z]): out.append(tuple(sorted((c,int(i[z]),int(j[z])))))
    return sorted(set(out))
def luck(X,g,tol,most,n=60,seed=7,find=fits):
    """How often a gap that is not the real one, 3 to 35 percent away in each kind of money, also finds a set. This is the chance that a fit means nothing."""
    rnd=random.Random(seed); hit=0
    for _ in range(n):
        q=np.array([x+rnd.choice((-1,1))*max(abs(x)*rnd.uniform(.03,.35),tol*rnd.uniform(3,30)) if abs(x)>tol else x for x in g]); hit+=bool(find(X,q,tol,most))
    return hit/n
def fact(q,k): return dict(do='+' if q>0 else '-',kind=k[0],account=k[1],line=k[2],part=k[3],name=label(k)[:140],value=[round(float(z),1) for z in five(k)])
def speaks(s,k): return any(said(s).get(q,0) for q in (k,('line',*k[1:3],''),*[z for z in kids[k[1:3]] if z[0]=='project'])) or k in set(names(s))
def split(r,wide=False,most=3):
    """Way: the kinds of money apart. A row that misses only mandatory money is searched among mandatory parts."""
    if r['gap'] is None: return []
    g=r['gap']; tol=max(.16,.00025*float(np.abs(r['dod']).max())); U=pool(r,wide); 
    if not U or np.abs(g).max()<1.2: return []
    X=np.array([u[2] for u in U]); F=[z for z in fits(X,g,tol,most)]; 
    if not F: return []
    ok=[u[0]<0 or speaks(r['s'],u[1]) for u in U]; told=[z for z in F if all(ok[c] for c in z)]; F=told if told else F; n=len(F[0]); p=luck(X[[i for i,o in enumerate(ok) if o]] if told else X,g,tol,n)
    return [dict(units=[fact(*U[c][:2]) for c in z],chance=round(p,3),rivals=len(F)-1,named=bool(told),way='wide' if wide else 'split') for z in F[:3]]
near_=near                                                     # the patterns of each system, from multi.py
def near(X,g,tol,most=1):
    """One unit that is the open amount in at least one kind of money to the last digit, spoils none of the others and takes a real part of the gap away."""
    a=np.abs(g); big=a>max(8*tol,3); 
    if not big.any(): return []
    E=np.abs(X-g); hit=((E<=tol)&big).sum(1); same=(E<=np.maximum(a,tol)+tol).all(1); less=E.sum(1)<=.85*a.sum(); return [(int(i),) for i in np.where((hit>=1)&same&less)[0]]
def partly(r):
    """Way: one step. It closes a kind of money completely and leaves the rest open."""
    if r['gap'] is None: return []
    g=r['gap']; tol=max(.16,.00025*float(np.abs(r['dod']).max())); U=pool(r)
    if not U: return []
    X=np.array([u[2] for u in U]); F=near(X,g,tol)
    if not F: return []
    ok=[u[0]<0 or speaks(r['s'],u[1]) for u in U]; told=[z for z in F if ok[z[0]]]; F=told or F; p=luck(X[[i for i,o in enumerate(ok) if o]] if told else X,g,tol,1,find=near)
    F.sort(key=lambda z:float(np.abs(g-X[z[0]]).sum())); return [dict(units=[fact(*U[z[0]][:2])],chance=round(p,3),rivals=len(F)-1,named=bool(told),way='one step',left=[round(float(v),1) for v in g-X[z[0]]]) for z in F[:3]]
def alone(r,most=3):
    """Way: one group of the money alone. The regular money of three years can close to the last digit while the mandatory money stays open, and the other way round. Before, a large mandatory gap hid every small regular one.
    The local model showed the way on December 29, 2026: the outfitting of the Columbia class is the open regular money of two years."""
    if r['gap'] is None: return []
    out=[]
    for cols,what in(([0,1,3],'regular money of three years'),([1,3],'regular money of two years'),([0,1],'FY2025 and the regular money of FY2026'),([0,3],'FY2025 and the regular money of FY2027')):
        rest=[c for c in range(5) if c not in cols]; g=np.zeros(5); g[cols]=r['gap'][cols]
        if (np.abs(g[cols])<3).any() or not (np.abs(r['gap'][rest])>1.2).any(): continue      # every year of the group is really open, and something else is open too: otherwise the other ways have it
        U=[u for u in pool({**r,'gap':g}) if speaks(r['s'],u[1])]; tol=.36
        if len(cols)==3: U=[u for u in U if (np.abs(u[2][rest])<=.4).all()]
        else: U=[u for u in U if (np.abs(r['gap'][rest]-u[2][rest])<=np.abs(r['gap'][rest])+.4).all()]      # what it brings elsewhere makes nothing worse
        if not U: continue
        X=np.array([u[2] for u in U]); F=fits(X[:,cols],g[cols],tol,most if len(cols)==3 else 1)
        if not F: continue
        p=luck(X[:,cols],g[cols],tol,len(F[0]),n=200); left=r['gap']-X[list(F[0])].sum(0)
        if (np.abs(left)>np.abs(r['gap'])+1.2).any(): continue
        out+=[dict(units=[fact(*U[c][:2]) for c in z],chance=round(p,3),rivals=len(F)-1,named=True,way='one group alone',group=what,left=[round(float(v),1) for v in r['gap']-X[list(z)].sum(0)]) for z in F[:3]]; break
    return out
def _best(X,g,w):
    """The subset of at most 20 rows that leaves the least, with every kind of money. All subsets are looked at."""
    n=len(X); A=np.zeros((1,5)); M_=np.zeros(1,np.int64)
    for i in range(n): A=np.vstack([A,A+X[i]]); M_=np.concatenate([M_,M_|(1<<i)])
    e=(np.abs(g-A)*w).sum(1); cost=e+.05*np.array([bin(int(m)).count('1') for m in M_]) if n<=14 else e; i=int(cost.argmin()); return float(e[i]),int(M_[i]),g-A[i]
def printed(r):
    """Way: the lists in the running text of the exhibits give spares by aircraft. What was counted before without being printed for the system has to compete with them, and may go out again."""
    if r['gap'] is None or not near_name(r['s']): return []
    dep=r['dep'] or tuple({where(k)[1] for k in r['mine']}); U=[k for k in ALL if k[0]=='listed' and where(k)[0]==r['sec'] and where(k)[1] in dep and near_name(r['s']).search(k[3].split(' ',1)[1])]
    if not U: return []
    old=[k for k,q in r['mine'].items() if q>0 and k[0] not in('line','listed','mandatory')]; P=(U+old)[:20]; X=np.array([F5[k] if k in F5 else five(k) for k in P]); g=r['gap']+sum((five(k) for k in old),np.zeros(5)); w=np.array([.6,1,1,2.,1.]); e,m,left=_best(X,g,w); now=float((np.abs(r['gap'])*w).sum()); keep={P[i] for i in range(len(P)) if m>>i&1}
    al=X[:len(U)].sum(0); own=[k for k in old if k[0]=='spares' and near_name(r['s']).search(k[3].split(' ',1)[-1])]; g1=g-al-sum((five(k) for k in own),np.zeros(5)); lim=max(1.2,.004*abs(float(r['dod3'][2])))
    if abs(g1[3]+g1[4])<=lim and abs(g1[3]+g1[4])<=.2*abs(float(r['gap'][3]+r['gap'][4])) and float((np.abs(g1)*w).sum())<now:   # no choice at all: every list that names the aircraft. The newest year stands in the same book, so it has to agree. The two older years are requests
        return [dict(units=[fact(1,k) for k in U]+[fact(-1,k) for k in old if k not in own],chance=0.0,rivals=0,named=True,way='printed lists, all of them',left=[round(float(v),1) for v in g1])]
    add=[k for k in U if k in keep]; out=[k for k in old if k not in keep]
    if not add or e>.5*now: return []
    big=np.abs(g)>8; rnd=random.Random(5); hit=0                # luck: does a wrong gap of the same size leave as little?
    for _ in range(60):
        q=np.array([x*(1+rnd.choice((-1,1))*rnd.uniform(.04,.35)) if b else x for x,b in zip(g,big)]); hit+=_best(X,q,w)[0]<=e*1.05+.5
    return [dict(units=[fact(1,k) for k in add]+[fact(-1,k) for k in out],chance=round(hit/60,3),rivals=0,named=True,way='printed lists',left=[round(float(v),1) for v in left])]
def near_name(s): names(s); return near_[s]
SCN=('017-1611','017-1612')
def ship(r):
    """Way: the rule of the ships. DoD's figure for a class is its construction line, its outfitting, its post delivery and its cost to complete. Found on December 29, 2026, after the local model saw the outfitting of the Columbia class in the open amounts.
    Held against all ship pages of seven books: 86 of 172 figures equal with the rule, 30 with the construction line alone. What was learned beside it from other lines has to compete with the rule, and may go out."""
    if r['gap'] is None or r['sec']!='P' or not near_name(r['s']): return []
    if not any(k[0]=='line' and k[1] in SCN and q>0 for k,q in r['mine'].items()): return []
    part=lambda k:k[0]=='item' and k[1] in SCN and k[2] in('5110','5300'); U=[k for k in ALL if part(k) and any(near_name(r['s']).search(n) for n in NAME.get(k,()))]; new=[k for k in U if k not in r['mine']]
    if not new: return []
    old=[k for k,q in r['mine'].items() if q>0 and not(k[0]=='line' and k[1] in SCN) and not part(k)][:12]; g=r['gap']+sum((five(k) for k in old),np.zeros(5))-sum((five(k) for k in new),np.zeros(5)); w=np.array([.6,1,1,2.,1.])
    e,m,left=_best(np.array([five(k) for k in old]),g,w) if old else (float((np.abs(g)*w).sum()),0,g); now=float((np.abs(r['gap'])*w).sum()); keep=[k for i,k in enumerate(old) if m>>i&1]
    p=1.                                                       # by luck: each kind of money that was open and is closed now to the last digit
    for a,b in zip(r['gap'],left):
        if abs(a)>2 and abs(b)<=.35: p*=min(1.,2*(abs(b)+.05)*2**len(old)/abs(a))
    if e>.75*now and p>.01: return []                          # a large open amount of another kind of money must not hide what was closed
    return [dict(units=[fact(1,k) for k in new]+[fact(-1,k) for k in old if k not in keep],chance=round(float(p),4),rivals=0,named=True,way='rule of the ships',left=[round(float(v),1) for v in left])]
OLD=V.get(Y0-1,{}); OM={k:v for k,v in OLD.items() if k[0]=='mandatory'}
def dates(r):
    """Way: the same year, another date. DoD's page may hold a year as it stood in the book before: the last enacted figure instead of what was really used, the request instead of what Congress gave."""
    if r['gap'] is None: return []
    g=r['gap']; tol=max(.16,.00025*float(np.abs(r['dod']).max())); U=[]
    for k,q in r['mine'].items():
        o=OLD.get(k); v=five(k)
        if o is None or q<0 or k[0]=='mandatory': continue
        m=OM.get(('mandatory',*k[1:]),(0,0,0)) if k[0]=='line' else (0,0,0)
        a=np.array([q*(o[1]-v[0]),0,0,0,0]); b=np.array([0,q*(o[2]-m[2]-v[1]),0,0,0])
        if abs(a[0])>.3: U.append((k,'FY2025 as it stood in the FY2026 book',a,(round(o[1],1),round(v[0],1))))
        if abs(b[1])>.3: U.append((k,'FY2026 as requested in the FY2026 book',b,(round(o[2]-m[2],1),round(v[1],1))))
    if not U: return []
    X=np.array([u[2] for u in U]); F=fits(X,g,tol,3) or near(X,g,tol)
    if not F: return []
    p=luck(X,g,tol,len(F[0]),find=lambda X,g,t,m:fits(X,g,t,m) or near(X,g,t)); z=F[0]
    return [dict(units=[dict(kind=U[c][0][0],account=U[c][0][1],line=U[c][0][2],part=U[c][0][3],name=label(U[c][0])[:140],what=U[c][1],there=U[c][3][0],here=U[c][3][1]) for c in z],chance=round(p,3),rivals=len(F)-1,named=True,way='another date',left=[round(float(v),1) for v in g-X[list(z)].sum(0)])]
def itself(r):
    """Way: DoD's book against itself. The rows of a page, its printed totals and the summary list in front do not always agree. Then the row that agrees with the budget lines is right."""
    x=KEY[Y0][r['system']]; out=[]; L=x['list']; T=x['v']
    if r['gap'] is not None and np.abs(r['gap']).max()<=1.2 and r['open']: out.append(dict(what='rows and total of the page',text=f"The kinds of money on the page add up to {', '.join(f'{v:,.1f}' for v in r['dod'])}, the budget lines give the same. The total printed beside them differs by {', '.join(f'{v:,.1f}' for v in r['gap3'])}."))
    d=[round(a-b,1) for a,b in zip(L,T)]
    O=MM[r['system']]['after']                                 # it explains an open row only when the budget lines agree with one of the two
    if max(map(abs,d))>1.2 and max(abs(a-b) for a,b in zip(L,O))<=1.2: out.append(dict(what='list and page',text=f"DoD's book gives two figures. The list in front of the book has {', '.join(f'{v:,.1f}' for v in L)}, the page of the system {', '.join(f'{v:,.1f}' for v in T)}. The budget lines add up to the list."))
    return out
if __name__=='__main__':
    t0=time.time(); R=rows5(); O=[r for r in R if r['open']]; print(len(R),'rows',len(O),'open')
    for r in O if len(sys.argv)<2 else [r for r in O if r['system'] in sys.argv[1].split(',')]:
        z=printed(r); a=z or split(r) or split(r,True,2); b=partly(r); a=[x for x in a if x['chance']<=.05] or b or a; c=dates(r); i=itself(r); print(r['system'],r['name'],None if r['gap'] is None else [round(float(x),1) for x in r['gap']],'|',[(f['chance'],f['rivals'],f['named'],[(u['do'],u['line'],u['part'][:12],u['name'][:22],u['value']) for u in f['units']],f.get('left')) for f in a][:2],round(time.time()-t0)); [print('     DATE',f['chance'],f['left'],[(u['line'],u['part'][:10],u['name'][:30],u['what'][:6],u['there'],u['here']) for u in f['units']]) for f in c]; [print('     BOOK',z['text']) for z in i]
