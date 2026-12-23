#!/usr/bin/env python3
"""kh_books.py - the shipbuilding books, from the raw store into the searchable library, with a table reader in front.

A budget table that is cut into cards as plain text loses its columns: the number stays, and which ship it belongs to is gone. This reader
takes the ship cost sheets (Exhibit P-5c) apart by the place of each word on the page and writes one sentence for each value: which ship, which
book, which line, how much. A sheet is written only when its own sums prove that it was read right: the parts add up to the printed total.
Which ship stands in a column is read from the production schedule (Exhibit P-27) of the same book, not from a list in this file.

  read     read every book and say what was proven. Changes nothing in the library
  load     copy the books and their cards into the library, file them, give them their numbers, count them
  count    count what the library holds and write data/reference/scn-indexed.json"""
from __future__ import annotations

import json, os, re, shutil, subprocess, sys, time
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
BANK = AI / "knowledge-bank/DOD-FM-Knowledge-Bank"
RAW = BANK / "_raw/11-Budget-Justification"
REL = "11-Budget-Justification/02_Procurement/Navy-Shipbuilding-SCN"
OUT = BANK / REL
DONE = AI / "data/reference/scn-indexed.json"
AGENT = AI / "apps/agent-server"
MONEY = re.compile(r"[\d,]*\d\.\d{3}")


def books() -> list[Path]:
    return sorted(RAW.glob("FY20*/03_Navy-MarineCorps/30_Procurement/FY*_PB_NAVY_PROC_Shipbuilding-and-Conversion-Navy.pdf"))


def lines(page) -> list[list]:
    """The words of a page as printed lines, left to right."""
    out: list = []
    for w in sorted(page.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if out and abs(out[-1][0] - y) < 2.6:
            out[-1][1].append(w)
        else:
            out.append([y, [w]])
    return [sorted(ws, key=lambda w: w[0]) for _, ws in out]


def ships(text: str) -> list[tuple[str, int]]:
    """(hull, fiscal year) from a production schedule. A hull line is letters and a number; its year is the next line that is only a year."""
    ls, out = [x.strip() for x in text.splitlines()], []
    a = next((i for i, x in enumerate(ls) if x == "Delivery Date"), None)
    for i, x in enumerate(ls[a + 1:] if a is not None else []):
        m = re.fullmatch(r"([A-Z][A-Z\-]{1,8}(?:\(X\)|\(R\))? ?\d{1,4})(?: ?\(\d+\)| ?\*+)*", x)
        if m:
            y = next((z for z in ls[a + 2 + i:a + 7 + i] if re.fullmatch(r"(19|20)\d\d", z)), None)
            if y:
                out.append((m[1], int(y)))
    return out


def sheet(page) -> tuple[list, list]:
    """(columns, rows) of one cost sheet. A column is (year, x). A row is (label, {column number: (value, printed)})."""
    ls = lines(page)
    head = next((l for l in ls if re.fullmatch(r"(?:FY (?:19|20)\d\d ?)+", " ".join(w[4] for w in l) + " ")), None)
    if not head:
        return [], []
    cols = [(int(w[4]), (w[0] + w[2]) / 2) for w in head if re.fullmatch(r"\d{4}", w[4])]
    rows = []
    for l in ls:
        num = [w for w in l if MONEY.fullmatch(w[4])]
        label = " ".join(w[4] for w in l if not re.fullmatch(r"[\d,.\-]+|\(†\)", w[4]) or re.fullmatch(r"(19|20)\d\d", w[4])).strip()
        if num and label:
            got: dict = {}
            for w in num:
                got.setdefault(min(range(len(cols)), key=lambda k: abs(cols[k][1] - (w[0] + w[2]) / 2)), []).append(w[4])
            rows.append((label, {k: (float(v[0].replace(",", "")), v[0]) for k, v in got.items() if len(v) == 1}))
    return cols, rows


def read(f: Path) -> dict:
    """Every ship of one book: what its cost sheet says, and what proves it."""
    import pymupdf
    fy, out, bad, sched, seen = int(f.name[2:6]), [], [], {}, {}
    with pymupdf.open(f) as d:
        text = [p.get_text() for p in d]
        li = [(re.search(r"^LI (\w+) - (.+)$", t, re.M) or [None, "", ""]) for t in text]
        for t, m in zip(text, li):
            if "Exhibit P-27, " in t:
                sched.setdefault(m[1], []).extend(ships(t))
        for i, t in enumerate(text):
            if "Exhibit P-5c, Ship Cost Analysis" not in t:
                continue
            cols, rows = sheet(d[i])
            if not cols:
                bad.append(f"page {i + 1}: no heads"); continue
            key = (li[i][1], tuple(cols_y for cols_y, _ in cols))
            if any(r[0].startswith("Total Ship Estimate") for r in rows) or key not in seen:
                seen[key] = {"li": li[i][1], "name": li[i][2].strip(), "page": i + 1, "cols": cols, "rows": rows}
            else:                                            # a long sheet goes on on the next page
                seen[key]["rows"] = seen[key]["rows"] + rows
    for (_, _), s in seen.items():
        for k, (y, _) in enumerate(s["cols"]):
            v = [(lab, *c[k]) for lab, c in s["rows"] if k in c]
            total = next((x for lab, x, _ in v if lab.startswith("Total Ship Estimate")), None)
            parts = []                                       # every line above the total, whatever it is called
            for lab, x, _ in v:
                if lab.startswith("Total Ship Estimate"): break
                parts.append(x)
            less = [x for lab, x, _ in v if lab.startswith("Less ")]
            net = next((x for lab, x, _ in v if lab.startswith("Net P-1")), None)
            hulls = list(dict.fromkeys(h for h, z in sched.get(s["li"], []) if z == y))
            if total is None or not total:
                continue
            if abs(sum(parts) - total) > .0045:
                bad.append(f"page {s['page']}: {s['name']} FY {y}, the parts give {sum(parts):,.3f} and the page prints {total:,.3f}"); continue
            out.append({"book": fy, "li": s["li"], "name": s["name"], "page": s["page"], "year": y, "hulls": hulls, "rows": [(lab, p) for lab, _, p in v], "net": net is not None and bool(less) and abs(total - sum(less) - net) < .0065})
    return {"book": fy, "file": f, "ships": out, "bad": bad}


def cards(r: dict) -> str:
    """One short passage per ship and subject, each sentence complete on its own, so no cut can part a number from its ship."""
    b, L = r["book"], [f"# FY{r['book']} President's Budget, Shipbuilding and Conversion, Navy: ship cost sheets", "",
                       f"Read by plain code from {r['file'].name}. Dollars are then-year, in millions. In every sheet the parts add up to the printed total.", ""]
    for s in r["ships"]:
        one = s["hulls"][0] if len(s["hulls"]) == 1 else ""
        who = one or f"{s['name']}, FY{s['year']} ship" + (f"s {', '.join(s['hulls'])}" if s["hulls"] else "")
        tail = f"(Exhibit P-5c, line {s['li']}, page {s['page']})"
        put = lambda t, rows: L.extend([f"## {who}: {t}, FY{b} President's Budget", "", f"{who} ({s['name']}, funded in FY{s['year']}). Source: FY{b} Navy shipbuilding book {tail}.", ""] + [f"- {who}, FY{b} President's Budget: {lab} ${val} million." for lab, val in rows] + [""]) if rows else None
        put("ship cost analysis, total ship estimate and its parts", [x for x in s["rows"] if not x[0].startswith(("Less", "Net", "Plus", "Full", "Total Obligation"))])
        put("advance procurement by year", [x for x in s["rows"] if x[0].startswith("Less Advance")])
        put("later full funding, cost to complete and net", [x for x in s["rows"] if x[0].startswith(("Less", "Net", "Plus", "Full", "Total Obligation")) and not x[0].startswith("Less Advance")])
    return "\n".join(L) + "\n"


def build(write: bool, say=print) -> list[dict]:
    got = []
    for f in books():
        r = read(f)
        got.append(r)
        n = sum(len(s["rows"]) for s in r["ships"])
        say(f"FY{r['book']}: {len(r['ships'])} ships, {n} values proven by their sums" + (f", {len(r['bad'])} columns left out" if r["bad"] else "") if r["ships"] or r["bad"] else f"FY{r['book']}: an older form without this sheet. The book itself goes in")
        for x in r["bad"]:
            say(f"   left out: {x}")
        if write:
            OUT.mkdir(parents=True, exist_ok=True)
            t = OUT / f.name
            if not t.exists() or t.stat().st_size != f.stat().st_size:
                shutil.copy2(f, t)
            if r["ships"]:
                c = OUT / f"{f.stem}.cards.md"
                new = cards(r)
                if not c.exists() or c.read_text(encoding="utf-8") != new:
                    c.write_text(new, encoding="utf-8")
    return got


def count(say=print) -> dict:
    """What the library really holds, from its own table. Run with the agent-server venv."""
    sys.path.insert(0, str(AGENT)); os.chdir(AGENT)
    import pgstore
    with pgstore.connect() as c:
        rows = c.execute("SELECT rel_path, status, chunks FROM kb.files WHERE collection = ? AND rel_path LIKE ?", ("DOD-FM", REL + "/%")).fetchall()
        q = c.execute("SELECT count(*) AS n, count(embedding_q3) AS e FROM kb_dodfm.chunks WHERE NOT retired AND source LIKE ?", (REL + "/%",)).fetchone()
    ok = [r for r in rows if r["status"] == "indexed"]
    out = {"at": time.time(), "books": sum(r["rel_path"].endswith(".pdf") for r in ok), "card_files": sum(r["rel_path"].endswith(".cards.md") for r in ok), "cards": q["n"], "numbered": q["e"], "not_read": [r["rel_path"].split("/")[-1] for r in rows if r["status"] != "indexed"][:20]}
    DONE.parent.mkdir(parents=True, exist_ok=True); DONE.write_text(json.dumps(out, indent=1))
    say(f"DONE {out['books']} of {len(books())} books and {out['card_files']} table files are searchable: {out['cards']:,} cards, {out['numbered']:,} with their numbers")
    return out


def load() -> int:
    build(True)
    py = sys.executable
    for what, cmd in (("Reading and filing", ["kb_sync.py", "--bank", "DOD-FM", "--max-minutes", "60"]), ("Giving the new cards their numbers", ["nightly/embed_backfill.py", "--collection", "DOD-FM", "--max", "40000"])):
        print(f"{what} ...", flush=True)
        if subprocess.call([py, *cmd], cwd=AGENT):
            print(f"ERROR {what} did not finish. Start this again, it goes on where it stopped"); return 1
    return 0 if count()["books"] >= len(books()) else 1


if __name__ == "__main__":
    a = sys.argv[1:2]
    if a == ["read"]: sys.exit(0 if build(False) else 1)
    if a == ["cards"]: sys.exit(0 if build(True) else 1)
    if a == ["count"]: count(); sys.exit(0)
    if a == ["load"]: sys.exit(load())
    sys.exit(__doc__)
