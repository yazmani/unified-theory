"""Where agent time goes, from pi transcripts: model time vs tool time, tool time by command kind.
   python3 -I bench/bugfix/tooltime.py LABEL [LABEL ...]   (sandbox dirs sprint-LABEL-TASK-rN, pi harness)

Model time is each reply's durationMs (includes waiting for the server when attempts share it); tool time is each
tool result's durationMs. Unlike the proxy report's gaps, this stays right when two runs of a task share a session id."""
import collections, glob, json, os, re, sys

SB = os.environ["TMPDIR"] + "/agent-sandbox/bugfix/"


def kind(name, args):
    if name != "bash":
        return name
    c = args.get("command", "")
    if re.search(r"pytest", c):
        return "bash:pytest"
    if re.search(r"(python[\d.]*|\.venv/bin/python)\b", c):
        return "bash:python"
    if re.search(r"^\s*(cd [^;&]+&&\s*)?(grep|rg|find|ls|cat|sed|head|tail|wc|awk)\b", c):
        return "bash:search/read"
    if re.search(r"\bgit\b", c):
        return "bash:git"
    if re.search(r"\b(pip|uv)\b", c):
        return "bash:install"
    return "bash:other"


def attempt(path):
    msgs = []
    for l in open(path):
        try:
            e = json.loads(l)
        except ValueError:
            continue
        if e.get("type") == "message_end":
            msgs.append(e["message"])
    calls, model_ms, tool = {}, 0, []
    first = last = None
    for m in msgs:
        ts = m.get("timestamp")
        if ts:
            first = first or ts
            last = max(last or ts, ts + (m.get("durationMs") or 0))
        if m["role"] == "assistant":
            model_ms += m.get("durationMs") or 0
            for c in m.get("content") or []:
                if c.get("type") == "toolCall":
                    calls[c["id"]] = (c["name"], c.get("arguments") or {})
        elif m["role"] == "toolResult":
            n, a = calls.get(m["toolCallId"], (m.get("toolName"), {}))
            tool.append((kind(n, a), m.get("durationMs") or 0, a.get("command", "")[:160], m.get("isError")))
    return (last - first) if first else 0, model_ms, tool


for label in sys.argv[1:]:
    wall = model = 0
    by = collections.defaultdict(lambda: [0, 0])
    slow = []
    n = 0
    for p in glob.glob(SB + f"sprint-{label}-*-r*/turn1.jsonl"):
        w, m, tl = attempt(p)
        n += 1; wall += w; model += m
        task = p.split(f"sprint-{label}-")[1].split("/")[0]
        for k, d, cmd, _err in tl:
            by[k][0] += 1; by[k][1] += d
            slow.append((d, task, k, cmd))
    tool_ms = sum(v[1] for v in by.values())
    print(f"\n== {label}: {n} attempts, wall {wall/60000:.0f} min, model {model/60000:.0f} min ({100*model/wall:.0f}%), "
          f"tools {tool_ms/60000:.0f} min ({100*tool_ms/wall:.0f}%), other {100*(wall-model-tool_ms)/wall:.0f}%")
    for k, (c, d) in sorted(by.items(), key=lambda x: -x[1][1]):
        print(f"   {k:18} calls {c:5}  {d/60000:6.1f} min  {100*d/max(tool_ms,1):4.0f}% of tool time  median-ish {d/max(c,1)/1000:6.1f} s/call")
    slow.sort(reverse=True)
    print("   slowest calls:")
    for d, task, k, cmd in slow[:12]:
        print(f"     {d/1000:7.1f} s  {task:20} {k:16} {cmd[:110]!r}")
    big = sum(d for d, *_ in slow if d > 60000)
    print(f"   calls over 60 s: {sum(1 for d, *_ in slow if d > 60000)}, {big/60000:.0f} min ({100*big/max(tool_ms,1):.0f}% of tool time)")
