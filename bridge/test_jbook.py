"""Checks of kh_jbook.py against the P-1 and R-1: the same line, the same request, from two different papers."""
import os, sqlite3, sys
from pathlib import Path
R = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")) / "data/reference"; ro = lambda f: sqlite3.connect(f"file:{R / f}?mode=ro", uri=True); J, L = ro("jbook.sqlite"), ro("loa.sqlite"); bad = 0
for pb in range(2018, 2028):
    B = {(a[:4], l.strip()): v for a, l, v in J.execute("select appn,line,max(value) from item join money on item=id and project='' and measure in('ProgramElementFunding','TotalObligationAuthority') and fy=pb and pb=? group by 1,2", (pb,))}
    S = [(m, b, r) for m, b, r in L.execute('select "A3 main account","B4 budget line",sum(request) from lines where fy=? group by 1,2', (pb,)) if r and r > 0 and (m, str(b).strip()) in B]
    q = sum(abs(B[(m, str(b).strip())] * 1e6 - r) <= max(1e5, .002 * r) for m, b, r in S) / max(1, len(S)); good = len(S) > 1000 and q > .95; bad += not good; print("ok  " if good else "FAIL", pb, len(S), "lines,", f"{q:.1%} equal")
print("all right" if not bad else f"{bad} wrong"); sys.exit(bool(bad))
