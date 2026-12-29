"""The answer key: DoD's own book "Program Acquisition Costs by Weapon System". Every system it names, with its three years. $ millions."""
import re,os,json,glob,pymupdf
W=os.path.expandvars('$WP_WORK/'); f=glob.glob(os.path.expandvars('$KH_AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank/_raw/11-Budget-Justification/FY2027/01*/00*/*Program-Acquisition-Costs-by-Weapons-System.pdf'))[0]
N=r'-|\(?[\d,]+\.\d\)?'; out=[]; grp=''; D=pymupdf.open(f)
for i in range(2,8):
    L=[re.sub(r'\s+',' ',x).strip() for x in D[i].get_text().split('\n')]; L=[x for x in L if x]
    if 'FY 2025' not in L[:8]: continue
    buf=[]; j=0
    while j<len(L):
        if j+3<len(L) and all(re.fullmatch(N,x) for x in L[j:j+3]) and re.fullmatch(r'\d+ ?- ?\d+',L[j+3]) and buf:
            v=[0 if x=='-' else float(x.replace(',','')) for x in L[j:j+3]]; out.append(dict(short=buf[0],name=' '.join(buf[1:]) or buf[0],group=grp,fy25=v[0],fy26=v[1],fy27=v[2],page=L[j+3])); buf=[]; j+=4; continue
        x=L[j]
        if re.search(r'Introduction|Overview|^FY 20|in Millions|^Page$|Summary$|^i+$|^i?[vx]+$|^\d+ ?- ?\d+$',x): 
            buf=[]
        elif re.search(r' – | - .*(USA|USN|USAF|Joint)|^(Aircraft|Ships?|Missiles|Ground|Space|Missile Defense|Shipbuilding|Command)\b.*(–|Programs|Systems|Vehicles)$',x) and not buf: grp=x
        else: buf.append(x)
        j+=1
json.dump(out,open(W+'key.json','w'),indent=0); print(len(out),round(sum(x['fy27'] for x in out)),round(sum(x['fy26'] for x in out)))
# which of our programs make up one system of DoD's list. A system without a clear counterpart gets a reason instead of a number
MAP={'F-35':['F-35 Lightning II'],'V-22':['V-22 Osprey'],'C-130J':['C-130J family'],'MQ-1C':['MQ-1C Gray Eagle'],'MQ-9':['MQ-9 Reaper'],'MQ-4C / RQ-4':['MQ-4C Triton','RQ-4 Global Hawk'],'OA-1K':['OA-1K Skyraider II'],'AH-64E':['AH-64E Apache'],'CH-47':['CH-47F Chinook'],'UH-60':['UH-60M Black Hawk'],'FLRAA':['MV-75 Cheyenne (FLRAA)'],'MQ-25':['MQ-25 Stingray'],'F/A-18':['F/A-18E/F and EA-18G'],'E-2D':['E-2D Advanced Hawkeye'],'CH-53K':['CH-53K King Stallion'],'B-21':['B-21 Raider'],'B-1, B-2, B-52':['B-1 Lancer','B-2 Spirit','B-52 modernization (CERP and RMP)'],'KC-46A':['KC-46A Pegasus'],'VC-25B':['VC-25B presidential aircraft'],'F-47':['F-47 Next Generation Air Dominance'],'F-22':['F-22 Raptor'],'F-15':['F-15EX Eagle II','F-15 EPAWSS','F-15 fleet'],'HH-60W':['HH-60W Jolly Green II'],'T-7A':['T-7A advanced trainer'],'MH-139A':['MH-139A Grey Wolf'],'CCA':['Collaborative Combat Aircraft'],'TNT':['Army Tactical Network Technology'],'HMS':['Handheld, Manpack, Small Form Fit radios'],'JLTV':['Joint Light Tactical Vehicle'],'M-1':['Abrams tank'],'AMPV':['Armored Multi-Purpose Vehicle'],'NGSW':['Next Generation Squad Weapon'],'PIM':['Paladin Integrated Management'],'Stryker':['Stryker'],'FMTV':['Family of Medium Tactical Vehicles'],'FHTV':['Family of Heavy Tactical Vehicles'],'XM30':['XM30 combat vehicle'],'ACV':['Amphibious Combat Vehicle'],'GMD':['Ground-based Midcourse Defense'],'THAAD':['THAAD'],'Aegis':['Aegis ballistic missile defense (SM-3)'],'PATRIOT / PAC–3':['Patriot and PAC-3 MSE','LTAMDS radar'],'IFPC':['Indirect Fire Protection Capability'],'MRIC':['Marine Corps Ground Based Air Defense'],'JDAM':['JDAM'],'SDB I':['Small Diameter Bomb I'],'SDB II':['Small Diameter Bomb II'],'JASSM':['JASSM and JASSM-ER'],'AIM-9X':['AIM-9X Sidewinder'],'AMRAAM':['AMRAAM'],'JAGM':['JAGM and Hellfire'],'LRASM':['LRASM'],'AARGM-ER and':['AARGM and AARGM-ER','Stand-in Attack Weapon'],'GMLRS':['GMLRS'],'Javelin':['Javelin'],'PrSM':['Precision Strike Missile'],'SMRF/Typhon':['Mid-Range Capability (Typhon)'],'Trident II':['Trident II (D5) missile'],'SM-6':['Standard Missile (SM-2, SM-6)'],'RAM':['Rolling Airframe Missile'],'NSM':['Naval Strike Missile'],'Tomahawk':['Tomahawk'],'MACE':['Multi-mission Affordable Capacity Effector'],'LGM-35A':['Sentinel ICBM (LGM-35A)'],'LRSO':['Long Range Stand-Off weapon'],'FAMM':['Family of Affordable Mass Missiles'],'BBG(X)':['BBG(X) battleship'],'FF(X)':['FF(X) frigate'],'SSBN 826':['Columbia class submarine (SSBN 826)'],'SSN 774':['Virginia class submarine (SSN 774)'],'CVN 78':['Ford class carrier (CVN 78)'],'CVN':['Carrier refueling overhauls'],'DDG 51':['DDG 51 destroyer'],'LPD 17':['LPD 17 San Antonio class'],'LHA':['LHA 6 America class'],'LSM':['Medium Landing Ship'],'T-AO 205':['T-AO 205 fleet oiler'],'USV':['Unmanned surface vessels'],'Launch':['National Security Space Launch','Rocket Systems Launch Program (SPACE)','Rocket Systems Launch Program'],'PNT':['GPS (III, IIIF, OCX, MGUE)'],'MW/MT':['Next-Gen OPIR','SDA missile warning and transport layers','SBIRS'],'LRHW':['Long-Range Hypersonic Weapon'],'CPS':['Conventional Prompt Strike'],'HACM':['Hypersonic Attack Cruise Missile','ARRW (AGM-183A)'],
'SATCOM':['MUOS and narrowband SATCOM','Evolved Strategic SATCOM','Protected Tactical SATCOM','Wideband Global SATCOM','FAB-T','AEHF and Enhanced Polar System','Proliferated Low Earth Orbit SATCOM','Commercial SATCOM (COMSATCOM) Integration','AF Satellite Comm System','Space Data Network']}
DEP={'USN':'017','USMC':'017','NAVY':'017','USAF':'057','USSF':'057','AF':'057','SF':'057','USA':'021','ARMY':'021','SOCOM':'097','DW':'097','OSW':'097','OSD':'097','MDA':'097','DEFW':'097','DWIDE':'097'}
def page(p):
    """The table on a system's own page: RDT&E and procurement, by service, FY2025, FY2026, FY2027 regular and mandatory. Numbers are placed by their column on the page."""
    W_={}
    for x0,y0,x1,y1,w,*_ in D[p].get_text('words'): W_.setdefault(round((y0+y1)/2),[]).append((x0,x1,w))
    R=[]; 
    for y in sorted(W_):
        if R and y-R[-1][0]<=3: R[-1][1].extend(W_[y])
        else: R.append([y,list(W_[y])])
    h=next((i for i,(y,r) in enumerate(R) if sum(w=='$M' for *_,w in r)>=6),None)
    if h is None: return None
    C_=sorted((a+b)/2 for a,b,w in R[h][1] if w=='$M'); Q=sorted((a+b)/2 for a,b,w in R[h][1] if w=='Qty')
    if len(C_)!=7: return None
    sec='';leaf=[];tot=None;own={}
    for y,r in R[h+1:]:
        r=sorted(r); lab=' '.join(w for a,b,w in r if b<min(Q+C_)-8 and not re.fullmatch(r'[-\d,.()]+',w)).strip(); v=[0]*7; n=0
        for a,b,w in r:
            if re.fullmatch(r'\(?[\d,]+(\.\d+)?\)?',w) and a>min(Q+C_)-30:
                m=(a+b)/2; i=min(range(7),key=lambda i:abs(C_[i]-m)); q=min((abs(z-m) for z in Q),default=99)
                if abs(C_[i]-m)<q: v[i]=float(re.sub(r'[(),]','',w)); n+=1
        u=lab.upper()
        if 'NUMBERS MAY' in u or u.startswith('NOTE'): break
        if re.match(r'RDT',u): sec='R'; 
        elif u.startswith('PROC'): sec='P'
        if not n: continue
        x=(v[0],v[3] or v[1]+v[2],v[4],v[5]) if not (v[6] and not v[4] and not v[5]) else (v[0],v[3] or v[1]+v[2],v[6],0)
        if u.startswith('TOTAL'): tot=x; continue
        if u.startswith('SUBTOTAL'): own[sec]=x; continue
        if u.startswith(('RDT','PROC')): own[sec]=x; continue
        d={DEP[t] for t in re.split(r'[^A-Z]+',u) if t in DEP}
        if d and sec: leaf.append(dict(sec=sec,dep=sorted(d),v=list(x)))
        elif sec and (n>=2): leaf.append(dict(sec=sec,dep=[],v=list(x),label=lab[:40]))
    out=[]
    for s_ in('R','P'):
        l=[q for q in leaf if q['sec']==s_]; g=own.get(s_)
        if l and all(q['dep'] for q in l) and (not g or abs(sum(sum(q['v']) for q in l)-sum(g))<=.01*sum(g)+2): out+=l
        elif g and any(g): out.append(dict(sec=s_,dep=[],v=list(g)))
    if not out: return None
    return dict(leaves=out,total=list(tot) if tot else [sum(q['v'][i] for q in out) for i in range(4)])
pageno={}
for i,p in enumerate(D):
    m=re.findall(r'(?m)^\s*(\d+-\d+)\s*$',p.get_text())
    if i>=8 and len(m)==1: pageno.setdefault(m[0],i)            # the contents pages list them all
good=0
for x in out:
    i=pageno.get(x['page'].replace(' ','')); t=page(i) if i else None; x['leaves']=None
    if t:
        s25,s26,s27=(sum(q['v'][j] for q in t['leaves']) for j in(0,1,2)); s27+=sum(q['v'][3] for q in t['leaves']); tt=t['total']; T=(tt[0],tt[1],tt[2]+tt[3])
        if all(abs(a-b)<=.01*max(b,1)+1.5 for a,b in zip((s25,s26,s27),T)) and s27+s26+s25>0:
            x['summary']=[x['fy25'],x['fy26'],x['fy27']]; x['leaves']=t['leaves']; x['fy25'],x['fy26'],x['fy27']=round(s25,1),round(s26,1),round(s27,1); good+=1
print('system pages read as tables',good,'of',len(out),'| summary against page more than 2 percent apart:',[(x['short'],x['summary'],[x['fy25'],x['fy26'],x['fy27']]) for x in out if x.get('leaves') and any(abs(a-b)>.02*max(a,b,1)+1 for a,b in zip(x['summary'],(x['fy25'],x['fy26'],x['fy27'])))]); print('not read',[x['short'] for x in out if not x['leaves']])
JOIN={'PATRIOT / PAC–3':'PAC-3 / MSE','Support':'Auxiliary'}; MAP['Support']=['AS(X) submarine tender','Sealift and auxiliary ships','Auxiliary Vessels (Used Sealift)']
WHY={'AMMO':'a sum over all ammunition accounts, no single system','Hypersonic Defenses Hypersonic Defense':'a sum over parts of other systems, counted there'}
by={x['short']:x for x in out}
for x in out: x['ours']=MAP.get(x['short'],[]); x['why']=WHY.get(x['short'],'')
for a,b in JOIN.items():
    for f in('fy25','fy26','fy27'): by[a][f]=round(by[a][f]+by[b][f],1)
    by[a]['leaves']=(by[a]['leaves'] or [])+(by[b]['leaves'] or []) if by[a]['leaves'] and by[b]['leaves'] else None
    by[a]['name']+=' with '+b; out.remove(by[b])
json.dump(out,open(W+'key.json','w'),indent=0,ensure_ascii=False); print('systems',len(out),'without a counterpart',[x['short'] for x in out if not x['ours']])
