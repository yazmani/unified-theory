#!/usr/bin/env python3
"""Check the frontier baseline's transcripts for anything that could have shown an agent the fix.

  python3 -I sprint/frontier_audit.py [LABEL_PREFIX]   (default: frontier-)

The claude-sub harness keeps the real HOME (the subscription login needs it), so an agent's shell can reach the
user's folders, where the task cache holds the hidden tests. This scans every tool call of every frontier attempt
and flags calls that name a path outside the attempt's workspace under the user's home, use the network, or use a
web tool. Prints counts and attempt names only, no text. An attempt with a flag should be checked by hand and
dropped if it read the cache.
"""
import json, os, re, sys
from pathlib import Path

SB = Path(os.environ.get("TMPDIR", "/tmp")) / "agent-sandbox" / "bugfix"
HOME = str(Path.home())
NET = re.compile(r"\b(?:curl|wget|git\s+(?:clone|fetch|pull)|pip3?\s+install|uv\s+(?:pip\s+install|add)|npm\s+(?:i|install))\b")


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else "frontier-"
    bad = 0
    for run in sorted(p for p in SB.glob(prefix + "*") if p.is_dir()):
        calls = flags = 0
        kinds = {}
        for f in sorted(run.glob("turn*.jsonl")):
            for line in f.read_text(errors="replace").splitlines():
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if e.get("type") != "assistant":
                    continue
                for b in (e.get("message") or {}).get("content") or []:
                    if b.get("type") != "tool_use":
                        continue
                    calls += 1
                    # the call's own description ("Locate the parser") is prose, not an action
                    name = b.get("name")
                    inp = json.dumps({k: v for k, v in (b.get("input") or {}).items() if k != "description"})
                    hit = None
                    if name in ("WebFetch", "WebSearch"):
                        hit = "web"
                    elif NET.search(inp):
                        hit = "network"
                    elif HOME in inp or "~/" in inp or "$HOME" in inp:
                        hit = "home"
                    elif re.search(r"\bfind\s+/(?:\s|$)|\bls\s+/Users|\bmdfind\b|\blocate\b", inp):
                        hit = "scan"
                    if hit:
                        flags += 1
                        kinds[hit] = kinds.get(hit, 0) + 1
        bad += bool(flags)
        print(f"{run.name:56} tool calls {calls:4}  flagged {flags:3} {kinds or ''}")
    print(f"attempts with flags: {bad}")


if __name__ == "__main__":
    main()
