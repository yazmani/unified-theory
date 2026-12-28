"""The bug-fix suite's helpers and task files (bench/bugfix)."""
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import support
import clear
import common
import grade

BUGFIX = support.ROOT / "bench" / "bugfix"


def ids(name):
    return [t["id"] for t in json.loads((BUGFIX / name).read_text())]


class ParseOutcomesTest(unittest.TestCase):
    def test_summary_lines(self):
        log = "\n".join([
            "PASSED tests/test_a.py::test_one",
            "FAILED tests/test_a.py::test_two - AssertionError: 1 != 2",
            "ERROR tests/test_b.py::test_three - ImportError: no module",
            "SKIPPED [1] tests/test_a.py:10: needs network",
            "===== 1 failed, 1 passed in 0.10s =====",
        ])
        self.assertEqual(common.parse_outcomes(log), {
            "tests/test_a.py::test_one": "PASSED",
            "tests/test_a.py::test_two": "FAILED",
            "tests/test_b.py::test_three": "ERROR",
        })

    def test_a_parametrized_id_keeps_its_brackets(self):
        out = common.parse_outcomes("PASSED tests/test_a.py::test_p[a - b]\nFAILED tests/test_a.py::test_p[c] - boom")
        self.assertEqual(out, {"tests/test_a.py::test_p[a - b]": "PASSED", "tests/test_a.py::test_p[c]": "FAILED"})

    def test_a_failed_subtest_fails_its_test(self):
        log = "SUBFAILED[case with spaces] tests/test_a.py::test_sub - AssertionError\nPASSED tests/test_a.py::test_sub"
        self.assertEqual(common.parse_outcomes(log), {"tests/test_a.py::test_sub": "FAILED"})

    def test_other_output_is_ignored(self):
        self.assertEqual(common.parse_outcomes("PASSED\nFAILED to import\nrandom PASSED tests/x.py::t\n\nTIMEOUT"), {})


class ParseGoOutcomesTest(unittest.TestCase):
    def test_test_events_and_subtests(self):
        log = "\n".join([
            '{"Action":"run","Package":"ex.com/m/pkg","Test":"TestA"}',
            '{"Action":"output","Package":"ex.com/m/pkg","Test":"TestA","Output":"--- PASS: TestA\\n"}',
            '{"Action":"pass","Package":"ex.com/m/pkg","Test":"TestA","Elapsed":0}',
            '{"Action":"fail","Package":"ex.com/m/pkg","Test":"TestB/case_1","Elapsed":0}',
            '{"Action":"skip","Package":"ex.com/m/pkg","Test":"TestC","Elapsed":0}',
            '{"Action":"fail","Package":"ex.com/m/pkg","Elapsed":0.1}',
            "FAIL\tex.com/m/other [build failed]",
        ])
        self.assertEqual(common.parse_go_outcomes(log), {
            "ex.com/m/pkg::TestA": "PASSED", "ex.com/m/pkg::TestB/case_1": "FAILED", "ex.com/m/pkg::TestC": "SKIPPED"})

    def test_the_tail_is_plain_output_without_test_chatter(self):
        log = "\n".join([
            '{"Action":"output","Package":"ex.com/m/pkg","Test":"TestA","Output":"noise\\n"}',
            '{"Action":"output","Package":"ex.com/m/pkg","Output":"FAIL\\tex.com/m/pkg\\t0.1s\\n"}',
            "# ex.com/m/other", "other/x.go:3:2: undefined: Foo",
        ])
        self.assertEqual(common.go_tail(log), "FAIL\tex.com/m/pkg\t0.1s\n# ex.com/m/other\nother/x.go:3:2: undefined: Foo")


class ParseCargoOutcomesTest(unittest.TestCase):
    def test_tests_are_named_by_crate_and_test_target(self):
        log = "\n".join([
            "   Compiling demo v0.1.0 (/x/demo)",
            "     Running unittests src/lib.rs (target/debug/deps/demo-0a1b)",
            "running 2 tests",
            "test parser::tests::empty ... ok",
            "test parser::tests::slow ... ignored",
            "     Running tests/api.rs (target/debug/deps/api-2c3d)",
            "test round_trip ... FAILED",
            "test parser::tests::empty ... ok",
            "---- round_trip stdout ----",
            "test result: FAILED. 1 passed; 1 failed; 0 ignored",
        ])
        self.assertEqual(common.parse_cargo_outcomes(log, "crates/demo"), {
            "crates/demo::src/lib.rs::parser::tests::empty": "PASSED",
            "crates/demo::src/lib.rs::parser::tests::slow": "SKIPPED",
            "crates/demo::tests/api.rs::round_trip": "FAILED",
            "crates/demo::tests/api.rs::parser::tests::empty": "PASSED"})
        self.assertEqual(common.cargo_tail(log).splitlines()[-1], "test result: FAILED. 1 passed; 1 failed; 0 ignored")

    def test_one_cargo_run_per_crate(self):
        cmds = common.cargo_commands([".::a", ".::--lib", "crates/x::*"])
        self.assertEqual([(c, cmd[1:]) for c, cmd in cmds], [
            (".", ["test", "--manifest-path", "./Cargo.toml", "--no-fail-fast", "--lib", "--test", "a"]),
            ("crates/x", ["test", "--manifest-path", "crates/x/Cargo.toml", "--no-fail-fast", "--test", "*"])])


class ParseVitestReportTest(unittest.TestCase):
    def test_tests_are_named_by_file_and_full_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            report = {"testResults": [{"name": str(ws / "src/a.test.ts"), "assertionResults": [
                {"fullName": " parse handles empty input", "status": "passed"},
                {"fullName": "parse keeps order", "status": "failed"},
                {"fullName": "parse later", "status": "todo"}]}]}
            self.assertEqual(common.parse_vitest_report(report, ws), {
                "src/a.test.ts::parse handles empty input": "PASSED", "src/a.test.ts::parse keeps order": "FAILED",
                "src/a.test.ts::parse later": "SKIPPED"})


class JestTest(unittest.TestCase):
    def test_the_runner_is_the_one_the_test_script_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(os.path.realpath(tmp))
            (ws / "node_modules/.bin").mkdir(parents=True)
            for r in ("vitest", "jest"):
                (ws / "node_modules/.bin" / r).touch()
            (ws / "package.json").write_text(json.dumps({"scripts": {"test": "jest --coverage"}}))
            self.assertEqual(common.ts_runner(ws), "jest")
            (ws / "package.json").write_text(json.dumps({"scripts": {"test": "turbo run test"}}))
            self.assertEqual(common.ts_runner(ws), "vitest")   # not named: vitest when installed
            (ws / "node_modules/.bin/vitest").unlink()
            self.assertEqual(common.ts_runner(ws), "jest")

    def test_one_jest_run_per_nearest_config_in_its_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(os.path.realpath(tmp))
            (ws / "packages/a/src").mkdir(parents=True)
            (ws / "packages/a/jest.config.js").touch()
            (ws / "packages/b/src").mkdir(parents=True)
            (ws / "packages/b/package.json").write_text(json.dumps({"name": "b", "jest": {}}))
            (ws / "src").mkdir()
            cmds = common.jest_commands(ws, ["src/x.test.ts", "packages/a/src/y.test.ts", "packages/b/src/z.test.ts"],
                                        ws / "r")
            rel = lambda p: os.path.relpath(p, ws)
            self.assertEqual([([rel(f) for f in c[c.index("--runTestsByPath") + 1:]],
                               rel(c[c.index("--config") + 1]) if "--config" in c else None, rel(cwd))
                              for _, c, cwd in cmds],
                             [(["src/x.test.ts"], None, "."), (["packages/a/src/y.test.ts"], "packages/a/jest.config.js", "packages/a"),
                              (["packages/b/src/z.test.ts"], "packages/b/package.json", "packages/b")])
            self.assertTrue(all("--ci" in c and "--no-watchman" in c for _, c, _ in cmds))

    def test_a_package_of_a_monorepo_brings_its_own_jest_and_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(os.path.realpath(tmp))
            pkg = ws / "packages/sc"
            (pkg / "node_modules/.bin").mkdir(parents=True)
            (pkg / "node_modules/.bin/jest").touch()
            (pkg / "jest.config.main.js").touch()
            (pkg / "src").mkdir()
            (pkg / "package.json").write_text(json.dumps({"scripts": {
                "test": "pnpm run test:web && pnpm run test:native", "test:web": "jest -c jest.config.main.js"}}))
            (ws / "package.json").write_text(json.dumps({"scripts": {"test": "pnpm --filter sc test"}}))
            test = "packages/sc/src/a.test.ts"
            self.assertEqual(common.ts_runner(ws, test), "jest")
            [(_, cmd, cwd)] = common.jest_commands(ws, [test], ws / "r")
            self.assertEqual(cmd[0], str(pkg / "node_modules/.bin/jest"))
            self.assertEqual(cmd[cmd.index("--config") + 1], str(pkg / "jest.config.main.js"))
            self.assertEqual(cwd, pkg)   # jest runs in the package, as its own test script does

    def test_vm_modules_only_when_the_project_turns_them_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(os.path.realpath(tmp))
            (ws / "package.json").write_text(json.dumps({"scripts": {"test": "jest --coverage"}}))
            self.assertEqual(common.jest_env(ws), {})
            (ws / "package.json").write_text(json.dumps({"scripts": {
                "test": "node --experimental-vm-modules ./node_modules/jest/bin/jest.js"}}))
            self.assertIn("--experimental-vm-modules", common.jest_env(ws)["NODE_OPTIONS"])

    def test_jest_also_runs_code_files_in_tests_folders(self):
        tests = [("M", "src/__tests__/client.ts"), ("M", "src/__tests__/__mocks__/fetch.ts"), ("A", "src/x.test.tsx"),
                 ("M", "src/__tests__/__snapshots__/client.ts.snap")]
        self.assertEqual(common.targets_for({"lang": "ts"}, tests), ["src/__tests__/client.ts", "src/x.test.tsx"])


class PathsTest(unittest.TestCase):
    def test_is_test_path(self):
        for p in ("tests/test_x.py", "pkg/tests/data/case.json", "pkg/test_x.py", "pkg/x_test.py", "Testing/helper.py"):
            self.assertTrue(common.is_test_path(p), p)
        for p in ("pkg/x.py", "pkg/testing.py", "docs/contest/x.py", "latest/x.py"):
            self.assertFalse(common.is_test_path(p), p)

    def test_go_test_paths(self):
        for p in ("x_test.go", "pkg/x_test.go", "pkg/testdata/case.yaml"):
            self.assertTrue(common.is_test_path(p, "go"), p)
        for p in ("pkg/x.go", "pkg/testing.go", "tests/x.go"):
            self.assertFalse(common.is_test_path(p, "go"), p)

    def test_go_targets_are_the_packages_of_the_changed_test_files(self):
        tests = [("M", "a/b/x_test.go"), ("A", "a/b/y_test.go"), ("M", "c_test.go"), ("D", "d/z_test.go"),
                 ("M", "a/testdata/in.txt")]
        self.assertEqual(common.targets_for({"lang": "go"}, tests), [".", "./a/b"])

    def test_rust_test_paths(self):
        for p in ("tests/api.rs", "crates/x/tests/snapshots/a.snap", "src/parser/tests.rs", "src/tests/mod.rs"):
            self.assertTrue(common.is_test_path(p, "rust"), p)
        for p in ("src/lib.rs", "src/testing.rs", "benches/b.rs", "build.rs"):
            self.assertFalse(common.is_test_path(p, "rust"), p)

    def test_rust_targets_are_test_targets_of_their_crates(self):
        tests = [("M", "tests/a.rs"), ("A", "tests/b/main.rs"), ("D", "tests/gone.rs"), ("M", "tests/snapshots/a.snap"),
                 ("M", "crates/x/tests/common/mod.rs"), ("M", "crates/x/tests/c.rs"), ("M", "crates/y/src/z/tests.rs")]
        self.assertEqual(common.targets_for({"lang": "rust"}, tests), [".::a", ".::b", "crates/x::*", "crates/y::--lib"])
        self.assertEqual(common.targets_for({"lang": "rust"}, [("M", "tests/snapshots/a.snap")]), [".::*"])

    def test_ts_test_paths_and_targets(self):
        for p in ("src/a.test.ts", "test/utils.ts", "packages/x/src/__tests__/b.tsx", "a.spec.mjs"):
            self.assertTrue(common.is_test_path(p, "ts"), p)
        for p in ("src/a.ts", "src/testing.ts", "packages/test-utils.ts"):
            self.assertFalse(common.is_test_path(p, "ts"), p)
        tests = [("M", "src/a.test.ts"), ("M", "test/utils.ts"), ("D", "b.spec.js"), ("A", "packages/p/test/x.spec.mts")]
        self.assertEqual(common.targets_for({"lang": "ts"}, tests), ["src/a.test.ts", "packages/p/test/x.spec.mts"])

    def test_targets_for(self):
        tests = [("M", "tests/test_a.py"), ("D", "tests/test_gone.py"), ("A", "tests/data/x.json"), ("M", "tests/conftest.py")]
        self.assertEqual(common.targets_for({}, tests), ["tests/test_a.py"])
        self.assertEqual(common.targets_for({"targets": ["tests/test_b.py::test_one"]}, tests), ["tests/test_b.py::test_one"])


class TaskFilesTest(unittest.TestCase):
    FILES = {"tasks.json": 21, "tasks-hard.json": 11, "tasks-fresh.json": 93, "tasks-fresh-core.json": 81,
             "tasks-fresh-dev.json": 20, "tasks-fresh-dev-fair.json": 13, "tasks-fresh-rest.json": 61,
             "tasks-fresh-fair.json": 29,
             "tasks-rebench.json": 35, "tasks-go.json": 37, "tasks-go-fair.json": 21,
             "tasks-rust.json": 29, "tasks-rust-fair.json": 16,
             "tasks-ts.json": 62, "tasks-ts-fair.json": 37}

    def test_sizes_and_unique_ids(self):
        for name, n in self.FILES.items():
            got = ids(name)
            self.assertEqual(len(got), n, name)
            self.assertEqual(len(set(got)), n, name)

    def test_every_task_has_what_build_and_run_need(self):
        for name in self.FILES:
            for t in common.load_tasks(path=BUGFIX / name):
                for key in ("id", "repo", "pr", "merged", "fix", "prompt"):
                    self.assertTrue(t.get(key), f"{name}: {t.get('id')} lacks {key}")
                self.assertRegex(t["fix"], r"^[0-9a-f]{7,40}$", t["id"])

    def test_the_fresh_sets_nest(self):
        fresh, core = set(ids("tasks-fresh.json")), set(ids("tasks-fresh-core.json"))
        quick, held_out = set(ids("tasks-fresh-dev.json")), set(ids("tasks-fresh-rest.json"))
        self.assertLess(core, fresh)
        self.assertEqual(quick | held_out, core)
        self.assertFalse(quick & held_out)

    def test_the_fair_set_is_the_held_out_set_without_the_unfair_tasks(self):
        unfair = json.loads((BUGFIX / "unfair.json").read_text())
        held_out, fair = ids("tasks-fresh-rest.json"), ids("tasks-fresh-fair.json")
        self.assertEqual(len(unfair), 32)
        self.assertLess(set(unfair), set(held_out))
        self.assertEqual(fair, [i for i in held_out if i not in unfair])   # same order as the held-out file
        for task, reason in unfair.items():
            self.assertRegex(reason, r"^(exact text|new name|opposite|beyond the issue): \S", task)

    def test_the_fair_quick_set_is_the_quick_set_without_its_unfair_task(self):
        unfair = json.loads((BUGFIX / "unfair-quick.json").read_text())
        quick, fair = ids("tasks-fresh-dev.json"), ids("tasks-fresh-dev-fair.json")
        self.assertLess(set(unfair), set(quick))
        self.assertEqual(fair, [i for i in quick if i not in unfair])   # same order as the quick-set file
        for task, reason in unfair.items():
            self.assertRegex(reason, r"^(exact text|new name|opposite|beyond the issue): \S", task)

    def test_the_fair_go_set_is_the_go_set_without_its_unfair_tasks(self):
        unfair = json.loads((BUGFIX / "unfair-go.json").read_text())
        go, fair = ids("tasks-go.json"), ids("tasks-go-fair.json")
        self.assertLess(set(unfair), set(go))
        self.assertEqual(fair, [i for i in go if i not in unfair])   # same order as the Go set
        for task, reason in unfair.items():
            self.assertRegex(reason, r"^(exact text|new name|opposite|beyond the issue): \S", task)

    def test_the_fair_rust_set_is_the_rust_set_without_its_unfair_tasks(self):
        unfair = json.loads((BUGFIX / "unfair-rust.json").read_text())
        rust, fair = ids("tasks-rust.json"), ids("tasks-rust-fair.json")
        self.assertLess(set(unfair), set(rust))
        self.assertEqual(fair, [i for i in rust if i not in unfair])   # same order as the Rust set
        for task, reason in unfair.items():
            self.assertRegex(reason, r"^(exact text|new name|opposite|beyond the issue): \S", task)

    def test_the_fair_ts_set_is_the_ts_set_without_its_unfair_tasks(self):
        unfair = json.loads((BUGFIX / "unfair-ts.json").read_text())
        ts, fair = ids("tasks-ts.json"), ids("tasks-ts-fair.json")
        self.assertLess(set(unfair), set(ts))
        self.assertEqual(fair, [i for i in ts if i not in unfair])   # same order as the TypeScript set
        for task, reason in unfair.items():
            self.assertRegex(reason, r"^(exact text|new name|opposite|beyond the issue): \S", task)

    def test_the_go_set_is_go_and_apart_from_the_python_sets(self):
        go = common.load_tasks(path=BUGFIX / "tasks-go.json")
        self.assertTrue(all(common.lang_of(t) == "go" for t in go))
        python = set(ids("tasks.json")) | set(ids("tasks-hard.json")) | set(ids("tasks-fresh.json"))
        self.assertFalse({t["id"] for t in go} & python)

    def test_the_rust_set_is_rust_and_apart_from_the_other_sets(self):
        rust = common.load_tasks(path=BUGFIX / "tasks-rust.json")
        self.assertTrue(all(common.lang_of(t) == "rust" for t in rust))
        others = set(ids("tasks.json")) | set(ids("tasks-hard.json")) | set(ids("tasks-fresh.json")) | set(ids("tasks-go.json"))
        self.assertFalse({t["id"] for t in rust} & others)

    def test_the_ts_set_is_ts_and_apart_from_the_other_sets(self):
        ts = common.load_tasks(path=BUGFIX / "tasks-ts.json")
        self.assertTrue(all(common.lang_of(t) == "ts" for t in ts))
        others = set(ids("tasks.json")) | set(ids("tasks-hard.json")) | set(ids("tasks-fresh.json"))
        others |= set(ids("tasks-go.json")) | set(ids("tasks-rust.json"))
        self.assertFalse({t["id"] for t in ts} & others)

    def test_the_hand_picked_sets_do_not_overlap(self):
        main, hard, fresh = set(ids("tasks.json")), set(ids("tasks-hard.json")), set(ids("tasks-fresh.json"))
        self.assertFalse(main & hard)
        self.assertFalse((main | hard) & fresh)

    def test_a_subset_holds_the_same_task_as_the_full_set(self):
        full = {t["id"]: t for t in common.load_tasks(path=BUGFIX / "tasks-fresh.json")}
        for name in ("tasks-fresh-core.json", "tasks-fresh-dev.json", "tasks-fresh-dev-fair.json", "tasks-fresh-rest.json",
                     "tasks-fresh-fair.json"):
            for t in common.load_tasks(path=BUGFIX / name):
                self.assertEqual(t, full[t["id"]], f"{name}: {t['id']} differs from tasks-fresh.json")

    def test_load_tasks_selects_and_rejects(self):
        first = ids("tasks.json")[0]
        self.assertEqual([t["id"] for t in common.load_tasks(ids=[first])], [first])
        with self.assertRaises(SystemExit):
            common.load_tasks(ids=["no-such-task"])


def make_repo(ws: Path):
    """A one-commit project like a task template: a tracked source file, a test file and an ignored virtualenv."""
    (ws / "src").mkdir(parents=True)
    (ws / "tests").mkdir()
    (ws / "src" / "lib.py").write_text("def f():\n    return 1\n")
    (ws / "tests" / "test_lib.py").write_text("def test_f():\n    assert True\n")
    (ws / ".gitignore").write_text("ignored.txt\n")
    git = lambda *a: subprocess.run(["git", "-C", str(ws), "-c", "user.name=t", "-c", "user.email=t@t", *a],  # noqa: E731
                                    check=True, capture_output=True, text=True).stdout
    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-qm", "template")
    return git


class FlakyTest(unittest.TestCase):
    """A test listed in flaky.json fails at random on upstream's own fix: breaking it does not fail an attempt."""

    def graded(self, task, broken):
        with tempfile.TemporaryDirectory() as tmp:
            ws, tdir = Path(tmp) / "ws", Path(tmp) / "task"
            make_repo(ws)
            (tdir / "hidden").mkdir(parents=True)
            flaky, steady = grade.FLAKY["anyio-1521"][0], "tests/test_lib.py::test_f"
            (tdir / "meta.json").write_text(json.dumps({"id": task, "targets": [], "hidden_tests": [],
                                                        "fail_to_pass": ["t::new"], "pass_to_pass": [flaky, steady]}))
            out = {"t::new": "PASSED", flaky: "PASSED", steady: "PASSED"}
            out[{"flaky": flaky, "steady": steady}[broken]] = "FAILED"
            with mock.patch.object(grade, "test_outcomes", return_value=(out, "")):
                return grade.grade(ws, tdir)

    def test_a_flaky_test_does_not_count_but_any_other_does(self):
        self.assertTrue(self.graded("anyio-1521", "flaky")["resolved"])
        self.assertFalse(self.graded("anyio-1521", "steady")["resolved"])
        self.assertFalse(self.graded("another-task", "flaky")["resolved"])

    def test_every_entry_is_a_known_task(self):
        known = {i for name in TaskFilesTest.FILES for i in ids(name)}
        self.assertLessEqual(set(grade.FLAKY), known)


class ResetGoTestsTest(unittest.TestCase):
    def test_test_files_go_back_to_the_base_and_added_ones_go(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "pkg").mkdir()
            for name, text in (("pkg/a.go", "package pkg\n"), ("pkg/a_test.go", "package pkg // base\n"),
                               ("pkg/h_test.go", "package pkg // hidden\n")):
                (ws / name).write_text(text)
            subprocess.run(["git", "init", "-q"], cwd=ws, check=True)
            subprocess.run(["git", "add", "-A"], cwd=ws, check=True)
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", "commit", "-qm", "base"], cwd=ws, check=True)
            base = common.git(ws, "rev-parse", "HEAD").strip()
            (ws / "pkg/a_test.go").write_text("package pkg // edited by the agent\n")
            (ws / "pkg/new_test.go").write_text("package pkg // added by the agent\n")
            (ws / "pkg/h_test.go").write_text("package pkg // hidden, as overlaid\n")
            meta = {"targets": ["./pkg"], "hidden_tests": [["M", "pkg/h_test.go"]]}
            grade.reset_go_tests(ws, base, meta)
            self.assertEqual((ws / "pkg/a_test.go").read_text(), "package pkg // base\n")
            self.assertFalse((ws / "pkg/new_test.go").exists())
            self.assertEqual((ws / "pkg/h_test.go").read_text(), "package pkg // hidden, as overlaid\n")


class ResetRustTestsTest(unittest.TestCase):
    def test_files_under_tests_go_back_to_the_base_and_added_ones_go(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            for name, text in (("src/lib.rs", "// lib\n"), ("tests/common/mod.rs", "// base\n"), ("tests/h.rs", "// hidden\n")):
                (ws / name).parent.mkdir(parents=True, exist_ok=True)
                (ws / name).write_text(text)
            subprocess.run(["git", "init", "-q"], cwd=ws, check=True)
            subprocess.run(["git", "add", "-A"], cwd=ws, check=True)
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", "commit", "-qm", "base"], cwd=ws, check=True)
            base = common.git(ws, "rev-parse", "HEAD").strip()
            (ws / "tests/common/mod.rs").write_text("// edited by the agent\n")
            (ws / "tests/mine.rs").write_text("// added by the agent\n")
            (ws / "src/lib.rs").write_text("// the fix\n")
            meta = {"targets": [".::h"], "hidden_tests": [["M", "tests/h.rs"]]}
            grade.reset_rust_tests(ws, base, meta)
            self.assertEqual((ws / "tests/common/mod.rs").read_text(), "// base\n")
            self.assertFalse((ws / "tests/mine.rs").exists())
            self.assertEqual((ws / "src/lib.rs").read_text(), "// the fix\n")


class SavePatchTest(unittest.TestCase):
    def test_patch_has_commits_edits_and_new_files_and_leaves_the_copy_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws, dest = Path(tmp) / "ws", Path(tmp) / "agent.patch"
            git = make_repo(ws)
            (ws / "src" / "lib.py").write_text("def f():\n    return 2\n")
            git("commit", "-qam", "the agent committed although told not to")
            (ws / "tests" / "test_lib.py").write_text("def test_f():\n    assert 1 + 1 == 2\n")
            (ws / "src" / "new_module.py").write_text("NEW = True\n")
            (ws / "ignored.txt").write_text("ignored by the project\n")
            for env_dir in (".venv/lib", "pkg/__pycache__", "node_modules/x", "demo.egg-info"):
                (ws / env_dir).mkdir(parents=True)
                (ws / env_dir / "junk.py").write_text("JUNK = 1\n")
            status = git("status", "--short")

            self.assertTrue(common.save_patch(ws, dest))
            patch = dest.read_text()
            self.assertIn("+    return 2", patch)             # a committed change
            self.assertIn("+    assert 1 + 1 == 2", patch)    # an uncommitted edit
            self.assertIn("+NEW = True", patch)               # a new, untracked file
            self.assertNotIn("JUNK", patch)
            self.assertNotIn("ignored by the project", patch)
            self.assertEqual(git("status", "--short"), status)   # the copy's own index is untouched

    def test_patch_applies_to_a_fresh_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws, fresh, dest = Path(tmp) / "ws", Path(tmp) / "fresh", Path(tmp) / "agent.patch"
            git = make_repo(ws)
            subprocess.run(["git", "clone", "-q", str(ws), str(fresh)], check=True, capture_output=True)
            (ws / "src" / "lib.py").write_text("def f():\n    return 3\n")
            (ws / "src" / "added.py").write_text("X = 1\n")
            self.assertTrue(common.save_patch(ws, dest))
            subprocess.run(["git", "-C", str(fresh), "apply", str(dest)], check=True, capture_output=True)
            self.assertEqual((fresh / "src" / "lib.py").read_text(), "def f():\n    return 3\n")
            self.assertEqual((fresh / "src" / "added.py").read_text(), "X = 1\n")
            del git

    def test_an_edit_in_the_same_second_as_the_commit_is_in_the_patch(self):
        # git trusts a file whose size and whole-second times match the index, unless the index file itself is as
        # old as the file. A copy of the index must keep that age, or a same-size edit made right after a commit is
        # read as "unchanged". The times are set by hand so the test does not depend on the clock.
        with tempfile.TemporaryDirectory() as tmp:
            ws, dest, then = Path(tmp) / "ws", Path(tmp) / "agent.patch", time.time() - 3600
            (ws / "src").mkdir(parents=True)
            lib = ws / "src" / "lib.py"
            lib.write_text("def f():\n    return 1\n")
            os.utime(lib, (then, then))
            git = lambda *a: subprocess.run(["git", "-C", str(ws), "-c", "user.name=t", "-c", "user.email=t", *a],  # noqa: E731
                                            check=True, capture_output=True, text=True).stdout
            git("init", "-q", "-b", "main")
            git("config", "core.trustctime", "false")
            git("add", "-A")
            git("commit", "-qm", "template")
            lib.write_text("def f():\n    return 3\n")          # same size, and the same time as the commit:
            os.utime(lib, (then, then))
            os.utime(ws / ".git" / "index", (then, then))
            self.assertTrue(common.save_patch(ws, dest))
            self.assertIn("+    return 3", dest.read_text())

    def test_no_repository_means_no_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            self.assertFalse(common.save_patch(ws, Path(tmp) / "agent.patch"))
            self.assertFalse((Path(tmp) / "agent.patch").exists())


class ClearTest(unittest.TestCase):
    def sandbox(self, tmp):
        """Three attempts: graded, stopped before grading (a real repository), and one with a linked project copy."""
        root = Path(tmp) / "bugfix"
        for name in ("graded", "stopped", "linked"):
            (root / name / "tmp").mkdir(parents=True)
            (root / name / "turn1.jsonl").write_text("{}\n")
        make_repo(root / "graded" / "ws")
        (root / "graded" / "grade.json").write_text("{}")
        (root / "graded" / "agent.patch").write_text("")
        make_repo(root / "stopped" / "ws")
        (root / "stopped" / "ws" / "src" / "lib.py").write_text("def f():\n    return 9\n")
        outside = Path(tmp) / "outside"
        outside.mkdir()
        (outside / "keep.txt").write_text("not the bench's to delete\n")
        (root / "linked" / "ws").symlink_to(outside)
        (root / "graded.metrics.json").write_text("{}")
        return root, outside

    def test_default_clears_graded_attempts_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, outside = self.sandbox(tmp)
            cleared, kept = clear.clear(root)
            self.assertEqual((cleared, kept), (["graded"], ["stopped"]))
            self.assertFalse((root / "graded" / "ws").exists())
            self.assertFalse((root / "graded" / "tmp").exists())
            for kept_file in ("turn1.jsonl", "grade.json", "agent.patch"):
                self.assertTrue((root / "graded" / kept_file).exists())
            self.assertTrue((root / "stopped" / "ws").is_dir())
            self.assertTrue((outside / "keep.txt").exists())

    def test_all_saves_a_patch_first_and_never_follows_a_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, outside = self.sandbox(tmp)
            cleared, kept = clear.clear(root, everything=True)
            self.assertEqual((cleared, kept), (["graded", "stopped"], []))
            self.assertIn("+    return 9", (root / "stopped" / "agent.patch").read_text())
            self.assertFalse((root / "stopped" / "ws").exists())
            self.assertTrue((root / "linked" / "ws").is_symlink())
            self.assertTrue((outside / "keep.txt").exists())

    def test_all_keeps_a_copy_no_patch_can_be_made_from(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bugfix"
            (root / "husk" / "ws").mkdir(parents=True)
            (root / "husk" / "ws" / "file.py").write_text("x = 1\n")
            self.assertEqual(clear.clear(root, everything=True), ([], ["husk"]))
            self.assertTrue((root / "husk" / "ws" / "file.py").exists())

    def test_dry_run_deletes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = self.sandbox(tmp)
            cleared, _ = clear.clear(root, everything=True, dry_run=True)
            self.assertEqual(cleared, ["graded", "stopped"])
            self.assertTrue((root / "graded" / "ws").is_dir())
            self.assertFalse((root / "stopped" / "agent.patch").exists())


if __name__ == "__main__":
    unittest.main()
