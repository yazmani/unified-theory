#!/usr/bin/env python3
"""Build the side-by-side gallery of the visual bench: every graded label's screenshot of every task.

Reads results/visual/*.json and the screenshots grade.py left in .local/visual/<label>/shots/, and writes
.local/visual/index.html. The checks say what works; the gallery is where you judge how it looks.

  python3 -I bench/visual/gallery.py            # write the page
  python3 -I bench/visual/gallery.py --serve    # write it and serve it: screenshots link to the live pages
"""
import argparse, functools, html, http.server, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = ROOT / ".local" / "visual"

CSS = """
:root { --bg: #f6f7f8; --card: #fff; --ink: #16202a; --soft: #5b6875; --line: #dde2e7; --good: #1d7a55; --bad: #b3402e; --bar: #2f6f9f; }
@media (prefers-color-scheme: dark) { :root { --bg: #12161b; --card: #1b2129; --ink: #e8edf2; --soft: #9aa7b4; --line: #2c3540; --good: #58c79a; --bad: #f08a76; --bar: #6fb1e0; } }
* { box-sizing: border-box; }
body { margin: 0; padding: 32px 28px 64px; background: var(--bg); color: var(--ink); font: 15px/1.5 system-ui, sans-serif; }
h1 { font-size: 26px; margin: 0 0 4px; } h2 { font-size: 18px; margin: 40px 0 2px; } p { margin: 0; color: var(--soft); max-width: 75ch; }
table { border-collapse: collapse; margin-top: 20px; font-variant-numeric: tabular-nums; }
th, td { padding: 7px 14px 7px 0; text-align: right; border-bottom: 1px solid var(--line); white-space: nowrap; }
th { font-weight: 600; color: var(--soft); } th:first-child, td:first-child { text-align: left; }
.row { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(300px, 1fr); gap: 16px; margin-top: 12px; overflow-x: auto; padding-bottom: 6px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
.card img, .none { display: block; width: 100%; aspect-ratio: 16 / 10; object-fit: cover; background: #000; }
.none { display: grid; place-items: center; color: #9aa7b4; background: repeating-linear-gradient(45deg, #20262d, #20262d 8px, #262d35 8px, #262d35 16px); }
.meta { padding: 10px 12px 12px; } .top { display: flex; justify-content: space-between; gap: 12px; font-weight: 600; }
.bar { height: 4px; margin: 8px 0; background: var(--line); border-radius: 2px; } .bar i { display: block; height: 100%; background: var(--bar); border-radius: 2px; }
.small { font-size: 13px; color: var(--soft); } .ok { color: var(--good); }
details summary { cursor: pointer; font-size: 13px; color: var(--bad); } ul { margin: 6px 0 0; padding-left: 18px; font-size: 13px; } li span { color: var(--soft); }
"""


def load():
    """Graded labels, best first."""
    runs = [json.loads(p.read_text()) for p in sorted((ROOT / "results" / "visual").glob("*.json"))]
    return sorted(runs, key=lambda r: -(r["summary"]["score"] or 0))


def card(run, tid) -> str:
    e, label, t = html.escape, run["label"], run["tasks"].get(tid)
    if not t:
        return f'<div class="card"><div class="none">not run</div><div class="meta"><div class="top"><span>{e(label)}</span></div></div></div>'
    shot = WORK / label / "shots" / f"{tid}.png"
    picture = (f'<a href="{e(label)}/{e(tid)}.html"><img loading="lazy" src="{e(label)}/shots/{e(tid)}.png" alt="{e(label)}: {e(tid)}"></a>'
               if shot.exists() else '<div class="none">no page</div>')
    cost = " · ".join(x for x in (f'{t["seconds"]:.0f} s' if t.get("seconds") else "", f'{t["output_tokens"]:,} tokens' if t.get("output_tokens") else "",
                                  "cut off at the token limit" if t.get("finish") == "length" else "") if x)
    m = t.get("metrics") or {}
    detail = " · ".join(f"{m[k]:,} {name}" for k, name in (("source_chars", "characters"), ("svg_shapes", "SVG shapes"), ("meshes", "meshes"), ("triangles", "triangles"), ("materials", "materials")) if m.get(k))
    failed = "".join(f'<li>{e(n)}<span>{": " + e(str(t["why"][n])) if n in t.get("why", {}) else ""}</span></li>' for n in t["failed"])
    checks = f'<details><summary>{len(t["failed"])} failed</summary><ul>{failed}</ul></details>' if t["failed"] else '<div class="small ok">every check passes</div>'
    return (f'<div class="card">{picture}<div class="meta"><div class="top"><span>{e(label)}</span><span>{t["passed"]}/{t["total"]}</span></div>'
            f'<div class="bar"><i style="width:{100 * t["passed"] / t["total"]:.0f}%"></i></div><div class="small">{e(detail)}</div><div class="small">{e(cost)}</div>{checks}</div></div>')


def page(runs, tasks) -> str:
    e = html.escape
    families = list(dict.fromkeys(t["family"] for t in tasks))
    head = "".join(f"<th>{e(f)}</th>" for f in families)
    rows = "".join(
        f'<tr><td>{e(r["label"])}</td><td>{r["summary"]["score"] * 100:.0f}%</td><td>{r["summary"]["perfect"]}/{r["summary"]["tasks"]}</td>'
        f'<td>{r["summary"]["checks_passed"]}/{r["summary"]["checks"]}</td>'
        + "".join(f'<td>{r["summary"]["families"][f] * 100:.0f}%</td>' if r["summary"]["families"].get(f) is not None else "<td></td>" for f in families)
        + f'<td>{e(r.get("when") or "")}</td></tr>' for r in runs)
    sections = "".join(f'<h2>{e(t["title"])}</h2><p>{e(t["id"])} · {e(t["family"])}</p><div class="row">{"".join(card(r, t["id"]) for r in runs)}</div>' for t in tasks)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Visual bench</title>'
            f'<style>{CSS}</style><h1>Visual bench</h1><p>One request per task, one self-contained page per answer, graded in headless Chrome. '
            f'The score is the share of checks passed, averaged over the tasks. A screenshot opens the live page when this gallery is served '
            f'(<code>gallery.py --serve</code>).</p><table><tr><th>label</th><th>score</th><th>all checks</th><th>checks</th>{head}<th>run</th></tr>{rows}</table>{sections}</html>\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--serve", action="store_true", help="serve .local/visual on --port after writing the page")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    runs, tasks = load(), json.loads((HERE / "tasks.json").read_text())
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "index.html").write_text(page(runs, tasks))
    print(f"{len(runs)} labels -> {WORK / 'index.html'}")
    if a.serve:
        print(f"http://127.0.0.1:{a.port}/  (Ctrl-C to stop)")
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(WORK))
        http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler).serve_forever()


if __name__ == "__main__":
    main()
