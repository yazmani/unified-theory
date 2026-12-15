"""tools/: the leak check, the link check, and the engine statistics read from a Splash server log."""
import unittest

import support
import check_links
import check_private
import session_stats

# Built from pieces so that this file does not itself trip the leak check.
HOME = "/" + "Users" + "/someone/project/file.py"
LINUX_HOME = "/" + "home" + "/someone/.cache"
TEMP = "/" + "var" + "/folders/ab/cd/T/x"
MAIL = "someone" + "@" + "example.org"
HOST = "macbook" + "." + "local"


def kinds(line, terms=()):
    return [kind for kind, _ in check_private.scan_line(line, terms)]


class LeakCheckTest(unittest.TestCase):
    def test_flags_what_must_not_be_published(self):
        self.assertEqual(kinds(f"cd {HOME}"), ["home path"])
        self.assertEqual(kinds(f"ls {LINUX_HOME}"), ["home path"])
        self.assertEqual(kinds(f"log in {TEMP}"), ["temp path"])
        self.assertEqual(kinds(f"contact {MAIL} for access"), ["email"])
        self.assertEqual(kinds(f"ssh {HOST}"), ["host name"])

    def test_reports_the_matched_text(self):
        self.assertEqual(check_private.scan_line(f"mail {MAIL}")[0], ("email", MAIL))

    def test_placeholders_and_public_addresses_pass(self):
        for line in ("/" + "home" + "/USER/project", "/" + "Users" + "/you/models", "/" + "home" + "/runner/work",
                     "123+name" + "@" + "users.noreply.github.com", "noreply" + "@" + "anthropic.com",
                     "see .local/README.md", "http://localhost:8000/v1", "a plain sentence."):
            self.assertEqual(kinds(line), [], line)

    def test_a_decorator_after_an_escaped_newline_is_not_an_address(self):
        self.assertEqual(kinds('"prompt": "def f(): pass\\n' + "@" + 'pytest.mark.parametrize"'), [])

    def test_markdown_cites_dates_not_times_of_day(self):
        doc = lambda line: [kind for kind, _ in check_private.scan_line(line, doc=True)]  # noqa: E731
        self.assertEqual(doc("the run started at 19" + ":06 and took 17 min"), ["clock time"])
        self.assertEqual(doc("measured this " + "morning"), ["time of day"])
        for line in ("2026-12-13: 10/20 in 54 attempt-min", "serve on 127.0.0.1:8000", "linear and MLA layers, 5:1",
                     "took 1:1 the same", "a 20-minute wait"):
            self.assertEqual(doc(line), [], line)
        self.assertEqual(kinds("swap.log: 19" + ":06:07 swap 5102M"), [])   # other files keep their timestamps

    def test_result_files_name_the_model_file_not_its_folder(self):
        res = lambda line: [kind for kind, _ in check_private.scan_line(line, result=True)]  # noqa: E731
        self.assertEqual(res('"notes": "Splash 1.8.2; --model-dir ' + "~" + '/models/q/model.gguf"'), ["local path"])
        self.assertEqual(res('"notes": "Splash 1.8.2; --model-dir model.gguf"'), [])
        self.assertEqual(kinds("hf download REPO --local-dir " + "~" + "/models/q"), [])   # guides may say where to put files

    def test_private_terms_match_in_any_case(self):
        self.assertEqual(kinds("Deployed for ACME Corp today", ["acme corp"]), ["private term"])
        self.assertEqual(kinds("nothing here", ["acme corp"]), [])


class LinkCheckTest(unittest.TestCase):
    README = support.ROOT / "README.md"

    def broken(self, text):
        anchors_of = lambda p: check_links.anchors(p.read_text("utf-8"))  # noqa: E731
        return [(target, why) for _, target, why in check_links.broken_links(self.README, text, anchors_of)]

    def test_anchor_of_a_heading(self):
        self.assertEqual(check_links.slug("Fresh set (mined)"), "fresh-set-mined")
        self.assertEqual(check_links.slug("Qwen4-35B-A3B (2026-12-04)"), "qwen4-35b-a3b-2026-12-04")
        self.assertEqual(check_links.slug("Using `the` *extension*"), "using-the-extension")
        self.assertEqual(check_links.slug("Gotcha: OpenCode trusts `$PWD`"), "gotcha-opencode-trusts-pwd")

    def test_repeated_headings_are_numbered(self):
        self.assertEqual(check_links.anchors("# Runs\n\n## Notes\n\n## Notes\n"), {"runs", "notes", "notes-1"})

    def test_good_links_pass(self):
        text = "[a](LICENSE) [b](docs/README.md#guides) [c](#license) [d](https://example.org/x) [e](sprint/)"
        self.assertEqual(self.broken(text), [])

    def test_a_missing_file_and_a_missing_heading_are_reported(self):
        text = "[a](docs/nope.md)\n[b](docs/README.md#no-such-heading)\n[c](#nowhere)"
        self.assertEqual(self.broken(text), [("docs/nope.md", "no such file"),
                                             ("docs/README.md#no-such-heading", "no such heading"),
                                             ("#nowhere", "no such heading")])

    def test_code_is_not_read_as_links(self):
        text = "`[x](nope.md)`\n```\n[y](nope.md)\n# not a heading\n```\n![image](nope.png)"
        self.assertEqual(self.broken(text), [])

    def test_tables_and_code_do_not_count_toward_the_page_length(self):
        text = "# Title\n\nthree plain words\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n```\ncode here\n```\n"
        self.assertEqual(check_links.words(text), 5)

    def test_a_long_page_and_a_working_note_are_reported(self):
        long_text = "word " * (check_links.MAX_WORDS + 1)
        self.assertEqual(len(check_links.page_faults("docs/findings/models.md", long_text)), 1)
        self.assertEqual(check_links.page_faults("docs/findings/models.md", "short"), [])
        for name in ("sprint/PLAN.md", "docs/journal.md", "sprint/log/runs.md", "docs/archive/2026-11.md", "TODO.md"):
            self.assertEqual(len(check_links.page_faults(name, "short")), 1, name)
        for name in ("README.md", "docs/guides/splash.md", "bench/long_session/README.md", "docs/methodology.md"):
            self.assertEqual(check_links.page_faults(name, "short"), [], name)


def done(req, inp, cached, out, ttft, tps, cycle=None):
    tail = f" · {cycle} tok/cycle" if cycle else ""
    return f"10:53:36 Done · request {req} · input {inp:,} · cached {cached:,} · output {out} · tools 4 · TTFT {ttft}s · {tps} tok/s{tail}"


class SessionStatsTest(unittest.TestCase):
    def test_no_request_lines(self):
        self.assertIsNone(session_stats.stats(["10:53:29 Loading", ""]))

    def test_totals_speeds_and_cache_hit(self):
        s = session_stats.stats([
            "10:53:32 Weights loaded in 2.39 s.",
            done(1, 12_000, 0, 100, 4.0, 150.0, 3.0),
            done(2, 13_000, 12_000, 300, 0.5, 100.0, 5.0),
            done(3, 13_400, 13_000, 8, 0.2, 999.0),          # a tiny answer: not a decode sample
        ])
        self.assertEqual(s["requests"], 3)
        self.assertEqual(s["generated_tokens"], 408)
        self.assertEqual(s["decode_peak_tps"], 150.0)
        self.assertEqual(s["decode_weighted_tps"], 112.5)     # (150*100 + 100*300) / 400
        self.assertEqual(s["prefix_cache_hit"], round(25_000 / 38_400, 3))
        self.assertEqual(s["prefill_mean_tps"], round(13_400 / 4.7))
        self.assertEqual(s["prefill_mean_tps_2k_plus"], 3000)  # only the first request read 2K+ new tokens
        self.assertEqual(s["accept_tokens_per_cycle"], 4.0)
        self.assertEqual(s["largest_prompt"]["input"], 13_400)

    def test_percentile(self):
        self.assertEqual(session_stats.pct([3, 1, 2], 50), 2)
        self.assertEqual(session_stats.pct([1, 2, 3, 4], 95), 4)
        self.assertIsNone(session_stats.pct([], 50))


if __name__ == "__main__":
    unittest.main()
