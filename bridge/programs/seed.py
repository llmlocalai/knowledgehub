# name | service | group | SAR file pattern | contract program codes | words in budget line titles | words not wanted | names in contract texts
RAW=r'''
F-35 Lightning II|Air Force, Navy, Marine Corps|Aircraft|^F_?35|198|\bF-35|Joint Strike Fighter|^JSF\b||F-?35|JOINT STRIKE FIGHTER
B-21 Raider|Air Force|Aircraft|||B-21|Long Range Strike - Bomber||\bB-?21\b|LONG RANGE STRIKE BOMBER
F-47 Next Generation Air Dominance|Air Force|Aircraft|||Next Generation Air Dominance|\bF-47\b||NEXT GENERATION AIR DOMINANCE
Collaborative Combat Aircraft|Air Force|Aircraft|||Collaborative Combat Aircraft||COLLABORATIVE COMBAT AIRCRAFT
F-15EX Eagle II|Air Force|Aircraft|^F_?15_?EX||^F-15EX||F-?15 ?EX
F-15 EPAWSS|Air Force|Aircraft|^F_?15_?EPAWSS||F-15 EPAW|EPAWSS||EPAWSS
F-15 fleet|Air Force|Aircraft||124|^F-15$|F-15E Squadrons|F-15 Mods||
F-22 Raptor|Air Force|Aircraft|^F_?22|265,474,684|\bF-22||\bF-?22
F-16 Falcon|Air Force|Aircraft||125|\bF-16||
F/A-18E/F and EA-18G|Navy|Aircraft|^EA_18G|549,378,126|F/A-18|\bF-18|EA-18||F/?A-?18|EA-?18
Navy next generation fighter (F/A-XX)|Navy|Aircraft|||^Next Generation Fighter||
B-52 modernization (CERP and RMP)|Air Force|Aircraft|^B_?52||\bB-52||\bB-?52
B-2 Spirit|Air Force|Aircraft|^B_2|755,376,431|\bB-2[AB]?\b||\bB-?2\b
B-1 Lancer|Air Force|Aircraft||168,288|\bB-1\b|\bB-1B||\bB-?1B\b
KC-46A Pegasus|Air Force|Aircraft|^KC_?46|387|KC-46||KC-?46
KC-135|Air Force|Aircraft||181|KC-135||KC-?135
C-130J family|Air Force, Navy, SOCOM|Aircraft|^KC_130J|^C_130J|^HC_?MC|220,257|C-130||C-?130J
C-17 Globemaster III|Air Force|Aircraft||200|\bC-17||\bC-?17\b
C-5 Galaxy|Air Force|Aircraft|^C_5|327,201|\bC-5\b|\bC-5M||
E-2D Advanced Hawkeye|Navy|Aircraft|^E_2D|364|E-2D|E-2 Series|Advanced Hawkeye||E-?2D
E-7A Wedgetail|Air Force|Aircraft||707|^E-7\b||\bE-?7A?\b
E-130J TACAMO|Navy|Aircraft|^E_130J||E-130J|TACAMO Modernization||E-?130J|TACAMO
Survivable Airborne Operations Center|Air Force|Aircraft|^SAOC||SAOC|Survivable Airborne Operations||SURVIVABLE AIRBORNE OPERATIONS|\bSAOC\b
VC-25B presidential aircraft|Air Force|Aircraft|^VC_?25B||VC-25B||VC-?25B
P-8A Poseidon|Navy|Aircraft|^P_8A|334,311|\bP-8|Multi-Mission Maritime||\bP-?8A?\b
MQ-4C Triton|Navy|Aircraft|^MQ_4C|373|MQ-4|RQ-4 Modernization||MQ-?4C|TRITON
MQ-25 Stingray|Navy|Aircraft|^MQ_25|462|MQ-25|Unmanned Carrier Aviation|UMCS-Unman||MQ-?25
MQ-9 Reaper|Air Force|Aircraft|^MQ_9|424|MQ-9||MQ-?9
MQ-1C Gray Eagle|Army|Aircraft|^M[QO]_1C|420|MQ-1\b|MQ-1C|Gray Eagle||GRAY EAGLE|MQ-?1C
RQ-4 Global Hawk|Air Force|Aircraft|^RQ_4|252|RQ-4|Global Hawk|Modernization|RQ-?4|GLOBAL HAWK
T-7A advanced trainer|Air Force|Aircraft|^T_?7|^APT|436|T-7A|Advanced Trainer Replacement|Advanced Pilot Training||\bT-?7A\b|ADVANCED PILOT TRAINING
V-22 Osprey|Navy, Air Force, Marine Corps|Aircraft|^V_22|212|V-22||V-?22
CH-53K King Stallion|Navy, Marine Corps|Aircraft|^CH_53K|390|CH-53K||CH-?53K
CH-47F Chinook|Army, SOCOM|Aircraft|^CH_47F|278,577,115|CH-47|MH-47||CH-?47
UH-60M Black Hawk|Army|Aircraft|^UH_60M|341,156|UH-60||UH-?60
AH-64E Apache|Army|Aircraft|^AH_?64E|202,437,158|AH-64|Apache||AH-?64|APACHE
HH-60W Jolly Green II|Air Force|Aircraft|^HH_?60W|^CRH|329|Combat Rescue Helicopter|HH-60W|\bCRH\b||HH-?60W|COMBAT RESCUE HELICOPTER
MH-139A Grey Wolf|Air Force|Aircraft|^MH_139A|^UH_1N|562|MH-139|UH-1N Repl||MH-?139
MH-60R and MH-60S Seahawk|Navy|Aircraft|^MH_60|191,282|MH-60||MH-?60[RS]
H-1 upgrades (AH-1Z, UH-1Y)|Navy, Marine Corps|Aircraft|^H_1|101|\bH-1\b||AH-?1Z|UH-?1Y
VH-92A presidential helicopter|Navy|Aircraft|^VH_92A|429|VH-92|Executive Helicopter||VH-?92
MV-75 Cheyenne (FLRAA)|Army|Aircraft|^MV_75|550|Future Long Range Assault|FLRAA|MV-75||FLRAA|FUTURE LONG RANGE ASSAULT|MV-?75
JPALS landing system|Navy|Electronics and C3|^JPALS||Joint Precision Approach|JPALS||\bJPALS\b
MQ-8 Fire Scout|Navy|Aircraft|^MQ_8|253|MQ-8|Fire Scout||MQ-?8|FIRE SCOUT
Improved Turbine Engine|Army|Aircraft|^ITEP|487|Improved Turbine Engine||IMPROVED TURBINE ENGINE|\bITEP\b
CIRCM infrared countermeasures|Army|Aircraft|^CIRCM|446|CIRCM||\bCIRCM\b
Compass Call (EA-37B)|Air Force|Aircraft|||Compass Call|EA-37||COMPASS CALL|EA-?37B
Columbia class submarine (SSBN 826)|Navy|Ships|^SSBN_826||COLUMBIA|OHIO Replacement||COLUMBIA CLASS|OHIO REPLACEMENT|SSBN ?82\d
Virginia class submarine (SSN 774)|Navy|Ships|^SSN_774|516|Virginia Class|New Design SSN||VIRGINIA CLASS|SSN ?774|SSN ?8[01]\d
SSN(X) next attack submarine|Navy|Ships|||SSN\(X\)||SSN\(X\)
Ford class carrier (CVN 78)|Navy|Ships|^CVN_78|223|Carrier Replacement|CVN-8\d|CVN 78|Gerald R||CVN[- ]?(78|79|80|81)
Carrier refueling overhauls|Navy|Ships||161|CVN Refueling||CVN[- ]?7[2345]\b.{0,40}(RCOH|REFUEL)|REFUELING COMPLEX OVERHAUL
DDG 51 destroyer|Navy|Ships|^DDG_51|180|DDG-51|^DDG Mod||DDG[- ]?51|ARLEIGH BURKE
DDG 1000 destroyer|Navy|Ships|^DDG_1000|197|DDG[- ]1000|DDG-1000||DDG[- ]?1000|ZUMWALT
DDG(X) next destroyer|Navy|Ships|||DDG\(X\)|Next Generation Destroyer||DDG\(X\)
BBG(X) battleship|Navy|Ships|||BBG\(X\)||BBG\(X\)
FFG 62 frigate|Navy|Ships|^FFG_62|606|^FFG|Frigate||FFG[- ]?62|CONSTELLATION CLASS
FF(X) frigate|Navy|Ships|||^FF\(X\)||\bFF\(X\)
Littoral combat ship and mission modules|Navy|Ships|^LCS|374,443|\bLCS\b|Littoral Combat||LITTORAL COMBAT|\bLCS\b
LHA 6 America class|Navy|Ships|^LHA_6|333|^LHA||LHA[- ]?(6|7|8|9|10|R)\b
LPD 17 San Antonio class|Navy|Ships|^LPD_17|542|^LPD||LPD[- ]?(17|2\d|3\d)\b
Medium Landing Ship|Navy, Marine Corps|Ships||W9B|Medium Landing Ship||MEDIUM LANDING SHIP|LANDING SHIP MEDIUM
T-AO 205 fleet oiler|Navy|Ships|^T_AO_205||TAO Fleet Oiler||T-?AO[- ]?2\d\d|FLEET OILER
T-AGOS 25 surveillance ship|Navy|Ships|^T_AGOS||TAGOS|T-AGOS||T-?AGOS
Expeditionary Fast Transport|Navy|Ships|^EPF|^JHSV||Expeditionary Fast Transport||EXPEDITIONARY FAST TRANSPORT|\bEPF\b
Expeditionary Sea Base|Navy|Ships|^ESB||Expeditionary Sea Base|\bESB\b||EXPEDITIONARY SEA BASE|\bESB\b
AS(X) submarine tender|Navy|Ships|||Submarine Tender||AS\(X\)|SUBMARINE TENDER
Ship to Shore Connector|Navy|Ships|^SSC|303|Ship to Shore Connector||SHIP TO SHORE CONNECTOR|LCAC 100
Advanced Arresting Gear|Navy|Ships|^AAG||Advanced Arresting Gear||ADVANCED ARRESTING GEAR
SPY-6 radar (AMDR)|Navy|Ships|^AMDR|384|Air and Missile Defense Radar|AMDR|SPY-6||SPY-?6|\bAMDR\b
Cooperative Engagement Capability|Navy|Ships|^CEC|582|Cooperative Engagement||COOPERATIVE ENGAGEMENT
Trident II (D5) missile|Navy|Nuclear|^TRIDENT|178,177|Trident II|Strategic Sub & Weapons System||TRIDENT II|TRIDENT \(?D-?5
Sentinel ICBM (LGM-35A)|Air Force|Nuclear|^LGM_35A|493|Ground Based Strategic Deterrent|LGM-35|Sentinel ICBM||GROUND BASED STRATEGIC DETERRENT|LGM-?35|\bGBSD\b
Long Range Stand-Off weapon|Air Force|Nuclear|^LRSO|489|Long[- ]Range Stand-? ?off Weapon||LONG RANGE STAND.?OFF|\bLRSO\b
Minuteman III|Air Force|Nuclear||401,302|MM III|Minuteman||MINUTEMAN
ICBM Fuze Mod|Air Force|Nuclear|^ICBM_Fuze||ICBM FUZE||ICBM FUZE
Mk21A reentry vehicle|Air Force|Nuclear|^Mk21A|576|ICBM Reentry||MK ?21A
B61-12 tail kit|Air Force|Nuclear|^B61||\bB61||\bB61
Conventional Prompt Strike|Navy|Missiles and munitions|||Conventional Prompt Strike||CONVENTIONAL PROMPT STRIKE
Long-Range Hypersonic Weapon|Army|Missiles and munitions|||LONG-RANGE HYPERSONIC|Hypersonics EMD||LONG.RANGE HYPERSONIC
Hypersonic Attack Cruise Missile|Air Force|Missiles and munitions|||Hypersonic Attack Cruise||HYPERSONIC ATTACK CRUISE
ARRW (AGM-183A)|Air Force|Missiles and munitions|||AGM-183|ARRW|^Hypersonics Prototyping$||\bARRW\b|AGM-?183
Stand-in Attack Weapon|Air Force|Missiles and munitions|||Stand[- ]In Attack||STAND.IN ATTACK
Tomahawk|Navy, Marine Corps|Missiles and munitions|^TACTOM|289|Tomahawk||TOMAHAWK
Standard Missile (SM-2, SM-6)|Navy|Missiles and munitions|^SM_6|391,234|^Standard Missile|\bSM-6||STANDARD MISSILE|\bSM-?6\b
Evolved SeaSparrow Missile|Navy|Missiles and munitions|||\bESSM\b|Evolved Sea||EVOLVED SEA ?SPARROW|\bESSM\b
Rolling Airframe Missile|Navy|Missiles and munitions|||^Ram$|Rolling Airframe||ROLLING AIRFRAME
Mk 48 torpedo|Navy|Missiles and munitions|||MK-48||MK ?48
AARGM and AARGM-ER|Navy|Missiles and munitions|^AARGM|^AGM_88E|368|AARGM||AARGM
AMRAAM|Air Force, Navy|Missiles and munitions|^AMRAAM|185,184|AMRAAM||AMRAAM|AIM-?120
AIM-9X Sidewinder|Navy, Air Force|Missiles and munitions|^AIM_9X|442,581|Sidewinder|AIM-9X||AIM-?9X|SIDEWINDER
Joint Advanced Tactical Missile|Air Force, Navy|Missiles and munitions|||Joint Advanced? Tactical Missile|\bJATM\b||\bJATM\b
JASSM and JASSM-ER|Air Force|Missiles and munitions|^JASSM|555|JASSM|Joint Air-(to-)?Surface Standoff||JASSM
LRASM|Navy, Air Force|Missiles and munitions|^OASuW|^LRASM||LRASM|Offensive Anti-Surface Warfare||LRASM|LONG RANGE ANTI.SHIP
JAGM and Hellfire|Army, Navy, Air Force|Missiles and munitions|^JAGM|108|JAGM|Joint Air-to-Ground|Hellfire||\bJAGM\b|HELLFIRE
Small Diameter Bomb II|Air Force, Navy|Missiles and munitions|^SDB_II|439|SMALL DIAMETER BOMB II|SDB II|Small Diameter Bomb \(SDB\) *(II)?$||SMALL DIAMETER BOMB.{0,3}(II|INCREMENT II)|SDB II|STORMBREAKER
Small Diameter Bomb I|Air Force|Missiles and munitions||354|^Small Diameter Bomb$||
JDAM|Air Force, Navy|Missiles and munitions|^JDAM|503|Joint Direct Attack|JDAM||\bJDAM\b|JOINT DIRECT ATTACK
GMLRS|Army|Missiles and munitions|^GMLRS|260|Guided MLRS|GMLRS||GMLRS|GUIDED MLRS
HIMARS and MLRS launchers|Army, Marine Corps|Missiles and munitions|^HIMARS|367,130|HIMARS|High Mobility Artillery Rocket|MLRS Mods||HIMARS|\bMLRS\b
Precision Strike Missile|Army|Missiles and munitions|^PrSM|494|PRSM|Precision Strike Missile||PRECISION STRIKE MISSILE|\bPRSM\b
Patriot and PAC-3 MSE|Army|Missiles and munitions|^PAC_3|492,148,106,531,564|MSE Missile|Patriot|\bPAC-3||PATRIOT|PAC-?3
LTAMDS radar|Army|Missile defense|^LTAMDS||Lower Tier Air||LTAMDS|LOWER TIER AIR
Integrated Air and Missile Defense (IBCS)|Army|Missile defense|^IAMD|205|IAMD Battle|Army Integrated Air|AIAMD||\bIBCS\b|INTEGRATED AIR AND MISSILE DEFENSE
M-SHORAD|Army|Missile defense|||M-SHORAD||M-?SHORAD
Indirect Fire Protection Capability|Army|Missile defense|||Indirect Fire Protection||INDIRECT FIRE PROTECTION|\bIFPC\b
Javelin|Army, Marine Corps|Missiles and munitions||280|Javelin||JAVELIN
Stinger|Army, Marine Corps|Missiles and munitions||150|Stinger||STINGER
TOW missile|Army, Marine Corps|Missiles and munitions||308,236|\bTOW\b||\bTOW\b.{0,12}MISSILE
155mm artillery ammunition|Army, Marine Corps|Missiles and munitions|||155MM|Artillery Propellants|Artillery Munitions|PRECISION ARTILLERY MUN||155 ?MM
Ground-based Midcourse Defense|Missile Defense Agency|Missile defense|||Ground.Based Midcourse|Midcourse Defense Segment|Improved Homeland Defense||GROUND.BASED MIDCOURSE|NEXT GENERATION INTERCEPTOR
Aegis ballistic missile defense (SM-3)|Missile Defense Agency|Missile defense|||AEGIS BMD|SM-3|Aegis Ashore||STANDARD MISSILE.?3|SM-3|AEGIS BALLISTIC
OA-1K Skyraider II|SOCOM|Aircraft|||Armed Overwatch|Skyraider||OA-?1K|ARMED OVERWATCH
Family of Affordable Mass Missiles|Air Force|Munitions|||Affordable Mass Missile||AFFORDABLE MASS MISSILE
Multi-mission Affordable Capacity Effector|Navy|Munitions|||Affordable Capacity Effector||AFFORDABLE CAPACITY EFFECTOR
Unmanned surface vessels|Navy|Ships|||Unmanned Surface Veh|\bMUSV||UNMANNED SURFACE VE
Sealift and auxiliary ships|Navy|Ships|||Strategic Sealift|Used Sealift|T-AH\(X\)|Special Mission Ship|Fireboats|Bulk Fuel|T-AOT||
Army Tactical Network Technology|Army|Command and control|||Tactical Network Technology|Tactical Network Communication||TACTICAL NETWORK TECHNOLOGY|WIN-?T
Missile Defense System (MDA)|Missile Defense Agency|Missile defense|^MDS|^BMDS|CAA,362,110|Ballistic Missile Defense|\bBMDS?\b|Homeland Defense Interceptor|\bSM-3|Aegis Ashore|Hypersonic Defense|Guam Defense|Sea Based X|Special Programs - MDA|^BMDS|Defense Of Guam|Ground Based Midcourse||
Golden Dome for America|Defense-wide|Missile defense|||Golden Dome||GOLDEN DOME
Mid-Range Capability (Typhon)|Army|Missiles and munitions|||MID-RANGE CAPABILITY|Strategic Mid-Range Fires||MID-RANGE CAPABILITY|\bTYPHON\b
Defense Autonomous Warfare Group|Defense-wide|Other|||Defense Autonomous Warfare||DEFENSE AUTONOMOUS WARFARE
THAAD|Missile Defense Agency, Army|Missile defense|^THAAD|CNX|THAAD|TERMINAL HIGH ALT||THAAD
Israeli cooperative missile defense|Missile Defense Agency|Missile defense|||Iron Dome|Iron Beam|Israeli Cooperative|Short Range Ballistic Missile Defense|\bArrow\b||
Abrams tank|Army|Ground systems||157,575,460|Abrams||ABRAMS|M1A[12]
Bradley fighting vehicle|Army|Ground systems||128,601|Bradley||BRADLEY
Armored Multi-Purpose Vehicle|Army|Ground systems|^AMPV|471|Armored Multi|AMPV||\bAMPV\b|ARMORED MULTI.PURPOSE
Paladin Integrated Management|Army|Ground systems|^PIM|^Army_PIM|466,A64|Paladin||PALADIN|M109A7
Stryker|Army|Ground systems||299|Stryker||STRYKER
Joint Light Tactical Vehicle|Army, Marine Corps|Ground systems|^JLTV|279|JOINT LIGHT TACTICAL|JLTV||JLTV|JOINT LIGHT TACTICAL
M10 Booker|Army|Ground systems|^Booker|^MPF||Mobile Protected Firepower||MOBILE PROTECTED FIREPOWER|M10 BOOKER
XM30 combat vehicle|Army|Ground systems||850|Manned Ground Vehicle|XM30|Optionally Manned||XM30|OPTIONALLY MANNED FIGHTING
Amphibious Combat Vehicle|Marine Corps|Ground systems|^ACV|472|Amphibious Combat Vehicle||AMPHIBIOUS COMBAT VEHICLE|\bACV\b
Family of Medium Tactical Vehicles|Army|Ground systems||746|Medium Tactical Veh||\bFMTV\b|MEDIUM TACTICAL VEHICLE
Family of Heavy Tactical Vehicles|Army|Ground systems|||Heavy Tactical Vehicles||HEAVY TACTICAL VEHICLE|\bFHTV\b
M88A2 Hercules|Army|Ground systems|^M88|539|M88|HERCULES|Improved Recovery Vehicle||M88A2|HERCULES
Next Generation Squad Weapon|Army|Ground systems|||Next Generation Squad||NEXT GENERATION SQUAD
G/ATOR radar|Marine Corps|Ground systems|^G_?ATOR|386|G/ATOR|Ground/Air Task||G/ATOR|GROUND/AIR TASK
Marine Corps Ground Based Air Defense|Marine Corps|Ground systems|||Ground Based Air Defense||
Naval Strike Missile|Navy, Marine Corps|Missiles and munitions|||Naval Strike Missile||NAVAL STRIKE MISSILE
Next Generation Jammer|Navy|Electronics and C3|^NGJ||Next Generation Jammer||NEXT GENERATION JAMMER|\bNGJ\b
Infrared Search and Track|Navy|Electronics and C3|^IRST||Infrared Search and Track||INFRARED SEARCH AND TRACK
IDECM|Navy|Electronics and C3|^IDECM|418|IDECM|Integrated Defensive Electronic||\bIDECM\b
MIDS|Navy, joint|Electronics and C3|^MIDS|554|\bMIDS\b|Multifunctional Info||\bMIDS\b
Handheld, Manpack, Small Form Fit radios|Army|Electronics and C3|^HMS|385|Handheld Manpack||HANDHELD.{0,3}MANPACK|MANPACK RADIO
CANES|Navy|Electronics and C3||417|CANES||\bCANES\b
WIN-T|Army|Electronics and C3|^WIN_T|349,296|WIN-T|Warfighter Information||WIN-T
National Security Space Launch|Space Force|Space|^NSSL|176|National Security Space Launch|Evolved Expendable||NATIONAL SECURITY SPACE LAUNCH|\bNSSL\b|\bEELV\b
GPS (III, IIIF, OCX, MGUE)|Space Force|Space|^GPS|^OCX|^MGUE|292,166|\bGPS|Global Positioning||\bGPS III|\bGPS OCX|\bMGUE\b
Next-Gen OPIR|Space Force|Space|^Next_Gen_OPIR||OPIR|Next Generation OPIR||NEXT.GEN(ERATION)? OPIR|OVERHEAD PERSISTENT
SBIRS|Space Force|Space|^SBIRS|210|SBIRS|Space Based Infrared||\bSBIRS\b
SDA missile warning and transport layers|Space Force|Space|||Resilient Missile Warning|Space Development Agency|SDA\b|Data Transport Layer||TRANCHE \d (TRANSPORT|TRACKING)|SPACE DEVELOPMENT AGENCY
Evolved Strategic SATCOM|Space Force|Space|^ESS|586|Evolved Strategic SATCOM||EVOLVED STRATEGIC
AEHF and Enhanced Polar System|Space Force|Space|^AEHF|^EPS|121,261|\bAEHF|Advanced EHF|Polar MILSATCOM|Enhanced Polar||\bAEHF\b|ENHANCED POLAR
Protected Tactical SATCOM|Space Force|Space||589,MBA|Protected Tactical||PROTECTED TACTICAL
MUOS and narrowband SATCOM|Space Force, Navy|Space|^MUOS|345|MUOS|Narrowband Satellite|Mobile User Objective||\bMUOS\b
Weather System Follow-on|Space Force|Space|^WSF||Weather System Follow|\bWSF||WEATHER SYSTEM FOLLOW
Wideband Global SATCOM|Space Force|Space|^WGS|326|Wideband (Global|Gapfiller)|\bWGS||WIDEBAND GLOBAL
FAB-T|Space Force|Space|^FAB_T|199|FAB-T|Family of Beyond||FAB-T
Chemical weapons demilitarization|Army|Other|^Chem_Demil|243,285|Chem(ical)? Demil|Chem Demilitarization||
'''
import re,os,json
def seeds(auto=True):
    out=[]
    for l in RAW.strip().splitlines():
        # fields are split by | but patterns hold | too: fixed count from the left (3), SAR patterns start with ^, codes are the first field of codes or empty
        a=l.split('|'); name,svc,grp=a[:3]; r=a[3:]; sar=[]
        while r and r[0].startswith('^') and re.match(r'^\^[A-Z(\[M]',r[0]) and '_' in r[0]+'_' and not re.search(r'[a-z]{4}| |\$',r[0].replace('Fuze','').replace('Next_Gen','').replace('Chem_Demil','').replace('Booker','').replace('Mk21A','').replace('OASuW','').replace('PrSM','')) and len(sar)<3: sar.append(r.pop(0))
        if not sar: r.pop(0)
        codes=[c for c in r.pop(0).split(',') if c]
        k=r.index('') if '' in r else None
        # RQ-4 has a word that is not wanted
        t=r[:k] if k is not None else r; text=r[k+1:] if k is not None else []; no=''
        if name.startswith('RQ-4'): t,no,text=['RQ-4','Global Hawk'],'Modernization',['RQ-?4','GLOBAL HAWK']
        out.append(dict(name=name,svc=svc,grp=grp,sar=[s for s in sar],codes=codes,title='|'.join(t),no=no,text='|'.join(x for x in text if x)))
    f=os.path.expandvars('$WP_WORK/auto.json')               # lines nobody named by hand carry their own name (link.py writes them)
    if auto and os.path.exists(f): out+=json.load(open(f))
    return out
if __name__=='__main__':
    S=seeds(); print(len(S))
    for s in S: print(s['name'],'|',s['sar'],s['codes'],'|',s['title'][:70],'|',s['text'][:50])
