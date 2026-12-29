"""The loop that closes a gap by itself. For each weapon system in DoD's own list: our sum against DoD's, three years at once.
A gap is a question: which lines are missing, which are too many? Every line, project and spares item has a fingerprint of three years.
The loop tries sets of up to five changes and keeps one only when all three years land on DoD's figure and chance cannot explain it
(sets tried x the chance that a random set lands there). What it keeps is written down with its proof. What it cannot close stays open, with the amount."""
import os,re,json,pickle,sqlite3,itertools,math
import numpy as np
from collections import defaultdict,Counter
W=os.path.expandvars('$WP_WORK/'); B=pickle.load(open(W+'b1.pkl','rb')); own,L=B['own'],B['L']; RC=pickle.load(open(W+'recon.pkl','rb')); K=json.load(open(W+'key.json')); LK=json.load(open(W+'link.json')); from seed import seeds
S={s['name']:s for s in seeds()}; J=sqlite3.connect('file:'+os.environ['KH_JBOOK']+'?mode=ro',uri=True); ACC={k[0][4:]:k[0] for k in L}
title={}; 
for (a,l,fy,t),x in sorted(L.items(),key=lambda z:z[0][2]): title[(a,l)]=x['title'] or title.get((a,l),'')
RD={'017-1319','021-2040','057-3600','057-3620','097-0400','097-0390'}; EX={}
g=lambda r,*f:sum(r.get(x) or 0 for x in f)/1e6; U={}; words=defaultdict(str)
for (a,l),r in RC.items():
    v=(g(r,'act25','rec25'),g(r,'en26','sp26'),g(r,'disc27'),g(r,'mand27')); EX[('line',a,l,'')]=(a[:3],'R' if a in RD else 'P')
    if any(v): U[('line',a,l,'')]=v
ids={i:(ACC.get(ap[:4]),l.strip(),t) for i,ap,l,t in J.execute("select id,appn,line,title from item where pb=2027")}
for i,p,w in J.execute("select item,project,words from words"):
    if i in ids: words[(*ids[i][:2],p)]+=' '+w
pr=defaultdict(lambda:[0,0,0,0]); nm={}
for i,n,t,fy,v in J.execute("select p.item,p.number,p.title,m.fy,m.value from project p join money m on m.item=p.item and m.project=p.number and m.measure='ProjectFunding' where m.fy between 2025 and 2027 and p.item in(select id from item where pb=2027)"):
    a,l,_=ids[i]; pr[('project',a,l,n)][fy-2025]+=v or 0; nm[('project',a,l,n)]=t
many=Counter(k[1:3] for k in pr)
for k,v in pr.items():
    if any(v) and many[k[1:3]]>1: U[k]=tuple(v)
sp=defaultdict(lambda:[0,0,0,0])
for i,kd,el,n,fy,v in J.execute("select item,kind,line,name,fy,value from spare where fy between 2025 and 2027 and item in(select id from item where pb=2027)"):
    a,l,_=ids[i]; sp[('spares',a,l,f'{el} {n}')][fy-2025]+=v or 0; nm[('spares',a,l,f'{el} {n}')]=n
for k,v in sp.items():
    if any(v): U[k]=tuple(v)
pt=defaultdict(lambda:[0,0,0,0])
for i,kd,n,fy,v in J.execute("select item,kind,name,fy,value from part where fy between 2025 and 2027 and item in(select id from item where pb=2027)"):
    a,l,_=ids[i]; pt[('item',a,l,n)][fy-2025]=v
for k,v in pt.items():
    if any(v): U[k]=tuple(v); nm[k]=k[3]
# the mandatory money of a mixed line is printed only in the P-1 and R-1 workbooks, never by weapon
MIX=re.compile(r'(?i)spares|repair parts|support equip|common|post production|industrial')
for (a,l),q in RC.items():
    v=(0,0,0,g(q,'mand27'))
    if v[3] and MIX.search(title.get((a,l),'')): U[('mandatory',a,l,'')]=v; nm[('mandatory',a,l,'')]='mandatory money'
name=lambda k: title.get(k[1:3],'') if k[0]=='line' else f"{title.get(k[1:3],'')}: {nm.get(k,'')}"
base0=defaultdict(set)
for k in U:
    if k[0]=='line' and own.get(k[1:3]): base0[own[k[1:3]][0]].add(k)
for s in LK['shares']:
    if s['fy'] in(2025,2026,2027):
        k=next((k for k in U if k[0]=='spares' and k[1]==s['a'] and k[2]==s['l'] and k[3].startswith(s['of']+' ')),None) if 'spares' in s['part'] else ('project',s['a'],s['l'],s['part'][8:])
        if k in U and ('line',*k[1:3],'') not in base0[s['program']]: base0[s['program']].add(k)
arr=lambda ks:np.array([U[k] for k in ks],float).reshape(-1,4); out=[]; where=lambda k:(k[1][:3],'R' if k[1] in RD else 'P')
def solve(x,part):
    """One table row of DoD's page (research or procurement of one service), or the three totals when the page has no table."""
    global tried
    base=set().union(*(base0[p] for p in x['ours'])); fits=lambda k:part is None or (where(k)[1]==part['sec'] and (where(k)[0] in part['dep'] if part['dep'] else where(k)[0] not in part['not']))
    base={k for k in base if fits(k)}; D=np.array(part['v'] if part else [x['fy25'],x['fy26'],x['fy27'],0.]); two=lambda V:V if part else np.column_stack([V[:,0],V[:,1],V[:,2]+V[:,3],0*V[:,3]])
    r=D-two(arr(base)).sum(0) if base else D.copy(); tol=np.maximum(.6,.0004*D)+.05*len(base)**.5; vec=lambda k:two(arr([k]))[0]; e=dict(changes=[],before=D-r,state='equal' if not (np.abs(r)>tol).any() else 'open')
    pats=[p for q in x['ours'] for p in (S.get(q,{}).get('text'),S.get(q,{}).get('title')) if p]+[re.escape(t) for t in re.split(r'[ /,]+',x['short']) if len(t)>3 and re.search(r'\d',t)]
    rx=re.compile('|'.join(f'(?:{p})' for p in pats),re.I) if pats else None
    said={}
    def about(k):                                             # does its own name, or what the book says of it, speak of the system?
        if k not in said:
            own_=len(rx.findall(nm.get(k,'') if k[0]!='line' else title.get(k[1:3],''))) if rx else 0; w=words.get((k[1],k[2],k[3] if k[0]=='project' else ''),'')[:4000] if k[0] in('line','project') else ''
            said[k]=(own_,len(rx.findall(w)) if rx and w else 0)
        return said[k]
    kin=lambda a,b:a!=b and a[1:3]==b[1:3] and ('line' in(a[0],b[0]) or a[0]==b[0]=='item' and (a[3].startswith(b[3]) or b[3].startswith(a[3])) or {a[0],b[0]}&{'mandatory'} and False or a[0]!=b[0] and {a[0],b[0]}=={'item','spares'})
    inside=lambda k,B:k in B or any(kin(k,b) for b in B)       # a line and a part of it, or a part and its own part, are never counted together
    e['steps']=0
    while (np.abs(r)>tol).any() and e['steps']<7:
        e['steps']+=1; now=(base|{c['k'] for c in e['changes'] if c['do']=='+'})-{c['k'] for c in e['changes'] if c['do']=='-'}; done={c['k'] for c in e['changes']}; C=[]
        for k in base-done: C.append(('-',k,0,0))
        for k in U:
            if k in done or not fits(k) or inside(k,now): continue
            o,w=about(k)
            if o or w or k[0]=='mandatory': C.append(('+',k,o,w))
        C=[c for c in C if np.abs(vec(c[1])).sum()>.3]; add=sorted((c for c in C if c[0]=='+'),key=lambda c:(-(c[2]>0),-c[3],-sum(U[c[1]])))[:36]; sub=sorted((c for c in C if c[0]=='-'),key=lambda c:-abs(np.array(U[c[1]])).sum())[:14]; P=add+sub
        if not P: break
        V=np.array([(1 if c[0]=='+' else -1)*vec(c[1]) for c in P]).reshape(-1,4); best=None; dims=[j for j in range(4) if part or j<3]
        for n in range(1,6):
            if len(P)<n or math.comb(len(P),n)>2.2e6: break
            I=np.fromiter(itertools.chain.from_iterable(itertools.combinations(range(len(P)),n)),int).reshape(-1,n); Z=V[I].sum(1); d=np.abs(Z-r); hit=np.where((d<=tol).all(1))[0]; tried+=len(I); sd=Z.std(0)+1
            wide=np.maximum(20*tol,.25*sd); chance=len(I)*float(np.prod([max(1/len(I),(np.abs(Z[:,j]-r[j])<=wide[j]).mean())*tol[j]/wide[j] for j in dims])); ok=[]
            for h in hit:
                c=[P[q] for q in I[h]]; ks=[x_[1] for x_ in c]
                if any(kin(p_[1],q_[1]) and not(p_[0]=='-' and p_[1][0]=='line' or q_[0]=='-' and q_[1][0]=='line') for p_,q_ in itertools.combinations(c,2)): continue
                if (np.abs(V[I[h]]).max(1)<=2*tol.max()).any(): continue                                             # a part too small to prove anything
                weak=sum(1 for x_ in c if x_[0]=='+' and not x_[2] and x_[1][0] not in('line','project','mandatory'))
                if not weak: ok.append((sum(1 for x_ in c if x_[0]=='+' and not x_[2]),d[h].sum(),h))
            if ok and chance<(.05 if n<=2 else .002): best=(I[min(ok)[2]],chance,len(ok)); break
        if best:
            for c in best[0]: e['changes'].append(dict(do=P[c][0],k=P[c][1],named=P[c][2],said=P[c][3],proof='three years equal',chance=float(f'{best[1]:.2g}')))
            r=r-V[best[0]].sum(0); e['state']='closed by the loop'; e['fits']=best[2]; break
        # one sure step: it carries the name itself, no year gets worse, and it takes away a real part of the gap
        q=[(np.abs(r-V[j]).sum(),j) for j,c in enumerate(P) if (np.abs(r-V[j])<=np.abs(r)+tol).all() and (c[2] if c[0]=='+' else True) and np.abs(r-V[j]).sum()<=(.88 if c[0]=='+' else .7)*np.abs(r).sum()]
        man=[(np.abs(r-V[j]).sum(),j) for j,c in enumerate(P) if c[1][0]=='mandatory' and c[0]=='+' and abs(r[3])>20 and abs(r[3]-V[j][3])<=max(1.5,.002*D[3])]
        q=man or q
        if not q: break
        j=min(q)[1]; e['changes'].append(dict(do=P[j][0],k=P[j][1],named=P[j][2],said=P[j][3],proof='the mandatory column is equal' if man else 'carries the name, all years nearer' if P[j][0]=='+' else 'all years nearer without it',chance=None)); r=r-V[j]
    for c in e['changes']: k=c.pop('k'); c.update(kind=k[0],account=k[1],line=k[2],part=k[3],name=name(k)[:140],value=[round(U[k][0],1),round(U[k][1],1),round(U[k][2]+U[k][3],1)],row=(f"{'research' if part['sec']=='R' else 'procurement'} {'/'.join(part['dep']) or 'other services'}" if part else ''))
    e['after']=D-r; return e
tried=0; f3=lambda v:np.array([v[0],v[1],v[2]+v[3]])
for x in K:
    if not x['ours']: continue
    P_=x.get('leaves') or [None]; both=defaultdict(set)
    for p in P_:
        if p: both[p['sec']]|=set(p['dep'])
    for p in P_:
        if p: p['not']=both[p['sec']] if any(q['dep'] for q in P_ if q and q['sec']==p['sec']) else set()
    # rows of a page that name the same service twice are one row
    M_={}
    for p in P_:
        if p:
            q=M_.setdefault((p['sec'],tuple(p['dep'])),dict(p,v=[0,0,0,0])); q['v']=[a+b for a,b in zip(q['v'],p['v'])]
    E_=[solve(x,p) for p in (list(M_.values()) or [None])]; dod=[x['fy25'],x['fy26'],x['fy27']]; allb=set().union(*(base0[p] for p in x['ours'])); rest=np.zeros(4)
    if M_:                                                    # our lines in a service or kind of money that DoD's page does not show at all
        for k in allb:
            w=where(k)
            if not any(w[1]==s_ and (w[0] in d or not d and w[0] not in both[s_]) for s_,d in M_): rest+=np.array(U[k])
    e=dict(short=x['short'],name=x['name'],page=x['page'],ours=x['ours'],dod=dod,before=[round(float(v),1) for v in f3(sum(q['before'] for q in E_)+rest)],after=[round(float(v),1) for v in f3(sum(q['after'] for q in E_))],changes=[c for q in E_ for c in q['changes']],rows=len(M_),rows_equal=sum(q['state']!='open' for q in E_) if M_ else None,summary=x.get('summary'),row_gap=[round(float(sum(np.abs(np.array((q_v:=(p['v'] if p else [*dod,0.])),float)-q[w]).sum() for p,q in zip(list(M_.values()) or [None],E_))),1) for w in('before','after')])
    e['state']='open' if any(q['state']=='open' for q in E_) else 'closed by the loop' if e['changes'] else 'equal'; e['outside']=[round(float(v),1) for v in f3(rest)]
    out.append(e)
json.dump(out,open(W+'fit.json','w'),indent=0,ensure_ascii=False); near=lambda e,f:abs(e[f][2]-e['dod'][2])<=.05*max(1,e['dod'][2])
print(Counter(e['state'] for e in out),'FY2027 within 5 percent: before',sum(near(e,'before') for e in out),'after',sum(near(e,'after') for e in out),'of',len(out),'| all years equal:',sum(e['state']!='open' for e in out),'| rows of DoD pages equal',sum(e['rows_equal'] or 0 for e in out),'of',sum(e['rows'] for e in out),'| sets tried',tried)
for e in out:
    if e['state']!='equal': print(e['state'][:6],e['short'],'gap',[round(d-b,1) for d,b in zip(e['dod'],e['before'])],'|',[(c['do'],c['kind'],c['line'],c['part'][:14],c['name'][:34],c['value']) for c in e['changes']] if e['changes'] else '','left',[round(d-b,1) for d,b in zip(e['dod'],e['after'])])
