import sys; sys.path.insert(0,'.')
import duckdb,os,pickle,json,types,kh_line as KL
d=duckdb.connect(os.path.expandvars('$WP_WORK/w.duckdb')); d.execute("set memory_limit='2GB'")
d.execute("create or replace view fb as select fy,period,fa,tas,park,case when fy=2026 then null else code end code,act,undelivered,opening from fb0")
T=types.SimpleNamespace(db=d); K=KL.keys(T,2026); print('keys',len(K))
json.dump({f'{a}|{k}':v for (a,k),v in K.items()},open(os.path.expandvars('$WP_WORK/keys.json'),'w'))
d.execute("create or replace table km(fa varchar,park varchar,c varchar,how varchar)"); d.executemany("insert into km values(?,?,?,?)",[(a,k,v[0],v[3]) for (a,k),v in K.items()])
# since FY2026 a row may stand once under each activity key: count once
d.execute("""create or replace table ex as with x as (select fy,fa,tas,b,e,a.dr,a.park,case when fy=2026 then coalesce(km.c,'????') else code end ba,obl,deob,outl,oc,defc,undelivered from fb0 a left join km using(fa,park) where b>=2021 or (fa='017-1612') )
 select fa,tas,b,e,ba,fy,sum(obl) filter(dr='D') obl,sum(deob) filter(dr='D') deob,sum(outl) filter(dr='D') outl,sum(obl) filter(dr='R') robl from x group by all""")
print(d.execute("select round(sum(obl) filter(ba='????')/1e9,2),round(sum(obl)/1e9,2) from ex where fy=2026").fetchall())
A=('017-1506','017-1507','017-1508','017-1611','017-1612','017-1810','017-1109','021-2031','021-2032','021-2033','021-2034','021-2035','057-3010','057-3011','057-3020','057-3021','057-3022','057-3080','097-0300','017-1319','021-2040','057-3600','057-3620','097-0400','097-0360','097-0390')
print(d.execute(f"select fa,round(sum(obl)/1e9,2),round(sum(obl) filter(ba='????')/1e9,2) from ex where fy=2026 and fa in {A} group by 1 having sum(obl) filter(ba='????')<>0").fetchall())
# check of whole rows doubled
print(d.execute("select fa,sum(obl)/1e9 from fb0 where fy=2026 and fa in ('057-3010','017-1611') group by 1").fetchall(), d.execute("select fa,sum(obl)/1e9 from fa0 where fy=2026 and fa in ('057-3010','017-1611') group by 1").fetchall())
