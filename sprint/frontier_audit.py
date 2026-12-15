#!/usr/bin/env python3
"""Check the frontier baseline's transcripts for anything that could have shown an agent the fix.

  python3 -I sprint/frontier_audit.py [LABEL_PREFIX]   (default: frontier-; any harness: Claude Code, OpenCode, pi)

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


def tool_calls(e):
    """(name, arguments) of every tool call in one transcript event: Claude Code, OpenCode or pi JSON lines."""
    if e.get("type") == "assistant":                                    # Claude Code stream-json
        for b in (e.get("message") or {}).get("content") or []:
            if b.get("type") == "tool_use":
                yield b.get("name"), b.get("input") or {}
    elif e.get("type") == "tool_use":                                   # OpenCode run --format json
        p = e.get("part") or {}
        yield p.get("tool"), (p.get("state") or {}).get("input") or {}
    elif e.get("type") == "message_end" and (e.get("message") or {}).get("role") == "assistant":   # pi --mode json
        for b in e["message"].get("content") or []:
            if b.get("type") == "toolCall":
                yield b.get("name"), b.get("arguments") or {}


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
                for name, args in tool_calls(e):
                    calls += 1
                    # the call's own description ("Locate the parser") is prose, not an action
                    inp = json.dumps({k: v for k, v in (args if isinstance(args, dict) else {}).items() if k != "description"})
                    hit = None
                    if name in ("WebFetch", "WebSearch", "webfetch", "websearch"):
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
