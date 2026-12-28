#!/usr/bin/env python3
"""Grade one bug-fix workspace: put the hidden upstream tests in place and run them.

Resolved = every fail-to-pass test now passes and every pass-to-pass test still passes, except those flaky.json lists:
they fail at random on upstream's own fix. Grades in place, so run it
on a throwaway workspace (run.py does). With BENCH_SANDBOX set (sprint runs), the tests run in a sandbox:
they execute the agent's code. Prints JSON without any code or test output.

  python3 -I bench/bugfix/grade.py WORKSPACE CACHE/tasks/ID
"""
import json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import git, lang_of, overlay, test_outcomes  # noqa: E402


FLAKY = json.loads((Path(__file__).resolve().parent / "flaky.json").read_text())


def reset_go_tests(ws: Path, base: str, meta: dict) -> None:
    """Go compiles every test file of a package together, so a test file the agent added or edited can break the
    hidden tests' build or change what they run. As in Python, where only the hidden test files run: put each target
    package's test files back as they were (the agent's patch is saved before grading) and drop the ones it added."""
    hidden = {p for _, p in meta["hidden_tests"]}
    for target in meta["targets"]:
        d = target[2:] if target.startswith("./") else ("" if target == "." else target)
        here = ws / d
        tracked = [p for p in git(ws, "ls-tree", "--name-only", base, "--", f"{d}/" if d else ".").splitlines()
                   if p.endswith("_test.go") and p not in hidden]
        if tracked:
            git(ws, "checkout", base, "--", *tracked, check=False)
        for f in here.glob("*_test.go"):
            rel = str(f.relative_to(ws))
            if rel not in hidden and rel not in tracked:
                f.unlink()


def reset_rust_tests(ws: Path, base: str, meta: dict) -> None:
    """The hidden integration tests can share modules and data with the crate's other files under tests/, and a
    file there that does not compile stops the run: put those back as they were and drop the ones the agent added."""
    hidden = {p for _, p in meta["hidden_tests"]}
    for crate in sorted({t.split("::")[0] for t in meta["targets"] if not t.endswith("::--lib")}):
        d = "tests" if crate == "." else f"{crate}/tests"
        tracked = [p for p in git(ws, "ls-tree", "-r", "--name-only", base, "--", f"{d}/").splitlines() if p not in hidden]
        if tracked:
            git(ws, "checkout", base, "--", *tracked, check=False)
        known = hidden | set(tracked)
        for f in sorted((ws / d).rglob("*"), reverse=True):
            rel = str(f.relative_to(ws))
            if f.is_file() and rel not in known:
                f.unlink()


def grade(ws: Path, tdir: Path) -> dict:
    meta = json.loads((tdir / "meta.json").read_text())
    root = git(ws, "rev-list", "--max-parents=0", "HEAD", check=False).strip().splitlines()
    stat = git(ws, "diff", "--shortstat", root[0], check=False).strip() if root else ""
    commits = int(git(ws, "rev-list", "--count", "HEAD", check=False).strip() or 1) - 1
    if lang_of(meta) == "go" and root:
        reset_go_tests(ws, root[0], meta)
    if lang_of(meta) == "rust" and root:
        reset_rust_tests(ws, root[0], meta)
    overlay(ws, tdir / "hidden", meta["hidden_tests"])
    out, tail = test_outcomes(ws, meta["targets"], lang_of(meta), sandbox=bool(os.environ.get("BENCH_SANDBOX")),
                              cargo_home=tdir / "cargo-home")
    f2p_ok = [t for t in meta["fail_to_pass"] if out.get(t) == "PASSED"]
    flaky = FLAKY.get(meta["id"], [])
    p2p_bad = [t for t in meta["pass_to_pass"] if out.get(t) != "PASSED" and t not in flaky]
    return {"id": meta["id"], "resolved": len(f2p_ok) == len(meta["fail_to_pass"]) and not p2p_bad,
            "fail_to_pass": f"{len(f2p_ok)}/{len(meta['fail_to_pass'])}", "pass_to_pass_broken": len(p2p_bad),
            "pass_to_pass_broken_ids": p2p_bad[:10], "diff": stat, "commits": commits,
            "collected": len(out), "pytest_tail": tail.splitlines()[-1] if tail else ""}


if __name__ == "__main__":
    print(json.dumps(grade(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), indent=1))
