#!/usr/bin/env python3
"""Where an agent session's time goes, from a sprint proxy log (one JSON line per model request).

  python3 -I sprint/report.py results/sprint/LABEL/requests.jsonl [more ...]

Per log: requests per session; time split into waiting for the first generated token (prefill and queueing), streaming the
answer (decode) and the gap before the next request (tool runs and harness); and what the model wrote: thinking,
text and tool-call arguments, as shares of the output. Character counts are converted to tokens with the request's
completion_tokens when the engine reports usage.
"""
import json, statistics as st, sys
from collections import defaultdict


def report(path):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    rows = [r for r in rows if r.get("status") == 200]
    if not rows:
        return f"{path}: no completed requests"
    sess = defaultdict(list)
    for r in rows:
        sess[r["session"]].append(r)
    for r in rows:   # first generated token; older logs only have the first byte (which can be a keep-alive)
        r["ttfb_s"] = r.get("ttft_s", r["ttfb_s"])
    ttfb = sum(r["ttfb_s"] for r in rows)
    stream = sum(r["total_s"] - r["ttfb_s"] for r in rows)
    gaps = [r["gap_s"] for r in rows if r.get("gap_s") is not None]
    gap = sum(gaps)
    total = ttfb + stream + gap
    out_tok = sum(r.get("completion_tokens") or 0 for r in rows)
    chars = {k: sum(r.get(f"{k}_chars", 0) for r in rows) for k in ("reasoning", "content", "tool_arg")}
    allc = sum(chars.values()) or 1
    per_req = [r.get("completion_tokens") or 0 for r in rows]
    lines = [f"== {path}: {len(sess)} sessions, {len(rows)} requests ({len(rows) / len(sess):.0f} per session)",
             f"   time: first token {100 * ttfb / total:.0f}% · streaming {100 * stream / total:.0f}% · between requests "
             f"(tools, harness) {100 * gap / total:.0f}%   [{total / 60 / len(sess):.1f} min per session]",
             f"   output: {out_tok / len(sess) / 1000:.1f}K tokens per session, per request median {st.median(per_req):.0f}, "
             f"p90 {sorted(per_req)[int(.9 * len(per_req))]}; thinking {100 * chars['reasoning'] / allc:.0f}% · text "
             f"{100 * chars['content'] / allc:.0f}% · tool arguments {100 * chars['tool_arg'] / allc:.0f}% of characters",
             f"   gap between requests: median {st.median(gaps) if gaps else 0:.1f} s, p90 "
             f"{sorted(gaps)[int(.9 * len(gaps))] if gaps else 0:.1f} s, max {max(gaps) if gaps else 0:.0f} s",
             f"   stream speed: median {st.median((r.get('completion_tokens') or 0) / max(r['total_s'] - r['ttfb_s'], 1e-3) for r in rows):.0f} tok/s "
             f"per request; first token median {st.median(r['ttfb_s'] for r in rows):.2f} s"]
    return "\n".join(lines)


if __name__ == "__main__":
    print("\n".join(report(p) for p in sys.argv[1:]))
