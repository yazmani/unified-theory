"""Request policies for the sprint proxy. Each policy edits a chat-completion request body in place before it goes
to the engine and returns a short note for the log (or None when it did nothing).

Rule for every policy: never rewrite a message the engine has already seen. Harnesses resend the whole history on
every request and the engine reuses its cache only for an identical prefix, so a policy may only change the newest
message, or change earlier ones in a way that is a pure function of their content (the same edit every time).
The one deliberate exception is Mask: it cuts the history at rare, sticky points, and each cut costs one re-prefill
of the (shorter) prompt from that point on.
"""
import hashlib
import json
import re
import threading


class Budget:
    """budget:N - cap thinking at N tokens per request (Splash `thinking_token_budget`)."""
    name = "budget"

    def __init__(self, arg):
        self.n = int(arg or 8192)

    def apply(self, body, rec):
        body["thinking_token_budget"] = self.n
        return f"budget={self.n}"


class Effort:
    """effort:LEVEL - set `reasoning_effort` on every request that does not set one (none, minimal, low, medium, high,
    xhigh or max; default low). What a level does is up to the server and the model's chat template, so check it with
    a few requests before a run. It sets no thinking cap: the server's own stays in force."""
    name = "effort"
    LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")

    def __init__(self, arg):
        self.level = arg or "low"
        if self.level not in self.LEVELS:
            raise SystemExit(f"effort: unknown level {self.level!r}; known: {', '.join(self.LEVELS)}")

    def apply(self, body, rec):
        if body.get("reasoning_effort"):
            return None
        body["reasoning_effort"] = self.level
        return f"effort={self.level}"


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


def _chars(m):
    return (len(_text(m.get("content"))) + len(m.get("reasoning_content") or "")
            + sum(len(json.dumps(tc)) for tc in m.get("tool_calls") or []))


class Mask:
    """mask:TRIGGER/KEEP/GROW - observation masking. Once a session's prompt passes about TRIGGER tokens, cut its
    history: every tool output but the last KEEP becomes a one-line note, and the assistant turns before them lose
    their thinking and the long string arguments of their tool calls (file contents written, long edits), which are
    on disk now. The commands the agent ran and what it said stay. Default 48000/8/16000.

    The cut is sticky: it is stored per session as the key of the last masked tool message and applied the same way
    to every later request, so the engine's cache holds until the next cut. The next cut comes only once the prompt
    has grown GROW tokens past what the last cut left (and is over TRIGGER): without that, a session whose unmasked
    part alone passes TRIGGER would cut, and lose its cache, on every request (seen in the first A/B, 2026-12-02).
    Tokens are estimated from characters (0.30 per character on KAT-Ornith sessions, thinking included: the chat
    template renders the thinking of earlier turns). If the harness rewrites its history (its own compaction) and
    the stored key is gone, the session starts over uncut."""
    name = "mask"
    TOK_PER_CHAR = 0.30
    ARG_CHARS = 400   # tool-call string arguments longer than this are cut in masked turns

    def __init__(self, arg):
        parts = (arg or "").split("/")
        vals = [int(x) for x in parts if x] + [48000, 8, 16000][len([x for x in parts if x]):]
        self.trigger, self.keep, self.grow = vals[:3]
        self.cut = {}      # session -> (key of the last masked tool message, estimated tokens the cut left)
        self.lock = threading.Lock()

    @staticmethod
    def _key(m):
        return m.get("tool_call_id") or hashlib.sha1(_text(m.get("content")).encode()).hexdigest()

    @staticmethod
    def _note(m):
        t = _text(m.get("content"))
        return (f"[Output removed to save context: {t.count(chr(10)) + 1} lines, {len(t)} characters. "
                "Run the command again if you need it.]")

    @classmethod
    def _short(cls, v):
        if isinstance(v, str) and len(v) > cls.ARG_CHARS:
            return f"[{len(v)} characters removed to save context]"
        if isinstance(v, dict):
            return {k: cls._short(x) for k, x in v.items()}
        if isinstance(v, list):
            return [cls._short(x) for x in v]
        return v

    @classmethod
    def _apply_cut(cls, msgs, lo, hi):
        """Mask messages[lo..hi] (inclusive). Never mask a message twice: the note would describe the note."""
        for j in range(lo, hi + 1):
            m = msgs[j]
            if m.get("role") == "tool":
                m["content"] = cls._note(m)
            elif m.get("role") == "assistant":
                m.pop("reasoning_content", None)
                for tc in m.get("tool_calls") or []:
                    fn = tc.get("function") or {}
                    a = fn.get("arguments")
                    if isinstance(a, str) and len(a) > cls.ARG_CHARS:
                        try:
                            fn["arguments"] = json.dumps(cls._short(json.loads(a)), ensure_ascii=False)
                        except json.JSONDecodeError:
                            pass

    def _est(self, msgs):
        return int(sum(_chars(m) for m in msgs) * self.TOK_PER_CHAR)

    def apply(self, body, rec):
        msgs = body.get("messages") or []
        sess = rec.get("session")
        tools = [j for j, m in enumerate(msgs) if m.get("role") == "tool"]
        with self.lock:
            cid, left = self.cut.get(sess, (None, 0))
        upto = next((j for j in tools if self._key(msgs[j]) == cid), None) if cid else None
        reset = cid is not None and upto is None
        if upto is not None:
            self._apply_cut(msgs, 0, upto)
        else:
            left = 0
        est = self._est(msgs)
        moved = False
        if est > max(self.trigger, left + self.grow) and len(tools) > self.keep:
            new = tools[-self.keep - 1]
            if upto is None or new > upto:
                key = self._key(msgs[new])   # before masking: later requests resend the original text
                self._apply_cut(msgs, 0 if upto is None else upto + 1, new)
                upto, moved = new, True
                est = self._est(msgs)
                with self.lock:
                    self.cut[sess] = (key, est)
        if upto is None:
            return "mask=reset" if reset else None
        rec["mask_est_tokens"] = est
        return f"mask={'cut' if moved else 'held'}:{upto}"


REGISTRY = {c.name: c for c in (Budget, Effort, Adaptive, Mask)}


def make(spec):
    name, _, arg = spec.partition(":")
    if name not in REGISTRY:
        raise SystemExit(f"unknown policy {name!r}; known: {sorted(REGISTRY)}")
    return REGISTRY[name](arg)
