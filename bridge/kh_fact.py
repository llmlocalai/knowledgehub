#!/usr/bin/env python3
"""kh_fact.py - the gold fact table. A fact goes in only with its paragraph, its exact words and a yes from the owner.

  draft <paragraph ids, comma>   the specialist writes facts from those paragraphs, then six checks run (agent-server venv)
  recheck                        after a new master list: does every gold fact still rest on the same words?

Six checks, five of them plain code:  quote  the copied words are in the paragraph      numbers  every number in the fact is in the paragraph
  edition  the paragraph is in the current edition     reading  the paragraph itself passed its reading checks
  limits  words such as must, may, only, except are not lost     judge  a second AI from another family agrees the paragraph says it
quote or numbers fails -> thrown out.  Anything else fails -> look again.  All pass -> ready for the owner.  Only the owner makes it gold."""
from __future__ import annotations

import hashlib, json, os, re, sqlite3, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh_ref  # noqa: E402

DB = kh_ref.OUT / "facts.sqlite"
ROWS = kh_ref.AI / "logs/hub-lab/rows.jsonl"
DDL = """CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, at REAL, fact TEXT, quote TEXT, question TEXT, key TEXT, ref TEXT, edition TEXT, vol TEXT, ch TEXT, part INT, num TEXT, page INT, para_sha TEXT,
  checks TEXT, state TEXT, why TEXT, writer TEXT, judge TEXT, decided REAL, note TEXT, taught INT DEFAULT 0, UNIQUE(fact, ref));"""
LIMITS = ("must", "shall", "may not", "not", "only", "except", "unless", "may", "should")


def connect():
    kh_ref.OUT.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=20); c.executescript(DDL); c.row_factory = sqlite3.Row
    return c


def norm(t: str) -> str:
    t = t.lower().replace("’", "'").replace("“", '"').replace("”", '"').replace("\u2011", "-")
    return re.sub(r"[^a-z0-9$%.§'-]+", " ", t).strip()


def numbers(t: str) -> set[str]:
    return {x.strip(".,").replace(",", "") for x in re.findall(r"\d[\d,.]*", t)} - {""}


def has(word: str, t: str) -> bool:
    return bool(re.search(rf"\b{re.escape(word)}\b", t.lower()))


def model(role: str, system: str, user: str) -> tuple[object, str]:
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "kh_model.py"), role], input=json.dumps([{"role": "system", "content": system}, {"role": "user", "content": user}]), capture_output=True, text=True, timeout=1000)
    v = json.loads(next((l for l in reversed(r.stdout.splitlines()) if l.startswith("@@KH@@")), '@@KH@@{"error": "the model helper failed"}')[6:])
    if v.get("error"):
        raise RuntimeError(v["error"])
    t = re.sub(r"<think>.*?</think>", "", v["text"], flags=re.S); m = re.search(r"\{.*\}|\[.*\]", t, re.S)
    try:
        return json.loads(m[0]) if m else {}, v.get("model", role)
    except ValueError:
        return {}, v.get("model", role)


def rules(f: dict, p) -> dict:
    """The checks plain code can do. True is a pass."""
    text = f"{p['title']}. {p['text']}"; q, src = str(f.get("quote", "")), norm(text); fact = str(f.get("fact", ""))
    lost = [w for w in LIMITS if has(w, q) and not has(w, fact) and not (w == "may" and has("may not", q)) and not (w in ("must", "shall") and re.search(r"\b(must|shall|requires?|required|has to|have to|is to|are to)\b", fact.lower())) and not (w in ("not", "may not") and re.search(r"\b(not|never|no|cannot|prohibit\w*|without|neither)\b|n't", fact.lower()))
            and not (w == "may" and re.search(r"\b(can|allow\w*|permit\w*|authori[sz]\w*)\b", fact.lower()))]
    return {"quote": len(norm(q).split()) >= 5 and norm(q) in src, "numbers": numbers(fact) <= numbers(text) | numbers(p["num"]) | {p["vol"]}, "edition": p["edition"] == "current", "reading": bool(p["ok"]), "limits": not lost}


def decide(ck: dict) -> tuple[str, str]:
    """The decision tree, in the order the page draws it."""
    if not ck["quote"]: return "out", "the copied words are not in the paragraph"
    if not ck["numbers"]: return "out", "a number in the fact is not in the paragraph"
    if not ck["edition"]: return "look", "the paragraph is from an older edition"
    if not ck["reading"]: return "look", "the paragraph itself did not pass its reading checks"
    if not ck["limits"]: return "look", "a limit such as must, only or except may be lost"
    if ck.get("judge") is None: return "look", "the second AI did not answer"
    if not ck["judge"]: return "look", "the second AI says the paragraph does not state this"
    return "ready", "passed six checks"


def draft(ids: list[int]) -> int:
    made = {"ready": 0, "look": 0, "out": 0}
    for pid in ids[:12]:
        p = kh_ref.one(pid)
        if not p:
            print(f"paragraph {pid} is not in the master list"); continue
        ref = kh_ref.ref(p); print(f"{ref}, page {p['page']}: {p['title'][:70]}", flush=True)
        got, writer = model("specialist", 'You turn one paragraph of a regulation into standalone facts. Use only this paragraph. Keep every condition, limit and number, and keep must, may, only and except as written. Each fact is read alone, without the paragraph: name what it is about and when it applies, never "this paragraph" or a bare "any amount" or "such funds". '
                            'Copy the exact words that prove each fact. Add one question the fact answers and the shortest key that proves an answer right. Reply with JSON only: {"facts": [{"fact": "...", "quote": "copied exactly", "question": "...", "key": "..."}]}. Three facts at most. If the paragraph states no rule, definition, amount or duty, reply {"facts": []}.',
                            f"{ref}\nTitle: {p['title']}\n\n{p['text'][:6000]}")
        rows = [f for f in (got.get("facts") if isinstance(got, dict) else got) or [] if isinstance(f, dict) and f.get("fact")][:3]
        if not rows:
            print("  no fact in it"); continue
        ck = [rules(f, p) for f in rows]; ask = [i for i, c in enumerate(ck) if c["quote"] and c["numbers"]]; judge = ""
        if ask:
            try:
                v, judge = model("checker", 'You check facts against one paragraph. For each fact answer yes only if the paragraph alone states it, with nothing added, dropped or changed. Look hard for a lost condition or a wrong subject. Each fact is read alone, so also answer no when it sounds wider than the paragraph, because it does not name the kind of account, fund, person or case the paragraph is about. Reply with JSON only: {"verdicts": [{"n": 1, "ok": true, "why": "..."}]}',
                                 f"Paragraph {p['num']}, {p['title']}:\n{p['text'][:6000]}\n\nFacts:\n" + "\n".join(f"{i + 1}. {rows[i]['fact']}" for i in ask))
                for x in (v.get("verdicts") if isinstance(v, dict) else []) or []:
                    i = int(x.get("n", 0)) - 1
                    if i in ask: ck[i]["judge"] = x.get("ok") is True; ck[i]["judge_why"] = str(x.get("why", ""))[:240]
            except Exception as e:  # noqa: BLE001
                print(f"  the second AI did not answer: {str(e)[:120]}")
        c = connect()
        with c:
            for f, k in zip(rows, ck):
                st, why = decide(k); made[st] += 1
                c.execute("INSERT INTO facts(at,fact,quote,question,key,ref,edition,vol,ch,part,num,page,para_sha,checks,state,why,writer,judge) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(fact,ref) DO UPDATE SET checks=excluded.checks, why=excluded.why, state=CASE WHEN facts.state IN ('gold','no') THEN facts.state ELSE excluded.state END",
                          (time.time(), str(f["fact"])[:900], str(f.get("quote", ""))[:900], str(f.get("question", ""))[:400], str(f.get("key", ""))[:120], ref, p["edition"], p["vol"], p["ch"], p["part"], p["num"], p["page"], p["sha"], json.dumps(k), st, why, writer, judge))
                print(f"  {'READY ' if st == 'ready' else 'LOOK  ' if st == 'look' else 'OUT   '} {str(f['fact'])[:150]}\n         {why}", flush=True)
        c.close()
    print(f"DONE {made['ready']} ready for you, {made['look']} to look at again, {made['out']} thrown out")
    return 0


def mark(fid: int, yes: bool, note: str) -> dict:
    """Only the owner's button reaches this. A yes also becomes a study card for the model, split by paragraph so an exam card never trains."""
    c = connect(); r = c.execute("SELECT * FROM facts WHERE id=?", (fid,)).fetchone()
    if not r:
        c.close(); raise ValueError("that fact is not in the table")
    if yes and r["state"] == "out":
        c.close(); raise ValueError("its words are not in the paragraph, so it cannot be gold")
    if yes and r["state"] == "look" and len(note.strip()) < 5:
        c.close(); raise ValueError("a check failed on this one. Say in the note why it is right anyway")
    taught = r["taught"]
    if yes and not taught and r["question"] and r["key"] and norm(r["key"]) in norm(r["quote"]):
        n = int(hashlib.md5(f"{r['vol']}|{r['ch']}|{r['num'].split('.')[0]}".encode()).hexdigest(), 16) % 10
        ROWS.parent.mkdir(parents=True, exist_ok=True)
        with open(ROWS, "a", encoding="utf-8") as f:
            f.write(json.dumps({"question": r["question"], "answer": r["fact"], "quote": r["quote"], "key": r["key"], "ref": r["ref"], "set": "exam" if n == 0 else "valid" if n == 1 else "train", "topic": "gold facts", "flow": f"fact-{fid}", "at": time.strftime("%Y-%m-%d")}) + "\n")
        taught = 1
    with c:
        c.execute("UPDATE facts SET state=?, decided=?, note=?, taught=? WHERE id=?", ("gold" if yes else "no", time.time(), note[:400], taught, fid))
    c.close()
    return {"id": fid, "state": "gold" if yes else "no"}


def recheck() -> int:
    c = connect(); m = kh_ref.connect(ro=True); n = bad = 0
    with c:
        for r in c.execute("SELECT * FROM facts WHERE state='gold'").fetchall():
            n += 1
            p = m.execute("SELECT * FROM paras WHERE edition=? AND vol=? AND ch=? AND part=? AND num=?", (r["edition"], r["vol"], r["ch"], r["part"], r["num"])).fetchone()
            if not p or (p["sha"] != r["para_sha"] and norm(r["quote"]) not in norm(f"{p['title']}. {p['text']}")):
                bad += 1; c.execute("UPDATE facts SET state='look', why=? WHERE id=?", ("the regulation changed under this fact", r["id"]))
                print(f"changed: {r['ref']}: {r['fact'][:120]}")
    print(f"DONE {n} gold facts checked, {bad} moved back to look again")
    return 0


def table(limit=150) -> dict:
    if not DB.exists():
        return {"counts": {}, "rows": []}
    c = connect()
    n = {r[0]: r[1] for r in c.execute("SELECT state, COUNT(*) FROM facts GROUP BY state")}
    rows = [{**{k: r[k] for k in ("id", "at", "fact", "quote", "question", "key", "ref", "page", "state", "why", "writer", "judge", "decided", "note", "taught")}, "checks": json.loads(r["checks"] or "{}")}
            for r in c.execute("SELECT * FROM facts ORDER BY CASE state WHEN 'ready' THEN 0 WHEN 'look' THEN 1 WHEN 'gold' THEN 2 ELSE 3 END, id DESC LIMIT ?", (limit,))]
    c.close()
    return {"counts": n, "rows": rows}


def cards(q: str, n=2) -> list[dict]:
    """Gold facts that share most of a question's words. Search puts them first."""
    if not DB.exists():
        return []
    stop = set("the a an of for to in is are what how does do and or when can be on it with that this by from as at which who".split())
    w = {x for x in norm(q).split() if x not in stop and len(x) > 2}
    if len(w) < 2:
        return []
    c = connect(); got = []
    for r in c.execute("SELECT id, fact, quote, question, ref, page FROM facts WHERE state='gold'"):
        t = set(norm(f"{r['fact']} {r['question']}").split()); s = len(w & t) / len(w)
        if s >= .6: got.append((s, r))
    c.close()
    return [{"source": f"{r['ref']}, page {r['page']}", "chunk": f"gold-{r['id']}", "text": f"{r['fact']} Exact words: \"{r['quote']}\"", "relevance": round(s, 2), "source_authority": "gold fact, approved by the owner"} for s, r in sorted(got, key=lambda x: -x[0])[:n]]


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    sys.exit(draft([int(x) for x in a[0].split(",")]) if cmd == "draft" else recheck())
