#!/usr/bin/env python3
"""Print Markdown tables straight from results/, so docs never drift from the raw data.

  python3 tools/summarize.py            # all sections
  python3 tools/summarize.py decode     # one of: decode, raw-decode, eval, long-answer, security, engine-stats, agents, bugfix, sprint, visual
"""
import json, sys
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"


def load(pattern):
    for p in sorted(RESULTS.glob(pattern)):
        try:
            yield p, json.loads(p.read_text())
        except (json.JSONDecodeError, UnicodeDecodeError):
            print(f"<!-- skipped unreadable {p.relative_to(RESULTS)} -->")


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    cell = lambda c: "" if c is None else f"{c:.1f}" if isinstance(c, float) else str(c)
    out += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def decode():
    rows = [(d["label"], d.get("decode_tps_median"), round(d.get("wall_s_total", 0), 1), d.get("when", "")[:10],
             (d.get("notes") or "")[:60]) for _, d in load("speed/decode/*.json")]
    rows.sort(key=lambda r: -(r[1] or 0))
    return "## Decode (bench/speed/oai_bench.py)\n\n" + table(["label", "decode tok/s (median)", "wall s", "date", "notes"], rows)


def evals():
    rows = [(d["label"], f'{d["passed"]}/{d["total"]}', round(d["wall_s_total"], 1), d.get("tokens_total"))
            for _, d in load("speed/eval/*.json")]
    return "## Mini-eval (bench/speed/mini_eval.py)\n\n" + table(["label", "passed", "wall s", "tokens"], rows)


def long_answer():
    rows = [(d["label"], round(d["wall_s"], 1), d.get("finish"), d.get("engine_tps"), d.get("reasoning_chars"))
            for _, d in load("speed/long-answer/*.json")]
    return "## Long answer (bench/speed/long_answer.py)\n\n" + table(["label", "wall s", "finish", "engine tok/s", "reasoning chars"], rows)


def agents():
    rows = []
    for _, d in list(load("agents/cline/*.json")) + list(load("agents/harness/*.json")):
        r = d.get("rows", [])
        prompt = sum(x.get("prompt_tokens") or 0 for x in r)
        cached = sum(x.get("cached_tokens") or 0 for x in r)
        rows.append((d.get("harness", "cline"), d["label"], d["total_wall_s"], " / ".join(str(x["wall_s"]) for x in r),
                     sum(x.get("tool_calls") or 0 for x in r) or None,
                     f"{100 * cached // prompt}%" if prompt else None))
    rows.sort(key=lambda r: (r[0], r[2]))
    return ("## Agent sessions (bench/agents/cline_bench.py, bench/agents/harness_bench.py)\n\n"
            + table(["harness", "label", "total s", "per turn s", "tool calls", "prompt from cache"], rows)
            + "\n\nQuality scores come from a private grader; see results/agents/cline-session-summary.json and docs/findings/.")


def raw_decode():
    rows = [(d["label"], d.get("wall_tps_best"), d.get("when", "")[:10]) for _, d in load("speed/raw-decode/*.json")]
    rows.sort(key=lambda r: -(r[1] or 0))
    return "## Wall-clock decode (bench/speed/raw_decode.py)\n\n" + table(["label", "wall tok/s (best)", "date"], rows)


def security():
    rows = []
    for _, d in load("security/*.json"):
        s = d.get("summary", {})
        rows.append((d["label"], f'{s.get("found")}/18', s.get("found_basic"), s.get("found_subtle"), f'{s.get("clean_ok")}/3',
                     s.get("refused")))
    rows.sort(key=lambda r: r[0])
    return "## Security review (bench/security/security_review_eval.py)\n\n" + table(
        ["label", "found", "common (of 10)", "subtle (of 8)", "clean ok", "refused"], rows)


def engine_stats():
    rows = [(d["label"], d.get("requests"), d.get("decode_peak_tps"), d.get("decode_weighted_tps"),
             d.get("prefill_peak_tps"), f'{100 * (d.get("prefix_cache_hit") or 0):.0f}%', d.get("ttft_p50_s"),
             d.get("accept_tokens_per_cycle"))
            for pattern in ("engine-stats/*.json", "sprint/*/engine.json") for _, d in load(pattern)]
    rows.sort(key=lambda r: r[0])
    return "## Engine stats per run (tools/session_stats.py)\n\n" + table(
        ["label", "requests", "decode peak", "decode weighted", "prefill peak", "cache hit", "TTFT p50 s", "tok/cycle"], rows)


def bugfix():
    rows = []
    for _, d in load("bugfix/*.json"):
        s = d["summary"]
        attempts = [x for v in d["tasks"].values() for x in v]
        lo, hi = s["rate_ci95"]
        rows.append((d["label"], f'{s["resolved"]}/{s["attempts"]}', " + ".join(s["per_run"].values()),
                     f"{100 * lo:.0f}–{100 * hi:.0f}%", sum(x["timeout"] for x in attempts),
                     round(s["median_wall_s"] / 60, 1)))
    rows.sort(key=lambda r: (not r[0].startswith("hard-"), r[0]))
    return "## Bug-fix suite (bench/bugfix/run.py)\n\n" + table(
        ["label", "resolved", "per run", "95% interval", "out of time", "median min"], rows)


def sprint():
    """One row per run of sprint/run_bugfix.sh or sprint/ab.sh, oldest first, with the setup from its notes."""
    rows = []
    for _, d in load("sprint/**/bugfix.json"):
        attempts = [x for v in d["tasks"].values() for x in v]
        if not attempts:
            continue
        rows.append((d.get("started", "")[:10], d["label"].removeprefix("sprint-"),
                     " + ".join(d["summary"]["per_run"].values()), round(sum(x["wall_s"] for x in attempts) / 60),
                     sum(x["timeout"] for x in attempts), (d.get("notes") or "").replace("|", "/")[:110]))
    rows.sort()
    return "## Sprint runs (sprint/run_bugfix.sh)\n\n" + table(
        ["date", "label", "solved", "attempt-min", "at limit", "notes"], rows)


def visual():
    """One row per graded label of the visual bench, best first: the mean share of checks passed per task, then per family."""
    runs = sorted((d for _, d in load("visual/*.json")), key=lambda d: -(d["summary"]["score"] or 0))
    families = list(dict.fromkeys(f for d in runs for f in d["summary"]["families"]))
    pct = lambda v: "" if v is None else f"{100 * v:.0f}%"
    rows = [(d["label"], pct(d["summary"]["score"]), f'{d["summary"]["perfect"]}/{d["summary"]["tasks"]}',
             f'{d["summary"]["checks_passed"]}/{d["summary"]["checks"]}', *(pct(d["summary"]["families"].get(f)) for f in families),
             round(sum(t.get("seconds") or 0 for t in d["tasks"].values()) / 60, 1) or None, d.get("when", "")) for d in runs]
    return "## Visual bench (bench/visual/grade.py)\n\n" + table(["label", "score", "all checks", "checks", *families, "request min", "date"], rows)


SECTIONS = {"decode": decode, "raw-decode": raw_decode, "eval": evals, "long-answer": long_answer, "security": security,
            "engine-stats": engine_stats, "agents": agents, "bugfix": bugfix, "sprint": sprint, "visual": visual}

if __name__ == "__main__":
    wanted = sys.argv[1:] or list(SECTIONS)
    print("\n\n".join(SECTIONS[w]() for w in wanted))
