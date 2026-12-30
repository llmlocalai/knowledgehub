"""Who owns a budget line, from what the justification books print: program codes, related program elements, spares by weapon, projects with a code.
Changes b1.pkl: own (one program for a line), and writes link.json: shares (the printed part of a shared line), codes, and what each kind of proof brought."""
import os,re,json,pickle,sqlite3
if os.path.exists(os.path.expandvars('$WP_WORK/auto.json')): os.replace(os.path.expandvars('$WP_WORK/auto.json'),os.path.expandvars('$WP_WORK/auto.old.json'))
from collections import defaultdict,Counter
W=os.path.expandvars('$WP_WORK/'); B=pickle.load(open(W+'b1.pkl','rb')); L,own,S=B['L'],B['own'],B['S']; own0=dict(own)
J=sqlite3.connect('file:'+(os.environ.get('KH_JBOOK') or os.path.expandvars('$KH_AI_DATA/data/reference/jbook.sqlite'))+'?mode=ro',uri=True); q=lambda s,*a:J.execute(s,a).fetchall()
ACC={k[0][4:]:k[0] for k in L}; money=defaultdict(float); title={}
for (a,l,fy,t),x in L.items(): money[(a,l)]+=(x['request'] or 0); title[(a,l)]=x['title'] or title.get((a,l),'')
junk=lambda c:not c or re.fullmatch(r'0+|N/?A|TBD|NONE|X+',c.strip(),re.I) or len(c.strip())>6
norm=lambda c:re.sub(r'^P(?=\d)','',c.strip().upper())
GEN=re.compile(r'(?i)spares|items (less|under)|^other |training|management hq|equipment \(|common|misc|support equip|infrastructure|warfare innovation|anti-tamper|executive agent|preliminary design'); word=lambda t:{w for w in re.findall(r'[a-z0-9]{3,}',t.lower().replace('-',''))}-{'the','and','for','system','systems','program','programs','missile','aircraft','class','family','development','procurement','advanced','air','force','army','navy','series','mods','modifications','ship','weapon','modernization','joint','block','satellite','communications','vehicles','vehicle','tactical'}
I={}; proj=defaultdict(dict)
for i,pb,kind,ap,line,ti,md,rel in q("select id,pb,kind,appn,line,title,mdap,related from item where pb>=2021 order by pb"):
    a=ACC.get(ap[:4]); k=(a,line.strip())
    if a and k in title:
        x=I.setdefault(k,dict(codes=Counter(),rel=Counter(),ids=[],pb=0)); x['ids'].append((pb,i)); x['pb']=max(x['pb'],pb)
        C={norm(c) for c in md.split(',') if not junk(c)}
        if kind=='R' and C:                                   # a code owns an element only when projects with this code hold most of its money
            m=defaultdict(float); t=0
            for md2,v in q("select p.mdap,sum(abs(m.value)) from project p join money m on m.item=p.item and m.project=p.number and m.measure='ProjectFunding' and m.fy between ? and ? where p.item=? group by p.number",pb-2,pb,i):
                t+=v or 0; c2={norm(c) for c in md2.split(',') if not junk(c)}
                if len(c2)==1: m[next(iter(c2))]+=v or 0
            C={c for c in C if t and m[c]>=.6*t}
        if not GEN.search(ti): 
            for c in C: x['codes'][c]+=1
        for r in rel.split(','):
            if re.fullmatch(r'\s*\d{7}\w{0,3}\s*',r): x['rel'][r.strip()]+=1
# a code belongs to the program whose own lines (found by title or SAR) carry it
seed={c:s['name'] for s in S for c in s['codes']}; vote=defaultdict(Counter)
for k,x in I.items():
    if k in own and len(x['codes'])==1:
        vote[next(iter(x['codes']))][own[k][0]]+=1
code={c:v.most_common(1)[0][0] for c,v in vote.items() if v.most_common(1)[0][1]>=.6*sum(v.values()) and c not in seed}
apart={c:(seed[c],v.most_common(1)[0][0]) for c,v in vote.items() if c in seed and v.most_common(1)[0][0]!=seed[c]}
for c,n in seed.items(): code.setdefault(c,n)
why=Counter(); val=Counter(); right=[0,0]
for k,x in I.items():                                         # test: does the code say the same as the title?
    if k in own0 and own0[k][1] in('title','paper and title') and len(x['codes'])==1:
        c=next(iter(x['codes'])); n=[m for m in vote[c].elements()]; n.remove(own0[k][0]) if own0[k][0] in n else None
        g=Counter(n).most_common(1)[0][0] if n else seed.get(c)
        if g: right[1]+=1; right[0]+=g==own0[k][0]
def put(k,n,how,ref=''):
    if k in own: return
    own[k]=(n,how,[n],ref); why[how]+=1; val[how]+=money[k]
for k,x in I.items():
    c={code[c] for c in x['codes'] if c in code}
    if len(c)==1: 
        if k in own and own[k][0] in c: own[k]=(own[k][0],own[k][1]+', code',*own[k][2:])
        put(k,next(iter(c)),'code',f"budget book FY{x['pb']}, program code {', '.join(x['codes'])}")
pe={l:(a,l) for a,l in title if re.match(r'\d{7}',l)}; back=defaultdict(set)
for k,x in I.items():
    if k in own:
        for r in x['rel']: back[r].add(own[k][0])
    else:
        for r in x['rel']: back[r].add(None)
for r,P in back.items():                                      # a program element that only the lines of one program name
    if r in pe and len(P)==1 and None not in P and not GEN.search(title[pe[r]]) and word(title[pe[r]])&(word(next(iter(P)))|{w for k in own if own[k][0] in P for w in word(title[k])}): put(pe[r],next(iter(P)),'related element','budget book, P-40 of its procurement lines')
for k,x in I.items():                                         # a procurement line that names only elements of one program
    if k not in own and k[1] not in pe and x['rel']:
        P={own[pe[r]][0] if r in pe and pe[r] in own else None for r in x['rel']}
        if len(P)==1 and None not in P and not GEN.search(title[k]) and word(title[k])&(word(next(iter(P)))|{w for j in own if own[j][0] in P for w in word(title[j])}): put(k,next(iter(P)),'related element','budget book, P-40 names its program element')
# every line that is left gets a program of its own: the same code, the same element in another service, or the same title is one program
SV={'017':'Navy, Marine Corps','021':'Army','057':'Air Force, Space Force','097':'Defense-wide'}
clean=lambda t:re.sub(r'\s+',' ',re.sub(r'(?i)\s*[-(]?\b(adv(ance)? proc(urement)?|\(ap\)|cy|mods?|modifications?)\b\)?\s*$','',t or '')).strip(' -') or (t or 'No title')
def grp(k,x):
    a,l=k; ba=sorted(x['b2'])[0] if x['b2'] else ''; t=title[k]
    if l.startswith('9999999999') or 'classified' in t.lower(): return None
    if x['ex']=='R-1': return 'Science and technology' if ba in('01','02','03') else 'Test and management support' if ba=='06' else 'Industrial base and production support' if re.search(r'(?i)industrial|manufactur|production act|microelectron',t) else 'Other development'
    if a in('021-2034','017-1508','057-3011'): return 'Ammunition' if not re.search(r'(?i)industrial fac|demil',t) else 'Industrial base and production support'
    if a in('097-0360','097-0362','017-1613') or re.search(r'(?i)industrial|production charges|production base',t): return 'Industrial base and production support'
    if re.search(r'(?i)spares|repair parts|outfitting|post delivery|completion of|support equip|ground equip|facilit|first destination',t): return 'Spares and support'
    return 'Other equipment'
G=defaultdict(list); last={}
for (a,l,fy,t),x in L.items():
    if (a,l) not in own and ((a,l) not in last or fy>last[(a,l)][0]): last[(a,l)]=(fy,x)
for k,(fy,x) in last.items():
    g=grp(k,x)
    if not g: continue
    c=[z for z in I.get(k,{}).get('codes',{}) if z not in code]; t=clean(title[k])
    G[('code',c[0]) if len(c)==1 else ('element',k[1][:7]) if re.match(r'\d{7}',k[1]) and not re.search(r'(?i)classified',t) else ('title',re.sub(r'\W+','',t.lower()),k[0][:3] if GEN.search(t) else '')].append((k,g))
names=Counter(); auto=[]
for key,m in sorted(G.items(),key=lambda z:-sum(money[k] for k,_ in z[1])):
    b=max(m,key=lambda z:money[z[0]]); n=clean(title[b[0]]); n=' '.join(w.capitalize() if w.isalpha() and len(w)>3 else w for w in n.split()) if n.isupper() and len(n)>8 else n
    if names[n.lower()] or any(s['name'].lower()==n.lower() for s in S): n=f"{n} ({SV[b[0][0][:3]]}, {b[0][1]})"
    names[n.lower()]+=1; auto.append(dict(name=n,svc=', '.join(sorted({SV[k[0][:3]] for k,_ in m})),grp=b[1],sar=[],codes=[key[1]] if key[0]=='code' else [],title='',no='',text='',auto=True))
    for k,_ in m: own[k]=(n,'own line'+(', code' if key[0]=='code' else ''),[n],'')
json.dump(auto,open(W+'auto.json','w')); print('programs named after their own line:',len(auto),Counter(a['grp'] for a in auto),'with a program code',sum(bool(a['codes']) for a in auto))
# printed parts of shared lines
shares=[]
for pb in range(2022,2028):
    for ap,line,kind,el,nm,fy,v in q("select i.appn,i.line,s.kind,s.line,s.name,s.fy,sum(s.value) from spare s join item i on i.id=s.item where i.pb=? and s.fy in(?,?) group by 1,2,3,4,5,6",pb,pb if pb==2027 else pb-2,pb-1 if pb==2027 else pb-2):
        a=ACC.get(ap[:4]); e=own.get((a,el)) 
        if a and e and v and own.get((a,line),[None])[0]!=e[0]: shares.append(dict(program=e[0],a=a,l=line,part=kind.replace('Spares',' spares').lower(),of=el,name=nm,fy=fy,value=v))
    for ap,line,n,pt,md,fy,v in q("select i.appn,i.line,p.number,p.title,p.mdap,m.fy,m.value from project p join item i on i.id=p.item join money m on m.item=i.id and m.project=p.number and m.measure='ProjectFunding' where i.pb=? and p.mdap<>'' and m.fy in(?,?)",pb,pb if pb==2027 else pb-2,pb-1 if pb==2027 else pb-2):
        a=ACC.get(ap[:4]); c={code[norm(x)] for x in md.split(',') if not junk(x) and norm(x) in code}
        if a and len(c)==1 and v and own.get((a,line),[None])[0] not in c: shares.append(dict(program=next(iter(c)),a=a,l=line,part='project '+n,of=md,name=pt,fy=fy,value=v))
u={}
for s in shares: u[(s['program'],s['a'],s['l'],s['part'],s['of'],s['fy'])]=s
shares=list(u.values()); B['own']=own; pickle.dump(B,open(W+'b1.pkl','wb')); pickle.dump(B,open(W+'b1.link.pkl','wb'))      # the state before DoD's figures come in: multi.py and apply.py start from it, however often they run
print('lines with a book:',len(I),'of',len(title),'| owned before',len(own0),'now',len(own),{k:(n,round(val[k]/1e9,1)) for k,n in why.items()}); print('code against title:',right,'codes that point elsewhere than my hand list:',apart)
print('shares',len(shares),{f:round(sum(s['value'] for s in shares if s['fy']==f)) for f in range(2020,2028)})
json.dump(dict(shares=shares,codes=code,apart=apart,right=right,new=[(k[0],k[1],title[k],own[k][0],own[k][1]) for k in own if k not in own0]),open(W+'link.json','w'))
print([(title[k][:36],own[k][0][:22],own[k][1]) for k in own if k not in own0][:70])
