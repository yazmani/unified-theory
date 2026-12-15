"""sprint/dash.py: what the live page is told about a run folder."""
import json
import os
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
import dash


def request(t, session, prompt, tokens=50, total=10.0):
    return {"t": t, "session": session, "status": 200, "ttft_s": 1.0, "total_s": total, "prompt_tokens": prompt,
            "completion_tokens": tokens}


def attempt(solved, prompt, wall, timeout=False):
    return {"run": 1, "resolved": solved, "timeout": timeout, "wall_s": wall, "tool_calls": 3, "prompt_tokens": prompt,
            "fail_to_pass": "1/1" if solved else "0/1"}


def folder(tmp, tasks, requests, at=1125, label="sprint-demo-temp02"):
    path = Path(tmp)
    (path / "bugfix.json").write_text(json.dumps({"label": label, "timeout_s": 900, "tasks": tasks}))
    (path / "requests.jsonl").write_text("".join(json.dumps(r) + "\n" for r in requests) + '{"t": 1')   # a line half written
    (path / "swap.log").write_text("x swap 1024.00M\nx swap 2048.00M\n")
    for name in ("bugfix.json", "requests.jsonl"):
        os.utime(path / name, (at, at))
    return path


REQUESTS = [request(1000, "s1", 100), request(1030, "s1", 200), request(1060, "s2", 500), request(1100, "s3", 70)]
TASKS = {"a-1": [attempt(True, 300, 40.0)], "b-2": [attempt(False, 500, 900.0, timeout=True)], "c-3": []}


class RunTest(unittest.TestCase):
    def test_a_run_in_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = dash.run(folder(tmp, TASKS, REQUESTS), now=1130)
        self.assertEqual((r["label"], r["state"]), ("demo-temp02", "running"))
        self.assertEqual((r["solved"], r["done"], r["expected"], r["at_cap"]), (1, 2, 3, 1))
        self.assertEqual(r["attempt_min"], 15.7)
        self.assertEqual((r["requests"], r["out_tokens"]), (4, 200))
        self.assertEqual(r["stream_tps"], 5.6)   # 50 tokens in the 9 s after the first one
        self.assertEqual(r["open"], [{"min": 0.5, "requests": 1}])   # s3 matches no graded attempt

    def test_attempts_get_their_minute_from_the_session_with_the_same_prompt_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = dash.run(folder(tmp, TASKS, REQUESTS), now=1130)
        self.assertTrue(r["timed"])
        self.assertEqual(r["tasks"]["a-1"][0]["end_min"], 0.67)   # s1 ends 40 s after the first request
        self.assertEqual(r["solved_line"], [[0, 0], [0.67, 1], [1.17, 1], [2.17, 1]])
        self.assertEqual(r["tokens_line"], [[0, 0], [1, 0.1], [2, 0.2]])   # thousands, running total
        self.assertEqual(r["swap_line"], [[1, 1.0], [2, 2.0]])

    def test_an_attempt_cut_at_the_cap_without_a_session_keeps_the_line(self):
        tasks = {"a-1": [attempt(True, 300, 40.0)], "b-2": [attempt(False, 12345, 900.0, timeout=True)]}
        with tempfile.TemporaryDirectory() as tmp:
            r = dash.run(folder(tmp, tasks, REQUESTS), now=1130 + 3000)
        self.assertEqual((r["state"], r["timed"], r["at_cap"]), ("finished", True, 1))
        self.assertEqual(r["solved_line"], [[0, 0], [0.67, 1], [1.83, 1]])

    def test_sessions_older_than_the_cap_are_not_in_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = dash.run(folder(tmp, TASKS, REQUESTS, at=2090), now=2100)   # s3 began 1,000 s ago, the cap is 900 s
        self.assertEqual((r["state"], r["open"]), ("running", []))

    def test_a_request_without_tools_is_not_an_attempt(self):
        summary = dict(request(1105, "s4", 9000), tools=0)   # the harness summarising a long session
        with tempfile.TemporaryDirectory() as tmp:
            r = dash.run(folder(tmp, TASKS, [*REQUESTS, summary]), now=1130)
        self.assertEqual(r["open"], [{"min": 0.5, "requests": 1}])

    def test_no_solved_line_when_the_log_does_not_cover_the_attempts(self):
        tasks = {"a-1": [attempt(True, 999, 40.0)]}
        with tempfile.TemporaryDirectory() as tmp:
            r = dash.run(folder(tmp, tasks, REQUESTS), now=5000)
        self.assertEqual((r["state"], r["timed"], r["solved_line"], r["open"]), ("finished", False, [], []))
        self.assertEqual(r["elapsed_min"], 1.8)   # to the last request, not to now

    def test_states_of_an_unfinished_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = folder(tmp, TASKS, REQUESTS)
            self.assertEqual(dash.run(path, now=1125 + 400)["state"], "quiet")
            self.assertEqual(dash.run(path, now=1125 + 2000)["state"], "stopped")
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(dash.run(tmp)["state"], "waiting")


class NamesTest(unittest.TestCase):
    def test_short_names_drop_the_shared_start(self):
        self.assertEqual(dash.short_names(["a-b-temp02", "a-b-s181"]), ["temp02", "s181"])
        self.assertEqual(dash.short_names(["a-b-temp02", "a-b"]), ["temp02", "base"])
        self.assertEqual(dash.short_names(["a-b"]), ["a-b"])

    def test_snapshot_names_every_run(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            s = dash.snapshot(folder(tmp, TASKS, REQUESTS), [folder(other, TASKS, REQUESTS, label="sprint-demo")], now=1130)
        self.assertEqual([s["run"]["short"], s["vs"][0]["short"]], ["temp02", "base"])


if __name__ == "__main__":
    unittest.main()
