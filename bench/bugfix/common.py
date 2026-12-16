"""Shared helpers for the bug-fix suite: task list, git, pytest runs and result parsing."""
import json, os, re, shutil, signal, subprocess, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS = HERE / "tasks.json"
# Grading limit for one hidden-test run. The slowest valid run takes 91 s alone and 265 s with four attempts
# sharing the machine; a patch that makes the tests spin would otherwise hold a run for this long.
PYTEST_TIMEOUT = 600
# setuptools-scm / hatch-vcs need a version when the tree has no tags (the template is a fresh one-commit repo)
BUILD_ENV = {"SETUPTOOLS_SCM_PRETEND_VERSION": "0.0.0", "UV_NO_PROGRESS": "1"}
SUBTEST_ID = re.compile(r"\s(\S+?\.py::\S+)")
OUTCOMES = ("PASSED", "FAILED", "ERROR", "XFAIL", "XPASS", "SKIPPED")
# Left out of an attempt's saved patch: environments and caches, wherever they sit in the tree.
PATCH_EXCLUDE = (".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".tox", ".mypy_cache", ".ruff_cache",
                 "*.egg-info")


def load_tasks(ids=None, path=None):
    tasks = json.loads(Path(path or TASKS).read_text())
    if ids:
        known = {t["id"] for t in tasks}
        missing = set(ids) - known
        if missing:
            raise SystemExit(f"unknown task ids: {sorted(missing)}")
        tasks = [t for t in tasks if t["id"] in ids]
    return tasks


def git(repo, *args, check=True):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=check).stdout


def is_test_path(path: str) -> bool:
    parts = path.lower().split("/")
    return any(p in ("test", "tests", "testing") for p in parts[:-1]) or parts[-1].startswith("test_") \
        or parts[-1].endswith("_test.py")


def changed_files(repo, base, fix):
    """(test files, other files) changed between base and fix, with their status (A/M/D)."""
    rows = [l.split("\t") for l in git(repo, "diff", "--name-status", "--no-renames", base, fix).splitlines()]
    tests = [(s, p) for s, p in rows if is_test_path(p)]
    other = [(s, p) for s, p in rows if not is_test_path(p)]
    return tests, other


def targets_for(task, tests):
    """Test modules to run: the task's explicit targets, else the changed test modules."""
    if task.get("targets"):
        return task["targets"]
    return [p for s, p in tests if s != "D" and p.endswith(".py") and Path(p).name.startswith("test")]


def pytest_outcomes(ws: Path, targets):
    """Run pytest on targets in ws; return ({node id: outcome}, tail of the log)."""
    cmd = [str(ws / ".venv/bin/python"), "-m", "pytest", "-p", "no:cacheprovider", "-rA", "-q",
           "-o", "addopts=", "--tb=no", "--color=no", *targets]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    # Own process group: code under test can start worker processes (multiprocessing) or loop forever, and a plain
    # timeout kills only pytest, leaving the workers holding the output pipe open.
    p = subprocess.Popen(cmd, cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
                         start_new_session=True)
    try:
        out, err = p.communicate(timeout=PYTEST_TIMEOUT)
        log = out + err
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            out, err = p.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            out, err = "", ""
        log = (out or "") + "\nTIMEOUT"
    finally:
        try:   # workers left behind by a passing run too
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    return parse_outcomes(log), "\n".join(log.strip().splitlines()[-5:])


def parse_outcomes(log: str):
    """{node id: outcome} from the short summary lines of a `pytest -rA` log."""
    out = {}
    for line in log.splitlines():
        word, _, rest = line.partition(" ")
        if word.startswith("SUBFAILED"):   # pytest 9 subtests: "SUBFAILED[case, may have spaces] test_id - message"
            m = SUBTEST_ID.search(line)
            if not m:
                continue
            word, rest = "FAILED", m.group(1)
        if word in OUTCOMES and "::" in rest:
            if word in ("FAILED", "ERROR") and " - " in rest:
                rest = rest.split(" - ", 1)[0]
            rest = rest.strip()
            if out.get(rest) not in ("FAILED", "ERROR"):   # a failed subtest fails its test even if it reports PASSED
                out[rest] = word
    return out


def overlay(ws: Path, hidden: Path, manifest):
    """Write the hidden (fix-version) test files into ws; delete those the fix deleted."""
    for status, path in manifest:
        dst = ws / path
        if status == "D":
            dst.unlink(missing_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(hidden / path, dst)


def save_patch(ws: Path, dest: Path) -> bool:
    """Write everything changed in ws since the template's commit (commits, edits, new files) to dest as one patch.

    Works on a scratch index, so the project copy's own index and files stay as the agent left them. Files git
    ignores are left out, as are PATCH_EXCLUDE. Returns False when ws has no usable git repository."""
    root = git(ws, "rev-list", "--max-parents=0", "HEAD", check=False).split()
    gitdir = git(ws, "rev-parse", "--absolute-git-dir", check=False).strip()
    if not root or not gitdir:
        return False
    spec = ["--", ".", *(f":(exclude,glob)**/{name}/**" for name in PATCH_EXCLUDE)]
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index"
        if (Path(gitdir) / "index").exists():   # start from the real index: unchanged files are not hashed again
            # copy2 keeps the index's own time: git re-reads a file as old as its index, and a newer-looking copy
            # would make it trust a same-size edit made in the second of the last commit as "unchanged"
            shutil.copy2(Path(gitdir) / "index", index)
        env = {**os.environ, "GIT_INDEX_FILE": str(index), "GIT_OPTIONAL_LOCKS": "0"}
        try:
            add = subprocess.run(["git", "-C", str(ws), "add", "-A", *spec], capture_output=True, env=env, timeout=300)
            diff = subprocess.run(["git", "-C", str(ws), "diff", "--cached", "--binary", root[0]], capture_output=True,
                                  env=env, timeout=300)
        except subprocess.TimeoutExpired:
            return False
    if add.returncode or diff.returncode:
        return False
    dest.write_bytes(diff.stdout)
    return True


def clear_attempt(att: Path) -> bool:
    """Delete an attempt's project copy (ws) and its temp folder; keep the transcript, patch and grade.

    Returns True when there was a project copy to delete. A ws that is a link is left alone."""
    ws, cleared = att / "ws", False
    if ws.is_dir() and not ws.is_symlink():
        shutil.rmtree(ws, ignore_errors=True)
        cleared = not ws.exists()
    tmp = att / "tmp"
    if tmp.is_dir() and not tmp.is_symlink():
        shutil.rmtree(tmp, ignore_errors=True)
    return cleared
