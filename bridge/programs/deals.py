"""Contracts as the program reports print them (MSAR): price, ceiling, price at completion, share done, cost and schedule variance, reasons, and the deliveries. -> deals.json"""
import json, os, re, subprocess, sys; from pathlib import Path; from collections import defaultdict; sys.path.insert(0, ".")
import kh_line as KL
import shutil
PT=shutil.which('pdftotext') or next((y for y in('/opt/homebrew/bin/pdftotext','/usr/local/bin/pdftotext') if os.path.exists(y)),None)      # without it the second reader works: on 2026-12-29 both agreed on all but 17 of 3,570 values
W=os.path.expandvars('$WP_WORK/'); C=Path(W)/'sar-text'; C.mkdir(exist_ok=True); num=lambda s:None if s in('-','') else float(s.replace(',','').replace('$',''))
WHEN={'PB_2027_MSARs':'2026-04','June_2025_MSARs':'2025-06','June_2024_MSARs':'2024-06','FY_2023_SARS':'2023-12'}; out=[]; seen=defaultdict(int); fault=[]; units=[]; kind=dt=None
def lab(t,l,stop=r'\s{3,}|\n'):
    m=re.search(re.escape(l)+r'\s+(\S.*?)(?:'+stop+')',t); return ' '.join(m[1].split()) if m else None
for d,at in WHEN.items():
    for f in KL.sar_files(d):
        x=C/(d+'__'+f.stem.replace('/','_')+'.txt')
        if not x.exists(): subprocess.run([PT,'-layout',str(f),str(x)] if PT else [sys.executable,'-m','pymupdf','gettext','-mode','layout','-output',str(x),str(f)],check=False,capture_output=True)
        if not x.exists(): fault.append(f.name); continue
        T=x.read_text(errors='replace').replace('\ufb01','fi').replace('\ufb02','fl').replace('\ufb00','ff').replace('\ufb03','ffi'); page=lambda i:T.count('\f',0,i)+1; clean=lambda s:re.sub(r'\n[^\n]*UNCLASSIFIED[^\n]*(?:\n[^\n]*){0,2}?UNCLASSIFIED[^\n]*\n','\n',s)
        # unit cost against the current and the original baseline: the law counts 15 and 25 percent over the current one, 30 and 50 over the original one (10 U.S.C. 4371)
        part=''
        for ln in T.splitlines():
            z=ln.strip(); m=re.match(r'\(U\) (.{2,60}?) Subprogram$',z); part=m[1] if m else part; m=re.match(r'\(U\) Current Estimate Compared with (Current|Original) Baseline',z)
            if m: kind=m[1].lower(); dt=None; continue
            m=re.match(r'(\d\d/\d\d/\d{4})\s+(PB 20\d\d|\S+)',z)
            if m and dt is None: dt=m[1]
            m=re.match(r'(PAUC|APUC)\s+([\d,.]+)\s+([\d,.]+)\s+(-?[\d.]+)%',z)
            if m and kind: units.append(dict(paper=d+'/'+f.name,at=at,part=part,base=kind,date=dt,measure=m[1],was=num(m[2]),now=num(m[3]),pct=float(m[4])))
        kind=None
        S=[m.start() for m in re.finditer(r'\(U\) Contract and Effort Identification, Price, Quantity and Performance',T)]
        for i,j in zip(S,S[1:]+[len(T)]):
            b=clean(T[i:j]); 
            for k in re.split(r'(?=\n *Effort Number:)',b)[1:] or [b]:
                head=b[:b.find('Effort Number:')] if 'Effort Number:' in b else b
                m=re.search(r'Target / Ceiling[^\n]*\n(?:[^\n]*\n)?\s*((?:-?\$?[\d,.]+|-)(?:\s+(?:-?\$?[\d,.]+|-)){5,8})\s*\n',k); v=[num(z) for z in m[1].split()] if m else []
                t=re.search(r'\n\s*Type:\s+(.*?)Award Date',k,re.S); tt=' '.join(t[1].split()) if t else ''; t2=re.search(r'\n\s*Type:[^\n]*\n\s+([A-Z][\w() -]{2,40}?)\s*(?:\n|\s{3})',k)
                if t2 and 'Date' not in t2[1] and tt.count('(')!=tt.count(')'): tt+=' '+t2[1].strip()
                n=re.search(r'Contract Number:\s+(N\S+|[A-Z0-9][A-Z0-9-]{9,})',head); ti=re.search(r'Contract Title:\s+(.*?)\s{3,}(?:Strategy:[^\n]*)?\n((?:\s{20,}\S[^\n]*\n)*)',head); title=' '.join((re.sub(r'\s*Strategy:.*','',ti[1])+' '+' '.join(re.split(r'\s{4,}',q.strip())[0] for q in ti[2].splitlines()[:3] if len(q)-len(q.lstrip())<45)).split()) if ti else lab(head,'Contract Title:')
                pay=lambda l:(lambda q:num(q[1]) if q else None)(re.search(re.escape(l)+r' \(TY\$M\):\s+([+-]?\$?[\d,.]*\d)',k)); why=lambda l:(lambda q:' '.join(q[1].split())[:900] if q else None)(re.search(r'Factors Contributing to '+l+r' Variance[^\n]*\n(.*?)(?=\n\s*Factors Contributing|\n\s*\(U\)|\Z)',k,re.S))
                done=re.search(r'Work Completed \(%\):\s+([\d.]+)',k); r=dict(paper=d+'/'+f.name,at=at,page=page(i),contract=n[1].replace('-','').split('/')[0] if n else None,order=lab(head,'Order Number:'),title=title,contractor=lab(head,'CAGE:'),effort=lab(k,'Effort Number:'),type=tt or None,award=lab(k,'Award Date:'),
                    cv=pay('Cost Variance'),sv=pay('Schedule Variance'),done=float(done[1]) if done else None,evm=lab(k,'IPMDAR Effective Date:'),why_cost=why('Cost'),why_time=why('Schedule'),raw=len(v))
                if len(v)>=6: r.update(target0=v[0],ceiling0=v[1] or None,target=v[2],ceiling=v[3] or None,eac_contractor=v[4],eac_pm=v[5]); r.update(zip(('q0','q','delivered'),v[6:9]))
                out.append(r); seen[d]+=1
json.dump(dict(deals=out,units=units),open(W+'deals.json','w'),indent=0,ensure_ascii=False); print({d:(n,sum(1 for r in out if r['paper'].startswith(d) and 'target' in r),sum(1 for r in out if r['paper'].startswith(d) and r['cv'] is not None)) for d,n in seen.items()},'no text',fault,'unit costs',len(units),len({u['paper'] for u in units}))
