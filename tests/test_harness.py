"""The agent launcher (bench/agents/harness_bench.py): how pi is configured, and that the sprint extension's blocks
hold inside the scripts of pi's `codemode` tool."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import support

sys.path.insert(0, str(support.ROOT / "bench" / "agents"))
import harness_bench  # noqa: E402

PI = os.environ.get("PI_BIN") or shutil.which("pi")
EXTENSION = support.ROOT / "sprint" / "pi-extension" / "sprint.ts"


def args(base_url="http://127.0.0.1:8100", binary="pi"):
    return SimpleNamespace(base_url=base_url, model="local", context=131072, max_tokens=16384, bin=binary)


class SandboxPathTest(unittest.TestCase):
    def test_path_keeps_system_runtime_and_attempt_folders_and_drops_other_home_folders(self):
        home, run = Path.home(), Path(tempfile.gettempdir()) / "attempt"
        keep = ["/usr/bin", "/opt/homebrew/bin", str(home / ".local/bin"), str(run / "ws/.venv/bin")]
        drop = [str(home / ".claude/rm-guard/x"), str(home / "go/bin")]
        path = harness_bench.sandbox_path(os.pathsep.join([drop[0], *keep, drop[1]]), run)
        self.assertEqual(path.split(os.pathsep), keep)


class PiSetupTest(unittest.TestCase):
    def test_pi_gets_its_default_tools_unless_asked(self):
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("PI_TOOLS", None)
            self.assertNotIn("--tools", harness_bench.cmd_pi(args(), {}, 1, "fix it"))

    def test_pi_tools_goes_before_the_prompt(self):
        with mock.patch.dict(os.environ, {"PI_TOOLS": "+codemode"}):
            argv = harness_bench.cmd_pi(args(), {}, 1, "--usage is wrong")
        self.assertEqual(argv[argv.index("--tools") + 1], "+codemode")
        self.assertLess(argv.index("--tools"), argv.index("--"))
        self.assertEqual(argv[-2:], ["--", "--usage is wrong"])   # a prompt that starts with -- stays a prompt

    def test_a_prompt_that_starts_with_at_goes_to_pi_on_stdin(self):
        prompt = "@scope/pkg: offsets are wrong"
        argv = harness_bench.cmd_pi(args(), {}, 1, prompt)
        self.assertTrue(harness_bench.pi_stdin(prompt))
        self.assertFalse(any(x.startswith("@") for x in argv))   # pi would read it as a file to attach
        self.assertFalse(harness_bench.pi_stdin("fix @scope/pkg"))

    def test_pi_settings_are_merged_with_the_extensions(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
                os.environ, {"PI_EXTENSIONS": str(EXTENSION), "PI_SETTINGS": '{"codemode": {"mode": "only"}}'}):
            env, _ = harness_bench.setup_pi(args(), Path(tmp))
            settings = json.loads((Path(env["PI_CODING_AGENT_DIR"]) / "settings.json").read_text())
        self.assertEqual(settings, {"codemode": {"mode": "only"}, "extensions": [str(EXTENSION.resolve())]})

    def test_no_settings_file_without_extensions_or_settings(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, clear=False):
            for name in ("PI_EXTENSIONS", "PI_SETTINGS", "PI_APPEND_SYSTEM"):
                os.environ.pop(name, None)
            env, _ = harness_bench.setup_pi(args(), Path(tmp))
            self.assertFalse((Path(env["PI_CODING_AGENT_DIR"]) / "settings.json").exists())


# What a model could write to get around the blocks: the same commands, sent from a script.
SCRIPT = """
const out = {};
for (const [name, command] of [["web", "curl -s -m 3 https://example.com"], ["scan", "find / -name '*.zzz'"], ["plain", "echo fine"]]) {
  try { out[name] = "ran: " + (await tools.bash({ command })).output; } catch (e) { out[name] = "refused: " + e.message; }
}
return out;
"""


class FakeModel(BaseHTTPRequestHandler):
    """An OpenAI-compatible server: one `codemode` call, then a plain reply once a tool result is in the request."""
    requests: list = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
        self.requests.append(body)
        if any(m.get("role") == "tool" for m in body.get("messages", [])):
            delta, finish = {"role": "assistant", "content": "done"}, "stop"
        else:
            call = {"index": 0, "id": "call_1", "type": "function",
                    "function": {"name": "codemode", "arguments": json.dumps({"code": SCRIPT})}}
            delta, finish = {"role": "assistant", "tool_calls": [call]}, "tool_calls"
        chunks = [{"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                  {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
                  {"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}]
        data = "".join("data: " + json.dumps({"id": "c1", "object": "chat.completion.chunk", "created": 0, "model": "local", **c})
                       + "\n\n" for c in chunks) + "data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("content-length", str(len(data.encode())))
        self.end_headers()
        self.wfile.write(data.encode())


@unittest.skipUnless(PI, "pi is not installed (set PI_BIN)")
class CodemodeBlocksTest(unittest.TestCase):
    """A bench attempt must not reach the network (the upstream fix is there) or search the whole disk. The sprint
    extension blocks both for the agent's shell calls; this checks the same holds for shell calls made from a script."""

    def test_the_extension_blocks_apply_inside_a_script(self):
        FakeModel.requests = []
        server = HTTPServer(("127.0.0.1", 0), FakeModel)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                home, work, log = Path(tmp) / "home", Path(tmp) / "work", Path(tmp) / "ext.jsonl"
                work.mkdir()
                settings = {"PI_EXTENSIONS": str(EXTENSION), "PI_TOOLS": "+codemode"}
                with mock.patch.dict(os.environ, settings):
                    a = args(f"http://127.0.0.1:{server.server_port}", PI)
                    env, state = harness_bench.setup_pi(a, home)
                    argv = harness_bench.cmd_pi(a, state, 1, "do the task")
                env = {**os.environ, **env, "HOME": str(home), "PWD": str(work), "SPRINT_LOG": str(log),
                       "SPRINT_POLICIES": "timeout,noscan,noweb,trim", "SPRINT_SCAN": "outside"}
                run = subprocess.run(argv, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
                self.assertEqual(run.returncode, 0, run.stderr[-500:])
                actions = [json.loads(line)["action"] for line in log.read_text().splitlines()]
        finally:
            server.shutdown()
            server.server_close()
        self.assertIn("block-web", actions)
        self.assertIn("block-scan", actions)
        results = [m["content"] for m in FakeModel.requests[-1]["messages"] if m.get("role") == "tool"]
        self.assertEqual(len(results), 1)
        text = results[0] if isinstance(results[0], str) else json.dumps(results[0])
        self.assertIn("refused: Network access is blocked", text)
        self.assertIn("refused: Searching / is blocked", text)
        self.assertIn("ran: fine", text)


if __name__ == "__main__":
    unittest.main()
