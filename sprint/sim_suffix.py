#!/usr/bin/env python3
"""Offline estimate: how much of an agent's output could a drafter copy from text it has already seen?

  python3 -I sprint/sim_suffix.py .local/sprint/LABEL [more capture dirs ...]

Reads the proxy's text capture (each session's last request, which holds the whole history, and every answer) and
replays the answers in time order. At each step a drafter matches the last few tokens of the output against a source
and proposes what followed there (up to 16 tokens); the proposal is accepted up to the first token that differs from
the real output. Two sources:

  prompt   this request's prompt (which holds the session's history) and the answer so far: what prompt lookup sees
           (Splash has it since 1.7.0)
  +corpus  that, plus every earlier answer of every session (SuffixDecoding's global tree): repeated tool-call patterns, test
           commands, recurring phrases of the model's thinking

Prints the share of output tokens a source covers and tokens per verification step, split by thinking, text and
tool-call arguments. Tokens are approximated with a Qwen-style pre-tokenizer (words with their leading space,
numbers, punctuation runs); shares are comparable between sources, absolute speedups are not. Prints no text.
"""
import json, re, sys
from collections import defaultdict
from pathlib import Path

PIECE = re.compile(r"""'s|'t|'re|'ve|'m|'ll|'d| ?[A-Za-z_]+| ?\d{1,3}| ?[^\sA-Za-z_\d]+|\s+(?!\S)|\s+""")
N, MAXD = 3, 16   # match the last N tokens; propose up to MAXD


def toks(s):
    return PIECE.findall(s or "")


class Index:
    """N-gram -> last position, over an append-only token list."""

    def __init__(self):
        self.t, self.pos = [], {}

    def add(self, ts):
        for x in ts:
            self.t.append(x)
            if len(self.t) > N:
                self.pos[tuple(self.t[-N - 1:-1])] = len(self.t) - 1

    def propose(self, ctx):
        p = self.pos.get(tuple(ctx[-N:]))
        return self.t[p:p + MAXD] if p is not None else []


def msg_text(m):
    parts = [m.get("reasoning_content") or ""]
    c = m.get("content")
    parts.append(c if isinstance(c, str) else "".join(x.get("text") or "" for x in c or [] if isinstance(x, dict)))
    for tc in m.get("tool_calls") or []:
        parts.append(((tc.get("function") or {}).get("arguments")) or "")
    return "\n".join(p for p in parts if p)


def replay(answer, sources):
    """Return per-kind (tokens, covered, steps) for one answer given drafter sources (list of Index)."""
    out = {}
    ctx_ext = Index()   # the answer so far
    ctx = []
    for kind in ("reasoning", "content", "tool_args"):
        ts = toks(answer.get(kind))
        i = cov = steps = 0
        while i < len(ts):
            best = []
            for src in sources + [ctx_ext]:
                prop = src.propose(ctx) if len(ctx) >= N else []
                k = 0
                while k < len(prop) and i + k < len(ts) and prop[k] == ts[i + k]:
                    k += 1
                if k > len(best):
                    best = ts[i:i + k]
            adv = len(best) + 1   # accepted draft plus the token the model writes itself
            adv = min(adv, len(ts) - i)
            cov += min(len(best), adv)
            steps += 1
            ctx.extend(ts[i:i + adv]); ctx_ext.add(ts[i:i + adv])
            i += adv
        out[kind] = (len(ts), cov, steps)
    return out


def main():
    sessions = []
    for d in sys.argv[1:]:
        for s in sorted(Path(d).iterdir()):
            lr, an = s / "last_request.json", s / "answers.jsonl"
            if lr.exists() and an.exists():
                msgs = json.loads(lr.read_text())["messages"]
                answers = [json.loads(l) for l in open(an)]
                sessions.append((s.name, msgs, answers))
    if not sessions:
        sys.exit("no captured sessions")
    # prompt of request i = messages before the i-th assistant message
    corpus = Index()
    tot = {src: defaultdict(lambda: [0, 0, 0]) for src in ("prompt", "+corpus")}
    # interleave sessions by request number: a rough stand-in for time order
    events = sorted(((a["i"], si, a) for si, (_, _, ans) in enumerate(sessions) for a in ans), key=lambda e: (e[0], e[1]))
    prompt_idx = {}
    for i, si, ans in events:
        name, msgs, _ = sessions[si]
        if si not in prompt_idx:
            prompt_idx[si] = (Index(), 0)   # (index, messages consumed)
        idx, used = prompt_idx[si]
        cut, seen = len(msgs), 0
        for j, m in enumerate(msgs):
            if m.get("role") == "assistant":
                seen += 1
                if seen == i:
                    cut = j
                    break
        for m in msgs[used:cut]:
            idx.add(toks(msg_text(m)))
        prompt_idx[si] = (idx, max(used, cut))
        for src, srcs in (("prompt", [idx]), ("+corpus", [idx, corpus])):
            for kind, (n, c, st) in replay(ans, srcs).items():
                t = tot[src][kind]
                t[0] += n; t[1] += c; t[2] += st
        for kind in ("reasoning", "content", "tool_args"):
            corpus.add(toks(ans.get(kind)))
    print(f"{len(sessions)} sessions, {len(events)} answers")
    for src in ("prompt", "+corpus"):
        allt = [sum(tot[src][k][x] for k in tot[src]) for x in range(3)]
        parts = " · ".join(f"{k} {100 * v[1] / max(v[0], 1):.0f}% ({v[0] / max(v[2], 1):.2f}/step)" for k, v in tot[src].items())
        print(f"  {src:<8} covers {100 * allt[1] / max(allt[0], 1):.0f}% of {allt[0]} tokens, "
              f"{allt[0] / max(allt[2], 1):.2f} tokens per step | {parts}")


if __name__ == "__main__":
    main()
