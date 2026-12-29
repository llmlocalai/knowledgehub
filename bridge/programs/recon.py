import openpyxl,os,pickle,glob,re
from collections import defaultdict
B=os.path.expandvars('$KH_AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification/FY2027/01_DoW-OSD-Summary/01_DoW-Budget-Exhibits-M1-O1-P1-R1-C1-RF1/')
AG={'A':'021','N':'017','F':'057','D':'097'}; X=defaultdict(lambda:defaultdict(float)); ME={}; print([f for f in os.listdir(B) if re.search('(?i)p-1|r-1',f)])
for f in sorted(os.listdir(B)):
    if not re.search(r'(?i)(p-1-p1|r-1-r1)-display',f): continue
    w=openpyxl.load_workbook(B+f,read_only=True); s=w[w.sheetnames[0]]; h=None
    for r in s.iter_rows(values_only=True):
        if h is None:
            if r and str(r[0]).strip()=='Account': h=[re.sub(r'\s+',' ',str(x or '')) for x in r]; print([x for x in h if '20' in x or 'TOA' in x or 'Line' in x or 'Program' in x])
            continue
        m=re.fullmatch(r'(\d{4})([A-Z])',str(r[0] or '').strip())
        if not m or m[2] not in AG: continue
        g=dict(zip(h,r)); 
        if str(g.get('Add/Non-Add') or '')=='Non-Add' or str(g.get('Include in TOA') or '')=='N': continue
        li=str(g.get('Budget Line Item') or g.get('Program Element/Budget Line Item (BLI)') or g.get('PE/BLI') or next((g[x] for x in h if 'Line Item' in x and 'Title' not in x or 'Program Element' in x and 'Title' not in x),'') or '').strip()
        ttl=next((g[x] for x in h if 'Title' in x and ('Line Item' in x or 'Program Element' in x)),''); ME[(f'{AG[m[2]]}-{m[1]}',li)]=dict(title=str(ttl or ''),ba=str(g.get('Budget Activity') or '').zfill(2)[-2:],bat=str(g.get('Budget Activity Title') or ''),at=str(g.get('Account Title') or ''),ex='R-1' if 'r-1-r1' in f.lower() else 'P-1',bsa=str(g.get('BSA') or ''))
        for k,rx in (('act25',r'FY 2025 Actuals( Amount)?$'),('rec25',r'FY 2025 Reconcil\w*( Amount)?$'),('en26',r'FY 2026 Discretionary Enacted( Amount)?$'),('sp26',r'FY 2026 PL 119-21 Spend Plan( Amount)?$'),('disc27',r'FY 2027 Discretionary Request( Amount)?$'),('mand27',r'FY 2027 Mandatory( Request)?( Amount)?$')):
            c=next((x for x in h if re.fullmatch(rx[:-1],x)),None)
            if c and g[c] not in(None,''): X[(f'{AG[m[2]]}-{m[1]}',li)][k]+=float(g[c])*1e3
X={k:dict(v) for k,v in X.items()}; pickle.dump(ME,open(os.path.expandvars('$WP_WORK/meta.pkl'),'wb')); pickle.dump(X,open(os.path.expandvars('$WP_WORK/recon.pkl'),'wb'))
S=defaultdict(lambda:defaultdict(float))
for (a,l),v in X.items():
    for k,z in v.items(): S[a][k]+=z
for a,v in sorted(S.items()): print(a,{k:round(z/1e6) for k,z in v.items()})
import duckdb
d=duckdb.connect(os.path.expandvars('$WP_WORK/w.duckdb'),read_only=True)
for r in d.execute("select fa,b,e,round(sum(appn)/1e6),round((sum(obl)-sum(deob)-sum(spend))/1e6),round(sum(unob) filter(fy=2026)/1e6) from fa0 where b=2025 group by 1,2,3 having sum(appn)>5e8 and (fa like '017-1%' or fa like '021-20%' or fa like '057-3%' or fa like '097-0%') order by 1,3").fetchall(): print(r)
