#!/usr/bin/env python3
"""kh_exam.py - run the library's own search exam and count along. Run with the agent-server venv.
It changes nothing in nightly/retrieval_eval.py: it stands in front of the search, prints each question as it passes, and says the result in plain words."""
import asyncio, contextlib, io, json, os, sys
from pathlib import Path
AGENT = Path(os.environ.get("KH_AGENT", "/Volumes/AI_DATA/apps/agent-server"))


def words(s: dict, before: dict) -> str:
    was = f" The last nightly run: {before['hit@10']:.0%}." if before else ""
    copy = f" In {s['same@10']:.0%} the right text was there, counting other copies of it." if "same@10" in s else ""
    return (f"DONE the right card was first for {s['hit@1']:.0%} of {s['n']} questions and in the first ten for {s['hit@10']:.0%}.{was}{copy} A search took {s['p50_seconds']} s."
            f"\nOur line is 65% in the first ten. " + ("It passes." if s["hit@10"] >= .65 else "It does not pass. Undo your last change and run this again."))


def main() -> int:
    sys.path[:0] = [str(AGENT), str(AGENT / "nightly")]; os.chdir(AGENT)
    import retrieval_eval as ev
    from tools import knowledge_base as kb
    n = len(json.loads(ev.gold_path("DOD-FM", "main").read_text())["items"]); real, k = kb.search_knowledge_base, [0]
    before = {}
    with contextlib.suppress(OSError):
        for l in (ev.OUT / "history.jsonl").read_text().splitlines():
            with contextlib.suppress(ValueError):
                r = json.loads(l)
                if (r.get("collection"), r.get("gold"), r.get("variant")) == ("DOD-FM", "main", "nightly"): before = r
    async def counted(coll, q, **kw):
        r = await real(coll, q, **kw); k[0] += 1
        print(f"{k[0]} of {n}  {q[:90]}", file=sys.stderr, flush=True)
        return r
    kb.search_knowledge_base = counted
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = asyncio.run(ev.run("hub", None))
    s = json.loads(next(l for l in reversed(out.getvalue().splitlines()) if l.startswith("{")))
    print(words(s, before), flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
