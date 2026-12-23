#!/usr/bin/env python3
"""kh_words.py - repair the word half of hybrid search, and keep the repair only when the sealed questions say it helps. Run with the agent-server venv.

The word half wants every word of a question on one card. A full question therefore finds nothing by words, and only its meaning is searched.
The new way asks for the rarest words of the question (tools/knowledge_base.py, _rare_words). Rare is counted in a sample of the library.

  count    count in how many cards of a sample each word stands (table word_df)
  trial    sit both ways through the sealed questions, the same questions in the same order. The new way goes live when it wins more than luck
           explains and takes no more than half as long again. Otherwise nothing changes. Result: data/reference/search-words.json
  off      go back to the old way"""
from __future__ import annotations

import asyncio, contextlib, io, json, os, statistics, sys, time
from math import comb
from pathlib import Path

AI = Path(os.environ.get("KH_AI_DATA", "/Volumes/AI_DATA"))
AGENT = Path(os.environ.get("KH_AGENT", str(AI / "apps/agent-server")))
ON, OUT = AI / "data/reference/search-words.on", AI / "data/reference/search-words.json"
SETS = (("main", "questions in plain words"), ("cite", "questions that name a rule"), ("define", "questions that ask what a term means"))
SLOWER = 1.5


def luck(won: int, lost: int) -> float:
    """How likely is it to win at least this many of the changed questions when the change does nothing?"""
    n = won + lost
    return sum(comb(n, k) for k in range(won, n + 1)) / 2 ** n if n else 1.0


def judge(old: list[dict], new: list[dict]) -> dict:
    """Question by question: found in the first ten, the same passage in another copy counts."""
    a, z = [bool(x["same10"]) for x in old], [bool(x["same10"]) for x in new]
    won, lost = sum(q and not p for p, q in zip(a, z)), sum(p and not q for p, q in zip(a, z))
    s0, s1 = statistics.median(x["seconds"] for x in old), statistics.median(x["seconds"] for x in new)
    r = {"n": len(a), "before": sum(a), "after": sum(z), "won": won, "lost": lost, "luck": round(luck(won, lost), 4), "first_before": sum(x["rank"] == 1 for x in old), "first_after": sum(x["rank"] == 1 for x in new), "seconds": [round(s0, 2), round(s1, 2)]}
    r["keep"] = r["luck"] <= .05 and s1 <= max(s0 * SLOWER, s0 + .5)
    r["why"] = ("it wins more than luck explains" if r["keep"] else f"it takes {s1:.1f} s against {s0:.1f} s" if r["luck"] <= .05 else "the gain is no more than luck gives" if won > lost else "it does not find more")
    return r


def count_words() -> int:
    import pgstore
    t = time.time()
    with pgstore.connect() as c:
        s = pgstore.schema_for("DOD-FM")
        c.raw.execute("SET LOCAL statement_timeout = '40min'")
        c.raw.execute(f"DROP TABLE IF EXISTS {s}.word_df")
        c.raw.execute(f"""CREATE TABLE {s}.word_df AS SELECT word, ndoc AS n FROM ts_stat($q$SELECT to_tsvector('english', coalesce(context, '') || ' ' || text)
                          FROM {s}.chunks TABLESAMPLE SYSTEM (4) REPEATABLE (7) WHERE NOT retired$q$)""")
        n = c.raw.execute(f"SELECT count(*) FROM {s}.chunks TABLESAMPLE SYSTEM (4) REPEATABLE (7) WHERE NOT retired").fetchone()[0]
        c.raw.execute(f"INSERT INTO {s}.word_df VALUES ('', %s)", (n,))
        c.raw.execute(f"ALTER TABLE {s}.word_df ADD PRIMARY KEY (word)")
        k = c.raw.execute(f"SELECT count(*) FROM {s}.word_df").fetchone()[0]
    print(f"{k:,} words counted in a sample of {n:,} cards, {time.time() - t:.0f} s", flush=True)
    return 0


def sit(ev, kb, gold: str, way: str) -> list[dict]:
    kb.LEXICAL_MODE = way
    real, k = kb.search_knowledge_base, [0]
    async def counted(coll, q, **kw):
        r = await real(coll, q, **kw); k[0] += 1
        if k[0] % 10 == 0: print(f"  {k[0]} questions", file=sys.stderr, flush=True)
        return r
    kb.search_knowledge_base = counted
    before = set((ev.OUT / "runs").glob("*"))
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            asyncio.run(ev.run(f"words-{way}", None, "DOD-FM", gold))
    finally:
        kb.search_knowledge_base = real
    f = max(set((ev.OUT / "runs").glob("*")) - before, key=lambda p: p.stat().st_mtime)
    return json.loads(f.read_text())["items"]


def trial() -> int:
    import pgstore
    with pgstore.connect() as c:
        have = c.raw.execute(f"SELECT to_regclass('{pgstore.schema_for('DOD-FM')}.word_df')").fetchone()[0]
    if not have:
        count_words()
    import retrieval_eval as ev
    from tools import knowledge_base as kb
    old, new, by = [], [], {}
    for g, say in SETS:
        a, z = [], []
        for way, into in (("and", a), ("rare", z)):
            print(f"{say}, {'all words' if way == 'and' else 'rarest words'} ...", flush=True)
            into += sit(ev, kb, g, way)
        by[g] = {"say": say, **judge(a, z)}
        print(f"  {by[g]['before']} of {by[g]['n']} before, {by[g]['after']} after", flush=True)
        old += a; new += z
    r = {"at": time.time(), **judge(old, new), "sets": by}
    if any(x["lost"] - x["won"] >= 4 for x in by.values()):
        r.update(keep=False, why="one kind of question gets worse")
    was = ON.exists()
    ON.parent.mkdir(parents=True, exist_ok=True)
    if r["keep"]:
        ON.write_text(time.strftime("%Y-%m-%d %H:%M") + f": {r['before']} to {r['after']} of {r['n']}\n")
    elif was:
        ON.unlink()
    r["on"] = ON.exists()
    OUT.write_text(json.dumps(r, indent=1))
    print(f"DONE {r['before']} of {r['n']} before, {r['after']} after. It won {r['won']} questions and lost {r['lost']}. {'The new way is live' if r['on'] else 'The old way stays'}: {r['why']}.")
    return 0


if __name__ == "__main__":
    a = (sys.argv[1:] or [""])[0]
    if a == "off":
        ON.unlink(missing_ok=True); print("DONE the old way answers again"); sys.exit(0)
    sys.path[:0] = [str(AGENT), str(AGENT / "nightly")]; os.chdir(AGENT)
    if a == "count": sys.exit(count_words())
    if a == "trial": sys.exit(trial())
    sys.exit(__doc__)
