#!/usr/bin/env python3
"""kh_paper.py - follow one real paper through the library. Run with the agent-server venv. Reads Postgres, writes nothing.
usage: kh_paper.py <words from its title, or its path>   -> JSON on stdout"""
import json, os, re, sys
AGENT = os.environ.get("KH_AGENT", "/Volumes/AI_DATA/apps/agent-server")
sys.path.insert(0, AGENT); os.chdir(AGENT)


def main(words: str) -> dict:
    import pgstore
    with pgstore.connect() as c:
        cur = c.raw.cursor()
        cur.execute("SET statement_timeout = '20s'")
        cur.execute("SET default_transaction_read_only = on")
        ok = "collection = 'DOD-FM' AND status = 'indexed' AND chunks BETWEEN 8 AND 6000"
        terms = [t for t in re.findall(r"[A-Za-z0-9.-]{2,}", words)][:8]
        where = "".join(" AND rel_path ILIKE %s" for _ in terms) or " AND rel_path LIKE '%%.pdf' AND chunks BETWEEN 20 AND 600"
        cur.execute(f"SELECT rel_path, bytes, chunks, extractor, chunker, updated_at FROM kb.files WHERE {ok}{where} ORDER BY (rel_path = %s) DESC, updated_at DESC LIMIT 6",
                    [f"%{t}%" for t in terms] + [words])
        rows = [tuple(r) for r in cur.fetchall()]
        if not rows:
            return {"error": "no searchable paper has those words in its title or folder"}
        path, size, n, ext, chk, at = rows[0]
        start = min(max(0, n // 4), max(0, n - 4))
        cur.execute("SELECT chunk_id, chunk_index, text, context, embedding_q3::text FROM kb_dodfm.chunks WHERE source = %s AND NOT retired AND chunk_index >= %s AND length(text) > 200 AND text NOT LIKE '%%.....%%' ORDER BY chunk_index LIMIT 4", (path, start))
        cards, vec, vid = [], None, ""
        for cid, i, text, ctx, v in cur.fetchall():
            nums = [float(x) for x in v.strip("[]").split(",")] if v else []
            cards.append({"n": i, "text": str(text)[:700], "where": str(ctx or "")[:200], "numbers": [round(x, 4) for x in nums[:24]], "dims": len(nums)})
            if v and vec is None and len(str(text)) > 200:
                vec, vid = v, cid
        near = []
        if vec:
            dims = len(vec.split(","))
            try:
                cur.execute(f"SELECT source, chunk_index, text, 1 - (embedding_q3 <=> %s::halfvec({dims})) FROM (SELECT * FROM kb_dodfm.chunks WHERE NOT retired ORDER BY embedding_q3 <=> %s::halfvec({dims}) LIMIT 40) x", (vec, vec))
                seen = {path}
                for s, i, t, d in cur.fetchall():
                    if s not in seen and len(near) < 3:
                        seen.add(s); near.append({"path": s, "n": i, "text": str(t)[:260], "score": round(float(d), 3)})
            except Exception:  # noqa: BLE001  (the neighbours are extra)
                pass
        return {"path": path, "bytes": size, "chunks": n, "extractor": ext, "chunker": chk, "indexed": at.timestamp() if at else None, "cards": cards, "of": vid, "near": near, "more": [r[0] for r in rows[1:]]}


if __name__ == "__main__":
    try:
        out = main(" ".join(sys.argv[1:]).strip())
    except Exception as e:  # noqa: BLE001
        out = {"error": f"{type(e).__name__}: {e}"[:300]}
    print("@@KH@@" + json.dumps(out, default=str))
