"""Lists that stand in the running text of a budget exhibit: "CH-53K: $308.506" under "FY2027 SPARES FOR AOA REPAIRABLES (J9713): $1,595.170". They give by weapon what the tables give only in one sum.
A list counts when its lines add up to the amount printed over it. Found on December 29, 2026, after it had been written here that no book prints it. -> listed.json"""
import glob,json,os,re,sys
import pymupdf
from collections import defaultdict
W=os.path.expandvars('$WP_WORK/'); ROOT=os.path.expandvars('$KH_AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification/')
LINE=re.compile(r'^(.{2,90}?)\s*: ?\$ ?([\d,]*\.\d+|[\d,]+)$'); LI=re.compile(r'P-1 Line Item Number / Title:\s*\n?\s*(\w+) / ([^\n]+)'); AP=re.compile(r'\b(\d{4})[A-Z]? / \d+')
HEAD=re.compile(r'(?i)^FY ?(20\d\d)\s+(.{4,90}?)\s*\((?:J)?(\d{4})\)\s*(?:\(\$ ?M\))?\s*: ?\$ ?([\d,]*\.\d+|[\d,]+)$'); OWN=re.compile(r'(?i)^(.{2,70}?)\s*\((?:J)?(\d{4})\)\s*: ?\$ ?([\d,]*\.\d+|[\d,]+)$')
num=lambda x:float(x.replace(',',''))
def read(f,pb):
    """One book: sections with their total, and the lines under them."""
    out=[]; cur=None; D=pymupdf.open(f)
    for no,p in enumerate(D,1):
        t=p.get_text(); L=[re.sub(r'\s+',' ',x).strip() for x in t.split('\n')]
        if sum(bool(LINE.match(x)) for x in L)<3: continue
        m=LI.search(t); a=AP.search(t); key=(a[1] if a else '',m[1] if m else '')
        for x in L:
            h=HEAD.match(x); o=None if h else OWN.match(x)
            if h or o:
                g=h or o; cur=dict(pb=pb,fy=int(h[1]) if h else pb,account=key[0],line=key[1],code=g[3] if h else g[2],section=(g[2] if h else g[1]).strip(' :'),total=num(g[4] if h else g[3]),page=no,file=os.path.relpath(f,ROOT),rows=[]); out.append(cur); continue
            q=LINE.match(x)
            if q and cur and (cur['account'],cur['line'])==key: cur['rows'].append((q[1].strip(),num(q[2]),no))
            elif re.match(r'^-{6,}$|^FY ?20\d\d .*(?:BREAKDOWN|INITIAL|REPLEN)',x): cur=None
    return out
if __name__=='__main__':
    S=[]
    for pb in range(2018,2028):
        more=[ROOT+b['path'] for b in (json.load(open(W+'books.json')) if os.path.exists(W+'books.json') else []) if b['year']==pb]      # books that the improvement loop found in another folder
        for f in sorted({*glob.glob(ROOT+f'FY{pb}/0*/3*/*.pdf'),*more}):
            if re.search(r'(?i)Aircraft-Procurement-Navy.*(?:6|7)|APN.*(?:6|7)|Aircraft-Procurement-Navy-BA',f): S+=read(f,pb)
    R=[]
    for s in S:
        t=sum(v for _,v,_ in s['rows']); s['adds']=bool(s['rows']) and abs(t-s['total'])<=max(.02,.0005*s['total'])
        for n,v,no in s['rows']: R.append(dict(pb=s['pb'],fy=s['fy'],account='017-'+s['account'],line=s['line'],code=s['code'],section=s['section'],name=n,value=v,page=no,file=s['file'],adds=s['adds'],total=s['total']))
        if not s['rows']: R.append(dict(pb=s['pb'],fy=s['fy'],account='017-'+s['account'],line=s['line'],code=s['code'],section=s['section'],name=s['section'],value=s['total'],page=s['page'],file=s['file'],adds=True,total=s['total']))
    json.dump(R,open(W+'listed.json','w'),indent=0); by=defaultdict(lambda:[0,0,0.])
    for s in S:
        if s['rows']: b=by[s['pb']]; b[0]+=1; b[1]+=s['adds']; b[2]+=s['total']
    print({k:(v[0],v[1],round(v[2])) for k,v in by.items()},len(R)); [print('does not add up',s['pb'],s['code'],s['section'][:40],s['total'],round(sum(v for _,v,_ in s['rows']),3)) for s in S if s['rows'] and not s['adds']][:0]
