"""The sprint proxy's own bookkeeping (sprint/proxy.py): session ids and what it counts from a stream."""
import json
import unittest

import support  # noqa: F401
import proxy


def sse(*chunks):
    return b"".join(b"data: " + json.dumps(c).encode() + b"\n\n" for c in chunks) + b"data: [DONE]\n\n"


class SessionKeyTest(unittest.TestCase):
    def test_the_first_user_message_names_the_session(self):
        a = {"messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "fix bug 1"}]}
        b = {"messages": a["messages"] + [{"role": "assistant", "content": "ok"}, {"role": "user", "content": "more"}]}
        self.assertEqual(proxy.session_key(a), proxy.session_key(b))

    def test_another_task_is_another_session(self):
        a = {"messages": [{"role": "user", "content": "fix bug 1"}]}
        b = {"messages": [{"role": "user", "content": "fix bug 2"}]}
        self.assertNotEqual(proxy.session_key(a), proxy.session_key(b))

    def test_content_given_as_parts(self):
        body = {"messages": [{"role": "user", "content": [{"type": "text", "text": "fix"}]}]}
        self.assertEqual(len(proxy.session_key(body)), 12)

    def test_no_user_message(self):
        self.assertEqual(proxy.session_key({"messages": []}), "none")
        self.assertEqual(proxy.session_key({}), "none")


class TextLenTest(unittest.TestCase):
    def test_lengths(self):
        self.assertEqual(proxy.text_len("abc"), 3)
        self.assertEqual(proxy.text_len([{"type": "text", "text": "ab"}, {"type": "image_url"}, "x"]), 2)
        self.assertEqual(proxy.text_len(None), 0)


class SSEMeterTest(unittest.TestCase):
    def test_counts_thinking_text_and_tool_arguments(self):
        m = proxy.SSEMeter()
        m.feed(sse(
            {"choices": [{"delta": {"reasoning_content": "hmm"}}]},
            {"choices": [{"delta": {"content": "hello"}}]},
            {"choices": [{"delta": {"tool_calls": [{"id": "c1", "function": {"name": "bash", "arguments": "{\"a\":"}}]}}]},
            {"choices": [{"delta": {"tool_calls": [{"function": {"arguments": "1}"}}]}}]},
            {"choices": [{"delta": {}, "finish_reason": "tool_calls"}], "usage": {"completion_tokens": 9}},
        ))
        self.assertEqual((m.reasoning, m.content, m.tool_args, m.tool_calls), (3, 5, 7, 1))
        self.assertEqual(m.finish, "tool_calls")
        self.assertEqual(m.usage, {"completion_tokens": 9})
        self.assertIsNotNone(m.t_token)

    def test_a_chunk_split_across_reads(self):
        m = proxy.SSEMeter()
        data = sse({"choices": [{"delta": {"content": "hello world"}}]})
        m.feed(data[:17])
        self.assertEqual(m.content, 0)
        m.feed(data[17:])
        self.assertEqual(m.content, 11)

    def test_keep_alive_and_broken_lines_are_skipped(self):
        m = proxy.SSEMeter()
        m.feed(b": keep-alive\n\ndata: {not json}\n\ndata: \n\n" + sse({"choices": [{"delta": {"content": "x"}}]}))
        self.assertEqual(m.content, 1)

    def test_keep_alive_chunks_do_not_start_the_clock(self):
        m = proxy.SSEMeter()
        m.feed(sse({"choices": [{"delta": {"role": "assistant"}}]}))
        self.assertIsNone(m.t_token)

    def test_a_non_streamed_body_and_kept_text(self):
        m = proxy.SSEMeter(keep_text=True)
        m.chunk({"choices": [{"message": {"content": "done", "reasoning": "why"}, "finish_reason": "stop"}]})
        self.assertEqual((m.reasoning, m.content, m.finish), (3, 4, "stop"))
        self.assertEqual("".join(m.text["content"]), "done")


if __name__ == "__main__":
    unittest.main()
