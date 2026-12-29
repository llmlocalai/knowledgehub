import sys,re,json,os,time; sys.path.insert(0,'.')
import warnings; warnings.filterwarnings('ignore')
import pymupdf, kh_line as KL
from pathlib import Path
S=KL.SARS; out={}; t0=time.time(); P=Path(os.path.expandvars('$WP_WORK/sar.json')); out=json.loads(P.read_text()) if P.exists() else {}
num=lambda s: float(s.replace(',','').replace('$','').replace('%','')) if re.fullmatch(r'\$?-?[\d,]*\.?\d+%?',s.strip()) else None
dirs=['PB_2027_MSARs','June_2025_MSARs','June_2024_MSARs','FY_2023_SARS','FY_2022_SARS','FY_2021_SARS','FY_2019_SARS','FY_2018_SARS','FY_2017_SARS','FY_2016_SARS']
for d in dirs:
    for f in KL.sar_files(d):
        k=str(f.relative_to(S)) if S in f.parents else d+'/'+f.name
        if k in out: continue
        if time.time()-t0>160: P.write_text(json.dumps(out)); print('more',len(out)); sys.exit()
        r={'dir':d,'track':[],'exp':[]}; on=0; at=None
        try:
            with pymupdf.open(f) as D:
                r['pages']=len(D)
                for i,p in enumerate(D):
                    t=p.get_text(); u=' '.join(t.split())
                    if 'Actual to Date' in t and 'Expenditures (TY' in t:
                        L=[x.strip() for x in t.splitlines() if x.strip()]
                        sub=''
                        for j,x in enumerate(L):
                            if 'Subprogram' in x: sub=x.replace('(U)','').strip()
                            if x.startswith('Appropriations (TY') or x.startswith('Expenditures (TY') or x=='Years Appropriated': r['exp'].append([i+1,sub,x[:16],L[j+1:j+4]])
                            if x=='Total' and j>3 and any('End Items' in y for y in L[:j]): r['exp'].append([i+1,sub,'Items',L[j+1:j+5]])
                    elif 'Expended and Appropriated' in t or 'Expended to Date' in t: r['exp'].append([i+1,'','old',u[:900]])
                    if 'Track to Budget' in u: on=6
                    if on:
                        on-=1
                        for ln in KL.printed(p).splitlines():
                            ln=' '.join(ln.split()); m=KL.LOA.match(ln)
                            if m: at=(KL.DEP[m[1].lower()],m[2],m[3] or '',(m[4] or '').upper()); continue
                            m=KL.ITEM.match(ln)
                            if not at or not m or not re.search(r'\d',m[1]) or re.search(r'UNCLASSIFIED|December 20|\bSAR\b',ln) or at[1]=='9999' or re.fullmatch(r'(.)\1{3,}',m[1]) or re.match(r'Appn\b',m[2]) or not re.search(r'[A-Za-z]{3}',m[2]): continue
                            r['track'].append([*at,m[1],m[2][:80],'(Shared)' in ln,'(Sunk)' in ln,i+1])
        except Exception as e: r['err']=str(e)[:100]
        out[k]=r
P.write_text(json.dumps(out)); print('all',len(out),round(time.time()-t0))
