#!/usr/bin/env python3
"""Grade the pages of one label of the visual bench in headless Chrome.

Each page is opened at 1280 × 800 from a local server, with every request to another host refused and counted.
Two screenshots are taken two seconds apart, then the task's checks run: four built-in ones (loads,
self_contained, not_blank, moves) and the ones in checks/<id>.js, which read the page through helpers.js. A
check that needs to press keys, click, resize or switch to dark mode gets a page of its own. A missing or broken
page fails every check of its task, so every label is scored out of the same total.

  .venv/bin/python bench/visual/grade.py LABEL [--only ID ...] [--jobs 2] [--notes TEXT]

Needs Playwright for Python and Google Chrome (bench/visual/setup.sh). Writes results/visual/<label>.json (which
checks passed, counts, times: no page content) and screenshots in .local/visual/<label>/shots/.
"""
import argparse, base64, concurrent.futures, functools, http.server, json, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = ROOT / ".local" / "visual"
VIEW = {"width": 1280, "height": 800}
FIRST_SHOT, SECOND_SHOT, SETTLE = 2.5, 2.0, 1.2   # seconds: load to first screenshot, first to second, load to a check's actions
TASK_TIMEOUT = 300

META = """() => window.__T.checks.map((c) => ({ name: c.name || null, names: c.names || null, own: !!(c.fresh || c.do), pre: !!c.pre,
  ms: c.ms || 20000, settle: c.settle, do: (c.do || []).map((s) => Object.fromEntries(Object.entries(s).map(([k, v]) => [k, typeof v === 'function' ? '__fn__' : v]))) }))"""
SNAP = "() => { try { return window.__T.snap ? window.__T.snap(window.__H) : null; } catch (e) { return null; } }"
TEST = """([i, A, B, P, IMG, ms]) => {
  const c = window.__T.checks[i], norm = (v) => (typeof v === 'string' ? v : !!v);
  const late = new Promise((done) => setTimeout(() => done('timed out'), ms));
  const work = Promise.resolve().then(() => c.test(window.__H, A, B, P, IMG)).then((v) => (c.names
    ? Object.fromEntries(c.names.map((n) => [n, v && typeof v === 'object' && n in v ? norm(v[n]) : 'no result'])) : norm(v)));
  return Promise.race([work, late]);
}"""
IMAGE = """async ([a, b]) => {
  const W = 160, H = 100, n = W * H;
  const read = async (s, w = W, h = H) => { const i = new Image(); i.src = 'data:image/png;base64,' + s; await i.decode();
    const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); x.drawImage(i, 0, 0, w, h); return x.getImageData(0, 0, w, h).data; };
  const A = await read(a), B = await read(b), bins = new Map(), band = Math.floor(H / 3);
  let top = 0, bottom = 0, mean = 0, warm = 0, diff = 0;
  for (let i = 0; i < n; i++) {
    const r = B[4 * i], g = B[4 * i + 1], u = B[4 * i + 2], l = (0.2126 * r + 0.7152 * g + 0.0722 * u) / 255, row = Math.floor(i / W);
    const k = ((r >> 4) << 8) | ((g >> 4) << 4) | (u >> 4); bins.set(k, (bins.get(k) || 0) + 1);
    mean += l; if (row < band) top += l; if (row >= H - band) bottom += l;
    if (r > u + 50 && l > 0.45) warm++;
    if (Math.abs(r - A[4 * i]) + Math.abs(g - A[4 * i + 1]) + Math.abs(u - A[4 * i + 2]) > 24) diff++;
  }
  return { colors: bins.size, dominant: Math.max(...bins.values()) / n, mean: mean / n, top: top / (band * W), bottom: bottom / (band * W),
    warm: warm / n, hues: window.__H.hueCount(await read(b, 1280, 800), 40), diff: diff / n };   // hues at full size: a planet can be 8 px wide
}"""


def tasks(only=None):
    return [t for t in json.loads((HERE / "tasks.json").read_text()) if not only or t["id"] in only]


def builtins(names, loaded, errors, external, img):
    """The checks every task can ask for, from what the browser saw."""
    all_ = {"loads": loaded and not errors or (errors[0][:120] if errors else False),
            "self_contained": (loaded and not external) or (f"{len(external)} requests to other hosts, first {external[0][:80]}" if external else False),
            "not_blank": bool(img) and img["dominant"] < 0.985 and img["colors"] >= 6,
            "moves": bool(img) and img["diff"] >= 0.0005}   # a still page gives exactly 0
    return {n: all_[n] for n in names}


def score(checks: dict) -> dict:
    """passed, total and the names that failed, from {check: True | False | 'why it failed'}."""
    failed = [n for n, v in checks.items() if v is not True]
    return {"passed": len(checks) - len(failed), "total": len(checks), "failed": failed}


def summary(per_task: dict, families: dict) -> dict:
    """Headline numbers of a label: the mean share of checks passed per task, so a task with many checks weighs like one with few."""
    share = lambda ids: round(sum(per_task[i]["passed"] / per_task[i]["total"] for i in ids) / len(ids), 3) if ids else None
    by_family = {}
    for i in per_task:
        by_family.setdefault(families[i], []).append(i)
    return {"tasks": len(per_task), "score": share(list(per_task)), "perfect": sum(t["passed"] == t["total"] for t in per_task.values()),
            "checks_passed": sum(t["passed"] for t in per_task.values()), "checks": sum(t["total"] for t in per_task.values()),
            "families": {f: share(ids) for f, ids in by_family.items()}}


# ---- one task, in its own process: a page that hangs the browser costs its own checks only ----

def emit(**row):
    print(json.dumps(row), flush=True)


def grade_one(label, task, port):
    from playwright.sync_api import sync_playwright
    tid, base = task["id"], f"http://127.0.0.1:{port}/"
    url, shots = f"{base}{label}/{tid}.html", WORK / label / "shots"
    helpers, source = (HERE / "helpers.js").read_text(), "window.__T = " + (HERE / "checks" / f"{tid}.js").read_text()
    shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=metal"] if sys.platform == "darwin" else [])
        blank = browser.new_page()
        blank.add_script_tag(content=helpers)
        blank.add_script_tag(content=source)
        meta = blank.evaluate(META)
        names = [n for c in meta for n in (c["names"] or [c["name"]])]
        emit(names=task["builtins"] + names)
        if not (WORK / label / f"{tid}.html").exists():
            emit(done=True, note="no page")
            return

        def open_page():
            ctx = browser.new_context(viewport=VIEW, device_scale_factor=1, color_scheme="light")
            page, errors, external = ctx.new_page(), [], []
            page.set_default_timeout(5000)

            def route(r):
                if r.request.url.startswith(base):
                    r.continue_()
                else:
                    external.append(r.request.url)
                    r.abort()
            page.route("**/*", route)
            page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0] if str(e) else "error"))
            loaded = True
            try:
                page.goto(url, wait_until="load", timeout=20000)
                page.add_script_tag(content=helpers)
                page.add_script_tag(content=source)
            except Exception as e:
                loaded, _ = False, errors.append(str(e).splitlines()[0])
            return ctx, page, errors, external, loaded

        ctx, page, errors, external, loaded = open_page()
        A = B = img = None
        if loaded:
            page.wait_for_timeout(FIRST_SHOT * 1000)
            a = page.screenshot(path=str(shots / f"{tid}-a.png"))
            A = page.evaluate(SNAP)
            page.wait_for_timeout(SECOND_SHOT * 1000)
            b = page.screenshot(path=str(shots / f"{tid}.png"))
            B = page.evaluate(SNAP)
            img = blank.evaluate(IMAGE, [base64.b64encode(a).decode(), base64.b64encode(b).decode()])
            (shots / f"{tid}-a.png").unlink()
            try:
                emit(metrics={"source_chars": len((WORK / label / f"{tid}.html").read_text(errors="replace")), **page.evaluate("() => window.__H.metrics()"),
                              "console_errors": len(errors), "image": {k: round(v, 4) for k, v in img.items()}})
            except Exception:
                pass
        for n, v in builtins(task["builtins"], loaded, errors, external, img).items():
            emit(check=n, result=v)

        def act(pg, i, j, step, P):
            """One step of a check's `do` list. Returns the new P for a `run` step, else P."""
            arg = lambda k: pg.evaluate("([i, j, k, P]) => window.__T.checks[i].do[j][k](window.__H, P)", [i, j, k, P]) if step[k] == "__fn__" else step[k]
            if "key" in step:
                pg.keyboard.down(step["key"]); pg.wait_for_timeout(step.get("ms", 100)); pg.keyboard.up(step["key"])
            elif "press" in step:
                pg.keyboard.press(step["press"])
            elif "wait" in step:
                pg.wait_for_timeout(step["wait"])
            elif "click" in step or "hover" in step:
                kind = "click" if "click" in step else "hover"
                at = arg(kind)
                if isinstance(at, str):
                    box = pg.evaluate("(s) => { const b = window.__H.box(s); return b && [b.cx, b.cy]; }", at)
                    if not box:
                        raise RuntimeError(f"nothing to {kind}: {at}")
                    at = box
                pg.mouse.move(at[0] - 30, at[1] - 30)
                pg.mouse.move(at[0], at[1], steps=6)
                if kind == "click":
                    pg.mouse.down(); pg.mouse.up()
            elif "drag" in step:
                x1, y1, x2, y2 = arg("drag")
                pg.mouse.move(x1, y1); pg.mouse.down(); pg.mouse.move(x2, y2, steps=10); pg.mouse.up()
            elif "viewport" in step:
                pg.set_viewport_size({"width": step["viewport"][0], "height": step["viewport"][1]})
            elif "scheme" in step:
                pg.emulate_media(color_scheme=step["scheme"])
            elif "fill" in step:
                pg.fill(step["fill"][0], step["fill"][1])
            elif "run" in step:
                v = arg("run")
                return P if v is None else v
            return P

        for i, c in enumerate(meta):
            own = None
            try:
                if not loaded:
                    raise RuntimeError("the page did not load")
                pg, P = page, None
                if c["own"]:
                    own = open_page()
                    pg = own[1]
                    if not own[4]:
                        raise RuntimeError("the page did not load")
                    pg.wait_for_timeout((c["settle"] or SETTLE) * 1000)
                if c["pre"]:
                    P = pg.evaluate("(i) => window.__T.checks[i].pre(window.__H)", i)
                for j, step in enumerate(c["do"]):
                    P = act(pg, i, j, step, P)
                result = pg.evaluate(TEST, [i, A, B, P, img, c["ms"]])
            except Exception as e:
                result = (str(e).splitlines() or ["error"])[0].replace("Page.evaluate: ", "")[:160] or "error"
            for n in c["names"] or [c["name"]]:
                emit(check=n, result=result[n] if isinstance(result, dict) else result)
            if own:
                own[0].close()
        emit(done=True)
        browser.close()


# ---- the run ----

def serve(folder: Path):
    """A quiet local file server on a free port; returns the port."""
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd.server_address[1]


def collect(lines, task):
    """A task's result from what its grading process printed before it ended or was stopped."""
    names, checks, metrics, done, note = [], {}, {}, False, ""
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        names = row.get("names", names)
        metrics = row.get("metrics", metrics)
        done = done or bool(row.get("done"))
        note = row.get("note", note)
        if "check" in row:
            checks[row["check"]] = row["result"]
    why = note or ("" if done else "the grader stopped")
    full = {n: checks.get(n, why or False) for n in names or task["builtins"]}
    return {"family": task["family"], **score(full), "why": {n: v for n, v in full.items() if isinstance(v, str)}, "metrics": metrics}


def run_task(label, task, port):
    proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), label, "--one", task["id"], "--port", str(port)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, err = proc.communicate(timeout=TASK_TIMEOUT)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
    if proc.returncode not in (0, -9) and not out:
        print(err.strip()[-2000:], file=sys.stderr)
    return collect(out.splitlines(), task)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("label")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--jobs", type=int, default=2, help="pages graded at once")
    ap.add_argument("--notes", default=None)
    ap.add_argument("--one", help=argparse.SUPPRESS)
    ap.add_argument("--port", type=int, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.one:
        return grade_one(a.label, tasks([a.one])[0], a.port)
    folder = WORK / a.label
    if not folder.is_dir():
        sys.exit(f"no pages for {a.label}: {folder} does not exist")
    if not (WORK / "vendor" / "three.module.js").exists():
        sys.exit("three.js is not in .local/visual/vendor: run bench/visual/setup.sh")
    if not (folder / "vendor").exists():
        (folder / "vendor").symlink_to("../vendor")
    port, todo = serve(WORK), tasks(a.only)
    out = ROOT / "results" / "visual" / f"{a.label}.json"
    old = json.loads(out.read_text()) if out.exists() else {}
    run = json.loads((folder / "run.json").read_text()) if (folder / "run.json").exists() else {}
    per_task = dict(old.get("tasks", {})) if a.only else {}
    with concurrent.futures.ThreadPoolExecutor(max(1, a.jobs)) as pool:
        for task, res in zip(todo, pool.map(lambda t: run_task(a.label, t, port), todo), strict=True):
            gen = run.get("tasks", {}).get(task["id"], {})
            res.update({k: gen[k] for k in ("seconds", "output_tokens", "finish") if gen.get(k) is not None})
            per_task[task["id"]] = res
            print(f"{task['id']:22s} {res['passed']:2d}/{res['total']:2d}  " + " ".join(res["failed"]), flush=True)
    order = [t["id"] for t in tasks() if t["id"] in per_task]
    per_task = {i: per_task[i] for i in order}
    result = {"label": a.label, "model": run.get("model") or old.get("model"), "when": run.get("when") or time.strftime("%Y-%m-%d"),
              "notes": a.notes if a.notes is not None else run.get("notes") or old.get("notes", ""),
              "summary": summary(per_task, {t["id"]: t["family"] for t in tasks()}), "tasks": per_task}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n")
    s = result["summary"]
    print(f"{a.label}: {s['score'] * 100:.1f}% of checks per task, {s['perfect']}/{s['tasks']} tasks with every check, {s['checks_passed']}/{s['checks']} checks -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
