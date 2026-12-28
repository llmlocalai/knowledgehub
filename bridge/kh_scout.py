#!/usr/bin/env python3
"""kh_scout.py - looks for data that the framework does not have yet. Stdlib only. Runs once a day by itself.
usage: kh_scout.py [n]     asks n questions (default 6), looks at the best finds, writes logs/hub-lab/scout.json

It does not search at random. What it asks comes from what is missing: sights of the onion that stay open, filters that could not be read, records of the field of which the library holds none, and the accounting elements that no held file has.
Where it asks: the catalog of Data.gov and the Federal Register, both made for programs, and the links on official pages that the collector already reads. What it finds is judged by plain code before anyone looks at it:
  official    the file lies on a .gov or .mil address          joins    a sample of the file has contract numbers, Treasury accounts, program elements or budget lines, so it can be linked
  readable    CSV, JSON, Excel, XML                             new      the collector does not have it
A find is a proposal with its sample. It enters the library only with the owner's yes. A question that brings nothing three times rests for a month, and the words that brought a joining file are asked first."""
from __future__ import annotations

import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

import kh_fetch, kh_news as W
from kh_follow_view import load

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA")); LAB = Path(os.environ.get("KH_LAB", AI / "logs/hub-lab")); OUT = LAB / "scout.json"; HERE = Path(__file__).resolve().parent
CATALOG = os.environ.get("KH_CATALOG", "https://api.gsa.gov/technology/datagov/v4/search"); REGISTER = os.environ.get("KH_REGISTER", "https://www.federalregister.gov/api/v1/documents.json")
KEYS = {"contract number": W.PIID, "Treasury account": re.compile(r"\b0?(?:17|21|57|97)-(?:\d{4}/\d{4}-|X-)?\d{4}(?:-\d{3})?\b"), "program element": re.compile(r"\b0[1-9]\d{5}[A-Z]{1,3}\b"), "budget line": re.compile(r"(?i)budget line item|\bBLI\b|line item number"), "account name": re.compile(r"(?i)treasury account|appropriation (?:account|symbol)|federal account"), "UEI": re.compile(r"(?i)\bUEI\b|unique entity")}
MISSING = ["contract funding by appropriation and fiscal year", "obligations by program element", "reprogramming actions defense", "unit identification code defense activity address", "product service code contract", "foreign military sales notifications", "contract subawards defense", "treasury account symbol master list", "inflation indices defense appropriation", "depot maintenance workload weapon system"]


def get(u: str, head=None, most=400000) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": W.UA, **(head or {})}), timeout=45) as r: return r.read(most)


def questions(S: dict) -> list[str]:
    """What is missing, in words that a catalog understands. The ones that helped before come first, the ones that never did rest."""
    Q: list = []
    for f in sorted((LAB / "peel").glob("*.json")) if (LAB / "peel").exists() else []:
        s = load(f, {})
        for x in (s.get("sights") or [])[:8] if isinstance(s, dict) else []:
            m = re.search(r"\d{3}-\d{4}", x["what"])
            if not x["explained"] and m: Q.append({"generic": "program activity obligations", "chain": "undelivered orders balances", "jump": "supplemental appropriation transfer", "over": "appropriation transfer reprogramming", "outside": "appropriation transfer reprogramming"}.get(x["check"], "expired account adjustments") + {"017": " Navy", "021": " Army", "057": " Air Force", "097": " Defense"}[m[0][:3]] if m[0][:3] in ("017", "021", "057", "097") else "")
    for w in HERE.glob("world-*.json"):
        for r in load(w, {}).get("records") or []: Q.append(re.sub(r"\([^)]*\)|,.*", "", r["name"]).strip() + " data")
    Q = [q for q in dict.fromkeys([*MISSING, *Q]) if q]; A = S.get("asked", {}); rest = lambda q: A.get(q, {}).get("empty", 0) >= 3 and time.time() - A[q]["at"] < 30 * 86400
    return sorted((q for q in Q if not rest(q)), key=lambda q: (-A.get(q, {}).get("joined", 0) if time.time() - A.get(q, {}).get("at", 0) > 7 * 86400 else 1, A.get(q, {}).get("at", 0)))


def catalog(q: str) -> list[dict]:
    """The catalog wants every word to be there, so a long question finds nothing. Then it is asked with two words at a time."""
    out = page(q); w = [x for x in re.findall(r"[a-z]{4,}", q.lower()) if x not in ("data", "with", "from", "list", "fiscal", "year")]
    for a, b in [(a, b) for i, a in enumerate(w) for b in w[i + 1:]][:5]:
        if len(out) >= 10: break
        time.sleep(1); out += page(f"{a} {b}")
    return list({x["title"]: x for x in out}.values())


def neighbours(S: dict, n=4) -> list[dict]:
    """Official pages point to each other. The pages that the collector already reads are looked at in turn, and links to official sites it does not know are candidates."""
    try: L = json.loads((kh_fetch.COLL / "sources.json").read_text()); L = L.get("sources", L)
    except (OSError, ValueError): return []
    host = lambda u: (urllib.parse.urlparse(u).hostname or "").lower(); U = sorted({x[k] for x in L for k in ("index_url",) if str(x.get(k, "")).startswith("http")}); know = {host(u) for u in re.findall(r"https?://[^\s\"']+", json.dumps(L))}; seen = S.setdefault("pages", {}); out: dict = {}
    for u in sorted(U, key=lambda u: seen.get(u, 0))[:n]:
        seen[u] = time.time()
        try:
            if not W.allowed(get(f"https://{host(u)}/robots.txt").decode("utf-8", "replace"), urllib.parse.urlparse(u).path or "/"): continue
            time.sleep(2); t = get(u, most=3_000_000).decode("utf-8", "replace")
        except (OSError, ValueError): continue
        for a, x in re.findall(r'<a\b[^>]*href="(https?://[^"#]+)"[^>]*>(.*?)</a>', t, re.S):
            x = " ".join(re.sub(r"<[^>]+>|&\w+;", " ", x).split())
            if len(x) > 8 and re.search(r"\.(?:gov|mil)$", host(a)) and host(a) not in know: out.setdefault(host(a), {"title": f"{x[:120]} ({host(a)})", "about": x, "who": host(a), "changed": "", "files": [{"url": a, "kind": "page"}], "from": "link on " + host(u)})
    return list(out.values())


def page(q: str) -> list[dict]:
    r = json.loads(get(f"{CATALOG}?{urllib.parse.urlencode({'q': q, 'per_page': 15, 'org_type': 'Federal Government'})}", {"X-Api-Key": kh_fetch.key() or "DEMO_KEY"}, 6_000_000)); out = []
    for x in r.get("results") or []:
        d = x.get("dcat") or {}; L = [{"url": z.get("downloadURL") or z.get("accessURL") or "", "kind": str(z.get("mediaType") or z.get("format") or "")} for z in d.get("distribution") or [] if isinstance(z, dict)]
        out.append({"title": str(x.get("title"))[:200], "about": re.sub(r"<[^>]+>|\s+", " ", str(x.get("description") or ""))[:600], "who": str((x.get("organization") or {}).get("name") or "")[:100], "changed": str(d.get("modified") or "")[:10], "files": [z for z in L if z["url"].startswith("http")][:8], "from": "Data.gov"})
    return out


def register(q: str) -> list[dict]:
    r = json.loads(get(f"{REGISTER}?{urllib.parse.urlencode([('conditions[term]', q), ('conditions[agencies][]', 'defense-department'), ('per_page', 5), ('order', 'relevance'), ('fields[]', 'title'), ('fields[]', 'abstract'), ('fields[]', 'html_url'), ('fields[]', 'publication_date')])}"))
    return [{"title": x["title"][:200], "about": (x.get("abstract") or "")[:600], "who": "Federal Register", "changed": x.get("publication_date") or "", "files": [{"url": x["html_url"], "kind": "text"}], "from": "Federal Register"} for x in r.get("results") or []]


def judge(x: dict, have: str) -> dict:
    """Before anything is opened: official, readable, about our field, not here yet."""
    t = f"{x['title']} {x['about']}"; u = [z["url"] for z in x["files"]]; host = lambda a: urllib.parse.urlparse(a).hostname or ""
    x["official"] = any(re.search(r"\.(gov|mil)$", host(a)) for a in u); x["machine"] = next((z["url"] for z in x["files"] if re.search(r"csv|json|excel|xls|xml|zip", z["kind"] + z["url"].lower()[-6:], re.I)), ""); x["words"] = sorted({w.lower() for w in re.findall(r"(?i)\b(?:defense|army|navy|air force|contract\w*|obligation\w*|appropriation\w*|budget\w*|treasury|weapon\w*|procurement|acquisition|account\w*|expenditure\w*|outlay\w*)\b", t)})
    x["held"] = any(a.lower().rstrip("/") in have for a in u); ours = bool(re.search(r"(?i)\b(?:defense|defence|department of war|dod|army|navy|air force|marine|military|usaspending|weapon)", f"{t} {x['who']}")); x["score"] = 2 * x["official"] + 2 * bool(x["machine"]) + min(4, len(x["words"])) + (1 if ours else -3) - 9 * x["held"]; return x


def probe(x: dict) -> None:
    """The first part of the file: does it hold a key that joins it with what is here?"""
    u = x["machine"]; p = urllib.parse.urlparse(u)
    try:
        try: rb = get(f"{p.scheme}://{p.netloc}/robots.txt").decode("utf-8", "replace")
        except urllib.error.HTTPError as e: rb = "User-agent: *\nDisallow: /" if e.code in (401, 403) else ""
        if not W.allowed(rb, p.path or "/"): x["probe"] = "The site closes this file to programs."; return
        time.sleep(1); b = get(u, most=300000)
        if b[:2] == b"PK": x["probe"] = "A packed file. It has to be opened by the collector."; return
        t = b.decode("utf-8", "replace"); J = {k: len(set(m if isinstance(m, str) else m[0] for m in r.findall(t))) for k, r in KEYS.items()}; x["joins"] = {k: v for k, v in J.items() if v}; x["columns"] = [c.strip(' "\ufeff')[:40] for c in t.splitlines()[0].split(",")][:40] if t.strip() and not t.lstrip().startswith(("{", "[", "<")) else []; x["probe"] = "The sample holds " + ", ".join(f"{v} times {k}" for k, v in x["joins"].items()) + "." if x["joins"] else "The sample holds no key that joins it with the files here."
    except urllib.error.HTTPError as e: x["probe"] = f"The site answered {e.code}. It is not asked again." 
    except (OSError, ValueError) as e: x["probe"] = f"Could not be opened: {type(e).__name__}."


def run(n=6) -> dict:
    t0 = time.time(); S = load(OUT, {}); S.setdefault("asked", {}); S.setdefault("finds", {}); said = []; src = kh_fetch.COLL / "sources.json"; have = src.read_text(errors="replace").lower() if src.exists() else ""; new = []
    for q in questions(S)[:n]:
        got = []
        for f in (catalog, register):
            try: got += f(q)
            except (OSError, ValueError, KeyError) as e: said.append(f"{f.__name__}: {type(e).__name__} {getattr(e, 'code', '')}".strip())
            time.sleep(1)
        k = [judge(x, have) for x in got]; k = [x for x in k if x["score"] >= 6 and x["official"] and x["title"] not in S["finds"]]
        for x in sorted(k, key=lambda x: -x["score"])[:3]:
            if x["machine"]: probe(x)
            x["for"], x["at"] = q, time.time(); S["finds"][x["title"]] = x; new.append(x)
        a = S["asked"].setdefault(q, {"empty": 0, "joined": 0}); a["at"] = time.time(); a["empty"] = 0 if k else a["empty"] + 1; a["joined"] += sum(bool(x.get("joins")) for x in k)
    for x in neighbours(S):
        judge(x, have)
        if x["official"] and x["words"] and not x["held"] and x["title"] not in S["finds"]:
            x["for"], x["at"], x["probe"] = "official pages point to it", time.time(), "A page, not a file. It has to be looked at."; S["finds"][x["title"]] = x; new.append(x)
    F = sorted(S["finds"].values(), key=lambda x: (-len(x.get("joins") or {}), -x["score"], -x["at"])); S["finds"] = {x["title"]: x for x in F[:200]}; S.update(at=time.time(), notes=list(dict.fromkeys(said))[:5], text=f"Scout: {len(S['asked'])} questions asked so far, {len(S['finds'])} sources kept, {sum(bool(x.get('joins')) for x in F)} of them hold a key that joins them with the files here. {len(new)} are new today." + (f" Trouble: {'; '.join(dict.fromkeys(said))}." if said else ""))
    OUT.parent.mkdir(parents=True, exist_ok=True); t = OUT.with_suffix(".tmp"); t.write_text(json.dumps(S, ensure_ascii=False, indent=1)); t.replace(OUT); return {"text": S["text"], "new": [x["title"] for x in new], "seconds": round(time.time() - t0, 1)}


if __name__ == "__main__":
    try: o = run(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 6)
    except Exception as e: o = {"error": f"{type(e).__name__}: {e}"[:300]}  # noqa: BLE001
    print("@@KH@@" + json.dumps(o))
