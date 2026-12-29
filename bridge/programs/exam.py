"""The exam for the loop: what it learned on the FY2027 book, tested on DoD books of other years that it never used.
Three ways are compared: titles only (how it was done at first), titles with printed codes, and with what the loop found."""
import os,re,json,pickle,sqlite3,glob,pymupdf
from collections import defaultdict,Counter
W=os.path.expandvars('$WP_WORK/'); J=sqlite3.connect('file:'+os.environ['KH_JBOOK']+'?mode=ro',uri=True); B=pickle.load(open(W+'b1.pkl','rb')); own=B['own']; FIT={e['short']:e for e in json.load(open(W+'fit.json'))}; SH=json.load(open(W+'link.json'))['shares']; ACC={k[0][4:]:k[0] for k in B['L']}
N=r'-|\(?[\d,]+\.\d\)?'
def key(y):
    f=glob.glob(os.path.expandvars(f'$KH_AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification/FY{y}/01*/00*/*Program-Acquisition-Costs-by-Weapons-System.pdf')); out={}
    D=pymupdf.open(f[0])
    for i in range(1,24):
        L=[re.sub(r'\s+',' ',x).strip() for x in D[i].get_text().split('\n')]; L=[x for x in L if x]
        if sum(bool(re.fullmatch(r'\d+ ?- ?\d+',x)) for x in L)<3: continue
        buf=[]; j=0
        while j<len(L):
            if j+3<len(L) and all(re.fullmatch(N,x) for x in L[j:j+3]) and re.fullmatch(r'\d+ ?- ?\d+',L[j+3]) and buf:
                out[buf[0]]=[0 if x=='-' else float(x.replace(',','')) for x in L[j:j+3]]; buf=[]; j+=4; continue
            buf=[] if re.search(r'Introduction|Overview|^FY 20|in Millions|^Page$|Summary$|^i+$|^i?[vx]+$|^\d+ ?- ?\d+$| – ',L[j]) else buf+[L[j]]; j+=1
    return out
def book(y):
    ids={i:(ACC.get(a[:4]),l.strip()) for i,a,l in J.execute("select id,appn,line from item where pb=?",(y,))}; q=f"item in(select id from item where pb={y}) and fy between {y-2} and {y}"; V=defaultdict(lambda:[0,0,0]); seen=set()
    for i,m,fy,v in J.execute(f"select item,measure,fy,value from money where project='' and measure in('TotalObligationAuthority','ProgramElementFunding') and {q}"): V[('line',*ids[i],'')][fy-y+2]=v or 0
    for i,p,fy,v in J.execute(f"select item,project,fy,value from money where project<>'' and {q}"): V[('project',*ids[i],p)][fy-y+2]=v or 0
    for i,n,fy,v in J.execute(f"select item,name,fy,value from part where {q}"): V[('item',*ids[i],n)][fy-y+2]=v or 0
    for i,l,n,fy,v in J.execute(f"select item,line,name,fy,sum(value) from spare where {q} group by 1,2,3,4"): V[('spares',*ids[i],f'{l} {n}')][fy-y+2]+=v or 0
    return V
base=defaultdict(set); titles=defaultdict(set)
for k,o in own.items():
    base[o[0]].add(('line',*k,''))
    if o[1].split(',')[0] in('title','paper and title','paper'): titles[o[0]].add(('line',*k,''))
res={}
for y in(2020,2021,2022,2023,2024,2025,2026,2027):
    try: KY=key(y)
    except Exception as e: print(y,e); continue
    V=book(y); R={w:[0,0,0.0,0.0] for w in('titles only','with codes','with the loop')}; det=[]
    for s,d in KY.items():
        e=FIT.get(s)
        if not e or sum(d)<=0: continue
        a=set().union(*(titles[p] for p in e['ours'])); b=set().union(*(base[p] for p in e['ours'])); sp={k for k in V if k[0]=='spares' and any(('line',k[1],k[3].split(' ')[0],'') in b for _ in(0,))}; b2=b|{k for k in sp if ('line',*k[1:3],'') not in b}
        c=set(b2)
        for ch in e['changes']:
            k=(ch['kind'],ch['account'],ch['line'],ch['part']); (c.add if ch['do']=='+' else c.discard)(k)
        row=[s]
        for w,z in(('titles only',a),('with codes',b2),('with the loop',c)):
            v=[sum(V[k][i] for k in z if k in V) for i in range(3)]; r=R[w]; row.append(round(v[2],1))
            for i in range(3):
                if d[i]>5: r[0]+=1; r[1]+=abs(v[i]-d[i])<=.05*d[i]; r[2]+=abs(v[i]-d[i]); r[3]+=d[i]
        det.append((*row,d[2]))
    res[y]={w:dict(figures=r[0],within5=r[1],share=round(r[1]/r[0],3) if r[0] else None,dollars_off=round(r[2]/r[3],3) if r[3] else None) for w,r in R.items()}; res[y]['systems']=len(det); print(y,len(KY),'systems in the book,',len(det),'compared',res[y])
json.dump(res,open(W+'exam.json','w'),indent=1)
