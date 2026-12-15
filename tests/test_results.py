"""results/: the layout that results/README.md describes, so new runs land where the tools look for them."""
import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

import support

RESULTS = support.ROOT / "results"
TOP = {"README.md", "speed", "context", "security", "livecodebench", "agents", "bugfix", "sprint", "engine-stats", "visual"}
ARM_FILES = {"bugfix.json", "requests.jsonl", "extension.jsonl"}
RUN_FILES = ARM_FILES | {"swap.log", "engine.json"}


def names(folder):
    return {p.name for p in folder.iterdir() if not p.name.startswith(".")}


class LayoutTest(unittest.TestCase):
    def test_top_level_is_the_documented_set(self):
        self.assertEqual(names(RESULTS), TOP)
        self.assertEqual(names(RESULTS / "speed"), {"decode", "raw-decode", "long-answer", "eval", "llama-bench"})
        self.assertEqual(names(RESULTS / "agents"), {"cline", "harness", "long-session", "cline-session-summary.json"})

    def test_every_top_level_folder_is_in_the_readme(self):
        readme = (RESULTS / "README.md").read_text()
        for name in TOP - {"README.md"}:
            self.assertIn(f"\n{name}/", readme)

    def test_a_sprint_run_is_one_folder_of_known_files(self):
        for run in sorted(p for p in (RESULTS / "sprint").iterdir() if not p.name.startswith(".")):
            with self.subTest(run=run.name):
                self.assertTrue(run.is_dir(), "a file directly in results/sprint")
                arms = {p.name for p in run.iterdir() if p.is_dir()}
                files = names(run) - arms
                self.assertTrue(files <= RUN_FILES, files - RUN_FILES)
                if arms:   # a paired run: both arms, the per-arm files inside them
                    self.assertEqual(arms, {"a", "b"})
                    for arm in arms:
                        self.assertTrue(names(run / arm) <= ARM_FILES, names(run / arm) - ARM_FILES)
                    self.assertFalse(files & ARM_FILES)
                self.assertTrue(files or arms, "an empty run folder")

    def test_prefixes_match_their_folder(self):
        for folder, prefixes in (("bugfix", ("bugfix-", "hard-", "frontier-")), ("engine-stats", ("stats-",)), ("security", ("sec-",)),
                                 ("context", ("longctx-", "multiturn-", "session-")), ("speed/eval", ("eval-",)),
                                 ("speed/raw-decode", ("raw-",)), ("speed/long-answer", ("long-genpython-",)),
                                 ("agents/cline", ("cline-",)), ("agents/harness", ("harness-",)),
                                 ("agents/long-session", ("longsess-", "grade-"))):
            for p in (RESULTS / folder).iterdir():
                if not p.name.startswith("."):
                    with self.subTest(file=f"{folder}/{p.name}"):
                        self.assertTrue(p.name.startswith(prefixes) and p.suffix == ".json")

    def test_every_score_file_parses_and_names_its_run(self):
        for p in sorted(RESULTS.glob("bugfix/*.json")) + sorted(RESULTS.glob("sprint/**/bugfix.json")):
            with self.subTest(file=str(p.relative_to(RESULTS))):
                d = json.loads(p.read_text())
                self.assertIn("tasks", d)
                if p.parent.parent.name == "sprint":
                    self.assertEqual(d["label"], f"sprint-{p.parent.name}")
                elif p.parent.name in ("a", "b"):
                    self.assertEqual(d["label"], f"sprint-{p.parent.parent.name}-{p.parent.name}")
                else:
                    self.assertEqual(p.name, f"{d['label']}.json")


class DatesTest(unittest.TestCase):
    """Result files are public: they give the day of a run, never the time of day."""
    FIELD = re.compile(r'"(?:when|started|updated)":\s*"[^"]*\d{2}:\d{2}')

    def test_no_result_file_carries_a_time_of_day(self):
        for p in sorted(RESULTS.rglob("*.json")):
            with self.subTest(file=str(p.relative_to(RESULTS))):
                self.assertIsNone(self.FIELD.search(p.read_text("utf-8")))
                self.assertIsNone(re.search(r"\d{8}-\d{6}", p.name))

    def test_a_decode_file_is_named_by_day_and_never_overwrites_one(self):
        spec = importlib.util.spec_from_file_location("oai_bench", support.ROOT / "bench" / "speed" / "oai_bench.py")
        oai_bench = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(oai_bench)
        with tempfile.TemporaryDirectory() as tmp:
            first = oai_bench.dated_path(Path(tmp), "my-model", day="20261213")
            self.assertEqual(first.name, "20261213-my-model.json")
            first.write_text("{}")
            self.assertEqual(oai_bench.dated_path(Path(tmp), "my-model", day="20261213").name, "20261213-my-model-2.json")


if __name__ == "__main__":
    unittest.main()
