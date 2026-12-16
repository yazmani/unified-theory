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
                 "*.egg-info", ".gomodcache", ".gocache", ".gopath")
# Go tasks keep their modules and build cache inside the project copy, so tests run offline and in the sandbox.
GO_DIRS = (".gomodcache", ".gocache", ".gopath")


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


def lang_of(task) -> str:
    return task.get("lang", "python")


TS_TEST_FILE = re.compile(r"\.(?:test|spec)\.[cm]?[jt]sx?$")   # vitest's default include, and jest's
JS_CODE = re.compile(r"\.[cm]?[jt]sx?$")


def ts_test_file(path: str) -> bool:
    """A file vitest or jest runs by default: *.test.ts and *.spec.ts, and (jest) any code file in __tests__."""
    dirs = path.split("/")[:-1]
    return bool(TS_TEST_FILE.search(path)) or ("__tests__" in dirs and bool(JS_CODE.search(path))
                                               and not {"__fixtures__", "__mocks__", "__snapshots__", "fixtures"} & set(dirs))


def is_test_path(path: str, lang: str = "python") -> bool:
    if lang == "ts":   # test files, and test folders with their helpers, fixtures and snapshots
        return bool(TS_TEST_FILE.search(path)) or any(d in ("test", "tests", "__tests__", "__snapshots__")
                                                     for d in path.split("/")[:-1])
    if lang == "rust":   # integration tests, their data and snapshots, and unit-test files (src/**/tests.rs)
        return "tests" in path.split("/")[:-1] or path.endswith("/tests.rs")
    if lang == "go":
        return path.endswith("_test.go") or "testdata" in path.split("/")[:-1]
    parts = path.lower().split("/")
    return any(p in ("test", "tests", "testing") for p in parts[:-1]) or parts[-1].startswith("test_") \
        or parts[-1].endswith("_test.py")


def changed_files(repo, base, fix, lang="python"):
    """(test files, other files) changed between base and fix, with their status (A/M/D)."""
    rows = [l.split("\t") for l in git(repo, "diff", "--name-status", "--no-renames", base, fix).splitlines()]
    tests = [(s, p) for s, p in rows if is_test_path(p, lang)]
    other = [(s, p) for s, p in rows if not is_test_path(p, lang)]
    return tests, other


def targets_for(task, tests, named=None):
    """Test modules to run: the task's explicit targets, else the changed test modules."""
    if task.get("targets"):
        return task["targets"]
    if lang_of(task) == "rust":
        return rust_targets([p for s, p in tests if s != "D"], named)
    if lang_of(task) == "ts":   # the changed test files the runner runs
        return [p for s, p in tests if s != "D" and ts_test_file(p)]
    if lang_of(task) == "go":   # the packages holding the changed test files
        return sorted({"./" + str(Path(p).parent) if "/" in p else "." for s, p in tests
                       if s != "D" and p.endswith("_test.go")})
    return [p for s, p in tests if s != "D" and p.endswith(".py") and Path(p).name.startswith("test")]


def rust_targets(paths, named=None) -> list:
    """`crate::test` targets for changed Rust test files: an integration test (tests/NAME.rs or tests/NAME/main.rs, or
    a path in `named`, {path: test target name} from Cargo.toml) runs alone, another source file under tests/ (a shared module) runs all the crate's integration tests (`*`), a
    unit-test file `--lib`. Data files (snapshots, inputs) pick no target unless nothing else does."""
    out, data = set(), set()
    for p in paths:
        parts = p.split("/")
        first = next((d for d in parts[:-1] if d in ("src", "tests")), None)
        if named is not None and first == "tests" and p.endswith(".rs"):   # what cargo itself says the targets are
            crate = "/".join(parts[:parts.index("tests")]) or "."
            out.add(f"{crate}::{named[p]}" if p in named else f"{crate}::*")
        elif first == "tests":
            i = parts.index("tests")
            crate, rest = "/".join(parts[:i]) or ".", parts[i + 1:]
            if not rest[-1].endswith(".rs"):
                data.add(f"{crate}::*")
            elif len(rest) == 1:
                out.add(f"{crate}::{rest[0][:-3]}")
            elif len(rest) == 2 and rest[1] == "main.rs":
                out.add(f"{crate}::{rest[0]}")
            else:
                out.add(f"{crate}::*")
        elif first == "src" and p.endswith(".rs"):
            out.add(f"{'/'.join(parts[:parts.index('src')]) or '.'}::--lib")
    out = out or data
    crates = {t.split("::")[0] for t in out if t.endswith("::*")}
    return sorted(t for t in out if t.endswith(("::*", "::--lib")) or t.split("::")[0] not in crates)


def grading_sandbox(ws: Path, sys_tmp=None, scratch=None, read=(), writable=()) -> str:
    """A macOS sandbox profile for grading: the tests run the agent's code, so they may write only the project copy,
    read nothing else under the home folder but the Python runtimes, and reach only localhost."""
    real = lambda p: os.path.realpath(str(p))
    home, ws = real(Path.home()), real(ws)
    return "\n".join([
        "(version 1)", "(allow default)",
        '(deny network-outbound)', '(allow network-outbound (remote ip "localhost:*") (remote unix-socket))',
        '(deny file-write* (subpath "/"))', '(allow file-write* (subpath "/dev"))',
        f'(deny file-read-data (subpath "{home}"))',
        f'(allow file-read-data (subpath "{real(Path.home() / ".local/share/uv/python")}"))',
        f'(allow file-read-data file-write* (subpath "{ws}"))',
        *([f'(allow file-read-data file-write* (subpath "{real(scratch)}"))'] if scratch else []),
        *(f'(allow file-read-data (subpath "{real(p)}"))' for p in read),
        *(f'(allow file-write* (subpath "{real(p)}"))' for p in writable),
        # /usr/bin/git (SymPy reads its version with it) keeps a lookup cache in the per-user temp folder
        *([f'(allow file-read-data file-write* (regex #"^{re.escape(real(sys_tmp))}/xcrun_db"))'] if sys_tmp else []),
    ])


def go_env(ws: Path) -> dict:
    """Environment for the go command in a Go task's project copy: its own module and build caches, no network, no
    toolchain downloads, no user config. -trimpath keeps the build cache valid across copies at other paths;
    -modcacherw lets a copy be deleted."""
    ws = Path(os.path.realpath(ws))
    return {"GOMODCACHE": str(ws / ".gomodcache"), "GOCACHE": str(ws / ".gocache"), "GOPATH": str(ws / ".gopath"),
            "GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local", "GOENV": "off", "GOFLAGS": "-mod=mod -modcacherw -trimpath",
            "CGO_ENABLED": "0"}


def cargo_test_targets(ws: Path, cargo_home: Path) -> dict:
    """{path relative to ws: test target name} for every integration test target in ws's workspace."""
    p = subprocess.run([cargo_bin(), "metadata", "--format-version", "1", "--no-deps"], cwd=ws, capture_output=True,
                       text=True, env={**os.environ, **rust_env(cargo_home)})
    root, out = os.path.realpath(ws), {}
    for pkg in json.loads(p.stdout or "{}").get("packages", []):
        for t in pkg["targets"]:
            if "test" in t["kind"]:
                out[os.path.relpath(os.path.realpath(t["src_path"]), root)] = t["name"]
    return out


def rust_env(cargo_home: Path) -> dict:
    """Environment for cargo in a Rust task: the task's own crate cache, read-only and offline. It sits at a fixed
    path outside the project, so a copy of the template reuses the template's build at any path (vendored crates
    inside the copy would all be rebuilt). No debug info and no incremental cache keep each copy's target/ small."""
    return {"CARGO_HOME": os.path.realpath(cargo_home), "CARGO_NET_OFFLINE": "true", "CARGO_INCREMENTAL": "0",
            "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0", "CARGO_TERM_COLOR": "never",
            "INSTA_UPDATE": "no", "RUST_BACKTRACE": "0"}


def node_runtimes() -> list:
    """Where node lives when it is under the home folder (fnm), which the grading sandbox otherwise shuts."""
    h = Path.home()
    return [p for p in (h / ".local/share/fnm", h / ".local/state/fnm_multishells") if p.is_dir()]


TS_ENV = {"CI": "1", "NO_COLOR": "1", "FORCE_COLOR": "0", "npm_config_offline": "true"}
# jest loads ES-module tests only with node's VM modules on. Only for projects whose test script turns them on: in a
# CommonJS project the flag breaks requiring ES-module packages.
JEST_ENV = {"NODE_OPTIONS": "--experimental-vm-modules --no-warnings=ExperimentalWarning"}


def test_script(ws: Path, d: Path = Path(".")) -> str:
    """The test script of the package in ws/d, followed by the scripts it runs (`npm run X`, `pnpm run X`)."""
    try:
        scripts = json.loads((ws / d / "package.json").read_text()).get("scripts") or {}
    except (OSError, ValueError, AttributeError):
        return ""
    s = scripts.get("test", "") if isinstance(scripts, dict) else ""
    for name in re.findall(r"\b(?:npm|pnpm|yarn)\s+(?:run\s+)?(test:[\w:.-]+)", s):
        s += " && " + str(scripts.get(name, ""))
    return s


def package_dirs(ws: Path, test=None) -> list:
    """The folders from a test file's own up to the project's top (relative to ws); just the top without a file."""
    dirs, d = [], Path(test).parent if test else Path(".")
    while str(d) not in ("", "."):
        dirs.append(d)
        d = d.parent
    return dirs + [Path(".")]


def runner_bin(ws: Path, d: Path, runner: str):
    """The runner's binary nearest above ws/d (monorepos install some only inside a package), relative to ws."""
    for up in package_dirs(ws, d / "x"):
        if (ws / up / "node_modules/.bin" / runner).exists():
            return up / "node_modules/.bin" / runner
    return None


def ts_runner(ws: Path, test=None) -> str:
    """vitest or jest for a test file: the one its nearest package's test script names, else the one installed
    nearest above it."""
    dirs = package_dirs(ws, test)
    for d in dirs:
        if (ws / d / "package.json").exists():
            script = test_script(ws, d)
            for r in ("vitest", "jest"):
                if re.search(rf"\b{r}\b", script) and runner_bin(ws, d, r):
                    return r
    for d in dirs:
        for r in ("vitest", "jest"):
            if (ws / d / "node_modules/.bin" / r).exists():
                return r
    return "jest"


def jest_env(ws: Path, test=None) -> dict:
    """JEST_ENV when the test's package (or the project) runs jest with VM modules on, else nothing."""
    on = any("--experimental-vm-modules" in test_script(ws, d) for d in package_dirs(ws, test))
    return JEST_ENV if on else {}


JEST_CONFIGS = ("jest.config.js", "jest.config.ts", "jest.config.mjs", "jest.config.cjs", "jest.config.json")


def script_config(ws: Path, d: Path = Path(".")):
    """The config file a package's test script passes to jest (`--config F`, `-c=F`), relative to ws."""
    script = test_script(ws, d)
    m = re.search(r"(?:--config|-c)[ =]['\"]?([^\s'\"&;]+)", script) if "jest" in script else None
    return str(Path(os.path.normpath(d / m.group(1)))) if m and (ws / d / m.group(1)).is_file() else None


def jest_config(ws: Path, test: str):
    """(config, folder to run in) for a test file, relative to ws: the jest config nearest above it, or the one its
    package's test script names, run from that package as its own test script does (configs resolve paths from
    there). Without one in a package: (the top script's or a side folder's config, or None for jest's own lookup),
    run from the top: started inside a package without a config, jest would stop at its package.json."""
    for d in package_dirs(ws, test)[:-1]:
        named = script_config(ws, d)
        if named:
            return named, d
        for name in JEST_CONFIGS:
            if (ws / d / name).exists():
                return str(d / name), d
        pkg = ws / d / "package.json"
        if pkg.exists():
            try:
                if "jest" in json.loads(pkg.read_text()):
                    return str(d / "package.json"), d
            except (OSError, ValueError, TypeError):
                pass
    top = script_config(ws) or next((f"{d}/{n}" for d in (".configs", "configs", "config", "jest", "scripts/jest")
                                     for n in JEST_CONFIGS if (ws / d / n).is_file()), None)
    return top, Path(".")


def jest_commands(ws: Path, targets, report_dir: Path) -> list:
    """One jest run per (folder, binary, config): [(report path, argv, folder to run in)]. Absolute paths, CI mode
    (no new snapshots), no watchman, two workers (jest's default is one per core, each a full node process, and
    gradings run side by side)."""
    ws = Path(os.path.realpath(ws))   # jest resolves its root's real path (/var is /private/var) and drops paths outside it
    groups = {}
    for t in targets:
        b = runner_bin(ws, Path(t).parent, "jest") or Path("node_modules/.bin/jest")
        config, cwd = jest_config(ws, t)
        groups.setdefault((str(cwd), str(b), config or ""), []).append(t)
    cmds = []
    for i, ((cwd, b, config), files) in enumerate(sorted(groups.items())):
        report = report_dir / f"report{i}.json"
        cmds.append((report, [str(ws / b), "--ci", "--json", f"--outputFile={report}",
                              "--no-watchman", "--maxWorkers=2", f"--cacheDirectory={report_dir / 'cache'}",
                              *(["--config", str(ws / config)] if config else []), "--runTestsByPath",
                              *[str(ws / f) for f in files]], ws / cwd))
    return cmds


def parse_vitest_report(report: dict, ws: Path) -> dict:
    """{test file::full test name: outcome} from vitest's JSON report, or jest's (vitest copies its shape)."""
    root, out = os.path.realpath(ws), {}
    status = {"passed": "PASSED", "failed": "FAILED", "skipped": "SKIPPED", "pending": "SKIPPED", "todo": "SKIPPED"}
    for f in report.get("testResults", []):
        name = os.path.relpath(os.path.realpath(f["name"]), root)
        for a in f.get("assertionResults", []):
            out[f"{name}::{a['fullName'].strip()}"] = status.get(a["status"], "FAILED")
    return out


def cargo_bin() -> str:
    """The first cargo on PATH outside the home folder: rustup's proxy under ~/.cargo reads ~/.rustup, which the
    sandboxes shut."""
    home = os.path.realpath(Path.home())
    for d in os.environ.get("PATH", "").split(os.pathsep):
        c = Path(d) / "cargo"
        if d and not os.path.realpath(d).startswith(home + os.sep) and os.access(c, os.X_OK):
            return str(c)
    return shutil.which("cargo") or "cargo"


def cargo_commands(targets) -> list:
    """One `cargo test` per crate for `crate::test` targets."""
    by_crate = {}
    for t in targets:
        crate, name = t.split("::", 1)
        by_crate.setdefault(crate, []).append(name)
    cmds = []
    for crate, names in sorted(by_crate.items()):
        sel = [a for n in sorted(names) for a in (["--lib"] if n == "--lib" else ["--test", n])]
        cmds.append((crate, [cargo_bin(), "test", "--manifest-path", f"{crate}/Cargo.toml", "--no-fail-fast", *sel]))
    return cmds


def test_outcomes(ws: Path, targets, lang="python", sandbox=False, cargo_home=None):
    """Run the task's tests on targets in ws; return ({test id: outcome}, tail of the log). With sandbox, under
    grading_sandbox(ws), with a temp folder and a home folder of its own. A Rust task needs its cargo_home."""
    env = {**os.environ}
    if lang == "rust":
        env.update(rust_env(cargo_home))
        outs, tails = {}, []
        for crate, cmd in cargo_commands(targets):
            log = run_tests(ws, cmd, env, sandbox, [cargo_home], merge=True)
            outs.update(parse_cargo_outcomes(log, crate))
            tails.append(cargo_tail(log))
        return outs, "\n".join(t for t in tails if t)
    if lang == "ts":
        env.update(TS_ENV)
        with tempfile.TemporaryDirectory(prefix="v", dir="/tmp") as rdir:
            first = targets[0] if targets else None
            if ts_runner(ws, first) == "jest":
                env.update(jest_env(ws, first))
                outs, tails = {}, []
                for report, cmd, cwd in jest_commands(ws, targets, Path(rdir)):
                    log = run_tests(ws, cmd, env, sandbox, [*node_runtimes(), rdir], writable=[rdir], cwd=cwd)
                    tails.append("\n".join(log.strip().splitlines()[-5:]))
                    try:
                        outs.update(parse_vitest_report(json.loads(report.read_text()), ws))
                    except (OSError, ValueError):   # no report: jest itself failed (a config or import error)
                        pass
                return outs, "\n".join(t for t in tails if t)
            report = Path(rdir) / "report.json"
            cmd = [str(ws / "node_modules/.bin/vitest"), "run", "--reporter=json", f"--outputFile={report}", *targets]
            log = run_tests(ws, cmd, env, sandbox, [*node_runtimes(), rdir], writable=[rdir])
            try:
                return parse_vitest_report(json.loads(report.read_text()), ws), "\n".join(log.strip().splitlines()[-5:])
            except (OSError, ValueError):   # no report: vitest itself failed (a config or import error)
                return {}, "\n".join(log.strip().splitlines()[-5:])
    if lang == "go":
        cmd = ["go", "test", "-json", "-count=1", *targets]
        env.update(go_env(ws))
    else:
        cmd = [str(ws / ".venv/bin/python"), "-m", "pytest", "-p", "no:cacheprovider", "-rA", "-q",
               "-o", "addopts=", "--tb=no", "--color=no", *targets]
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    log = run_tests(ws, cmd, env, sandbox)
    if lang == "go":
        return parse_go_outcomes(log), go_tail(log)
    return parse_outcomes(log), "\n".join(log.strip().splitlines()[-5:])


def run_tests(ws: Path, cmd, env, sandbox=False, read=(), merge=False, writable=(), cwd=None):
    """Run a test command in ws, or in cwd inside it (killing everything it started when done); return its log. With
    merge, stderr goes into stdout as it comes (cargo names each test binary on stderr, and its tests report on
    stdout)."""
    env = dict(env)
    scratch = None
    if sandbox:   # its own temp and home folders: the real ones are shut. Short, because a UNIX socket path
        # (tests make them under TMPDIR) may not exceed 104 bytes, and attempt folders have long paths.
        scratch = Path(tempfile.mkdtemp(prefix="g", dir="/tmp"))
        os.chown(scratch, -1, os.getgid())   # files take their folder's group, and /tmp's is root's (some tests check)
        (scratch / "home").mkdir()
        env.update(TMPDIR=str(scratch), HOME=str(scratch / "home"))
        cmd = ["/usr/bin/sandbox-exec", "-p", grading_sandbox(ws, os.environ.get("TMPDIR"), scratch, read, writable),
               *cmd]
    # Own process group: code under test can start worker processes (multiprocessing) or loop forever, and a plain
    # timeout kills only the runner, leaving the workers holding the output pipe open.
    p = subprocess.Popen(cmd, cwd=cwd or ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT if merge else subprocess.PIPE,
                         text=True, env=env, start_new_session=True)
    try:
        out, err = p.communicate(timeout=PYTEST_TIMEOUT)
        log = out + (err or "")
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
        if scratch:
            shutil.rmtree(scratch, ignore_errors=True)
    return log


def pytest_outcomes(ws: Path, targets, sandbox=False):
    """test_outcomes for a Python task."""
    return test_outcomes(ws, targets, "python", sandbox)


def parse_go_outcomes(log: str):
    """{package::test: outcome} from `go test -json` events (subtests as package::Test/case). A package that does
    not build reports no tests, so its tests count as not passed."""
    out = {}
    for line in log.splitlines():
        if not line.startswith("{"):
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("Test") and e.get("Action") in ("pass", "fail", "skip"):
            out[f"{e.get('Package')}::{e['Test']}"] = {"pass": "PASSED", "fail": "FAILED", "skip": "SKIPPED"}[e["Action"]]
    return out


CARGO_RUNNING = re.compile(r"^\s*Running (?:unittests )?(\S+)")
CARGO_TEST = re.compile(r"^test (\S+) \.\.\. (ok|FAILED|ignored)")


def parse_cargo_outcomes(log: str, crate: str):
    """{crate::binary::test: outcome} from `cargo test` output, binary being the test target's source file
    (tests/NAME.rs, src/lib.rs). A crate that does not build runs no tests, so its tests count as not passed."""
    out, binary = {}, "?"
    for line in log.splitlines():
        m = CARGO_RUNNING.match(line)
        if m:
            binary = m.group(1)
            continue
        m = CARGO_TEST.match(line)
        if m:
            out[f"{crate}::{binary}::{m.group(1)}"] = {"ok": "PASSED", "FAILED": "FAILED", "ignored": "SKIPPED"}[m.group(2)]
    return out


def cargo_tail(log: str) -> str:
    """The last lines of a cargo log that are not single test results."""
    lines = [l.rstrip() for l in log.splitlines() if l.strip() and not CARGO_TEST.match(l)]
    return "\n".join(lines[-5:])


def go_tail(log: str) -> str:
    """The last lines of plain output in a `go test -json` log (build errors, the per-package result lines)."""
    lines = []
    for line in log.splitlines():
        if line.startswith("{"):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("Action") == "output" and not e.get("Test"):
                lines.append(e.get("Output", "").rstrip())
        elif line.strip():
            lines.append(line.rstrip())
    return "\n".join([l for l in lines if l][-5:])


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
