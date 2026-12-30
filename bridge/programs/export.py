import json,os,re,pickle
from collections import defaultdict
H=os.path.expandvars('$WP_WORK/'); D=json.load(open(H+'programs.json')); OUT=os.path.expandvars('$WP_OUT/'); os.makedirs(OUT,exist_ok=True)
spent={}
exec(open(H+'spent.py').read().split("E.sort()")[0]); spent={x[1]:x[0] for x in E}
z=lambda p,y,f:(p['y'].get(y,{}).get(f) or 0); R1=lambda v:None if v is None else round(v,1)
USED=set(); P=[];Y=[];L=[];C=[];K=[];Q=[];E2=[]; rank={'High':3,'Medium':2,'Low':1,'None':0}
for i,p in enumerate(sorted(D['programs'],key=lambda p:-(p['sum']['fund']+z(p,'2027','req')+z(p,'2027','mand')))):
    pid=re.sub(r'[^a-z0-9]+','-',p['n'].lower()).strip('-')[:40]; pid=pid if pid not in USED else f'{pid}-{i}'; USED.add(pid); c=[x for x in p['cost'] if x['tot']]
    tot=sum(x['tot'] for x in c) if c else None; sp=sum(x['spent'] for x in c) if c and all(x['spent'] for x in c) else None; old=min(x['asof'] for x in c) if c else None; new=max(x['asof'] for x in c) if c else None
    if c: p['conf']['cost']='High' if old=='2026-04' and not any(x['odd'] for x in c) else 'Medium' if old>='2023' else 'Low'
    if c and p['n'] in PART:
        if p['conf']['cost']=='High': p['conf']['cost']='Medium'
        p['why']['cost']+=f" It covers only {PART[p['n']]}, not the whole program."
    if not c: p['conf']['cost']='None'; p['why']['cost']='No SAR or MSAR in the library gives a total.'
    r27,m27=z(p,'2027','req'),z(p,'2027','mand'); e26=z(p,'2026','en'); bk=p['x'].get('plan') or {}; plan=sum(bk.values()) if bk and any(bk.values()) else sum(p['fydp'].values()) if p['fydp'] else None; e=p.get('fit') or {}; X=p['x']; os_=X.get('os') or {}; pv=[sum(q['value'][i] for q in p['parts']) for i in range(3)]
    st=[]
    if r27+m27<=0: st.append('No FY2027 request')
    elif e26<=0 and p['sum']['fund']<=0: st.append('New start in the FY2027 request')
    elif r27+m27>1.1*max(1,e26): st.append('FY2027 request grows')
    elif r27+m27<.9*e26: st.append('FY2027 request falls')
    else: st.append('FY2027 request steady')
    ob26=100*z(p,'2026','ob')/z(p,'2026','fund') if z(p,'2026','fund')>0 else None
    P.append(dict(pid=pid,program=p['n'],service=p['svc'],kind=p['grp'],accounts=', '.join(sorted({f"{x['a1']}-{x['a3']}" for x in p['loa']})),lines=len(p['loa']),
        req26=R1(z(p,'2026','req')),en26=R1(e26),fund26=R1(z(p,'2026','fund')),ob26=R1(z(p,'2026','ob')),recon=R1(z(p,'RA','fund')),req27=R1(r27),mand27=R1(m27),all27=R1(r27+m27),plan=R1(plan),
        fund=p['sum']['fund'],ob=p['sum']['ob'],lo=p['sum']['lo'],hi=p['sum']['hi'],out=p['sum']['ou'],end27=p['run']['e27'],
        total=R1(tot),spent=R1(sp),reports=len(c),report=(new if old==new else f'{old} to {new}') if c else None,delivered=c[0]['dl'] if len(c)==1 else None,required=c[0]['req'] if len(c)==1 else None,growth=c[0]['gr'] if len(c)==1 else None,
        contracts=p['con']['s21'],contracts_all=p['con']['all'],codes=', '.join(p['con']['codes']),test=spent.get(p['n'][:30]),
        c_scope=p['conf']['loa'],c_money=p['conf']['fund'],c_obl=p['conf']['ob'],c_cost=p['conf']['cost'],c_con=p['conf']['con'],w_scope=p['why']['loa'],w_money=p['why']['fund'],w_obl=p['why']['ob'],w_cost=p['why']['cost'],w_con=p['why']['con'],
        sure=sum(rank[p['conf'][k]] for k in('loa','fund','ob')),status=st[0],part=PART.get(p['n']) if c else None,auto=p['auto'],dod=e.get('short'),dod_name=e.get('name'),row_gap0=(e.get('row_gap') or [None]*2)[0],row_gap=(e.get('row_gap') or [None]*2)[1],dod_page=e.get('page'),dod25=(e.get('dod') or [None]*3)[0],dod26=(e.get('dod') or [None]*3)[1],dod27=(e.get('dod') or [None]*3)[2],sum25=(e.get('after') or [None]*3)[0],sum26=(e.get('after') or [None]*3)[1],sum27=(e.get('after') or [None]*3)[2],was27=(e.get('before') or [None]*3)[2],with_n=len(e.get('ours') or []) or None,parts25=R1(pv[0]),parts26=R1(pv[1]),parts27=R1(pv[2]),operate=os_.get('total'),operate_at=os_.get('asof'),operate_ref='; '.join(os_.get('papers') or []) or None,build=R1(sum(m['value'] for m in X.get('construction') or [])) if X.get('construction') else None,book_prior=X.get('book_prior'),book_total=X.get('book_total'),book_floor=R1(max(X.get('book_floor') or 0,(X.get('book_prior') or 0)+sum((X.get('plan') or {}).values())+(z(p,'2025','en') or z(p,'2025','fund'))+(z(p,'RA','en') or z(p,'RA','fund'))+e26+r27+m27)) or None,book_lines='{} of {}'.format(*X['book_lines']) if X.get('book_lines') else None,floor=X.get('floor'),office=(X.get('funding_office') or [[None]])[0][0],elements=0,also='; '.join(f"{x['a']} {x['l']} {x['t']}" for x in p['shared']) or None))
    for y in('2021','2022','2023','2024','2025','RA','2026','2027'):
        if y in p['y']:
            q=p['y'][y]; Y.append(dict(pid=pid,year='FY2025, P.L. 119-21' if y=='RA' else 'FY'+y,sort={'RA':2025.5}.get(y) or int(y),request=R1(q.get('req')),mandatory=R1(q.get('mand')),authorized=R1(q.get('ndaa')),enacted=R1(q.get('en')),now=R1(q.get('fund')),obligated=R1(q.get('ob')),lo=R1(q.get('lo')),hi=R1(q.get('hi')),spent=R1(q.get('ou')),contracts=p['con']['by'].get(y)))
            if y=='2027': Y[-1].update(dict.fromkeys(('authorized','enacted','now','obligated','lo','hi','spent')))      # no FY2027 law yet: empty, not zero
            else: Y[-1]['mandatory']=None
    for y,v in (bk if bk and any(bk.values()) else p['fydp']).items(): Y.append(dict(pid=pid,year='FY'+y,sort=int(y),plan=R1(v)))
    for x in p['loa']: L.append(dict(pid=pid,program=p['n'],**{k:x[k] for k in('a1','a3','a4','a27','a28','b2','b3','b4')},title=x['t'],account=x['at'],activity=x['ba'],exhibit=x['ex'],navy=', '.join(x['fund']) or None,symbols=', '.join(re.sub(r'-000$','',t) for t in x['tas']),proof={'paper and title':'SAR and title','title':'Title','paper':'SAR'}.get(x['grade'],'')+('' ),ref=x['ref'] or None,f2126=x['f26'],now26=x['en26'],req27=x['rq27'],mand27=x['md27'],level=x['lv']))
    for x in p['cost']:
        if x['tot'] or x['spent']: C.append(dict(pid=pid,report=x['sub'],date=x['asof'],total=x['tot'],appropriated=x['app2'] if x['odd'] else x['app'],odd=x['odd'],spent=x['spent'],required=x['req'],delivered=x['dl'],years_done=x['yrs'][0],years_all=x['yrs'][1],growth=x['gr'],paper=x['paper'],page=x['page']))
    for x in p['con']['top']: K.append(dict(pid=pid,contract=x['p'],under=x['par'] or None,company=x['who'],since21=x['u21'],all=x['usd'],found=x['how']))
for i,p in enumerate(sorted(D['programs'],key=lambda p:-(p['sum']['fund']+z(p,'2027','req')+z(p,'2027','mand')))):
    pid=P[i]['pid']; X=p['x']; seen={x['pid'] for x in E2}
    for q in p['parts']: Q.append(dict(pid=pid,kind={'item':'item in a mixed line','project':'project in a program element','spares':'spares by weapon','line':'whole line','mandatory':'mandatory part of a mixed line','listed':'spares printed by aircraft'}[q['kind']],account=q['account'],line=q['line'],part=q['part'][:60] or None,name=q['name'],y25=q['value'][0],y26=q['value'][1],y27=q['value'][2],sure=q['sure'],how=q['how'],proof=q['proof'],counts='yes'))
    for q in p['outside']: Q.append(dict(pid=pid,kind='not in DoD\'s count',account=q['account'],line=q['line'],part=q['part'][:60] or None,name=q['name'],y25=q['value'][0],y26=q['value'][1],y27=q['value'][2],sure='High' if q.get('sure')=='High' else 'Medium',how=q['proof'].split(': ',1)[-1],proof=q['proof'],counts='no'))
    for m in X.get('construction') or []: Q.append(dict(pid=pid,kind='construction',account=m['account'],line=m['project'],part=m['place'],name=m['title'],y25=m['value'] if m['fy']==2025 else 0,y26=m['value'] if m['fy']==2026 else 0,y27=m['value'] if m['fy']==2027 else 0,sure='High',how='the project title names it',proof='C-1, FY2027',counts='no'))
    n0=len(E2)
    for el,nm,src in(('funding_office','Funding office (DoDAAC, unit)','awards'),('contracting_office','Contracting office (DoDAAC)','awards'),('vendor','Vendor (UEI)','awards'),('object_class','Object class','awards'),('funding_accounts','Accounts that fund its awards','awards'),('product','Product or service code','awards')):
        for v in (X.get(el) or [])[:5]: 
            c=str(v[0]); t=v[1] if len(v)>2 else ''
            if el=='object_class' and ': ' in c: c,t=c.split(': ',1)
            E2.append(dict(pid=pid,element=nm,code=c,title=str(t or '')[:60],value=v[-1]))
    P[i]['elements']=(8 if p['loa'] else 0)+(1 if any(x['fund'] for x in p['loa']) else 0)+len({x['element'] for x in E2[n0:]})+(2 if p['con']['top'] else 0)
# contracts and unit cost as the program's own report prints them
DL=json.load(open(H+'deals.json')); FM=pickle.load(open(H+'b1.pkl','rb'))['files']; PID={x['program']:x for x in P}; DG=[];UG=[]; k0=lambda x:(x['contract'],re.sub(r'\W','',(x['title'] or ''))[:14].lower())
old={k0(x):x for x in DL['deals'] if x['at']=='2023-12'}; have=set(); newest={}
for x in DL['deals']+DL['units']:
    n=FM.get(x['paper']); b=re.sub(r'[^A-Za-z0-9]','',x['paper'].split('/')[-1])[:7]
    if n: newest[n,b]=max(newest.get((n,b),''),x['at'])
def who_pays(t):
    t=(t or '').lower()
    return 'Contractor above the ceiling' if 'fixed-price incentive' in t or 'fixed price incentive' in t else 'Contractor' if 'firm-fixed' in t or 'firm fixed' in t else 'Government' if 'cost' in t else 'Differs by line item' if 'multiple' in t or 'order dep' in t else None
for x in DL['deals']:
    n=FM.get(x['paper']); q=PID.get(n)
    if not q or x['at']<'2025' or 'target' not in x or not (x['target'] or x['eac_pm']): continue
    o=old.get(k0(x)) or {}; c=x['ceiling'] if (x['ceiling'] or 0)>=(x['target'] or 0)>0 else None; e=x['eac_pm']
    DG.append(dict(pid=q['pid'],contract=x['contract'],title=x['title'],company=re.sub(r'^\w+ - ','',x['contractor'] or '') or None,type=x['type'],pays=who_pays(x['type']),target=x['target'],ceiling=c,est=e,left=R1(c-e) if c and e else None,cv=x['cv'],sv=x['sv'],done=x['done'],asof=x['evm'],cv23=o.get('cv'),sv23=o.get('sv'),est23=o.get('eac_pm'),qty=x.get('q'),delivered=x.get('delivered'),why=(x['why_cost'] or '')[:420] or None,page=x['page'],paper=x['paper'].split('/')[-1]))
for x in DL['units']:
    q=PID.get(FM.get(x['paper']))
    if not q or x['at']<'2025': continue
    lim=(25,15) if x['base']=='current' else (50,30); UG.append(dict(pid=q['pid'],report=x['paper'].split('/')[-1],part=x['part'] or None,base=x['base'],date=x['date'],measure=x['measure'],was=x['was'],now=x['now'],pct=x['pct'],law='critical' if x['pct']>=lim[0] else 'significant' if x['pct']>=lim[1] else 'inside'))
for q in P:
    g=[x for x in DG if x['pid']==q['pid']]; u=[x for x in UG if x['pid']==q['pid']]
    if g: q['deals']=len(g); q['cv']=R1(sum(x['cv'] for x in g if x['cv'] is not None)) if any(x['cv'] is not None for x in g) else None; q['over']=R1(sum(-x['left'] for x in g if x['left'] is not None and x['left']<0 and x['pays']=='Contractor above the ceiling')) or None
    for b,k in(('current','unit'),('original','unit0')):
        v=[x['pct'] for x in u if x['base']==b]
        if v: q[k]=max(v)
for g in D['rest']:
    for x in g['top']:
        L.append(dict(pid='rest',program=g['n']+', '+g['svc'],a1=x['a'][:3],a3=x['a'][4:],a4='000',b2=x['b'],b4=x['l'],title=x['t'],symbols=', '.join(x['tas']),f2126=x['f'],req27=x['q'],mand27=x['m'],proof=''))
T=[]
cls={'Named programs':[p for p in D['programs'] if not p['auto']],'Classified, not split':[g for g in D['rest'] if g['n'].startswith('Classified')],'All other lines':[g for g in D['rest'] if not g['n'].startswith('Classified')]+[p for p in D['programs'] if p['auto']]}
for n,G in cls.items():
    for y in('2021','2022','2023','2024','2025','RA','2026','2027'):
        q=defaultdict(float)
        for g in G:
            for f,v in g['y'].get(y,{}).items(): q[f]+=v or 0
        T.append(dict(part=n,year='FY2025, P.L. 119-21' if y=='RA' else 'FY'+y,sort={'RA':2025.5}.get(y) or int(y),request=R1(q['req']),mandatory=R1(q['mand']),enacted=R1(q['en']),now=R1(q['fund']),obligated=R1(q['ob']),lo=R1(q['lo']),hi=R1(q['hi']),spent=R1(q['ou'])))
WP=[p for p in P if not p['auto']]; F=sum(p['fund'] for p in WP); S=[]
for k,n in(('c_scope','Accounts fit the program'),('c_money','Money in the account year'),('c_obl','Obligated'),('c_cost','Total cost'),('c_con','Contracts')):
    for g in('High','Medium','Low','None'): S.append(dict(item=n,grade=g,programs=sum(p[k]==g for p in WP),share=round(sum(p['fund'] for p in WP if p[k]==g)/F,4)))
b=pickle.load(open(H+'b2.pkl','rb')); q=[v/b['FA'][k][0] for k,v in b['tot'].items() if k in b['FA'] and b['FA'][k][0]>5e8]
t=[abs(x[0]) for x in E]; t.sort()
TS=dict(account_years=len(q),within2=sum(abs(x-1)<=.02 for x in q),within5=sum(abs(x-1)<=.05 for x in q),spent_programs=len(t),spent_median=round(t[len(t)//2],3),spent10=sum(x<=.1 for x in t),spent25=sum(x<=.25 for x in t),programs=len(WP),own_line=len(P)-len(WP),lines=len(L),named_lines=sum(x['pid']!='rest' for x in L),contracts=0)
for q in P: q.setdefault('est_whole',0) if not q['auto'] else None
J_=lambda n:json.load(open(H+n)) if os.path.exists(H+n) else []
EST=J_('estimates.json'); XPL=J_('explained.json'); FND=J_('found.json'); PI_={p['pid']:p for p in P}; near5=lambda a,b:abs(a-b)<=.05*max(1,b)
for e in EST:                                                  # what other official papers say of the total, where no program report gives it. It never replaces a program report
    q=PI_.get(e['pid'])
    if q and q.get('total') is None and q.get('book_total') is None: q.update(est_total=e.get('amount'),est_by=e['by'],est_at=e['as_of'],est_ref=f"{e['doc']}, page {e['page']}",est_scope=e.get('scope'),est_money=e.get('money') or None,est_whole=1 if e.get('whole') else 0,est_none=e.get('none'),c_cost=e['sure'] if e.get('amount') else 'None',w_cost=(f"No program report. {e['by']}, {e['as_of']}: {e['scope']}" if e.get('amount') else f"No public total. {e['by']}, {e['as_of']}: {e['none']}")[:600])
for e in json.load(open(H+'multi.json')):                      # DoD's book sometimes gives two figures for one system. Which one do the budget lines meet?
    l=e.get('summary') or e['dod']
    for q in P:
        if q.get('dod')==e['short']: q.update(list27=l[2],meets='page' if near5(e['after'][2],e['dod'][2]) else 'list' if near5(e['after'][2],l[2]) else None)
BK=json.load(open(H+'book.json')); SH_={p['dod']:p['pid'] for p in P if p.get('dod')}; BK=[dict(pid=SH_.get(b['system']),**b) for b in BK]
for o in(L,C,K,Q,E2,DG,UG,BK):
    for i,x in enumerate(o): x['id']=f'r{i+1}'
EX=json.load(open(H+'exam2.json')); FI=json.load(open(H+'multi.json')); LK=json.load(open(H+'link.json')); nr=lambda e,f:abs(e[f][2]-e['dod'][2])<=.05*max(1,e['dod'][2])
TS.update(dod_systems=len(FI),dod_before=sum(nr(e,'before') for e in FI),dod_after=sum(nr(e,'after') for e in FI),dod_equal=sum(e['state']!='open' for e in FI),closed=sum(e['state'].startswith('closed') for e in FI),rows_dod=sum(e['rows'] for e in FI),rows_equal=sum(e['rows_equal'] or 0 for e in FI),book_figures=sum(e['figures'][0] for e in FI),book_right=sum(e['figures'][1] for e in FI),**{f'exam{y}_{a}':EX[str(y)][w] for y in range(2020,2028) for a,w in(('old','titles and codes'),('one','one book'),('new','all other books'),('strict','older books only')) if not(y==2027 and a=='one')},**{f'figures{y}':EX[str(y)]['figures'] for y in range(2020,2028)},code_right=LK['right'][0],code_all=LK['right'][1])
KN={(x['system'],x['row']) for x in XPL}; TS.update(dod_right=sum(near5(e['after'][2],e['dod'][2]) or near5(e['after'][2],(e.get('summary') or e['dod'])[2]) for e in FI),rows_explained=sum((e['short'],o['row']) in KN for e in FI for o in e['open']),found=len(FND),estimates=sum(bool(e.get('amount')) for e in EST),no_total=sum(bool(e.get('none')) for e in EST))
TS['contracts']=len(pickle.load(open(H+'con.pkl','rb'))['X']); TS['odd']=sum(x['odd'] for x in C)
code=lambda *f:[dict(label=n,value=open(H+n).read(),type='code',lang='python') for n in f]
META=dict(programs=code('build2.py','final.py','export.py')+[dict(label='Input',value='FY2027 P-1 and R-1 exhibits, DD 1416 reports, USAspending Files A and B (FY2021 to FY2026, period 12), SAR and MSAR files, USAspending contract actions FY2007 to FY2026')],years=code('exec2.py','recon.py'),lines=code('build1.py','seed.py'),costs=code('sar.py','cost.py'),contracts=code('con.py','con2.py'),totals=[],sure=[],tests=code('spent.py','multi.py'),parts=code('link.py','fit.py','years.py','multi.py','apply.py'),book=code('multi.py'),elements=code('extra.py'))
META.setdefault('clock',code('clock.py')); META.setdefault('moves',code('clock.py')); META.setdefault('deals',code('deals.py')); META.setdefault('units',code('deals.py'))
for n,o in(('programs',P),('years',Y),('lines',L),('costs',C),('contracts',K),('totals',T),('sure',S),('tests',[TS]),('parts',Q),('elements',E2),('deals',DG),('units',UG),('book',BK),('clock',J_('clock.json')),('moves',J_('moves.json'))):
    if n in('programs','years','parts','elements','deals','units'): o=[{k:v for k,v in x.items() if v is not None and not(x.get('auto') and (k[:2]=='w_' or k in('accounts_all',)))  and not(n=='years' and v==0 and k not in('request','now'))} for x in o]
    json.dump(dict(rows=o,meta=META[n]),open(OUT+n+'.json','w'),separators=(',',':'),ensure_ascii=False); print(n,len(o),os.path.getsize(OUT+n+'.json'))
print(TS); print(S); print([x for x in T if x['year'] in('FY2026','FY2027')])
print(sorted(((p['end27'],p['program']) for p in P if p['end27']),reverse=True)[:10]); print(sum(x['odd'] for x in C),[p['program'] for p in P if p['status']=='No FY2027 request'])
