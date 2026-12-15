#!/usr/bin/env python3
"""Fail if a tracked Markdown file links to a file or heading of this repository that does not exist, runs past
the page length, or is a working note.

Links: relative ones only (`[text](path)`, `[text](path#heading)`, `[text](#heading)`); web links are left alone.
Headings are matched the way GitHub builds their anchors. Text inside code spans and code fences is skipped.
Length: at most MAX_WORDS words outside tables and code fences. Working notes (plans, journals, logs, archives)
belong in `.local/notes/`, not in a tracked file.

  python3 tools/check_links.py            # exit 1 and list what is wrong
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"(?<!!)\[[^\]\[]*(?:\[[^\]]*\][^\]\[]*)*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s*(```|~~~)")
CODE = re.compile(r"`[^`]*`")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
MAX_WORDS = 1000
NOTE = re.compile(r"(?:^|/)(?:plan|journal|todo|notes|status|changes?log)[^/]*\.md$|(?:^|/)(?:logs?|archive|notes)/", re.I)


def slug(heading: str) -> str:
    """GitHub's anchor for a heading: lower case, punctuation dropped, spaces to dashes."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)   # a link in a heading counts by its text
    text = re.sub(r"[`*_]", "", text).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def prose_lines(text: str):
    """(line number, line) outside code fences."""
    fenced = False
    for n, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            yield n, line


def words(text: str) -> int:
    """Words outside tables and code fences: what a reader has to read through."""
    return sum(len(line.split()) for _, line in prose_lines(text) if not line.lstrip().startswith("|"))


def page_faults(name: str, text: str) -> list:
    """Why a Markdown file does not belong in the tracked tree as it is."""
    out = []
    if NOTE.search(name):
        out.append("a working note: move it to .local/notes/")
    if words(text) > MAX_WORDS:
        out.append(f"{words(text)} words outside tables (limit {MAX_WORDS}): cut it before adding to it")
    return out


def anchors(text: str) -> set:
    seen, out = {}, set()
    for _, line in prose_lines(text):
        m = HEADING.match(line)
        if m:
            s = slug(m.group(1))
            k = seen.get(s, 0)
            seen[s] = k + 1
            out.add(s if k == 0 else f"{s}-{k}")   # a repeated heading gets -1, -2, ...
    return out


def broken_links(path: Path, text: str, anchors_of) -> list:
    """[(line number, target, reason)] for the relative links of one Markdown file."""
    out = []
    for n, line in prose_lines(text):
        for target in LINK.findall(CODE.sub("", line)):
            if re.match(r"[a-z][a-z0-9+.-]*:", target):   # http:, https:, mailto: ...
                continue
            file, _, frag = target.partition("#")
            dest = (path.parent / file).resolve() if file else path
            if not dest.exists():
                out.append((n, target, "no such file"))
            elif frag and dest.suffix == ".md" and frag.lower() not in anchors_of(dest):
                out.append((n, target, "no such heading"))
    return out


def main():
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "*.md"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split("\0")
    cache = {}

    def anchors_of(p: Path) -> set:
        if p not in cache:
            cache[p] = anchors(p.read_text("utf-8"))
        return cache[p]

    bad = 0
    for f in filter(None, files):
        path = ROOT / f
        if not path.is_file():
            continue
        text = path.read_text("utf-8")
        for n, target, why in broken_links(path, text, anchors_of):
            print(f"{f}:{n}: {why}: {target}")
            bad += 1
        for why in page_faults(f, text):
            print(f"{f}: {why}")
            bad += 1
    if bad:
        print(f"\n{bad} problem(s) in the docs.", file=sys.stderr)
        sys.exit(1)
    print("links: ok")


if __name__ == "__main__":
    main()
