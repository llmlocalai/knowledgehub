#!/usr/bin/env python3
"""kh_crosswalk.py - a table that tells another system (Foundry) what each file of a set really is. Changes no file of the set.
usage: kh_crosswalk.py [CATALOG.csv of the set] [out.csv]      the catalogue needs the columns folder, file, bytes, sha256
A file is matched with the original in the bank by its bytes, never by its name. What has no match is read on its own."""
from __future__ import annotations
import csv, hashlib, json, os, re, sys
from pathlib import Path
import kh_identity as K
I, AI = K.I, K.AI
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else AI / "git/l0l1/CATALOG.csv"; OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else AI / "data/reference/foundry-identity.csv"
c = I.db(ro=True); by: dict = {}; J = I.laws_known(c)
for r in c.execute("SELECT * FROM cards"): by.setdefault((r["size"], Path(r["path"]).suffix.lower()), []).append(dict(r))
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest(); mem: dict = {}; rows = []; n = {"matched by bytes": 0, "read on its own": 0, "no text": 0}
for r in csv.DictReader(open(SRC, encoding="utf-8-sig")):
    L = by.get((int(r["bytes"] or 0), Path(r["file"]).suffix.lower()), []); L.sort(key=lambda x: ({"proven": 0, "plain": 1, "unread": 2, "wrong": 3}[x["verdict"]], x["path"].startswith("_raw/") is False))
    o = None
    for x in L:
        if x["path"] not in mem:
            try: mem[x["path"]] = sha(I.BANK / x["path"])
            except OSError: mem[x["path"]] = ""
        if mem[x["path"]] == r["sha256"]: o = x; break
    if o: n["matched by bytes"] += 1
    else:
        p = SRC.parent / r["folder"] / r["file"]; t, how = I.first(p, r["file"]) if p.exists() and p.stat().st_size > 1000 else ("", "no file"); rel = ("_raw/11-Budget-Justification/" if re.match(r"FY\d{4}_", r["file"]) else "") + r["file"]
        o = I.card(rel, t, how, J); o["money_fy"] = json.dumps(o["money_fy"]); n["read on its own"] += 1; n["no text"] += how in ("no file", "no text")
    if o.get("path") and Path(o["path"]).name != r["file"]:      # the set may still carry an old name: it is that name that has to be judged
        d = c.execute("SELECT old FROM renamed WHERE new = ? AND old LIKE ?", (o["path"], "%/" + r["file"])).fetchone(); p = I.BANK / o["path"]; t, how = I.first(p, o["path"])
        k = I.card(d[0] if d else str(Path(o["path"]).with_name(r["file"])), t, how, J, I.made(p)); o = {**o, "verdict": k["verdict"] if k["verdict"] == "wrong" else o["verdict"], "why": k["why"] if k["verdict"] == "wrong" else o["why"], "name": Path(o["path"]).name}
    v = o["verdict"]
    rows.append({"folder": r["folder"], "file": r["file"], "what it is": o["label"], "is it law": "yes" if o["law"] else "no", "standing": o["standing"], "kind": o["kind"], "fiscal year of the paper": o["fy"] or "", "fiscal years named on its first pages": ", ".join(map(str, sorted(json.loads(o["money_fy"] or "[]")))),
                 "day signed or printed": o.get("day") or "", "public law": o.get("pl") or "", "name proven by the paper": {"proven": "yes", "plain": "the name claims nothing", "unread": "not yet", "wrong": "NO"}[v], "why not": o["why"] if v in ("wrong", "unread") else "", "right name": "" if o["name"] in (None, r["file"]) else o["name"], "may prove an enacted amount": "yes" if o["law"] else "no", "sha256": r["sha256"]})
OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", encoding="utf-8-sig", newline="") as f: w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(json.dumps({**n, "files": len(rows), "law": sum(r["is it law"] == "yes" for r in rows), "wrong name": sum(r["name proven by the paper"] == "NO" for r in rows), "not proven": sum(r["name proven by the paper"] == "not yet" for r in rows), "new name": sum(bool(r["right name"]) for r in rows), "out": str(OUT)}))
