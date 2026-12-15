#!/usr/bin/env python3
"""A live page for one sprint run: solves, stream speed, output and swap as lines over the run's minutes, next to
earlier runs of the same tasks.

  python3 -I sprint/dash.py LABEL [--vs LABEL ...] [--port 8200]      then open http://127.0.0.1:8200

LABEL is a folder under results/sprint, or a path to a run folder. The page asks again every few seconds and the
script reads bugfix.json, requests.jsonl and swap.log each time, so it follows a run in progress and also opens a
finished one. Up to three --vs runs are drawn beside it. Minutes count from the run's first model request; no clock
time is shown. Served on 127.0.0.1 only; standard library, no network.

An attempt gets its place on the time axis by matching its prompt-token total to one session of the proxy log. A
folder whose log does not cover its attempts (a label run twice) keeps its totals and loses the solved line.
"""
import argparse, json, os, statistics as st, time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = Path(__file__).with_name("dash.html")
QUIET_S = 180   # no request and no grade for this long: the run is shown as quiet, not running


def read_requests(path):
    rows = []
    try:
        with open(path) as f:
            for line in f:
                try:
                    rows.append(json.loads(line))
                except ValueError:   # the line being written
                    pass
    except OSError:
        pass
    return [r for r in rows if r.get("status") == 200 and r.get("total_s") is not None]


def read_swap(path):
    """swap.log has one line a minute, `CLOCK swap 123.45M`: the line's position is the minute."""
    out = []
    try:
        with open(path) as f:
            for i, line in enumerate(f):
                word = line.split()[-1] if line.split() else ""
                if word.endswith("M"):
                    out.append([i + 1, round(float(word[:-1]) / 1024, 2)])
    except (OSError, ValueError):
        pass
    return out


def mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def run(folder, now=None):
    """Everything the page shows for one run folder."""
    folder, now = Path(folder), now or time.time()
    try:
        bug = json.loads((folder / "bugfix.json").read_text())
    except (OSError, ValueError):
        bug = {}
    rows = read_requests(folder / "requests.jsonl")
    t0 = min((r["t"] for r in rows), default=now)
    end = max((r["t"] + r["total_s"] for r in rows), default=now)
    sess = defaultdict(list)
    for r in rows:
        sess[r["session"]].append(r)
    by_prompt = defaultdict(list)
    for sid, rs in sess.items():
        by_prompt[sum(r.get("prompt_tokens") or 0 for r in rs)].append(sid)

    tasks, matched, flat = {}, set(), []
    for task, tries in (bug.get("tasks") or {}).items():
        tasks[task] = []
        for a in tries:
            row = {"run": a.get("run", 1), "solved": bool(a.get("resolved")), "cap": bool(a.get("timeout")),
                   "wall_s": a.get("wall_s"), "tool_calls": a.get("tool_calls"), "tests": a.get("fail_to_pass"),
                   "broke": a.get("pass_to_pass_broken") or 0}
            sids = by_prompt.get(a.get("prompt_tokens")) or []
            if a.get("prompt_tokens") and len(sids) == 1:
                rs = sess[sids[0]]
                matched.add(sids[0])
                row["end_min"] = round((rs[-1]["t"] + rs[-1]["total_s"] - t0) / 60, 2)
            tasks[task].append(row)
            flat.append(row)
    runs = max((a["run"] for a in flat), default=1)
    expected, done = len(tasks) * runs, len(flat)

    cap_s = float(bug.get("timeout_s") or 900)
    quiet = now - max(mtime(folder / "requests.jsonl"), mtime(folder / "bugfix.json"))
    if expected and done >= expected:
        state = "finished"
    elif not rows and not bug:
        state = "waiting"
    elif quiet < QUIET_S:
        state = "running"
    else:
        state = "quiet" if quiet < cap_s + QUIET_S else "stopped"
    live = state in ("running", "quiet")
    elapsed = ((now if live else end) - t0) / 60

    # The line needs a minute for every solve. An attempt cut at the time cap can miss its session: it changes no count.
    timed = bool(flat) and all("end_min" in a for a in flat if a["solved"])
    solved_line = []
    if timed:
        n, solved_line = 0, [[0, 0]]
        for a in sorted((a for a in flat if "end_min" in a), key=lambda a: a["end_min"]):
            n += a["solved"]
            solved_line.append([a["end_min"], n])
        solved_line.append([round(max(elapsed, solved_line[-1][0]), 2), n])

    bins = defaultdict(lambda: [0, 0.0, 0])   # minute -> output tokens, seconds of streaming, tokens streamed
    for r in rows:
        b = bins[int((r["t"] + r["total_s"] - t0) // 60)]
        tok, secs = r.get("completion_tokens") or 0, r["total_s"] - (r.get("ttft_s") or r.get("ttfb_s") or 0)
        b[0] += tok
        if tok and secs > 0:
            b[1] += secs
            b[2] += tok
    speed_line, tokens_line, total = [], [[0, 0]], 0
    for m in range(max(bins, default=-1) + 1):
        tok, secs, streamed = bins.get(m, (0, 0.0, 0))
        total += tok
        tokens_line.append([m + 1, round(total / 1000, 1)])
        speed_line.append([m + 0.5, round(streamed / secs, 1) if secs else None])
    per_request = [(r.get("completion_tokens") or 0) / max(r["total_s"] - (r.get("ttft_s") or r.get("ttfb_s") or 0), 1e-3)
                   for r in rows]

    # In progress: no graded attempt matches the session, it is younger than the cap, and it carries tools (a request
    # without any is the harness summarising a long session, not an attempt).
    still_open = [{"min": round((now - rs[0]["t"]) / 60, 1), "requests": len(rs)} for sid, rs in sess.items()
                  if sid not in matched and now - rs[0]["t"] <= cap_s + 60 and not all(r.get("tools") == 0 for r in rs)
                  ] if live else []
    label = str(bug.get("label") or folder.name)
    return {
        "label": label[len("sprint-"):] if label.startswith("sprint-") else label,
        "notes": bug.get("notes") or "", "started": bug.get("started") or "",
        "timeout_min": round(cap_s / 60, 1),
        "state": state, "quiet_min": round(quiet / 60, 1), "elapsed_min": round(elapsed, 1),
        "expected": expected, "done": done, "solved": sum(a["solved"] for a in flat),
        "at_cap": sum(a["cap"] for a in flat),
        "attempt_min": round(sum(a["wall_s"] or 0 for a in flat) / 60, 1),
        "requests": len(rows), "out_tokens": total,
        "stream_tps": round(st.median(per_request), 1) if per_request else None,
        "timed": timed, "solved_line": solved_line, "speed_line": speed_line, "tokens_line": tokens_line,
        "swap_line": read_swap(folder / "swap.log"), "tasks": tasks,
        "open": sorted(still_open, key=lambda s: -s["min"]),
    }


def short_names(labels):
    """What tells the labels apart: each without the words they all start with (`a-b-x`, `a-b-y` -> `x`, `y`)."""
    parts = [label.split("-") for label in labels]
    k = 0
    while len(parts) > 1 and all(len(p) > k for p in parts) and len({p[k] for p in parts}) == 1:
        k += 1
    return ["-".join(p[k:]) or "base" for p in parts]


def snapshot(folder, others=(), now=None):
    out = {"run": run(folder, now), "vs": [run(o, now) for o in others]}
    for r, short in zip([out["run"], *out["vs"]], short_names([out["run"]["label"], *(v["label"] for v in out["vs"])]),
                        strict=True):
        r["short"] = short
    return out


def resolve(name):
    path = Path(name)
    return path if path.is_dir() else ROOT / "results" / "sprint" / name


def handler(folder, others):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] == "/data.json":
                body, kind = json.dumps(snapshot(folder, others)).encode(), "application/json"
            elif self.path.split("?")[0] == "/":
                body, kind = PAGE.read_bytes(), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("label", help="a folder under results/sprint, or a path to a run folder")
    ap.add_argument("--vs", action="append", default=[], help="an earlier run to draw beside it (up to three)")
    ap.add_argument("--port", type=int, default=8200)
    a = ap.parse_args()
    if len(a.vs) > 3:
        raise SystemExit("--vs: three runs at most, so every line keeps its own colour")
    folder, others = resolve(a.label), [resolve(v) for v in a.vs]
    for f in (*others, folder.parent):
        if not f.is_dir():
            raise SystemExit(f"no such run folder: {f}")
    print(f"sprint dash: http://127.0.0.1:{a.port}  ({folder.name}{''.join(' vs ' + o.name for o in others)})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), handler(folder, others)).serve_forever()


if __name__ == "__main__":
    main()
