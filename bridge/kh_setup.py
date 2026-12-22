#!/usr/bin/env python3
"""kh_setup.py - what is installed on this Mac and what is not: apps, Python libraries, models, repos, keys, start files. Read-only.
Key values are never read out: a key counts as set when its line has something after the equals sign."""
from __future__ import annotations

import os, re, shutil
from pathlib import Path

APPS = [  # name, what it is for, how to tell, how to get it, needed
    ("Homebrew", "Installs the other command-line programs.", ["/opt/homebrew/bin/brew"], "https://brew.sh", True),
    ("Ollama", "Runs the big local AI models.", ["/Applications/Ollama.app", "/opt/homebrew/bin/ollama", "/usr/local/bin/ollama"], "https://ollama.com/download", True),
    ("PostgreSQL", "The database behind the library: words, numbers and notes.", ["/opt/homebrew/opt/postgresql*", "/Applications/Postgres.app", "/opt/homebrew/bin/postgres"], "brew install postgresql@17 pgvector", True),
    ("Tailscale", "The private door that lets this site reach the Mac.", ["/Applications/Tailscale.app", "/opt/homebrew/bin/tailscale", "/usr/local/bin/tailscale"], "https://tailscale.com/download", True),
    ("Git", "Copies and tracks code.", ["/usr/bin/git", "/opt/homebrew/bin/git"], "xcode-select --install", True),
    ("GitHub Desktop", "Sends this site's code to GitHub with a button.", ["/Applications/GitHub Desktop.app"], "https://desktop.github.com", False),
    ("Node.js", "Runs the site on the Mac, and some plugs of the chat AI.", ["/opt/homebrew/bin/node", "/usr/local/bin/node"], "brew install node", True),
    ("uv", "Starts Python plugs without installing them by hand.", ["/opt/homebrew/bin/uvx", "~/.local/bin/uvx"], "brew install uv", False),
    ("Claude", "The coach: writes and reviews this build.", ["/Applications/Claude.app"], "https://claude.com/download", True),
    ("VS Code", "To read the scripts yourself.", ["/Applications/Visual Studio Code.app"], "https://code.visualstudio.com", False),
    ("LibreOffice", "Opens Word and Excel files without Microsoft Office.", ["/Applications/LibreOffice.app"], "https://www.libreoffice.org/download", False),
]
LIBS = [  # package, what it is for, which environment
    ("pymupdf", "Reads the words, tables and bookmarks of a PDF.", "agent-server", True), ("pymupdf4llm", "Turns a PDF page into clean text with headings.", "agent-server", True), ("pypdf", "The second PDF reader. It checks the first one.", "agent-server", True),
    ("psycopg", "Talks to the PostgreSQL database.", "agent-server", True), ("fastapi", "Runs the chat server.", "agent-server", True), ("mlx_lm", "Trains and runs models on the Mac's own chip.", "agent-server", False), ("mlx_lm", "Runs the specialist.", "mlx", True),
    ("docling", "A heavier PDF reader, for scans and hard tables.", "agent-server", False), ("pyobjc-framework-Vision", "Reads the words in scanned pages with the Mac's own eyes.", "agent-server", True),
]
KEYS = [  # name, what for, where to get it
    ("DATA_GOV_API_KEY", "govinfo: public laws, U.S. Code, committee reports.", "https://api.data.gov/signup/"), ("SAM_API_KEY", "SAM.gov entity and contract data.", "https://sam.gov/profile/details"),
    ("SMTP_USER", "The mailbox that sends the daily report.", "Your mail account"), ("SMTP_APP_PASSWORD", "The app password for that mailbox.", "Your mail account, app passwords"), ("REPORT_TO", "Who gets the daily report.", "Any address"),
]


def _there(p: str) -> bool:
    q = Path(os.path.expanduser(p))
    return bool(list(q.parent.glob(q.name))) if "*" in p else q.exists()


def _version(site: Path, pkg: str) -> str:
    want = pkg.replace("-", "_").lower()
    for d in site.glob("*.dist-info"):
        n, _, v = d.name[:-10].rpartition("-")
        if n.replace("-", "_").lower() == want:
            return v
    return ""


def starters(ai: Path) -> list[dict]:
    """The double-click start files in the AI_DATA folder, with the first words of their own note."""
    out = []
    for f in sorted(ai.glob("*.command")):
        try:
            t = f.read_text(errors="replace")[:3000]
        except OSError:
            continue
        note = []
        for l in t.splitlines()[1:]:
            if not l.startswith("#"):
                if note: break
                continue
            x = l.lstrip("# ").strip()
            x = re.sub(rf"^{re.escape(f.name)}\s*(\([^)]*\))?\s*[:—-]*\s*", "", x)
            if x and not re.fullmatch(r"[=\-# ]+|rev .*|\[.*", x): note.append(x)
            if len(" ".join(note)) > 170: break
        out.append({"name": f.name, "what": " ".join(note)[:220], "at": f.stat().st_mtime})
    return out


def gaps(bank: Path) -> list[dict]:
    fmr = bank / "01-Regulations/FMR-DoD-7000.14-R"
    n = len(list(fmr.glob("*[Ss]upplemental*")))
    return [{"what": "FMR Supplemental guides, one for each volume", "why": "The September 2026 FMR moved its step-by-step procedures into these guides. Without them the library has the rules and not the how-to.", "where": "https://comptroller.war.gov/FMR/", "how": "By hand: open the page, save each Volume Supplemental PDF into this folder.", "folder": "01-Regulations/FMR-DoD-7000.14-R", "have": n},
            {"what": "FMR Authoritative Guidance lists", "why": "Each volume's list of the laws and circulars behind it. This is how a paragraph is tied to its statute.", "where": "https://comptroller.war.gov/FMR/", "how": "By hand: same page, same folder.", "folder": "01-Regulations/FMR-DoD-7000.14-R", "have": len(list(fmr.glob("*Authoritative*")))}]


def setup(ai: Path, bank: Path, coll: Path) -> dict:
    libs = []
    for pkg, what, env, need in LIBS:
        site = next((ai / "apps" / env / "venv/lib").glob("python3*/site-packages"), None)
        libs.append({"name": pkg, "what": what, "env": env, "need": need, "have": _version(site, pkg) if site else ""})
    env = {}
    try:
        for l in (coll / "collector.env").read_text().splitlines():
            m = re.match(r"\s*(?:export\s+)?([A-Z_]+)\s*=\s*(.*)", l)
            if m: env[m[1]] = bool(m[2].strip().strip("'\""))
    except OSError:
        pass
    du = shutil.disk_usage(ai)
    return {"apps": [{"name": n, "what": w, "get": g, "need": need, "have": any(_there(p) for p in ps)} for n, w, ps, g, need in APPS], "libs": libs,
            "keys": [{"name": n, "what": w, "get": g, "have": env.get(n, False)} for n, w, g in KEYS], "starters": starters(ai), "gaps": gaps(bank), "free_gb": round(du.free / 1e9)}
