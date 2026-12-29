"""Puts what the loop proved into the picture: a line that DoD's figures give to a program moves there; printed parts of mixed lines are written down as parts."""
import os,json,pickle
W=os.path.expandvars('$WP_WORK/'); B=pickle.load(open(W+'b1.pkl','rb')); F=json.load(open(W+'fit.json')); LK=json.load(open(W+'link.json')); parts=[]; moved=[]; out=[]
hand={s['name'] for s in B['S']}-{'Missile Defense System (MDA)'}       # the umbrella gives its lines to its parts
for e in F:
    long=sum(c['chance'] is not None for c in e['changes'])>=4
    for c in e['changes']:
        k=(c['account'],c['line']); p=e['ours'][0]; ref=f"DoD weapon book FY2027, page {e['page']}"+(f", split by service, {c['row']}" if c.get('row') else '')+f": {c['proof']}"
        if c['do']=='-': out.append(dict(program=B['own'].get(k,[p])[0] if c['kind']=='line' else p,**{x:c[x] for x in('kind','account','line','part','name','value')},proof=ref)); continue
        if long: parts.append(dict(program=p,sure='Low',how='likely, a set of several parts fits',**{x:c[x] for x in('kind','account','line','part','name','value')},proof=ref)); continue
        if c['kind']=='line' and B['own'].get(k,[None])[0] not in hand and c['proof']=='three years equal' and sum(abs(v)>1 for v in c['value'])>=2: B['own'][k]=(p,'DoD figure',[p],ref); moved.append((k,p))
        else: parts.append(dict(program=p,sure='High' if c['proof']=='three years equal' else 'Medium',how=c['proof'],**{x:c[x] for x in('kind','account','line','part','name','value')},proof=ref))
have={(x['program'],x['account'],x['line'],x['part']) for x in parts}
sh={}
for s in LK['shares']:                                        # printed by weapon in the spares exhibit, or a project with the program's code
    if s['fy'] in(2025,2026,2027): sh.setdefault((s['program'],s['a'],s['l'],s['part'],s['of'],s['name']),[0,0,0])[s['fy']-2025]+=s['value']
for (p,a,l,pt,of,nm),v in sh.items():
    if any(v): parts.append(dict(program=p,sure='High',how='printed by weapon' if 'spares' in pt else f'project with program code {of}',kind='spares' if 'spares' in pt else 'project',account=a,line=l,part=pt,name=nm,value=[round(x,1) for x in v],proof='budget book FY2027'))
pickle.dump(B,open(W+'b1.pkl','wb')); json.dump(dict(parts=parts,out=out,moved=[list(k)+[p] for k,p in moved]),open(W+'parts.json','w'),ensure_ascii=False); print('lines moved',len(moved),'parts',len(parts),'outside DoD count',len(out))
