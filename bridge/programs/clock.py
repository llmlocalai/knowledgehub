"""The clock of every source behind the money picture: the day the data speaks of, the last day it covers, when it was published, when it was read here, and when a newer one is due. -> clock.json
And the same year of money in three books (asked for, enacted, used): a number without its date is not a fact. -> moves.json"""
import glob,json,os,pickle,re,sqlite3,time
from datetime import date,datetime
import pymupdf
W=os.path.expandvars('$WP_WORK/'); AI=os.path.expandvars('$KH_AI_DATA/'); BANK=AI+'knowledge-bank/DOD-FM-Knowledge-Bank/'; RAW=BANK+'_raw/'; J=RAW+'11-Budget-Justification/'; NOW=date.today()
iso=lambda t:datetime.fromtimestamp(t).date().isoformat(); rel=lambda f:os.path.relpath(f,BANK)
def made(f):
    m=re.match(r'D:(\d{4})(\d\d)(\d\d)',(pymupdf.open(f).metadata or {}).get('creationDate') or ''); return '-'.join(m.groups()) if m else ''
def newest(p): return max(glob.glob(p,recursive=True),default='')
R=[]
def add(what,feeds,f,asof,until,published,due,note,n=1,ref=''):
    late=bool(due and due<NOW.isoformat()); age=(NOW-date.fromisoformat(until)).days if until else None
    R.append(dict(id=f'c{len(R)+1}',source=what,feeds=feeds,as_of=asof,until=until or None,published=published or None,read=iso(os.path.getmtime(f)) if f and os.path.exists(f) else None,due=due or None,state='A newer one should be out' if late else 'Newest one held' if f else 'Not held',age=age,note=note,files=n,paper=(ref or (os.path.basename(f) if f else '')).replace('_',' ')[:120]))
f=newest(J+'FY2027/01*/00*/*Program-Acquisition-Costs-by-Weapons-System.pdf'); p=made(f)
add("DoD weapon book, FY2027",'DoD\'s own figure for each system','' or f,'FY2025 used, FY2026 enacted, FY2027 asked for',p,p,'2027-05-01','Three years with three meanings. FY2025 is what was used, FY2026 what Congress gave (with the spend plan of P.L. 119-21), FY2027 a request.',len(glob.glob(J+'FY20*/01*/00*/*Program-Acquisition-Costs-by-Weapons-System.pdf')))
for x,n in(('p1','P-1, procurement lines'),('r1','R-1, research lines')):
    f=newest(J+f'FY2027/01*/01*/*-{x}-display.xlsx'); add(n+', FY2027','request, enacted and mandatory money of every line',f,'same three years as the weapon book',p,p,'2027-05-01','The only place that prints mandatory money and the spend plan of P.L. 119-21 by line.',len(glob.glob(J+f'FY20*/01*/01*/*-{x}-display.xlsx')))
F=[g for g in glob.glob(J+'FY2027/0[2-5]*/[34]*/*.pdf')]; p2=sorted(filter(None,(made(g) for g in F[:12]))); add('Justification books, FY2027','projects, items, spares, plans for FY2028 to FY2031',newest(AI+'data/reference/jbook.sqlite'),'FY2026 without the money of P.L. 119-21',p2[-1] if p2 else '',p2[0] if p2 else '','2027-05-01','Checked on 132 program elements: the FY2026 column is regular money only. Add the mandatory part from the P-1 or R-1 before comparing.',len(F),'Books of the Army, Navy, Air Force, Space Force and defense-wide agencies')
def rows(q,db):
    try: return sqlite3.connect('file:'+AI+'data/reference/'+db+'?mode=ro',uri=True).execute(q).fetchall()
    except sqlite3.Error: return []
A=sorted(glob.glob(AI+'data/usaspending/warehouse/accounts/file_b/**/*.parquet',recursive=True)); per=max((re.findall(r'(?:fiscal_year|fy)=(\d{4}).*?(?:period|submission_period)=(\d+)',a) or [('','')])[0] for a in A) if A else ('','')
fy,pd=(int(per[0]),int(per[1])) if per[0] else (2026,12); m=(pd+8)%12+1; y=fy-(m>=10); end=date(y+(m==12),m%12+1,1).toordinal()-1; end=date.fromordinal(end).isoformat()
add('Treasury reports, Files A and B','obligated and spent by account and budget activity',A[-1] if A else '',f'FY{fy}, period {pd}',end,'','2027-02-20','Reported each quarter, 45 days after its end. Obligated and spent of a program are worked out from it.',len(A),'USAspending account files')
C=sorted(glob.glob(AI+'data/usaspending/warehouse/contracts/vintage=*')); v=C[-1].split('=')[-1] if C else ''; back=date.fromordinal(date.fromisoformat(v).toordinal()-90).isoformat() if v else ''
add('Contract actions','contracts, offices, vendors',C[-1] if C else '',f'file of {v}',back,v,date.fromordinal(date.fromisoformat(v).toordinal()+31).isoformat() if v else '','DoD contracts appear 90 days late in the public file. The last 90 days are never complete.',len(C),'USAspending contract archive')
S=json.load(open(W+'cost.json')) if os.path.exists(W+'cost.json') else {}; D=sorted({e['asof'] for L in S.values() for e in L}) if isinstance(S,dict) else []
sar=newest(RAW+'**/*SAR*2026*.pdf') or newest(RAW+'**/*MSAR*.pdf')
add('Program reports (SAR, MSAR)','total cost, quantities, contract prices',sar,f"reports of {D[0]} to {D[-1]}" if D else '',(D[-1]+'-30') if D else '','2026-04-30','2027-05-15','Each program carries the date of its own report. Old reports are not mixed with new ones.',sum(len(L) for L in S.values()) if isinstance(S,dict) else 0)
g=BANK+'12-Oversight/GAO-Reports/gao-26-108457_2026-12-13.pdf'
if os.path.exists(g): add('GAO weapon systems assessment, July 2026','total cost of programs without a report to Congress',g,'program data of January 2026','2026-01-31','2026-07-02','2027-07-15','GAO prints cost in fiscal year 2025 dollars. That is not the same money as the then-year dollars of the program reports.')
for n,like,feeds,due,note in(('CBO reports','12-Oversight/CBO%','outside estimates','','Each has its own date and price base.'),('CRS reports on weapons','%08-CRS%','program history, issues for Congress','','The date is the one printed in the report, not the day of the download.')):
    q=rows(f"select max(day),count(*) from file where name like '{like}'",'outside.sqlite')
    if q and q[0][1]: add(n,feeds,AI+'data/reference/outside.sqlite','each report has its own date',q[0][0] or '',q[0][0] or '',due,note,q[0][1],n)
q=rows("select max(asof) from ex",'loa.sqlite'); F=[(d,g) for g in glob.glob(RAW+'11-Budget-Execution/DD-1416-Quarterly-Reports/*/*/**/*.*',recursive=True) for d in re.findall(r'/(20\d\d-\d\d-\d\d)/',g)]; f=max(F,default=('',''))[1]; d=max(F,default=('',''))[0]; d2=(date.fromisoformat(d).toordinal()+92+60) if d else 0; add('DD 1416 reports','money moved after the law',f,f'quarter that ended {d}' if d else '',d,'',date.fromordinal(d2).isoformat() if d2 else '','Shows transfers that the budget book does not show yet. A quarter comes out about two months after its end.',len(F),f'quarterly reports, {len({x[0] for x in F})} quarters')
missing=[]; BK={(b['want'],b['year']) for b in (json.load(open(W+'books.json')) if os.path.exists(W+'books.json') else [])}      # found by the loop in another folder
for y in range(2019,2028):
    for svc,pat in(('Navy aircraft, activities 6 and 7',r'(?i)NAVY.*Aircraft.*BA-?(?:5-|6)|APN.*6'),('Navy shipbuilding',r'(?i)Shipbuilding-and-Conversion')):
        if (svc,y) not in BK and not any(re.search(pat,os.path.basename(b)) for b in glob.glob(J+f'FY{y}/03*/3*/*.pdf')): missing.append(f'{svc}, FY{y}')
if missing: R.append(dict(id=f'c{len(R)+1}',source='Missing books',feeds='lists of spares by aircraft, ship entries',as_of='',until=None,published=None,read=None,due=None,state='Not held',age=None,note='; '.join(missing),files=0,paper=''))
json.dump(R,open(W+'clock.json','w'),ensure_ascii=False)
Z=pickle.load(open(W+'years.pkl','rb')); K=Z['KEY']; import importlib.util; M=[]
for e in json.load(open(W+'multi.json')):
    s=e['short']; at={y:K[y][s]['v'] for y in K if s in K[y]}
    for fy in(2024,2025,2026,2027):
        a,b,c=(at.get(fy) or [None]*3)[2],(at.get(fy+1) or [None]*3)[1],(at.get(fy+2) or [None]*3)[0]
        if any(x for x in(a,b,c)): M.append(dict(id=f'm{len(M)+1}',dod=s,year=f'FY{fy}',asked=a,enacted=b,used=c,moved=round(100*((c if c is not None else b)/a-1),1) if a and (c is not None or b is not None) else None))
json.dump(M,open(W+'moves.json','w')); print(len(R),'sources',len(M),'years of systems'); [print(r['source'],'|',r['as_of'],'| until',r['until'],'| out',r['published'],'| read',r['read'],'| due',r['due'],'|',r['state'],r['files']) for r in R]
