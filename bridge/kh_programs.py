"""The money picture of all weapon programs: lines of accounting, budget, execution, cost, confidence.

Runs the steps in programs/ one after the other and writes eight JSON tables. Read only on all sources.
    python kh_programs.py            all steps
    python kh_programs.py build1     from that step on
Work files: data/programs-work. Result: data/reference/programs/*.json. Amounts in $ millions.
Obligated and spent by program are estimates (the rate of the budget activity in File B) with a certain range.
"""
import os, shutil, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
AI = Path(os.environ.get("KH_AI_DATA") or "/Volumes/AI_DATA")
WORK = Path(os.environ.get("WP_WORK") or AI / "data/programs-work")
OUT = Path(os.environ.get("WP_OUT") or AI / "data/reference/programs")
STEPS = ["sar", "deals", "exec", "recon", "key", "build1", "link", "fit", "listed", "years", "multi", "apply", "exec2", "con", "con2", "gao", "cost", "build2", "extra", "final", "clock", "export"]
KEPT = ["found.json", "estimates.json", "explained.json", "settings.json", "books.json"]      # what the improvement loop keeps (kh_loop.py). It lies beside the tables and goes into every build


def main(first=None):
    WORK.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "KH_AI_DATA": str(AI), "WP_WORK": str(WORK), "WP_OUT": str(OUT), "KH_JBOOK": os.environ.get("KH_JBOOK") or str(AI / "data/reference/jbook.sqlite")}
    if not Path(env["KH_JBOOK"]).exists() or first is None:
        import kh_jbook; kh_jbook.main(2011, 2030)      # new or changed books only
    for n in KEPT:
        shutil.copyfile(OUT / n, WORK / n) if (OUT / n).exists() else None
    for f in (HERE / "programs").glob("*.py"):
        shutil.copyfile(f, WORK / f.name)      # export puts the code beside the numbers
    steps = STEPS[STEPS.index(first):] if first else STEPS
    for s in steps:
        t = time.time(); r = subprocess.run([sys.executable, str(HERE / "programs" / f"{s}.py")], cwd=HERE, env=env, capture_output=True, text=True)
        while s == "sar" and r.returncode == 0 and r.stdout.startswith("more"):      # it reads the reports in portions
            r = subprocess.run([sys.executable, str(HERE / "programs" / f"{s}.py")], cwd=HERE, env=env, capture_output=True, text=True)
        print(f"{s}: {'ok' if r.returncode == 0 else 'FAILED'}, {time.time() - t:.0f} s", flush=True)
        if r.returncode:
            print(r.stderr[-1500:]); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
