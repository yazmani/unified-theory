#!/usr/bin/env python3
"""Ask a model for the pages of the visual bench: one request per task, one self-contained HTML file per answer.

Each task in tasks.json is sent as a single user message (the shared preamble, the three.js note where the task
needs it, then prompts/<id>.md). The answer's HTML is saved for grade.py; nothing is run here.

  python3 -I bench/visual/run.py --url http://127.0.0.1:8000 --model local --label my-model [--jobs 2]
      [--only ID ...] [--max-tokens 32000] [--extra JSON] [--notes TEXT] [--force]

Writes .local/visual/<label>/<id>.html, the full answer in raw/<id>.txt, and run.json (time and token counts per
task). Running the same label again asks only for the pages that are missing.
"""
import argparse, concurrent.futures, json, re, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parent.parent / ".local" / "visual"
FENCE = re.compile(r"```[ \t]*([\w+-]*)[ \t]*\r?\n(.*?)(?:\n```|\Z)", re.S)


def tasks(only=None):
    rows = json.loads((HERE / "tasks.json").read_text())
    return [t for t in rows if not only or t["id"] in only]


def prompt(task) -> str:
    """The whole message for one task."""
    parts = ["_preamble"] + (["_three"] if task.get("three") else []) + [task["id"]]
    return "\n\n".join((HERE / "prompts" / f"{p}.md").read_text().strip() for p in parts) + "\n"


def extract_html(answer: str):
    """The page in a model's answer: the largest fenced block that holds a document, else the bare document.

    A block cut off by the token limit (no closing fence) is kept as it is: the grader shows what it renders."""
    blocks = [body for lang, body in FENCE.findall(answer) if lang.lower() in ("html", "") and re.search(r"<(!doctype|html|body|svg|canvas|script)\b", body, re.I)]
    if blocks:
        return max(blocks, key=len).strip() + "\n"
    m = re.search(r"<!doctype html.*?(</html>|\Z)|<html\b.*?(</html>|\Z)", FENCE.sub("", answer), re.I | re.S)   # not inside another language's block
    return m.group(0).strip() + "\n" if m else None


def ask(url, body, api_key=None, timeout=3600):
    """One streamed chat completion: the answer text, and what it cost."""
    body = {**body, "stream": True, "stream_options": {"include_usage": True}}
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", **({"Authorization": f"Bearer {api_key}"} if api_key else {})})
    t0, text, reasoning, usage, finish = time.perf_counter(), [], 0, {}, None
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                continue
            try:
                ev = json.loads(line[5:])
            except json.JSONDecodeError:
                continue
            usage = ev.get("usage") or usage
            for ch in ev.get("choices") or []:
                d = ch.get("delta") or {}
                text.append(d.get("content") or "")
                reasoning += len(d.get("reasoning_content") or d.get("reasoning") or "")
                finish = ch.get("finish_reason") or finish
    return "".join(text), {"seconds": round(time.perf_counter() - t0, 1), "output_tokens": usage.get("completion_tokens"),
                           "prompt_tokens": usage.get("prompt_tokens"), "reasoning_chars": reasoning, "finish": finish}


def one(a, task, out: Path):
    body = {"messages": [{"role": "user", "content": prompt(task)}], "max_tokens": a.max_tokens, **json.loads(a.extra)}
    if a.model:
        body["model"] = a.model
    try:
        answer, info = ask(a.url, body, a.api_key)
    except Exception as e:   # a failed request is a task with no page, not the end of the run
        return {"error": f"{type(e).__name__}: {e}"[:200]}
    (out / "raw").mkdir(exist_ok=True)
    (out / "raw" / f"{task['id']}.txt").write_text(answer)
    html = extract_html(answer)
    if html:
        (out / f"{task['id']}.html").write_text(html)
    return {**info, "chars": len(html or ""), "page": bool(html)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--url", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--jobs", type=int, default=2, help="requests at once")
    ap.add_argument("--max-tokens", type=int, default=32000)
    ap.add_argument("--extra", default="{}", help='JSON merged into each request, e.g. {"reasoning_effort":"low"}')
    ap.add_argument("--notes", default="")
    ap.add_argument("--api-key", default=None)
    ap.add_argument("--force", action="store_true", help="ask again for pages that exist")
    a = ap.parse_args()
    out = WORK / a.label
    out.mkdir(parents=True, exist_ok=True)
    state = out / "run.json"
    run = json.loads(state.read_text()) if state.exists() else {"tasks": {}}
    run.update(label=a.label, model=a.model, when=time.strftime("%Y-%m-%d"), notes=a.notes, max_tokens=a.max_tokens, extra=json.loads(a.extra))
    todo = [t for t in tasks(a.only) if a.force or not (out / f"{t['id']}.html").exists()]
    with concurrent.futures.ThreadPoolExecutor(max(1, a.jobs)) as pool:
        for task, info in zip(todo, pool.map(lambda t: one(a, t, out), todo), strict=True):
            run["tasks"][task["id"]] = info
            state.write_text(json.dumps(run, indent=1))
            print(f"{task['id']:22s} " + (info.get("error") or f"{info['seconds']:7.1f} s  {info['output_tokens'] or 0:6d} tokens  "
                  f"{info['chars']:6d} chars  {info['finish']}{'' if info['page'] else '  NO PAGE'}"), flush=True)
    print(f"pages in {out}")


if __name__ == "__main__":
    main()
