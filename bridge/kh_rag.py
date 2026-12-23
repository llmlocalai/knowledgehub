#!/usr/bin/env python3
"""kh_rag.py - look inside one hybrid search. Run with the agent-server venv. Reads only.

It asks the library's own query (tools/knowledge_base.py) one question and shows each stage on its own:
  1 numbers   the question as a row of numbers            2 meaning   the closest cards by those numbers
  3 words     the cards that hold the same words          4 merged    both lists together (reciprocal rank fusion)
  5 ranked    what search really returns, after links, reranker, authority and duplicates
usage: kh_rag.py <question>   -> JSON on stdout"""
import asyncio, json, os, sys, time
AGENT = os.environ.get("KH_AGENT", "/Volumes/AI_DATA/apps/agent-server")
sys.path.insert(0, AGENT); os.chdir(AGENT); os.environ.setdefault("AGENT_KB_TRACE_TAG", "hub-look")


async def main(q: str) -> dict:
    import numpy as np
    from pgvector import HalfVector
    import pgstore
    from tools import knowledge_base as kb
    t = time.time(); vec = await kb.embed_query_q3("DOD-FM", q); t1 = time.time()
    v = np.asarray(vec, dtype=np.float32); v = v / (np.linalg.norm(v) or 1.0)
    schema = pgstore.schema_for("DOD-FM")
    with pgstore.connect() as c:
        c.raw.execute("SET LOCAL statement_timeout = '25s'")
        tsq, how = kb._rare_words(c, schema, q) if kb.lexical_mode() == "rare" else ("", "all words")
        sql = kb._HYBRID_SQL_V2.format(schema=schema, vcol="embedding_q3", dim=1024, tsq=kb._TSQ_GIVEN if tsq else kb._TSQ_AND)
        c.raw.execute(f"SET LOCAL hnsw.ef_search = {kb.EF_SEARCH or 100}"); c.raw.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")
        cur = c.raw.cursor(); cur.execute(sql, {"vec": HalfVector(v.astype(np.float16)), "text": q, "n": 40, "pool": 40, "tsq": tsq, "most": 3000 if tsq else 1000000, "k": kb.RRF_K, "hybrid": True}); rows = cur.fetchall()
    t2 = time.time()
    # (chunk_id, rrf, dense_rank, lexical_rank, source, chunk_index, text, context, cosine)
    card = lambda r: {"path": r[4], "n": r[5], "text": " ".join(str(r[6]).split())[:200], "meaning": r[2], "words": r[3], "alike": round(float(r[8]), 3) if r[8] is not None else None}
    fin = await kb.search_knowledge_base("DOD-FM", q, top_k=5); t3 = time.time()
    first = {(r[4], r[5]): i + 1 for i, r in enumerate(rows)}
    return {"q": q, "how": how, "at": time.time(), "numbers": [round(float(x), 4) for x in vec[:32]], "dims": len(vec), "model": kb.Q3_MODEL,
            "meaning": [card(r) for r in sorted((r for r in rows if r[2]), key=lambda r: r[2])[:5]], "words": [card(r) for r in sorted((r for r in rows if r[3]), key=lambda r: r[3])[:5]],
            "merged": [card(r) for r in rows[:5]], "both": sum(1 for r in rows if r[2] and r[3]), "pool": len(rows),
            "ranked": [{"path": h.get("source"), "n": h.get("chunk"), "text": " ".join(str(h.get("text", "")).split())[:200], "was": first.get((h.get("source"), h.get("chunk"))), "why": h.get("source_authority", "")} for h in fin.get("results", [])],
            "seconds": {"numbers": round(t1 - t, 2), "database": round(t2 - t1, 2), "whole": round(t3 - t2, 2)}, "error": fin.get("error")}


if __name__ == "__main__":
    try:
        out = asyncio.run(main(" ".join(sys.argv[1:]).strip()))
    except Exception as e:  # noqa: BLE001
        out = {"error": f"{type(e).__name__}: {e}"[:300]}
    print("@@KH@@" + json.dumps(out, default=str))
