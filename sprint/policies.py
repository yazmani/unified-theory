"""Request policies for the sprint proxy. Each policy edits a chat-completion request body in place before it goes
to the engine and returns a short note for the log (or None when it did nothing).

Rule for every policy: never rewrite a message the engine has already seen. Harnesses resend the whole history on
every request and the engine reuses its cache only for an identical prefix, so a policy may only change the newest
message, or change earlier ones in a way that is a pure function of their content (the same edit every time).
"""


class Budget:
    """budget:N - cap thinking at N tokens per request (Splash `thinking_token_budget`)."""
    name = "budget"

    def __init__(self, arg):
        self.n = int(arg or 8192)

    def apply(self, body, rec):
        body["thinking_token_budget"] = self.n
        return f"budget={self.n}"


import re

FAIL = re.compile(r"Traceback|\bFAILED\b|\bfailed\b|\bERROR\b|Error:|AssertionError|exit code [1-9]|Command exited with code [1-9]")


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text") or "" for p in content if isinstance(p, dict))
    return ""


class Adaptive:
    """adaptive:HIGH/LOW - think up to HIGH tokens when there is something to work out (the task itself, or a tool
    result that shows a failure: traceback, failed test, error exit) and up to LOW after a plain tool result (a file
    read, a listing, an edit that went through). Default 8192/1024."""
    name = "adaptive"

    def __init__(self, arg):
        hi, _, lo = (arg or "8192/1024").partition("/")
        self.hi, self.lo = int(hi), int(lo or 1024)

    def apply(self, body, rec):
        msgs = body.get("messages") or []
        last = msgs[-1] if msgs else {}
        if last.get("role") != "tool":
            n, why = self.hi, "task"
        else:
            # several tool results can follow one assistant turn: look at all of them
            tail = []
            for m in reversed(msgs):
                if m.get("role") != "tool":
                    break
                tail.append(_text(m.get("content")))
            fail = any(FAIL.search(t) for t in tail)
            n, why = (self.hi, "fail") if fail else (self.lo, "ok")
        body["thinking_token_budget"] = n
        return f"adaptive={n}:{why}"


REGISTRY = {c.name: c for c in (Budget, Adaptive)}


def make(spec):
    name, _, arg = spec.partition(":")
    if name not in REGISTRY:
        raise SystemExit(f"unknown policy {name!r}; known: {sorted(REGISTRY)}")
    return REGISTRY[name](arg)
