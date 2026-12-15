"""bench/visual: the task set is consistent, answers are read correctly, and scoring cannot be gamed by a broken page.

Nothing here needs a browser or a model; the check files are parsed with node when it is installed.
"""
import importlib.util
import json
import re
import shutil
import subprocess
import unittest

import support

VISUAL = support.ROOT / "bench" / "visual"
BUILTINS = {"loads", "self_contained", "not_blank", "moves"}


def load(name):
    spec = importlib.util.spec_from_file_location(f"visual_{name}", VISUAL / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


run, grade, gallery = load("run"), load("grade"), load("gallery")
TASKS = json.loads((VISUAL / "tasks.json").read_text())


class TaskSetTest(unittest.TestCase):
    def test_every_task_has_a_prompt_and_checks_and_nothing_is_left_over(self):
        ids = [t["id"] for t in TASKS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual({p.stem for p in (VISUAL / "prompts").glob("*.md")} - {"_preamble", "_three"}, set(ids))
        self.assertEqual({p.stem for p in (VISUAL / "checks").glob("*.js")}, set(ids))
        for t in TASKS:
            with self.subTest(task=t["id"]):
                self.assertTrue(t["title"] and t["family"])
                self.assertTrue(set(t["builtins"]) <= BUILTINS and {"loads", "self_contained", "not_blank"} <= set(t["builtins"]))

    def test_a_prompt_is_the_preamble_then_the_task_with_the_three_note_only_where_needed(self):
        note = (VISUAL / "prompts" / "_three.md").read_text().strip()
        for t in TASKS:
            with self.subTest(task=t["id"]):
                text = run.prompt(t)
                self.assertTrue(text.startswith("Write one complete, self-contained HTML file"))
                self.assertTrue(text.rstrip().endswith((VISUAL / "prompts" / f"{t['id']}.md").read_text().strip()))
                self.assertEqual(note in text, bool(t.get("three")))
                self.assertNotRegex(text, r"https?://")   # a task never points a model at the network

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_check_files_parse_and_name_every_check_once(self):
        script = ("const fs = require('fs'); const out = {}; for (const f of process.argv.slice(1)) { const t = eval(fs.readFileSync(f, 'utf8'));"
                  " out[f] = t.checks.map((c) => ({ names: c.names || [c.name], test: typeof c.test, snap: typeof t.snap })); } console.log(JSON.stringify(out));")
        files = sorted(str(p) for p in (VISUAL / "checks").glob("*.js"))
        subprocess.run(["node", "--check", str(VISUAL / "helpers.js")], check=True)
        got = json.loads(subprocess.run(["node", "-e", script, *files], check=True, capture_output=True, text=True).stdout)
        for f, checks in got.items():
            with self.subTest(file=f.rsplit("/", 1)[-1]):
                names = [n for c in checks for n in c["names"]]
                self.assertGreaterEqual(len(names), 8)
                self.assertEqual(len(names), len(set(names)))
                self.assertFalse(set(names) & BUILTINS)
                self.assertTrue(all(re.fullmatch(r"[a-z0-9_]+", n or "") for n in names), names)
                self.assertTrue(all(c["test"] == "function" for c in checks))


class ExtractTest(unittest.TestCase):
    DOC = "<!doctype html>\n<html><body><canvas id=\"gl\"></canvas></body></html>"

    def test_the_fenced_page_is_taken_without_the_talk_around_it(self):
        self.assertEqual(run.extract_html(f"Here you go:\n\n```html\n{self.DOC}\n```\nEnjoy."), self.DOC + "\n")

    def test_the_largest_block_wins_over_a_snippet(self):
        answer = f"First the import map:\n```html\n<script type=\"importmap\">{{}}</script>\n```\nThen the page:\n```html\n{self.DOC}\n```"
        self.assertEqual(run.extract_html(answer), self.DOC + "\n")

    def test_an_answer_cut_off_at_the_token_limit_is_kept(self):
        self.assertEqual(run.extract_html("```html\n<!doctype html>\n<html><body><script>let a = 1;"), "<!doctype html>\n<html><body><script>let a = 1;\n")

    def test_a_bare_document_is_taken_and_talk_alone_is_nothing(self):
        self.assertEqual(run.extract_html(f"Sure.\n{self.DOC}\nDone."), self.DOC + "\n")
        self.assertIsNone(run.extract_html("I cannot do that."))
        self.assertIsNone(run.extract_html("```python\nprint('<html>')\n```"))


class ScoreTest(unittest.TestCase):
    TASK = {"id": "x", "family": "svg", "builtins": ["loads", "self_contained", "not_blank"]}

    def test_only_true_passes(self):
        s = grade.score({"a": True, "b": False, "c": "why it failed", "d": True})
        self.assertEqual((s["passed"], s["total"], s["failed"]), (2, 4, ["b", "c"]))

    def test_builtins_read_what_the_browser_saw(self):
        img = {"dominant": 0.4, "colors": 300, "diff": 0.05}
        names = ["loads", "self_contained", "not_blank", "moves"]
        self.assertEqual(grade.builtins(names, True, [], [], img), dict.fromkeys(names, True))
        bad = grade.builtins(names, True, ["ReferenceError: x is not defined"], ["https://cdn.example/three.js"], {"dominant": 0.999, "colors": 2, "diff": 0.0})
        self.assertFalse(any(v is True for v in bad.values()))
        self.assertIn("ReferenceError", bad["loads"])
        self.assertFalse(any(v is True for v in grade.builtins(names, False, [], [], None).values()))

    def test_a_missing_page_fails_every_check_of_the_task(self):
        out = grade.collect([json.dumps({"names": ["loads", "self_contained", "not_blank", "parts", "rich"]}), json.dumps({"done": True, "note": "no page"})], self.TASK)
        self.assertEqual((out["passed"], out["total"]), (0, 5))

    def test_a_grader_that_was_stopped_keeps_what_it_had_and_fails_the_rest(self):
        lines = [json.dumps({"names": ["loads", "self_contained", "not_blank", "parts", "rich"]}), json.dumps({"check": "loads", "result": True}),
                 json.dumps({"check": "parts", "result": True}), "half a li"]
        out = grade.collect(lines, self.TASK)
        self.assertEqual((out["passed"], out["total"]), (2, 5))
        self.assertEqual(out["why"]["rich"], "the grader stopped")

    def test_the_headline_is_the_mean_share_per_task(self):
        per_task = {"a": {"passed": 10, "total": 10}, "b": {"passed": 1, "total": 2}, "c": {"passed": 0, "total": 40}}
        s = grade.summary(per_task, {"a": "svg", "b": "svg", "c": "game"})
        self.assertEqual((s["score"], s["perfect"], s["checks_passed"], s["checks"]), (0.5, 1, 11, 52))
        self.assertEqual(s["families"], {"svg": 0.75, "game": 0.0})


class GalleryTest(unittest.TestCase):
    def test_text_that_came_from_a_page_is_escaped(self):
        task = {"passed": 1, "total": 2, "failed": ["parts"], "why": {"parts": "<script>alert(1)</script>"}}
        runs = [{"label": "<b>model</b>", "when": "2026-12-14", "tasks": {TASKS[0]["id"]: task},
                 "summary": {"score": 0.5, "perfect": 0, "tasks": 1, "checks_passed": 1, "checks": 2, "families": {TASKS[0]["family"]: 0.5}}}]
        page = gallery.page(runs, TASKS)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<b>model</b>", page)
        self.assertIn("&lt;b&gt;model&lt;/b&gt;", page)


class ResultFilesTest(unittest.TestCase):
    def test_a_result_file_is_named_by_its_label_and_scored_on_the_whole_set(self):
        for p in sorted((support.ROOT / "results" / "visual").glob("*.json")):
            with self.subTest(file=p.name):
                d = json.loads(p.read_text())
                self.assertEqual(p.name, f"{d['label']}.json")
                self.assertRegex(d["when"], r"^\d{4}-\d{2}-\d{2}$")
                self.assertEqual(list(d["tasks"]), [t["id"] for t in TASKS])
                self.assertEqual(d["summary"], grade.summary(d["tasks"], {t["id"]: t["family"] for t in TASKS}))


if __name__ == "__main__":
    unittest.main()
