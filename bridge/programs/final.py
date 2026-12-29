import sys,os,re,json,pickle; sys.path.insert(0,os.path.expandvars('$WP_WORK')); from seed import seeds
from collections import defaultdict,Counter
H=os.path.expandvars('$WP_WORK/'); b=pickle.load(open(H+'b2.pkl','rb')); B1=pickle.load(open(H+'b1.pkl','rb')); own=B1['own']; shared=B1['shared']; C=json.load(open(H+'cost.json')); CN=pickle.load(open(H+'con.pkl','rb')); FA=b['FA']; S=seeds(); RC=pickle.load(open(H+'recon.pkl','rb'))
M=lambda v: None if v is None else round(v/1e6,1)
rows=b['rows']; YR=[2021,2022,2023,2024,2025,'RA',2026,2027]
def agg(sel):
    Y={}
    for r in sel:
        z=Y.setdefault(str(r['y']),defaultdict(float)); 
        for f in('req','ndaa','fund','ob','lo','hi','ou','mand'): z[f]+=r.get(f) or 0
        z['en']+=(r['en'] if r['en'] is not None else (r['x']['actual'] or 0) if r['y']==2024 else 0) or 0
        bk=r['x']['actual'] if r['x']['actual'] is not None else r['x']['enacted']; nt=r['x']['net']
        if r['y'] not in('RA',2027) and bk is not None and nt is not None: z['both']+=max(abs(bk),abs(nt)); z['apart']+=min(abs(nt-bk),abs(nt-bk-(RC.get((r['a'],r['l']),{}).get('rec25',0)+RC.get((r['a'],r['l']),{}).get('sp26',0)))) if r['y']==2025 else abs(nt-bk)
    return {y:{f:M(v) for f,v in z.items()} for y,z in Y.items()}
def loa(sel):
    G=defaultdict(list)
    for r in sel: G[(r['a'],r['l'])].append(r)
    out=[]
    for (a,l),R in G.items():
        x=max((r for r in R if r['y']!='RA'),key=lambda r:r['y'],default=R[0])['x']; o=own.get((a,l))
        R=[r for r in R if r['y']!='RA']+[r for r in R if r['y']=='RA']; t=[r['tas'] for r in R if r['tas']]
        f=sum(r['fund'] for r in R); q=next((r for r in R if r['y']==2026),{}); q7=[r for r in R if r['y']==2027]
        out.append(dict(a1=x['a1'],a3=x['a3'],a4=x['a4'] or '000',a27=str(x['a27'] or ''),a28=str(x['a28'] or 'X'),b2=sorted(x['b2'])[0],b3=','.join(sorted(y for y in x['b3'] if y)),b4=l.split('/')[0],t=x['title'],at=x['acct_title'],ba=x['ba_title'],ex=x['ex'],fund=sorted(x['fund'])[:2],tas=sorted(set(t),reverse=True)[:9],grade=o[1] if o else '',ref=(o[3].replace('::',', ') if o else ''),f26=M(f),en26=M(q.get('fund')),rq27=M(sum((r['req'] or 0) for r in q7)),md27=M(sum(r.get('mand') or 0 for r in q7)),lv='account' if any(r.get('level')=='account' for r in R) else 'activity'))
    return sorted(out,key=lambda x:-((x['f26'] or 0)+(x['rq27'] or 0)+(x['md27'] or 0)))
TOP=defaultdict(list)
for (n,p,par),x in CN['X'].items(): TOP[n].append((x['usd'],x['usd21'],p,par,x['who'],x['how']))
END={}                                                       # last year a TAS takes new obligations
XT=json.load(open(H+'extra.json')); PT=json.load(open(H+'parts.json')); FIT={}
for e in json.load(open(H+'multi.json')):
    for p in e['ours']: FIT[p]=e
out=[]
for s in S:
    n=s['name']; sel=[r for r in rows if own.get((r['a'],r['l']),[None])[0]==n]
    if not sel and n not in C: continue
    Y=agg(sel); L=loa(sel); F=sum(z['fund'] or 0 for z in Y.values()); g=lambda f:round(sum(z.get(f) or 0 for z in Y.values()),1)
    # papers
    P=[]; fy=defaultdict(float); chkM=defaultdict(float)
    for e in sorted(C.get(n,[]),key=lambda e:e['asof'],reverse=True):
        sp=e['spent']; parts=e.get('parts') or []; tot=sum(v['total'] for v in sp.values() if v.get('total')) or sum(q['ty'] or 0 for q in parts)/1e6
        if n.startswith('Missile Defense System') and e['sub']=='BMDS' or e['sub'] in('ARMYPIM',): continue
        if e['sub']=='CVN78' and e['asof']=='2022-12': tot=61524.6; sp={'':sp.get('',{})}      # page 20 of that report: the reader takes only its second table
        big=max((v for v in sp.values() if v.get('total')),key=lambda v:v['total'],default={})
        ap=[v.get('appn') for v in sp.values() if v.get('appn')]; st=[v.get('spent') for v in sp.values() if v.get('spent')]
        gr=[(q['by'],q['obj'] or q['ms']) for q in parts if q.get('by') and (q.get('obj') or q.get('ms'))]
        pr=e.get('funding, prior years'); en=sum(x for f,stg,a,x in e.get('fund',[]) if stg=='enacted')
        # the paper calls all of the total appropriated, although years are left
        odd=bool(ap and tot and sum(ap)>=.995*tot and big.get('years') and big.get('yrs') and big['yrs']<big['years']-1)
        P.append(dict(sub=e['sub'],asof=e['asof'],tot=round(tot,1) or None,app=round(sum(ap),1) if ap else None,app2=M((pr or 0)+en) if odd and pr else None,odd=odd,spent=round(sum(st),1) if st else None,req=big.get('req'),dl=big.get('deliv'),yrs=[big.get('yrs'),big.get('years')],gr=round(100*(sum(x for x,_ in gr)/sum(y for _,y in gr)-1),1) if gr else None,by=(parts[0]['dol'] if parts else ''),paper=e['paper'].split('/')[-1].replace('_2026-12-19',''),page=e.get('exp_page')))
        if e['asof']=='2026-04':
            for f,stg,a,x in e.get('fund',[]):
                if f>=2028: fy[f]+=x
                if a in('Procurement','RDT&E') and f in(2026,2027): chkM[f]+=x
    our={2026:(Y.get('2026',{}).get('en') or 0)+(Y.get('RA',{}).get('en') or 0),2027:(Y.get('2027',{}).get('req') or 0)+(Y.get('2027',{}).get('mand') or 0)}
    if n.startswith('Columbia') : our[2026]=(Y['2026']['en'] or 0)+(Y.get('RA',{}).get('en') or 0)
    rat={y:(round(our[y]/(chkM[y]/1e6),2) if chkM.get(y) and chkM[y]>5e6 else None) for y in(2026,2027)}
    # contracts
    c=CN['Y'].get(n,{}); al=sum(sum(v.values()) for v in c.values()); s21=sum(sum(v.values()) for f,v in c.items() if f>=2021); hows=Counter()
    for f,v in c.items():
        if f>=2021:
            for (t,h),u in v.items(): hows[h]+=u
    pr=sum(u for f,v in c.items() if f>=2021 for (t,h),u in v.items() if t in('P,R&D',)); byf={str(f):M(sum(v.values())) for f,v in c.items() if f>=2017}
    tp=[dict(p=p,par=par,who=(w or '')[:44],usd=M(u),u21=M(u2),how=h.split(',')[0]) for u,u2,p,par,w,h in sorted(TOP.get(n,[]),reverse=True)[:6] if u>1e6]
    # confidence
    conf={}; why={}
    named=sum(x['f26'] or 0 for x in L if 'paper' in x['grade'])/F if F else 0
    rs=[r for r in rat.values() if r]
    e=FIT.get(n)
    if not L: conf['loa'],why['loa']='None','No budget line carries its name. Its money stands inside other lines.'
    elif s.get('auto'): conf['loa'],why['loa']='High','The program is this budget line itself. No name was guessed.'
    elif e:                                                   # DoD's own list of weapon systems is the judge: three years
        big3=[(y,d,a) for y,d,a in zip((2025,2026,2027),e['dod'],e['after']) if d>5]; off=[abs(a-d)/d for _,d,a in big3]; gp=e['dod'][2]-e['after'][2]
        conf['loa']='High' if off and max(off)<=.05 else 'Medium' if off and (off[-1]<=.05 or max(off)<=.15) else 'Low'
        why['loa']=f"DoD's own weapon book (FY2027, page {e['page']}) gives {e['short']} "+', '.join(f"${d:,.0f} million for FY{y}" for y,d,a in big3)+'. Our lines and parts give '+', '.join(f"${a:,.0f}" for y,d,a in big3)+'.'+(f" Open: ${gp:,.0f} million in FY2027." if abs(gp)>max(5,.01*e['dod'][2]) else '')+(f" This counts {len(e['ours'])} programs together." if len(e['ours'])>1 else '')
    elif rs:
        w=max(abs(r-1) for r in rs); m=min(abs(r-1) for r in rs); t=' and '.join(f"FY{y} {r:.2f}" for y,r in rat.items() if r)
        conf['loa']='High' if w<=.1 else 'Medium' if w<=.3 or m<=.05 else 'Low'; why['loa']=f"Our lines divided by the program's own report (MSAR, April 2026): {t}."+(' The lines hold more than the program.' if sum(rs)/len(rs)>1.1 else ' A part of its money stands on lines without its name.' if sum(rs)/len(rs)<.9 else '')
    elif named>=.6: conf['loa'],why['loa']='High' if named>.9 else 'Medium',f"{named:.0%} of the money stands on lines that a SAR names under Track to Budget. No newer report to check the size."
    else: conf['loa'],why['loa']='Medium','The line titles name the program. No SAR or MSAR checks it.'
    bo,ap_=g('both'),g('apart'); q=ap_/bo if bo else None; cov=bo/F if F else 0
    conf['fund']='None' if not F else 'Medium' if q is None or cov<.4 else 'High' if q<=.03 else 'Medium' if q<=.12 else 'Low'; why['fund']='No money in FY2021 to FY2026.' if not F else ('Only the budget book gives the amount.' if q is None or cov<.4 else f"The budget book and the DD 1416 reports are {q:.1%} apart.")
    xt=XT.get(n,{}); fl=min(xt.get('floor') or 0,g('hi')); low=max(g('lo'),fl); est=min(max(g('ob'),low),max(g('hi'),low)); wd=(g('hi')-low)/F if F else None
    conf['ob']='None' if not F else 'High' if wd<=.15 else 'Medium' if wd<=.4 else 'Low'; why['ob']='' if not F else f"Between ${low:,.0f} and ${g('hi'):,.0f} million. The number is the rate of its budget activity on the Treasury reports."+(f" Contracts paid only from its own accounts prove at least ${fl:,.0f} million." if fl>g('lo')+1 else '')
    p0=P[0] if P else None
    conf['cost']='None' if not p0 or not p0['tot'] else 'High' if p0['asof']=='2026-04' and not p0['odd'] else 'Medium' if p0['asof']>='2023' else 'Low'; why['cost']='No SAR or MSAR in the library.' if not p0 else f"{'MSAR' if p0['asof']>='2023' else 'SAR'} of {p0['asof']}."+(' It prints all money as appropriated although years are left, so that field is not used.' if p0['odd'] else '')
    tx=hows.get('text',0)/s21 if s21 else 0
    big=s21/1e6>1.25*max(1,g('ob'))
    conf['con']='None' if s21<1e6 else 'Low' if big else 'High' if tx<.15 else 'Medium' if tx<.7 else 'Low'; why['con']='No contract names it.' if s21<1e6 else f"{max(0,1-tx):.0%} of the dollars carry the program code of the award file, the rest is found by name."+(' More than its own budget lines hold, so sustainment, foreign sales or other programs are in it.' if big else ' A floor: contracts without code or name are missing.')
    # what runs out
    def left(a28):
        t=0
        for r in sel:
            if r['y'] in(2027,): continue
            e=2029 if r['y']=='RA' else r['x']['a28']
            if e and int(e)==a28: t+=r['fund']-r['ob']
        return M(t)
    out.append(dict(n=n,svc=s['svc'],grp=s['grp'],loa=L,y=Y,sum=dict(fund=g('fund'),ob=round(est,1),lo=round(low,1),hi=g('hi'),ou=round(min(g('ou'),est),1)),x=xt,auto=bool(s.get('auto')),fit=e,parts=[p for p in PT['parts'] if p['program']==n],outside=[p for p in PT['out'] if p['program']==n],cost=P,fydp={str(k):M(v) for k,v in sorted(fy.items())},rat=rat,con=dict(all=M(al),s21=M(s21),pr=M(pr),by=byf,top=tp,codes=s['codes']),conf=conf,why=why,run=dict(e26=left(2026),e27=left(2027)),shared=[dict(a=a,l=l,t=t) for a,l,t in shared.get(n,[])][:6]))
# the rest, so that the picture adds up
rest=defaultdict(list)
SV={'017':'Navy and Marine Corps','021':'Army','057':'Air Force and Space Force','097':'Defense-wide'}
for r in rows:
    if (r['a'],r['l']) in own: continue
    cl='Classified programs, not split in public papers' if r['l'].startswith('9999999999') or 'classified' in (r['x']['title'] or '').lower() else ('Other research lines' if r['x']['ex']=='R-1' else 'Other procurement lines')
    rest[(cl,SV[r['a'][:3]])].append(r)
R=[]
for (cl,sv),sel in sorted(rest.items()):
    L=loa(sel); Y=agg(sel); R.append(dict(n=cl,svc=sv,y=Y,k=len(L),top=[dict(a=x['a1']+'-'+x['a3'],b=x['b2'],l=x['b4'],t=x['t'],f=x['f26'],q=x['rq27'],m=x['md27'],tas=x['tas'][:1]) for x in L[:400]]))
T=agg(rows); 
doc=dict(asof='2026-12-29',programs=out,rest=R,total=T)
json.dump(doc,open(H+'programs.json','w'),separators=(',',':'),default=str); print(len(out),os.path.getsize(H+'programs.json')/1e6)
print({k:Counter(p['conf'][k] for p in out) for k in('loa','fund','ob','cost','con')})
print({y:T[y] for y in('2024','2025','RA','2026','2027')})
pr=defaultdict(float)
for p in out:
    for y,z in p['y'].items():
        for f in('fund','req','mand','ob','ou'): pr[(y,f)]+=z[f] or 0
print({str(k):round(v) for k,v in pr.items() if k[0] in('2026','2027','RA')})
for p in out:
    if p['n'][:4] in('F-35','Ford','Virg','Colu','Sent','B-21','MV-7'): print(p['n'],p['sum'],p['conf'],p['rat'],[(c['sub'],c['asof'],c['tot'],c['app'],c['app2'],c['spent'],c['req'],c['dl'],c['gr']) for c in p['cost']],p['fydp'],p['con']['all'],p['con']['s21'],p['run'],len(p['loa']))
