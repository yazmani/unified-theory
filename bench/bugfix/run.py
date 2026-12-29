#!/usr/bin/env python3
"""Run the bug-fix suite through one agent harness against one local server, and grade every attempt.

Each attempt is a single-turn session in a fresh copy of the task's template (bench/agents/harness_bench.py), graded
with the hidden upstream tests (grade.py). Runs go round the whole suite before repeating, so a stopped run still
covers every task. Re-running with the same --out resumes: finished attempts are kept.

  python3 -I bench/bugfix/run.py --label splash-katornith --harness pi --bin PATH/TO/pi \
      --base-url http://127.0.0.1:8000 --model local --runs 3 [--jobs 4] [--only ID ...] [--tasks FILE] [--cache .local/bugfix]

Writes results/bugfix/LABEL.json (times, counts, pass/fail; no code). Transcripts stay in --private-out,
one folder per attempt, with the attempt's changes (agent.patch, taken before the hidden tests are copied in) and its
grade (grade.json). --clear-ws deletes each project copy once it is graded; clear.py does it for earlier runs.
"""
import argparse, json, math, os, statistics, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import clear_attempt, lang_of, load_tasks, save_patch, ts_runner  # noqa: E402
from grade import grade  # noqa: E402

SUFFIX = ("\n\nThe repository is in the current directory. A virtualenv in `.venv` has the package installed "
          "(editable) with pytest: use `.venv/bin/python -m pytest`. Fix the bug in the library code; you may add "
          "or update tests. Don't commit.")
SUFFIXES = {"python": SUFFIX,
            "go": "\n\nThe repository is in the current directory. Its Go modules are downloaded and `go test` works "
                  "offline: run single packages, e.g. `go test ./path/to/pkg -run TestName`. Fix the bug in the library "
                  "code; you may add or update tests. Don't commit.",
            "rust": "\n\nThe repository is in the current directory. Its crates are downloaded and the tests are built, "
                    "so `cargo test` works offline: run single test targets, e.g. `cargo test --test NAME test_name`. "
                    "Fix the bug in the library code; you may add or update tests. Don't commit.",
            "ts": "\n\nThe repository is in the current directory. Its dependencies are installed in node_modules and "
                  "the tests run offline with vitest: run single test files, e.g. `npx vitest run path/to/file.test.ts`. "
                  "Fix the bug in the library code; you may add or update tests. Don't commit.",
            "ts-jest": "\n\nThe repository is in the current directory. Its dependencies are installed in node_modules and "
                       "the tests run offline with jest: run single test files, e.g. `npx jest path/to/file.test.ts`. "
                       "Fix the bug in the library code; you may add or update tests. Don't commit."}


def suffix(task, tdir: Path) -> str:
    """The prompt's last paragraph: how to run the task's tests (for TypeScript, with the runner of its tests)."""
    lang = lang_of(task)
    if lang == "ts":
        targets = json.loads((tdir / "meta.json").read_text()).get("targets") or [None]
        return SUFFIXES["ts-jest" if ts_runner(tdir / "template", targets[0]) == "jest" else "ts"]
    return SUFFIXES[lang]


def wilson(k, n, z=1.96):
    """95% confidence interval for a pass rate of k out of n."""
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def summarize(res):
    att = [a for runs in res["tasks"].values() for a in runs]
    k, n = sum(a["resolved"] for a in att), len(att)
    per_run = {}
    for a in att:
        per_run.setdefault(a["run"], []).append(a["resolved"])
    res["summary"] = {
        "attempts": n, "resolved": k, "rate": round(k / n, 3) if n else 0, "rate_ci95": wilson(k, n),
        "per_run": {r: f"{sum(v)}/{len(v)}" for r, v in sorted(per_run.items())},
        "tasks_solved_at_least_once": sum(any(a["resolved"] for a in v) for v in res["tasks"].values()),
        "tasks_solved_every_run": sum(all(a["resolved"] for a in v) for v in res["tasks"].values() if v),
        "median_wall_s": round(statistics.median(a["wall_s"] for a in att), 1) if n else None,
        "total_wall_s": round(sum(a["wall_s"] for a in att), 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--harness", default="pi")
    ap.add_argument("--bin", default=None)
    ap.add_argument("--base-url", required=True, help="server root, without /v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--tasks", default=None, help="task list (default tasks.json; tasks-hard.json for the hard set)")
    ap.add_argument("--cache", default=".local/bugfix")
    ap.add_argument("--private-out", default=os.path.join(os.environ.get("TMPDIR", "/tmp"), "agent-sandbox", "bugfix"))
    ap.add_argument("--context", type=int, default=131072)
    ap.add_argument("--timeout", type=int, default=900, help="seconds per attempt")
    ap.add_argument("--max-tokens", type=int, default=16384,
                    help="tokens per reply, thinking included: keep it above the server's thinking budget")
    ap.add_argument("--jobs", type=int, default=1, help="attempts run at once (the server must serve that many requests together)")
    ap.add_argument("--clear-ws", action="store_true", help="delete each project copy once it is graded (patch and grade are kept)")
    ap.add_argument("--notes", default="")
    ap.add_argument("--out", default=None, help="default results/bugfix/LABEL.json")
    a = ap.parse_args()
    cache, priv = Path(a.cache).resolve(), Path(a.private_out).resolve()
    out = Path(a.out or f"results/bugfix/{a.label}.json")
    tasks = [t for t in load_tasks(a.only, a.tasks) if json.loads((cache / "tasks" / t["id"] / "meta.json").read_text())["valid"]]
    res = json.loads(out.read_text()) if out.exists() else {
        "label": a.label, "harness": a.harness, "model": a.model, "context": a.context, "timeout_s": a.timeout,
        "notes": a.notes, "started": time.strftime("%Y-%m-%d"), "tasks": {}}
    out.parent.mkdir(parents=True, exist_ok=True)
    priv.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()

    def attempt(t, r):
        tdir = cache / "tasks" / t["id"]
        name = f"{a.label}-{t['id']}-r{r}"
        turns = priv / f"{name}.turns.json"
        turns.write_text(json.dumps([t["prompt"] + suffix(t, tdir)]))
        metrics = priv / f"{name}.metrics.json"
        cmd = [sys.executable, "-I", str(HERE.parent / "agents" / "harness_bench.py"), "--harness", a.harness,
               "--label", name, "--base-url", a.base_url, "--model", a.model, "--template", str(tdir / "template"),
               "--private-out", str(priv), "--metrics-out", str(metrics), "--context", str(a.context),
               "--turns", str(turns), "--timeout", str(a.timeout), "--max-tokens", str(a.max_tokens)]
        if a.bin:
            cmd += ["--bin", a.bin]
        subprocess.run(cmd, stdout=subprocess.DEVNULL)
        m = json.loads(metrics.read_text())
        row = m["rows"][0] if m["rows"] else {}
        save_patch(priv / name / "ws", priv / name / "agent.patch")   # before grading copies the hidden tests in
        g = grade(priv / name / "ws", tdir)
        (priv / name / "grade.json").write_text(json.dumps(g, indent=1))
        if a.clear_ws:
            clear_attempt(priv / name)
        with lock:
            res["tasks"][t["id"]].append({
                "run": r, "resolved": g["resolved"], "fail_to_pass": g["fail_to_pass"],
                "pass_to_pass_broken": g["pass_to_pass_broken"], "diff": g["diff"], "commits": g["commits"],
                "wall_s": m["total_wall_s"], "timeout": row.get("rc") == "timeout", "jobs": a.jobs,
                "tool_calls": row.get("tool_calls"), "prompt_tokens": row.get("prompt_tokens"),
                "cached_tokens": row.get("cached_tokens"), "stop": row.get("stop")})
            summarize(res)
            res["updated"] = time.strftime("%Y-%m-%d")
            out.write_text(json.dumps(res, indent=1))
            s = res["summary"]
            print(f"{name:48} {'PASS' if g['resolved'] else 'fail'} f2p {g['fail_to_pass']:>6} "
                  f"broke {g['pass_to_pass_broken']:3} {m['total_wall_s']:7.1f}s | total {s['resolved']}/{s['attempts']}",
                  flush=True)

    # Runs go round the whole suite before repeating; with --jobs N, N attempts share the server at once.
    pending = [(t, r) for r in range(1, a.runs + 1) for t in tasks
               if not any(x["run"] == r for x in res["tasks"].setdefault(t["id"], []))]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for f in [pool.submit(attempt, t, r) for t, r in pending]:
            f.result()
    print(json.dumps(res.get("summary", {}), indent=1))


if __name__ == "__main__":
    main()
