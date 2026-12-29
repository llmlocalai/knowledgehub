import sys,os,re,time; sys.path.insert(0,'.'); sys.path.insert(0,os.path.expandvars('$WP_WORK'))
import duckdb, kh_tables as K; from seed import seeds
T=K.Tables(); f,s=T.files('contracts'); S=seeds(); t0=time.time()
codes=sorted({c for x in S for c in x['codes']}|{'505'}); rx='|'.join(f"(?:{x['text']})" for x in S if x['text'])
d=duckdb.connect(os.path.expandvars('$WP_WORK/w.duckdb')); d.execute("set memory_limit='2500MB'; set threads=4; set temp_directory='/tmp/duck'")
d.execute("drop table if exists ct"); d.execute("create table if not exists ct(fy int,piid varchar,parent varchar,code varchar,base varchar,txt varchar,mp varchar,tas varchar,acts varchar,who varchar,office varchar,fund varchar,usd double,n bigint,src int)")
ys={}
for x in f: ys.setdefault(int(re.findall(r'/fy=(\d{4})/',x)[0]),[]).append(x)
have={r[0] for r in d.execute("select distinct src from ct").fetchall()}
for y in sorted(ys,reverse=True):
    if y in have: continue
    if time.time()-t0>float(os.environ.get("WP_LIMIT") or 1e9): break
    q=rx.replace("'","''")
    # the words of the largest action speak for the contract. Before, one was taken at random, and two runs on the same data differed
    d.execute(f"""insert into ct select action_date_fiscal_year::int, award_id_piid, coalesce(parent_award_id_piid,''), coalesce(dod_acquisition_program_code,''), left(max(struct_pack(a:=abs(coalesce(federal_action_obligation::double,0)),t:=coalesce(prime_award_base_transaction_description,''))).t,300), left(max(struct_pack(a:=abs(coalesce(federal_action_obligation::double,0)),t:=coalesce(transaction_description,''))).t,200), max(struct_pack(a:=abs(coalesce(federal_action_obligation::double,0)),t:=coalesce(concat_ws(' ',major_program,program_acronym),''))).t, coalesce(treasury_accounts_funding_this_award,''), max(struct_pack(a:=abs(coalesce(federal_action_obligation::double,0)),t:=coalesce(program_activities_funding_this_award,''))).t, max(struct_pack(a:=abs(coalesce(federal_action_obligation::double,0)),t:=coalesce(recipient_name,''))).t, max(struct_pack(a:=abs(coalesce(federal_action_obligation::double,0)),t:=coalesce(awarding_office_name,''))).t, max(struct_pack(a:=abs(coalesce(federal_action_obligation::double,0)),t:=coalesce(funding_sub_agency_name,''))).t, sum(federal_action_obligation::double), count(*), {y}
     from read_parquet({ys[y]}, union_by_name=true) where (awarding_agency_code='097' or funding_agency_name ilike '%defense%') and (dod_acquisition_program_code in ({','.join("'"+c+"'" for c in codes)}) or regexp_matches(concat_ws(' ',prime_award_base_transaction_description,transaction_description,major_program,program_acronym),'{q}','i')) group by 1,2,3,4,8""")
    print(y,round(time.time()-t0),flush=True)
print('left',sorted(set(ys)-{r[0] for r in d.execute("select distinct src from ct").fetchall()})); print(d.execute("select count(*),sum(usd)/1e9 from ct").fetchall())
