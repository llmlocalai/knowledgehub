"""GAO's yearly weapon assessment prints the cost of each program only as a picture. This step reads the pictures and checks each number in another way. -> gao.json, data/reference/gao-assessment.json
Checks: a second reading of the picture, the sum of the parts, and the text of the page: software cost divided by its share of the total has to give the total.
A picture that says that no estimate exists, or that the service did not release it, is kept too: it is the proof that no public figure exists."""
import glob,json,os,re,shutil,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
import pymupdf
W=os.path.expandvars('$WP_WORK/'); AI=os.path.expandvars('$KH_AI_DATA/'); BANK=AI+'knowledge-bank/DOD-FM-Knowledge-Bank/'; KEEP=AI+'data/reference/gao-assessment.json'; N=lambda s:float(s.replace(',',''))
def eyes():
    """One picture, looked at three times: two sizes and once with dark and light exchanged, because white numbers stand on dark bars. Gives (from top, from left, word), 0 to 1."""
    def picture(p,box,k):
        x=p.get_pixmap(clip=box,dpi=(300,200,300)[k]); x.invert_irect() if k==2 else None; return x
    if shutil.which('tesseract'):
        def r(p,box,k):
            f=f"{W}gao-{os.getpid()}-{p.number}-{k}"; x=picture(p,box,k); x.save(f+'.png'); subprocess.run(['tesseract',f+'.png',f,'--psm',('6','11','11')[k],'tsv'],capture_output=True,env={**os.environ,'OMP_THREAD_LIMIT':'1'}); L=[l.split('\t') for l in open(f+'.tsv').read().splitlines()[1:]] if os.path.exists(f+'.tsv') else []
            for e in('.png','.tsv'):
                if os.path.exists(f+e): os.remove(f+e)
            return [((int(l[7])+int(l[9])/2)/x.height,int(l[6])/x.width,l[11]) for l in L if len(l)>11 and l[11].strip()]
        return r
    sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import kh_ocr
    def r(p,box,k):
        out=[]
        for l,t,rt,b,w in kh_ocr.read_boxes(picture(p,box,k).tobytes('png')):
            n=max(1,len(w)); at=0
            for q in w.split(): i=w.index(q,at); at=i+len(q); out.append(((t+b)/2,l+(rt-l)*i/n,q))
        return out
    return r
def judge(seen,page):
    """The total from what the readings saw, with what proves it."""
    soft=[(N(a)/float(b)*100,N(a),float(b),l) for a,b,l in re.findall(r'\$\s?([\d,.]+\d)\s*\|\s*([\d.]+)%\s*(?:\((T\d|MTA|[A-Z][\w ]{2,20})[^)]*\))?',page) if float(b)>0]
    x=dict(soft=[[round(r[0]),r[1],r[2],r[3]] for r in soft]); T=[' '.join(w for _,_,w in sorted(z,key=lambda z:(round(z[0]*14),z[1]))) for z in seen]; a=' '.join(T); has=lambda p:bool(re.search(p,a,re.I))
    if has(r'not approved for public release'): x['none']='The service did not release the estimate to the public.'; return x,T
    if has(r'program has not developed (?:a )?formal cost') and not has(r'Current\W+(?:\S+\W+){0,6}\$'): x['none']='The program has no formal cost estimate.'; return x,T
    if has(r'costs? and schedule are under review'): x['none']='The program is under review after a cost breach and gives no current estimate.'; return x,T
    if has(r'N/A\s+(?:\S+\s+)?Procurement') and has(r'N/A\s+(?:\S+\s+)?Development'): x['none']='The program gave no cost.'; return x,T
    AMT=r'\$(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)'; two=lambda v:sum(any(abs(N(re.fullmatch(AMT,w)[1])-v)<=.6 for _,_,w in z if re.fullmatch(AMT,w)) for z in seen)
    def over(word):                                           # in a ring the amount stands right above its word
        for z in seen:
            for y,l,w in z:
                if w.lower().startswith(word) and l<.5:
                    c=[(y-q,N(re.fullmatch(AMT,v)[1])) for q,k,v in z if re.fullmatch(AMT,v) and 0<y-q<.25 and abs(k-l)<.16]
                    if c: return min(c)[1]
    p,d=(over('procurement'),over('development')) if has(r'Program Cost|Cost Program') else (None,None)
    if p is not None and d is not None: x.update(total=round(p+d,1),how='development and procurement',parts=[d,p]); ok=[*(['two readings'] if two(p)>1 and two(d)>1 else [])]
    else:
        W_=[z for s in seen for z in s]; cur=[z for z in W_ if re.match(r'(?i)current',z[2]) and z[1]<.3]; stop=min([z[1] for z in W_ if z[0]<.25 and z[1]>.3 and re.match(r'(?i)[|!\'‘i{]?(unit|quantities|tranche|initial|rapid|mta)$',z[2])],default=.6)
        if not cur: x.update(dict(total=round(soft[0][0],0),how='software cost divided by its share, the picture was not read in full',parts=[],checks=[]) if len(soft)==1 else {}); return x,T
        y=sorted(z[0] for z in cur)[len(cur)//2]; V=[]
        for q,l,w in sorted(W_,key=lambda z:z[1]):
            g=re.fullmatch(r'\D{0,2}\$(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\D?',w)
            if g and -.06<q-y<.09 and l<stop-.01 and not any(abs(l-c)<.03 and abs(v-N(g[1]))<.6 for v,c in V): V.append((N(g[1]),l))
        v=[z for z,_ in V]; ok=[]
        if not v: x.update(dict(total=round(soft[0][0],0),how='software cost divided by its share, the picture was not read in full',parts=[],checks=[]) if len(soft)==1 else {}); return x,T
        if has(r'Tranche 1 cost|Rapid Fielding Program|Initial Prototype Effort cost|Rapid Fielding Effort'): x.update(total=round(sum(v),1),how='sum of the efforts',parts=v)
        elif len(v)>2 and abs(v[0]+v[1]-v[2])<=1.6: x.update(total=v[2],how='development and procurement',parts=v[:2]); ok.append('the parts add up to the printed total')
        else: x.update(total=max(v),how='total',parts=v)
        if min(two(z) for z in v)>1: ok.append('two readings')
    near=[r for r in soft if any(abs(z/r[0]-1)<=max(.004,.0075/r[2]) for z in (x['total'],*x['parts']))]; whole=[r for r in soft if abs(x['total']/r[0]-1)<=max(.004,.0075/r[2])]
    if whole or near and x['how']=='sum of the efforts': ok.insert(0,'software cost divided by its share gives the same')
    elif soft and x['how']=='total' and len(soft)==1: x.update(total=round(soft[0][0],0),how='software cost divided by its share, the picture was not read in full'); ok=[]      # one number of three was read: the text of the page is the better witness
    elif x['how']=='total': ok=[]                             # one number alone may be a part
    x['checks']=ok; return x,T
EYE={('gao-26-108457',131):dict(total=815.0,how='total',parts=[815.0],checks=['read by eye: 815 in the bar and beside it, 2 percent more than the 801 of 2025'])}      # what no reader could see and a person or Claude read in the picture
def read(f):
    D=pymupdf.open(f); eye=eyes(); J=[]; day=re.search(r'(January|February|March|April|May|June|July|August|September|October|November|December) (?:\d{1,2}, )?(20\d\d)',re.sub(r'\s+',' ',D[0].get_text()+D[1].get_text()).title()); C=W+'gao-pages.json'; done=json.load(open(C)) if os.path.exists(C) else {}; k0=os.path.basename(f)
    for i,p in enumerate(D):
        t=re.sub(r'\s+',' ',p.get_text()); m=re.search(r'Program Type: (.*?) Common Name: (.*?)\s+Page',t); im=[pymupdf.Rect(b['bbox']) for b in p.get_image_info()]; im=[b for b in im if b.width>120 and b.height>60 and b.y0>270]
        if m and im: J.append((i,m,t,min(im,key=lambda b:b.y0)))
    def one(j):
        i,m,t,b=j; k=f'{k0} {i+1}'
        if k not in done: P=pymupdf.open(f)[i]; done[k]=[eye(P,b,n) for n in(0,1,2)]; json.dump(dict(done),open(C,'w')) if len(done)%8==0 else None
        r,e=judge(done[k],t); r.update(EYE.get((k0[:13],i+1),{})); g=re.search(r'Current\s+Estimate.{0,12}?\((\d{1,2}/20\d\d)\)|Current\W+(?:\S+\W+){0,8}?\((\d{1,2}/20\d\d)\)\W+Estimate',' '.join(e)); at=(g and (g[1] or g[2])) or None; a=re.search(r'as of (\w+ 20\d\d)',t); u=re.search(r'\| GAO-\d+-\d+ (.{10,1500}?) Estimated (?:Cost|Middle|Program)',t)
        return dict(name=m[2],type=m[1],page=i+1,at=at or (a[1] if a else ''),about=(u[1] if u else '')[:300],money=(lambda q:f'FY{q[1]} dollars' if q else '')(re.search(r'\(?.scal year (20\d\d) dollars',t)),**r,seen=[z[:220] for z in e])
    with ThreadPoolExecutor(4) as ex: R=list(ex.map(one,J))
    json.dump(done,open(C,'w')); return dict(file=os.path.relpath(f,BANK),published=f'{day[1]} {day[2]}' if day else '',rows=R)
if __name__=='__main__':
    K=json.load(open(KEEP)) if os.path.exists(KEEP) else {}; K=K if 'reports' in K else dict(reports=[],looked=[])
    for f in sorted(f for f in glob.glob(BANK+'**/GAO-Reports/gao-*-10*.pdf',recursive=True) if re.search(r'gao-2[4-9]-\d+',f)):
        if os.path.relpath(f,BANK) in K['looked']: continue
        D=pymupdf.open(f); new='Weapon Systems Annual Assessment' in re.sub(r'\s+',' ',''.join(D[i].get_text() for i in range(min(6,len(D))))); r=read(f) if new else {}; K['looked'].append(os.path.relpath(f,BANK))
        if len(r.get('rows',[]))>20: K['reports']=sorted([r,*K['reports']],key=lambda x:x['file'],reverse=True)
        json.dump(K,open(KEEP,'w'),ensure_ascii=False,indent=0)
    json.dump(K,open(W+'gao.json','w'),ensure_ascii=False)
    for K in K['reports']: R=K['rows']; print(K['file'],K['published'],len(R),'programs,',sum(bool(r.get('total')) for r in R),'with a total,',sum(bool(r.get('checks')) for r in R),'proved a second way,',sum(bool(r.get('none')) for r in R),'without a public estimate')
