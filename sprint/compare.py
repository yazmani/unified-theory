#!/usr/bin/env python3
"""Compare the two arms of a sprint A/B run (sprint/ab.sh), task by task.

  python3 -I sprint/compare.py LABEL [--tasks bench/bugfix/tasks.json]

Reads results/bugfix/bugfix-sprint-LABEL-{a,b}.json (scores, wall time), results/sprint/LABEL-{a,b}.jsonl (proxy:
requests, output, context) and results/sprint/LABEL-{a,b}.ext.jsonl (pi extension actions). The headline is wall
time per solved task: all attempt time of the arm divided by the tasks it solved. Proxy sessions map to tasks through
the hash of the task prompt, the same key the proxy uses.
"""
import argparse, hashlib, json, statistics as st, sys
sys.dont_write_bytecode = True   # importing run.py must not leave a __pycache__ in bench/bugfix
from collections import Counter, defaultdict
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "bench" / "bugfix"))
from run import SUFFIX  # noqa: E402


def keys(prompt):
    p = prompt + SUFFIX
    return {hashlib.sha1(x.encode()).hexdigest()[:12] for x in (p, json.dumps([{"type": "text", "text": p}], sort_keys=True))}


def arm(label, a, tasks):
    res = json.loads((R / f"results/bugfix/bugfix-sprint-{label}-{a}.json").read_text())
    by_key = {k: t["id"] for t in tasks for k in keys(t["prompt"])}
    reqs = defaultdict(list)
    log = R / f"results/sprint/{label}-{a}.jsonl"
    if log.exists():
        for line in open(log):
            r = json.loads(line)
            if r.get("status") == 200:
                reqs[by_key.get(r["session"], r["session"])].append(r)
    ext = R / f"results/sprint/{label}-{a}.ext.jsonl"
    actions = Counter(json.loads(l)["action"] for l in open(ext)) if ext.exists() else Counter()
    per = {}
    for tid, atts in res["tasks"].items():
        for at in atts:
            rs = reqs.get(tid, [])
            per[tid] = {"solved": at["resolved"], "wall": at["wall_s"], "timeout": at.get("timeout"),
                        "requests": len(rs), "out": sum(r.get("completion_tokens") or 0 for r in rs),
                        "ctx": max((r.get("prompt_tokens") or 0 for r in rs), default=0),
                        "gap": sum(r.get("gap_s") or 0 for r in rs),
                        "think": sum(r.get("reasoning_chars", 0) for r in rs),
                        "chars": sum(r.get("reasoning_chars", 0) + r.get("content_chars", 0) + r.get("tool_arg_chars", 0) for r in rs)}
    return per, actions, res.get("notes", "")


def line(name, per):
    v = list(per.values())
    solved = sum(x["solved"] for x in v)
    wall = sum(x["wall"] for x in v)
    return (f"{name}: solved {solved}/{len(v)} · wall per solved task {wall / max(solved, 1) / 60:.1f} min · "
            f"median attempt {st.median(x['wall'] for x in v) / 60:.1f} min · timeouts {sum(bool(x['timeout']) for x in v)} · "
            f"output {st.mean(x['out'] for x in v) / 1000:.1f}K tok · requests {st.mean(x['requests'] for x in v):.0f} · "
            f"output per request {sum(x['out'] for x in v) / max(sum(x['requests'] for x in v), 1):.0f} tok · "
            f"peak context {st.median(x['ctx'] for x in v) / 1000:.0f}K (median) · tool gaps {st.mean(x['gap'] for x in v):.0f} s · "
            f"thinking {100 * sum(x['think'] for x in v) / max(sum(x['chars'] for x in v), 1):.0f}% of output")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("label")
    ap.add_argument("--tasks", default=str(R / "bench/bugfix/tasks.json"))
    a = ap.parse_args()
    tasks = json.loads(Path(a.tasks).read_text())
    tasks = tasks if isinstance(tasks, list) else tasks.get("tasks", tasks)
    A, actA, nA = arm(a.label, "a", tasks)
    B, actB, nB = arm(a.label, "b", tasks)
    print(f"== {a.label}\n   A: {nA}\n   B: {nB}")
    print("   " + line("A", A))
    print("   " + line("B", B))
    if actA or actB:
        print(f"   extension actions: A {dict(actA)} · B {dict(actB)}")
    both = [t for t in A if t in B and A[t]["solved"] and B[t]["solved"]]
    if both:
        ratios = [B[t]["wall"] / A[t]["wall"] for t in both]
        print(f"   tasks both solved: {len(both)}; B/A wall time median {st.median(ratios):.2f}, "
              f"total {sum(B[t]['wall'] for t in both) / sum(A[t]['wall'] for t in both):.2f}; "
              f"B/A output tokens total {sum(B[t]['out'] for t in both) / max(sum(A[t]['out'] for t in both), 1):.2f}")
    only = lambda X, Y: sorted(t for t in X if X[t]["solved"] and not Y.get(t, {}).get("solved"))
    print(f"   solved by A only: {only(A, B) or '-'} · by B only: {only(B, A) or '-'}")
    print(f"   {'task':<24}{'A min':>7}{'B min':>7}{'A out':>8}{'B out':>8}{'A req':>6}{'B req':>6}")
    for t in sorted(set(A) | set(B)):
        x, y = A.get(t), B.get(t)
        f = lambda z, k, d: (f"{z[k] / d:.1f}" + ("" if z["solved"] else "x")) if z else "-"
        print(f"   {t:<24}{f(x, 'wall', 60):>7}{f(y, 'wall', 60):>7}{f(x, 'out', 1000):>8}{f(y, 'out', 1000):>8}"
              f"{x['requests'] if x else '-':>6}{y['requests'] if y else '-':>6}")
    print("   (x = not solved; out in K tokens)")


if __name__ == "__main__":
    main()
