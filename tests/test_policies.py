"""Request policies of the sprint proxy (sprint/policies.py)."""
import copy
import json
import unittest

import support  # noqa: F401
import policies


def tool(text, call_id=None):
    m = {"role": "tool", "content": text}
    if call_id:
        m["tool_call_id"] = call_id
    return m


class EffortTest(unittest.TestCase):
    def test_sets_effort_when_the_request_has_none(self):
        body = {"messages": []}
        self.assertEqual(policies.make("effort:low").apply(body, {}), "effort=low")
        self.assertEqual(body["reasoning_effort"], "low")

    def test_keeps_the_request_own_effort(self):
        body = {"reasoning_effort": "high"}
        self.assertIsNone(policies.make("effort:low").apply(body, {}))
        self.assertEqual(body["reasoning_effort"], "high")

    def test_defaults_to_low(self):
        self.assertEqual(policies.make("effort").level, "low")

    def test_rejects_an_unknown_level(self):
        with self.assertRaises(SystemExit):
            policies.make("effort:tiny")


class BudgetTest(unittest.TestCase):
    def test_caps_thinking(self):
        body = {}
        self.assertEqual(policies.make("budget:4096").apply(body, {}), "budget=4096")
        self.assertEqual(body["thinking_token_budget"], 4096)


class AdaptiveTest(unittest.TestCase):
    def setUp(self):
        self.policy = policies.make("adaptive:8192/512")

    def budget(self, messages):
        body = {"messages": messages}
        note = self.policy.apply(body, {})
        return body["thinking_token_budget"], note

    def test_the_task_itself_gets_the_high_budget(self):
        self.assertEqual(self.budget([{"role": "user", "content": "fix the bug"}]), (8192, "adaptive=8192:task"))

    def test_a_plain_tool_result_gets_the_low_budget(self):
        msgs = [{"role": "user", "content": "fix"}, {"role": "assistant", "content": ""}, tool("def f():\n    return 1")]
        self.assertEqual(self.budget(msgs), (512, "adaptive=512:ok"))

    def test_a_failing_tool_result_gets_the_high_budget(self):
        msgs = [{"role": "user", "content": "fix"}, tool("Traceback (most recent call last):\n  ...")]
        self.assertEqual(self.budget(msgs), (8192, "adaptive=8192:fail"))

    def test_every_result_of_the_last_turn_is_read(self):
        msgs = [{"role": "user", "content": "fix"}, tool("1 failed, 3 passed"), tool("ok")]
        self.assertEqual(self.budget(msgs)[0], 8192)

    def test_an_older_failure_does_not_count(self):
        msgs = [{"role": "user", "content": "fix"}, tool("AssertionError"), {"role": "assistant", "content": ""},
                tool("file written")]
        self.assertEqual(self.budget(msgs)[0], 512)

    def test_content_given_as_parts(self):
        msgs = [{"role": "user", "content": "fix"}, tool([{"type": "text", "text": "exit code 1"}])]
        self.assertEqual(self.budget(msgs)[0], 8192)

    def test_default_budgets(self):
        p = policies.make("adaptive")
        self.assertEqual((p.hi, p.lo), (8192, 1024))


class MaskTest(unittest.TestCase):
    """Mask may rewrite history, so what matters is that it rewrites it the same way on every later request."""

    def session(self, n_tools, chars=4000):
        msgs = [{"role": "user", "content": "fix the bug"}]
        for i in range(n_tools):
            msgs.append({"role": "assistant", "content": "", "reasoning_content": "think " * 50,
                         "tool_calls": [{"id": f"c{i}", "function": {"name": "bash", "arguments": json.dumps({"command": "ls"})}}]})
            msgs.append(tool(f"output {i}\n" + "x" * chars, f"c{i}"))
        return msgs

    def test_a_short_session_is_left_alone(self):
        policy = policies.make("mask:48000/8/16000")
        body = {"messages": self.session(3)}
        before = copy.deepcopy(body)
        self.assertIsNone(policy.apply(body, {"session": "s"}))
        self.assertEqual(body, before)

    def test_a_long_session_is_cut_and_the_last_outputs_stay(self):
        policy = policies.make("mask:2000/2/1000")
        body = {"messages": self.session(10)}
        note = policy.apply(body, {"session": "s"})
        self.assertTrue(note.startswith("mask=cut:"), note)
        outputs = [m["content"] for m in body["messages"] if m["role"] == "tool"]
        self.assertTrue(all(o.startswith("[Output removed") for o in outputs[:-2]))
        self.assertTrue(all(o.startswith("output ") for o in outputs[-2:]))
        self.assertEqual(body["messages"][0], {"role": "user", "content": "fix the bug"})

    def test_the_cut_is_the_same_on_the_next_request(self):
        policy = policies.make("mask:2000/2/5000")
        first = {"messages": self.session(10)}
        self.assertTrue(policy.apply(first, {"session": "s"}).startswith("mask=cut:"))
        longer = self.session(10) + [{"role": "assistant", "content": "next"}, tool("small", "c10")]
        second = {"messages": longer}
        note = policy.apply(second, {"session": "s"})
        self.assertTrue(note.startswith("mask=held:"), note)
        n = len(first["messages"])
        self.assertEqual(second["messages"][:n], first["messages"])   # the engine's cached prefix still matches

    def test_sessions_do_not_share_a_cut(self):
        policy = policies.make("mask:2000/2/1000")
        policy.apply({"messages": self.session(10)}, {"session": "a"})
        body = {"messages": self.session(2)}
        self.assertIsNone(policy.apply(body, {"session": "b"}))

    def test_a_rewritten_history_starts_over(self):
        policy = policies.make("mask:2000/2/1000")
        policy.apply({"messages": self.session(10)}, {"session": "s"})
        fresh = {"messages": [{"role": "user", "content": "fix the bug"}, tool("summary", "other")]}
        self.assertEqual(policy.apply(fresh, {"session": "s"}), "mask=reset")


class MakeTest(unittest.TestCase):
    def test_unknown_policy(self):
        with self.assertRaises(SystemExit):
            policies.make("turbo")

    def test_every_policy_is_registered_by_its_name(self):
        self.assertEqual(sorted(policies.REGISTRY), ["adaptive", "budget", "effort", "mask"])


if __name__ == "__main__":
    unittest.main()
