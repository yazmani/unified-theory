"""The SWE-rebench converter (bench/bugfix/rebench.py): which rows fit, and the commit it builds from two patches."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
import common
import rebench

FIX = """diff --git a/pkg/core.py b/pkg/core.py
index 0000000..1111111 100644
--- a/pkg/core.py
+++ b/pkg/core.py
@@ -1,2 +1,2 @@
 def answer():
-    return 41
+    return 42
"""
TESTS = """diff --git a/tests/test_core.py b/tests/test_core.py
new file mode 100644
index 0000000..2222222
--- /dev/null
+++ b/tests/test_core.py
@@ -0,0 +1,4 @@
+from pkg.core import answer
+
+def test_answer():
+    assert answer() == 42
"""


def row(**over):
    base = {"repo": "owner/pkg", "instance_id": "owner__Pkg-12", "base_commit": "HEAD", "patch": FIX,
            "test_patch": TESTS, "problem_statement": "answer() returns 41. " * 10, "created_at": "2026-03-01 10:00:00",
            "interface": "",
            "install_config": {"log_parser": "parse_log_pytest", "python": "3.13", "install": "pip install -e .",
                               "test_cmd": "pytest --no-header -rA --tb=line -p no:cacheprovider tests/test_core.py"}}
    base.update(over)
    return base


class FitTest(unittest.TestCase):
    def test_a_plain_small_fix_fits(self):
        self.assertIsNone(rebench.unfit(row(), 4, 150))

    def test_what_does_not_fit(self):
        cfg = row()["install_config"]
        cases = {
            "interface": row(interface="def answer() -> int"),
            "pytest": row(install_config={**cfg, "log_parser": "parse_log_go"}),
            "system packages": row(install_config={**cfg, "install": "apt-get install -y gdal && pip install -e ."}),
            "cleanly separated": row(test_patch=FIX.replace("pkg/core.py", "pkg/helpers.py")),
            "neither Python nor docs": row(patch=FIX + FIX.replace("pkg/core.py", "pkg/data.json")),
            "changed lines": row(patch=FIX.replace("+    return 42\n", "+    return 42\n" * 200)),
            "adds a module": row(patch=TESTS.replace("tests/test_core.py", "pkg/new.py")),
            "too short": row(problem_statement="It is broken."),
        }
        for word, r in cases.items():
            self.assertIn(word, rebench.unfit(r, 4, 150) or "fits", word)

    def test_a_changelog_beside_the_fix_is_allowed_and_not_counted(self):
        patch = FIX + FIX.replace("pkg/core.py", "docs/changelog.rst").replace("+    return 42\n", "+    return 42\n" * 200)
        self.assertIsNone(rebench.unfit(row(patch=patch), 4, 150))

    def test_ids_and_targets(self):
        self.assertEqual(rebench.task_id(row()), "rb-pkg-12")
        self.assertEqual(rebench.targets_of(row()["install_config"]["test_cmd"]), ["tests/test_core.py"])
        self.assertEqual(rebench.patch_files(FIX + TESTS), ["pkg/core.py", "tests/test_core.py"])


class FixCommitTest(unittest.TestCase):
    def repo(self, tmp):
        src = Path(tmp) / "repo"
        (src / "pkg").mkdir(parents=True)
        (src / "pkg/core.py").write_text("def answer():\n    return 41\n")
        for cmd in (["init", "-q", "-b", "main"], ["add", "-A"],
                    ["-c", "user.name=dev", "-c", "user.email=dev", "commit", "-qm", "base"]):
            subprocess.run(["git", "-C", str(src), *cmd], check=True)
        return src

    def test_the_commit_holds_both_patches_and_leaves_the_clone_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self.repo(tmp)
            base = common.git(src, "rev-parse", "HEAD").strip()
            sha = rebench.fix_commit(src, row(base_commit=base), "rb-pkg-12")
            self.assertEqual(common.git(src, "rev-parse", f"{sha}^1").strip(), base)
            self.assertIn("return 42", common.git(src, "show", f"{sha}:pkg/core.py"))
            self.assertIn("test_answer", common.git(src, "show", f"{sha}:tests/test_core.py"))
            self.assertEqual(common.git(src, "rev-parse", "refs/rebench/rb-pkg-12").strip(), sha)
            self.assertEqual(common.git(src, "status", "--porcelain").strip(), "")
            self.assertEqual((src / "pkg/core.py").read_text(), "def answer():\n    return 41\n")
            tests, other = common.changed_files(src, base, sha)   # how build.py will split it
            self.assertEqual((tests, other), ([("A", "tests/test_core.py")], [("M", "pkg/core.py")]))

    def test_the_same_row_gives_the_same_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self.repo(tmp)
            base = common.git(src, "rev-parse", "HEAD").strip()
            first = rebench.fix_commit(src, row(base_commit=base), "rb-pkg-12")
            self.assertEqual(rebench.fix_commit(src, row(base_commit=base), "rb-pkg-12"), first)


class TaskFileTest(unittest.TestCase):
    def test_every_task_names_its_public_row_and_what_convert_must_rebuild(self):
        tasks = common.load_tasks(path=support.ROOT / "bench/bugfix/tasks-rebench.json")
        for t in tasks:
            self.assertTrue(t["id"].startswith("rb-"), t["id"])
            self.assertRegex(t["base"], r"^[0-9a-f]{40}$", t["id"])       # convert commits the fix on top of it
            self.assertRegex(t["fix"], r"^[0-9a-f]{40}$", t["id"])
            self.assertEqual(rebench.task_id({"instance_id": t["instance_id"]}), t["id"])
            self.assertTrue(t["source"].startswith(rebench.DATASET + " "), t["id"])
            self.assertTrue(t["auto_deps"] and t["targets"], t["id"])


if __name__ == "__main__":
    unittest.main()
