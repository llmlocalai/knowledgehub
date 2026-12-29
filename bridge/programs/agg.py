import sys; sys.path.insert(0,'.')
import kh_tables as K,duckdb,time,os,re
T=K.Tables(); f,s=T.files('contracts'); t0=time.time()
d=duckdb.connect(os.path.expandvars('$WP_WORK/w.duckdb')); d.execute("set memory_limit='2GB'; set threads=4; set temp_directory='/tmp/duck'")
d.execute("create table if not exists prog(fy int, code varchar, pname varchar, claim varchar, tas varchar, usd double, n bigint, k bigint, src int)")
ys={}
for x in f: ys.setdefault(int(re.findall(r'/fy=(\d{4})/',x)[0]),[]).append(x)
have={r[0] for r in d.execute("select distinct src from prog").fetchall()}
for y in sorted(ys,reverse=True):
    if y in have: continue
    if time.time()-t0>140: break
    d.execute(f"insert into prog select action_date_fiscal_year::int, coalesce(dod_acquisition_program_code,''), any_value(dod_acquisition_program_description), '', coalesce(treasury_accounts_funding_this_award,''), sum(federal_action_obligation::double), count(*), count(distinct award_id_piid), {y} from read_parquet({ys[y]}, union_by_name=true) where awarding_agency_code='097' or funding_agency_name ilike '%defense%' group by 1,2,5")
    print(y,len(ys[y]),round(time.time()-t0),flush=True)
print('left',sorted(set(ys)-{r[0] for r in d.execute("select distinct src from prog").fetchall()}))
