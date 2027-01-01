#!/usr/bin/env python3
"""kh_search.py - one knowledge query for the KnowledgeHub bridge. Run with the agent-server venv.
usage: kh_search.py <claims|kb> <collection> <query>   -> JSON on stdout"""
import asyncio, json, os, sys
AGENT = os.environ.get("KH_AGENT", "/Volumes/AI_DATA/apps/agent-server")
sys.path.insert(0, AGENT); os.chdir(AGENT)

async def main(mode, coll, q):
    if mode == "claims":
        from tools.recall_claims import recall_claims
        return await recall_claims(q, domain=coll, k=8)
    from tools.knowledge_base import search_knowledge_base
    r = await search_knowledge_base(coll, q, top_k=8)
    for p in r.get("results", []):
        p.pop("_rank_score", None)
        if isinstance(p.get("text"), str): p["text"] = p["text"][:1600]
    return r

if __name__ == "__main__":
    mode, coll, q = sys.argv[1], sys.argv[2], " ".join(sys.argv[3:])
    try:
        out = asyncio.run(main(mode, coll, q))
    except Exception as e:  # noqa: BLE001
        out = {"error": f"{type(e).__name__}: {e}"}
    print(json.dumps(out, default=str))
