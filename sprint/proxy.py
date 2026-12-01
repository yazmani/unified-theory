#!/usr/bin/env python3
"""sprint proxy: an OpenAI-compatible pass-through between a coding agent and a local engine.

It measures every model request of an agent session (thinking, text and tool-call output, time to first byte, the
gap before the next request, which is tool and harness time) and can apply speed policies to the requests.
Standard library only.

  python3 -I sprint/proxy.py --upstream http://127.0.0.1:8000 --port 8100 --log runs/LABEL.jsonl [--policy NAME ...] \
      [--capture .local/sprint/LABEL]

Point the harness at http://127.0.0.1:8100. One JSON line per request goes to --log (counts and times, no text).
--capture also saves the text: each session's latest request and every answer, for offline studies (drafting,
compression). It contains the code under work: keep it out of git.
"""
import argparse, hashlib, http.client, json, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import policies  # noqa: E402

HOP = {"connection", "keep-alive", "transfer-encoding", "content-length", "host", "proxy-connection", "upgrade"}


class State:
    upstream = None
    log = None
    lock = threading.Lock()
    policies = []
    last_done = {}     # session -> time its previous response ended (gap = tool + harness time)
    seq = {}           # session -> request count
    capture = None     # directory for text capture, or None


def session_key(body):
    """The first user message identifies an agent session: harnesses resend the whole history every request."""
    for m in body.get("messages") or []:
        if m.get("role") == "user":
            c = m.get("content")
            text = c if isinstance(c, str) else json.dumps(c, sort_keys=True)
            return hashlib.sha1(text.encode()).hexdigest()[:12]
    return "none"


def text_len(content):
    if isinstance(content, str):
        return len(content)
    if isinstance(content, list):
        return sum(len(p.get("text") or "") for p in content if isinstance(p, dict))
    return 0


class SSEMeter:
    """Counts what the model wrote, from streamed chat-completion chunks (or one non-streamed body)."""

    def __init__(self, keep_text=False):
        self.reasoning = self.content = self.tool_args = self.tool_calls = 0
        self.text = {"reasoning": [], "content": [], "tool_args": []} if keep_text else None
        self.finish = None
        self.usage = None
        self.t_token = None   # when the first generated text arrived (Splash sends keep-alive chunks before it)
        self.buf = b""

    def feed(self, data: bytes):
        self.buf += data
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            line = line.strip()
            if line.startswith(b"data:"):
                payload = line[5:].strip()
                if payload and payload != b"[DONE]":
                    try:
                        self.chunk(json.loads(payload))
                    except json.JSONDecodeError:
                        pass

    def chunk(self, obj):
        if obj.get("usage"):
            self.usage = obj["usage"]
        for ch in obj.get("choices") or []:
            d = ch.get("delta") or ch.get("message") or {}
            r, c = d.get("reasoning_content") or d.get("reasoning") or "", d.get("content") or ""
            if self.t_token is None and (r or c or d.get("tool_calls")):
                self.t_token = time.time()
            self.reasoning += len(r)
            self.content += len(c)
            if self.text is not None:
                self.text["reasoning"].append(r)
                self.text["content"].append(c)
            for tc in d.get("tool_calls") or []:
                if tc.get("id"):
                    self.tool_calls += 1
                    if self.text is not None:
                        self.text["tool_args"].append(f"\n<call {((tc.get('function') or {}).get('name')) or ''}>\n")
                args = ((tc.get("function") or {}).get("arguments")) or ""
                self.tool_args += len(args)
                if self.text is not None:
                    self.text["tool_args"].append(args)
            if ch.get("finish_reason"):
                self.finish = ch["finish_reason"]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"   # close-delimited responses: streaming needs no chunked encoding

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.forward(None)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.forward(self.rfile.read(n))

    def forward(self, raw):
        t0 = time.time()
        body, rec = None, None
        if raw and self.path.rstrip("/").endswith("/chat/completions"):
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = None
        if body is not None:
            sess = session_key(body)
            with State.lock:
                i = State.seq[sess] = State.seq.get(sess, 0) + 1
                gap = t0 - State.last_done[sess] if sess in State.last_done else None
            msgs = body.get("messages") or []
            last = msgs[-1] if msgs else {}
            rec = {"t": round(t0, 3), "session": sess, "i": i, "gap_s": round(gap, 3) if gap is not None else None,
                   "messages": len(msgs), "prompt_chars": sum(text_len(m.get("content")) for m in msgs),
                   "last_role": last.get("role"), "last_chars": text_len(last.get("content")),
                   "tools": len(body.get("tools") or []), "stream": bool(body.get("stream"))}
            applied = []
            for p in State.policies:
                note = p.apply(body, rec)
                if note:
                    applied.append(note)
            rec["policies"] = applied
            if body.get("stream"):
                body.setdefault("stream_options", {})["include_usage"] = True
            raw = json.dumps(body).encode()

        up = urlsplit(State.upstream)
        conn = http.client.HTTPConnection(up.hostname, up.port or 80, timeout=3600)
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        if raw is not None:
            headers["Content-Length"] = str(len(raw))
        try:
            conn.request(self.command, self.path, body=raw, headers=headers)
            resp = conn.getresponse()
        except OSError as e:
            self.send_error(502, f"upstream: {e}")
            return
        self.send_response(resp.status)
        for k, v in resp.getheaders():
            if k.lower() not in HOP:
                self.send_header(k, v)
        self.end_headers()
        meter, t_first = SSEMeter(keep_text=rec is not None and State.capture is not None), None
        try:
            while True:
                data = resp.read1(65536)
                if not data:
                    break
                if t_first is None:
                    t_first = time.time()
                if rec is not None:
                    meter.feed(data)
                self.wfile.write(data)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            if rec is not None:
                rec["client_gone"] = True
        finally:
            conn.close()
        if rec is None:
            return
        if not body.get("stream"):
            try:
                meter.chunk(json.loads(meter.buf or b"{}"))
            except json.JSONDecodeError:
                pass
        t1 = time.time()
        u = meter.usage or {}
        rec.update({"status": resp.status, "ttfb_s": round((t_first or t1) - t0, 3),
                    "ttft_s": round((meter.t_token or t1) - t0, 3), "total_s": round(t1 - t0, 3),
                    "reasoning_chars": meter.reasoning, "content_chars": meter.content,
                    "tool_arg_chars": meter.tool_args, "tool_calls": meter.tool_calls, "finish": meter.finish,
                    "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                    "cached_tokens": (u.get("prompt_tokens_details") or {}).get("cached_tokens")})
        if State.capture is not None:
            cap = State.capture / rec["session"]
            cap.mkdir(parents=True, exist_ok=True)
            (cap / "last_request.json").write_text(json.dumps(body))
            with open(cap / "answers.jsonl", "a") as f:
                f.write(json.dumps({"i": rec["i"], **{k: "".join(v) for k, v in meter.text.items()}}) + "\n")
        with State.lock:
            State.last_done[rec["session"]] = t1
            State.log.write(json.dumps(rec) + "\n")
            State.log.flush()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--upstream", default="http://127.0.0.1:8000")
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--log", required=True)
    ap.add_argument("--policy", action="append", default=[], help="NAME or NAME:ARG; see policies.py")
    ap.add_argument("--capture", default=None, help="directory for request and answer text (keep out of git)")
    a = ap.parse_args()
    State.upstream = a.upstream
    Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    State.log = open(a.log, "a")
    State.policies = [policies.make(p) for p in a.policy]
    State.capture = Path(a.capture) if a.capture else None
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    srv.daemon_threads = True
    print(f"sprint proxy :{a.port} -> {a.upstream}; policies {[p.name for p in State.policies]}; log {a.log}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
