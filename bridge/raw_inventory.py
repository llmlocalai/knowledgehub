#!/usr/bin/env python3
"""raw_inventory.py: detailed inventory and integrity check of the raw store.

Writes <AI_DATA>/logs/raw-inventory.json for the KnowledgeHub "Raw store" pages.
Stdlib only. Read-only: it never moves, renames or deletes anything.

For every raw domain (_raw/<NN-domain>):
  files, bytes, newest file, file types, fiscal years seen in paths, subfolders (two levels),
  example paths, zero-byte files, truncated PDFs (no %%EOF) and zips (no end record),
  partial downloads (.part/.stale/.crdownload), and a check against the collector ledger
  (_collector/state.json): every ledger entry under the domain must exist with its bytes,
  and with --full its SHA-256.
For the J-book store (11-Budget-Justification) also:
  the catalog check against _catalog/tracking.csv (exact path + SHA-256 for every row),
  the failed rows with their notes, fiscal year x organization counts, organization x
  appropriation counts, and budget cycle counts.

Hashes are cached by (path, size, mtime) in logs/raw-inventory-hashcache.json, so re-runs
only read files that changed.

  python3 raw_inventory.py            size checks for the ledger, full SHA-256 for J-books
  python3 raw_inventory.py --full     also SHA-256 every collector-ledger file
  --root /path/to/AI_DATA             (default $KH_AI_DATA or /Volumes/AI_DATA)
"""
import argparse, collections, csv, hashlib, json, os, re, sys, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--root", default=os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
ap.add_argument("--full", action="store_true")
ap.add_argument("--out")
a = ap.parse_args()

AI = Path(a.root)
DEVICE_AI = "/Volumes/AI_DATA"            # paths shown in the UI are the Mac's own paths
BANK = AI / "knowledge-bank/DOD-FM-Knowledge-Bank"
RAW = BANK / "_raw"
JB = RAW / "11-Budget-Justification"
OUT = Path(a.out) if a.out else AI / "logs/raw-inventory.json"
CACHE_F = AI / "logs/raw-inventory-hashcache.json"
T0 = time.time()

def dev(p: Path) -> str:
    return DEVICE_AI + str(p)[len(str(AI)):]

try:
    CACHE = json.loads(CACHE_F.read_text())
except Exception:
    CACHE = {}

def sha(p: Path, st) -> str:
    k = dev(p)
    c = CACHE.get(k)
    if c and c[0] == st.st_size and c[1] == int(st.st_mtime):
        return c[2]
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(4 << 20), b""):
            h.update(b)
    CACHE[k] = [st.st_size, int(st.st_mtime), h.hexdigest()]
    return CACHE[k][2]

def tail_ok(p: Path, size: int, ext: str):
    if size == 0:
        return True
    try:
        with open(p, "rb") as f:
            f.seek(max(0, size - (2048 if ext == ".pdf" else 66000)))
            b = f.read()
    except OSError:
        return False
    if ext == ".pdf":
        return b"%%EOF" in b
    return b"PK\x05\x06" in b or b"PK\x06\x06" in b

NAMEYEAR = re.compile(r"(?<![0-9])(19[89][0-9]|20[0-3][0-9])(?![0-9])")
STAMP = re.compile(r"_20[0-9]{2}-[0-9]{2}-[0-9]{2}(?=\.[A-Za-z0-9]+$)")
FY = re.compile(r"(?<![0-9])FY[ _-]?((?:19|20)\d\d)(?![0-9])", re.I)
PARTIAL = (".part", ".stale", ".crdownload", ".download", ".tmp")
SUPPORT = {"_catalog", "_tools", "_derived", "_lexar-logs", "_large", "_Consolidated-Years"}

# ---------------------------------------------------------------- collector ledger
ledger = collections.defaultdict(list)          # domain -> [(path, bytes, sha)]
src_by_domain = collections.defaultdict(list)
try:
    state = json.loads((BANK / "_collector/state.json").read_text())
    for url, e in state.get("urls", {}).items():
        p = e.get("path") or ""
        if "/_raw/" not in p or e.get("alias_of"):
            continue
        dom = p.split("/_raw/", 1)[1].split("/")[0]
        ledger[dom].append((p, e.get("bytes"), e.get("sha256")))
    srcs = json.loads((BANK / "_collector/sources.json").read_text())
    srcs = srcs.get("sources", srcs) if isinstance(srcs, dict) else srcs
    sst = state.get("sources", {})
    for s in srcs:
        dest = str(s.get("dest", ""))
        if "_raw/" in dest or s.get("raw"):
            dom = dest.split("_raw/", 1)[-1].split("/")[0]
            st = sst.get(s.get("id"), {})
            src_by_domain[dom].append({"id": s.get("id"), "title": s.get("title") or s.get("name") or s.get("id"),
                                       "health": st.get("health"), "last_run": st.get("last_run"),
                                       "total_files": st.get("total_files")})
except Exception as e:  # noqa: BLE001
    print("ledger read failed:", e, file=sys.stderr)

# ---------------------------------------------------------------- walk each domain
domains = []
for d in sorted(RAW.iterdir()):
    if not d.is_dir() or d.name.startswith("."):
        continue
    files = bytes_ = 0
    sfiles = sbytes = 0
    newest = 0
    ext = collections.Counter(); years = collections.defaultdict(lambda: [0, 0]); nyears = collections.defaultdict(lambda: [0, 0])
    l1 = collections.defaultdict(lambda: [0, 0]); l2 = collections.defaultdict(lambda: [0, 0])
    zero, trunc, partial = [], [], []
    present = {}
    big = []
    for dp, dn, fn in os.walk(d):
        dn[:] = [x for x in dn if not x.startswith(".") and x != "__pycache__"]
        rel = Path(dp).relative_to(d).parts
        for f in fn:
            if f.startswith("."):
                continue
            p = Path(dp) / f
            try:
                st = p.stat()
            except OSError:
                continue
            files += 1; bytes_ += st.st_size; newest = max(newest, st.st_mtime)
            e = p.suffix.lower() or "(none)"
            if any(f.endswith(x) for x in PARTIAL):
                partial.append({"path": dev(p), "bytes": st.st_size, "modified": int(st.st_mtime)})
                continue
            k1 = rel[0] if rel else "(top level)"
            if rel and rel[0] in SUPPORT and d.name == "11-Budget-Justification":
                sfiles += 1; sbytes += st.st_size; files -= 1; bytes_ -= st.st_size
                l1[k1][0] += 1; l1[k1][1] += st.st_size
                continue
            ext[e] += 1
            l1[k1][0] += 1; l1[k1][1] += st.st_size
            if len(rel) >= 2:
                k2 = f"{rel[0]}/{rel[1]}"; l2[k2][0] += 1; l2[k2][1] += st.st_size
            if not (rel and rel[0] in SUPPORT):
                m = FY.search(str(p.relative_to(d)))
                if m:
                    y = years[m.group(1)]; y[0] += 1; y[1] += st.st_size
                ys = NAMEYEAR.findall(STAMP.sub("", f))
                if ys:
                    y = nyears[ys[0]]; y[0] += 1; y[1] += st.st_size
            if st.st_size == 0:
                zero.append(dev(p))
            elif e in (".pdf", ".zip", ".xlsx", ".docx", ".pptx") and not tail_ok(p, st.st_size, e):
                trunc.append({"path": dev(p), "bytes": st.st_size})
            present[str(p)] = st
            if len(big) < 5 or st.st_size > big[-1][0]:
                big.append((st.st_size, dev(p))); big.sort(reverse=True); big = big[:5]
    # ledger check
    led = ledger.get(d.name, [])
    lm, lsz, lsha, lok = [], 0, 0, 0
    arch = twin = 0
    per_path = collections.defaultdict(set)
    for p, b, h in led:
        per_path[p].add(h)
    overwritten = sorted(p for p, hs in per_path.items() if len(hs) > 1)
    by_size = collections.defaultdict(list)
    for q, st in present.items():
        by_size[st.st_size].append(q)
    live_size = collections.defaultdict(list)       # same domain in the live bank, for twins kept there
    if led and (BANK / d.name).is_dir():
        for dp2, dn2, fn2 in os.walk(BANK / d.name):
            for f2 in fn2:
                q = Path(dp2) / f2
                try:
                    live_size[q.stat().st_size].append(q)
                except OSError:
                    pass
    in_live = 0
    recovered = 0
    for p, b, h in led:
        if p in overwritten and b is not None and h and any(sha(Path(q), present[q]) == h for q in by_size.get(int(b), [])):
            recovered += 1
    for p, b, h in led:
        lp = str(AI) + p[len(DEVICE_AI):] if p.startswith(DEVICE_AI) else p
        st = present.get(lp)
        if st is None:
            relp = p.split("/_raw/", 1)[1] if "/_raw/" in p else ""
            if any((BANK / "_archive/duplicates" / c / "_raw" / relp).exists() for c in ("exact", "content")):
                arch += 1; continue
            if b is not None and h and any(sha(Path(q), present[q]) == h for q in by_size.get(int(b), [])):
                twin += 1; continue
            if b is not None and h and any(sha(q, q.stat()) == h for q in live_size.get(int(b), [])):
                in_live += 1; continue
            lm.append(p); continue
        if p in overwritten:
            continue
        if b is not None and int(b) != st.st_size:
            lsz += 1; continue
        if a.full and h and sha(Path(lp), st) != h:
            lsha += 1; continue
        lok += 1
    domains.append({
        "id": d.name, "path": dev(d), "files": files, "bytes": bytes_, "newest": int(newest) or None,
        "types": dict(ext.most_common()),
        "years": {k: {"files": v[0], "bytes": v[1]} for k, v in sorted(years.items())},
        "name_years": {k: {"files": v[0], "bytes": v[1]} for k, v in sorted(nyears.items())},
        "folders": [{"path": k, "files": v[0], "bytes": v[1]} for k, v in sorted(l1.items(), key=lambda kv: -kv[1][1])],
        "subfolders": [{"path": k, "files": v[0], "bytes": v[1]} for k, v in sorted(l2.items(), key=lambda kv: -kv[1][1])[:60]],
        "largest": [{"path": p, "bytes": s} for s, p in big],
        "integrity": {"zero_byte": zero[:50], "zero_byte_count": len(zero), "truncated": trunc[:50],
                      "truncated_count": len(trunc), "partial": partial},
        "support": {"files": sfiles, "bytes": sbytes},
        "ledger": {"entries": len(led), "verified": lok, "missing": len(lm), "size_mismatch": lsz,
                   "archived": arch, "kept_as_duplicate": twin, "kept_in_live": in_live,
                   "overwritten_paths": len(overwritten), "overwritten_versions": sum(len(per_path[p]) - 1 for p in overwritten),
                   "overwritten_examples": [p for p in overwritten[:20]],
                   "overwritten_entries": sum(1 for p, _, _ in led if p in overwritten), "overwritten_recovered": recovered,
                   "sha_mismatch": lsha, "sha_checked": bool(a.full), "missing_examples": lm[:20]},
        "sources": sorted(src_by_domain.get(d.name, []), key=lambda s: str(s["id"])),
    })

# ---------------------------------------------------------------- J-book catalog
jbook = None
TR = JB / "_catalog/tracking.csv"
if TR.exists():
    rows = list(csv.DictReader(open(TR, encoding="utf-8-sig")))
    on_disk = {}
    for dp, dn, fn in os.walk(JB):
        rel = Path(dp).relative_to(JB).parts
        if not rel or not rel[0].startswith("FY"):
            continue
        for f in fn:
            if not f.startswith("."):
                on_disk[str(Path(dp, f).relative_to(JB))] = Path(dp, f)
    ok = 0; missing = []; mism = []; expected = set()
    fy_org = collections.defaultdict(collections.Counter); org_app = collections.defaultdict(collections.Counter)
    cycles = collections.Counter(); failed = []
    for r in rows:
        if r["status"] != "downloaded":
            failed.append({"id": r["id"], "fy": r["fy"], "cycle": r["cycle"], "org": r["org"], "name": r["new_name"],
                           "url": r["source_url"], "http": r["http_status"], "note": r["notes"]})
            continue
        rel = str(Path(r["local_dir"].replace("\\", "/")).relative_to("library") / r["new_name"])
        expected.add(rel)
        p = on_disk.get(rel)
        if p is None:
            missing.append(rel); continue
        st = p.stat()
        if st.st_size != int(r["bytes"] or -1) or sha(p, st) != r["sha256"]:
            mism.append(rel); continue
        ok += 1
        parts = rel.split("/")
        fy_org[parts[0]][parts[1]] += 1
        org_app[parts[1]][parts[2] if len(parts) > 3 else "(org root)"] += 1
        cycles[r["cycle"] or "?"] += 1
    extra = sorted(set(on_disk) - expected)
    jbook = {
        "root": dev(JB),
        "template": "FY<year>/<NN_Organization>/<NN_Appropriation>/FY<year>_<cycle>_<org>_<approp>_<title>.<ext>",
        "example": "FY2027/02_Army/30_Procurement/FY2027_PB_ARMY_PROC_Aircraft-Procurement-Army.pdf",
        "catalog": {"file": dev(TR), "entries": len(rows), "downloaded": len(expected), "failed": len(failed),
                    "verified": ok, "missing": len(missing), "mismatch": len(mism), "not_in_catalog": len(extra),
                    "missing_examples": missing[:20], "mismatch_examples": mism[:20], "not_in_catalog_examples": extra[:20]},
        "failed": failed,
        "fy_org": {k: dict(v) for k, v in sorted(fy_org.items())},
        "org_approp": {k: dict(sorted(v.items())) for k, v in sorted(org_app.items())},
        "cycles": dict(cycles.most_common()),
        "support": [{"path": dev(JB / s), "files": sum(len(f) for _, _, f in os.walk(JB / s))}
                    for s in ("_catalog", "_tools", "_derived", "_lexar-logs") if (JB / s).exists()],
    }

out = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "root": dev(RAW), "full_hash": bool(a.full),
       "seconds": round(time.time() - T0), "domains": domains, "jbook": jbook,
       "totals": {"files": sum(x["files"] for x in domains), "bytes": sum(x["bytes"] for x in domains)}}
OUT.parent.mkdir(parents=True, exist_ok=True)
tmp = OUT.with_suffix(".tmp"); tmp.write_text(json.dumps(out, separators=(",", ":"))); tmp.replace(OUT)
CACHE_F.write_text(json.dumps(CACHE, separators=(",", ":")))
print(json.dumps({"out": dev(OUT), "domains": len(domains), "files": out["totals"]["files"], "seconds": out["seconds"],
                  "jbook_verified": jbook and jbook["catalog"]["verified"]}))
