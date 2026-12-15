#!/usr/bin/env python3
"""Fail if tracked (or staged) files contain private information, before anything leaves this machine.

Checks every file git tracks plus what is staged, for:
  - home-directory paths with a user name (/Users/<name>/, /home/<name>/) and temp/scratch paths
  - e-mail addresses (GitHub no-reply addresses are allowed)
  - local host names (*.local, *.lan)
  - in result files: paths into this machine's home folder (`~/…`): a run's notes name the model file, not where it sits
  - in Markdown files: clock times and time-of-day words (a public page cites dates, not when someone was at the
    machine)
  - every term listed in `.local/private-terms` (one per line, case-insensitive, `#` comments). That file is gitignored,
    so the words you want to keep private are never committed themselves.

  python3 tools/check_private.py          # exit 1 and list hits
  make hooks                              # run it automatically before every commit
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "home path": re.compile(r"/(?:Users|home)/(?!runner\b|USER\b|you\b|<)[A-Za-z0-9._-]+/"),
    "temp path": re.compile(r"/private/(?:tmp|var)/|/var/folders/"),
    # (?<!\\): "\n@decorator" in JSON-escaped text is a newline before a Python decorator, not an address
    "email": re.compile(r"(?<!\\)\b[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com)(?!anthropic\.com\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "host name": re.compile(r"\b[A-Za-z0-9-]+\.(?:lan|local)\b(?!/)"),
}
DOC_PATTERNS = {   # Markdown only: result files and logs carry timestamps by design
    "clock time": re.compile(r"(?<![\d:.\-])(?:[01]?\d|2[0-3]):[0-5]\d(?![\d:])"),
    "time of day": re.compile(r"\b(?:morning|afternoon|evening|tonight|overnight|last night|at night|midnight|noon)\b", re.I),
}
RESULT_PATTERNS = {   # results/ only: guides may tell readers where to put files, a run's notes may not say where ours are
    "local path": re.compile(r"~/[A-Za-z0-9._-]"),
}
SKIP = {"tools/check_private.py"}


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f and f not in SKIP]


def private_terms():
    p = ROOT / ".local" / "private-terms"
    if not p.exists():
        return []
    return [t.strip().lower() for t in p.read_text().splitlines() if t.strip() and not t.lstrip().startswith("#")]


def scan_line(line, terms=(), doc=False, result=False):
    """[(kind, what)] for one line of text: every pattern that matches, and every private term it contains.

    `doc` adds the Markdown-only patterns, `result` the ones for files under results/."""
    found = []
    for name, rx in {**PATTERNS, **(DOC_PATTERNS if doc else {}), **(RESULT_PATTERNS if result else {})}.items():
        m = rx.search(line)
        if m:
            found.append((name, m.group(0)))
    low = line.lower()
    found += [("private term", "<from .local/private-terms>") for t in terms if t in low]
    return found


def main():
    terms, hits = private_terms(), []
    for f in tracked_files():
        path = ROOT / f
        if not path.is_file():
            continue
        try:
            text = path.read_text("utf-8")
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            hits += [(f, n, kind, what) for kind, what in scan_line(line, terms, doc=f.endswith(".md"), result=f.startswith("results/"))]
    for f, n, kind, what in hits:
        print(f"{f}:{n}: {kind}: {what}")
    if hits:
        print(f"\n{len(hits)} possible leak(s). Fix them, or adjust the pattern if it is a false positive.", file=sys.stderr)
        sys.exit(1)
    print(f"privacy check: clean ({len(terms)} private terms checked)")


if __name__ == "__main__":
    main()
