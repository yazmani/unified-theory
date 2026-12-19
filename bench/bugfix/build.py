#!/usr/bin/env python3
"""Build and validate the bug-fix suite: one workspace template per task, plus the hidden upstream tests.

For each task in tasks.json:
  1. clone the upstream repo (blobless) into CACHE/repos/,
  2. write the code at the commit before the fix as a fresh one-commit repo (no future history to peek at), with a
     virtualenv in .venv (package installed editable, plus pytest and the task's extras),
  3. save the test files as the fix left them (the agent never sees these),
  4. validate: with the hidden tests in place, the template must fail at least one test that the upstream fix makes
     pass (fail-to-pass); tests passing both before and after are kept as pass-to-pass (regression checks).

  python3 -I bench/bugfix/build.py --cache .local/bugfix [--only ID ...] [--python 3.12] [--force]

Needs git, uv (Python), go (Go), cargo (Rust) or pnpm/npm (TypeScript), and network access. Writes CACHE/tasks/ID/{template,hidden,meta.json}.
On macOS the new templates' files that match another template's are then turned into clones (dedup.py; --no-dedup skips it).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "agents"))
from common import (BUILD_ENV, GO_DIRS, cargo_bin, cargo_commands, cargo_test_targets, changed_files, git, go_env, lang_of, load_tasks,  # noqa: E402
                    overlay, rust_env, targets_for, test_outcomes)
from harness_bench import copy_template, relocate_venv  # noqa: E402
from dedup import dedup  # noqa: E402


def run(cmd, cwd=None, **kw):
    env = kw.pop("env", None) or {**os.environ, **BUILD_ENV}
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env, **kw)
    if p.returncode:
        raise RuntimeError(f"{' '.join(map(str, cmd))} failed:\n{(p.stdout + p.stderr)[-2000:]}")
    return p.stdout


def clone(cache: Path, repo: str) -> Path:
    d = cache / "repos" / repo.replace("/", "__")
    if not d.exists():
        d.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "-q", "--filter=blob:none", f"https://github.com/{repo}.git", str(d)])
    return d


def make_template(src: Path, base: str, dest: Path, task, python: str):
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    archive = subprocess.run(["git", "-C", str(src), "archive", base], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
    run(["git", "init", "-q", "-b", "main"], dest)
    run(["git", "add", "-A"], dest)
    run(["git", "-c", "user.name=dev", "-c", "user.email=dev", "commit", "-qm", "base"], dest)
    if task.get("tag"):   # some projects (SymPy) derive their version from `git describe`
        run(["git", "tag", task["tag"]], dest)
    if lang_of(task) == "go":
        make_go_env(dest)
        return
    if lang_of(task) == "rust":
        make_rust_env(dest, dest.parent / "cargo-home")
        return
    if lang_of(task) == "ts":
        make_ts_env(dest, dest.parent)
        return
    with open(dest / ".git/info/exclude", "a") as f:
        f.write(".venv/\n")
    run(["uv", "venv", "-q", "--python", python, ".venv"], dest)
    pkg, extra = ".", []
    if task.get("auto_deps"):
        pkg, extra = test_deps(dest)
    run(["uv", "pip", "install", "-q", "--python", ".venv/bin/python", "-e", pkg, "pytest", *extra,
         *task.get("install", [])], dest)


def make_go_env(dest: Path):
    """A Go task's modules and a warm build cache inside the template (git ignores them): the agent and the grader
    then build and test offline. The download needs the network, so it happens here, outside any sandbox."""
    with open(dest / ".git/info/exclude", "a") as f:
        f.write("".join(f"{d}/\n" for d in GO_DIRS))
    env = {**go_env(dest), "GOPROXY": "https://proxy.golang.org,direct", "GOSUMDB": "sum.golang.org"}
    run(["go", "mod", "download"], dest, env={**os.environ, **BUILD_ENV, **env})
    # compile the packages and their tests once; a package that does not build yet is the task's problem, not ours
    subprocess.run(["go", "test", "-count=1", "-run", "^$", "./..."], cwd=dest, capture_output=True,
                   env={**os.environ, **go_env(dest)}, timeout=1800)


def make_rust_env(dest: Path, cargo_home: Path):
    """A Rust task's crates in its own cargo home beside the template (read-only to the agent and the grader), and a
    warm build of the tests in the template's target/ (git ignores both it and a generated Cargo.lock)."""
    with open(dest / ".git/info/exclude", "a") as f:
        f.write("target/\n" + ("" if (dest / "Cargo.lock").exists() else "/Cargo.lock\n"))
    if cargo_home.exists():
        shutil.rmtree(cargo_home)
    cargo_home.mkdir(parents=True)
    env = {**os.environ, **rust_env(cargo_home)}
    run([cargo_bin(), "fetch"], dest, env={**env, "CARGO_NET_OFFLINE": "false"})
    # build the tests once, as a plain `cargo test` would; a target that does not build yet is the task's problem
    subprocess.run([cargo_bin(), "test", "--tests", "--no-run"], cwd=dest, capture_output=True, env=env, timeout=3600)


def make_ts_env(dest: Path, tdir: Path):
    """A TypeScript task's node_modules inside the template (git ignores it), installed from the project's own lock
    file: the agent and the grader then run vitest or jest offline. pnpm's store sits beside the template only while
    installing: its files are cloned into node_modules."""
    with open(dest / ".git/info/exclude", "a") as f:
        f.write("node_modules/\n")
    env = {**os.environ, **BUILD_ENV, "CI": "1"}
    if (dest / "pnpm-lock.yaml").exists():
        run(["pnpm", "install", "--frozen-lockfile", "--store-dir", str(tdir / "pnpm-store"),
             "--config.package-import-method=clone-or-copy",
             # node_modules must hold its packages: a global virtual store (a project can opt in) links into the
             # store, which is deleted below
             "--config.virtual-store-type=project", "--config.enable-global-virtual-store=false"], dest, env=env)
    elif (dest / "package-lock.json").exists():
        run(["npm", "ci", "--no-audit", "--no-fund", "--cache", str(tdir / "npm-cache")], dest, env=env)
    else:
        raise RuntimeError("no pnpm or npm lock file")
    for store in ("pnpm-store", "npm-cache"):   # node_modules holds its own clones: the store is not needed again
        shutil.rmtree(tdir / store, ignore_errors=True)
    bins = [f"{'*/' * depth}node_modules/.bin/{r}" for depth in range(4) for r in ("vitest", "jest")]
    if not any(any(dest.glob(b)) for b in bins):   # at the top, or (monorepos) only inside packages
        raise RuntimeError("the project uses neither vitest nor jest")


def warm_rust(template: Path, targets, cargo_home: Path):
    """Build what grading runs, in the template: each copy then starts with it built."""
    for _, cmd in cargo_commands(targets):
        subprocess.run([*cmd, "--no-run"], cwd=template, capture_output=True, timeout=3600,
                       env={**os.environ, **rust_env(cargo_home)})


TEST_KEYS = ("test", "tests", "testing", "dev")
REQ_FILES = ("requirements-test.txt", "requirements-tests.txt", "test-requirements.txt", "requirements/test.txt",
             "requirements/tests.txt", "requirements/testing.txt", "requirements-dev.txt", "requirements/dev.txt")


def test_deps(src: Path):
    """For mined tasks: the package spec and uv arguments that also install the project's test dependencies
    (a test/tests/testing/dev extra, dependency group or requirements file, the first one found of each kind)."""
    import tomllib
    pkg, extra = ".", []
    try:
        pp = tomllib.loads((src / "pyproject.toml").read_text())
    except (OSError, ValueError):
        pp = {}
    opt = pp.get("project", {}).get("optional-dependencies", {})
    key = next((k for k in TEST_KEYS if k in opt), None)
    if key:
        pkg = f".[{key}]"
    groups = pp.get("dependency-groups", {})
    key = next((k for k in TEST_KEYS if k in groups), None)
    if key:
        extra += ["--group", key]
    if pkg == "." and (src / "setup.py").is_file():   # extras_require={'dev': [...]} in setup.py
        m = re.search(r"extras_require\s*=\s*\{(.*?)\n\s*\}", (src / "setup.py").read_text(errors="ignore"), re.S)
        key = m and next((k for k in TEST_KEYS if re.search(rf"[\"']{k}[\"']\s*:", m.group(1))), None)
        if key:
            pkg = f".[{key}]"
    req = next((r for r in REQ_FILES if (src / r).is_file()), None)
    if req:
        extra += ["-r", req]
    return pkg, extra


def copy_ws(template: Path, dest: Path):
    copy_template(template, dest)
    relocate_venv(dest, template)


# Validate as run.py grades: in the grading sandbox (no network), so a test that needs the internet is never a
# pass-to-pass check.
SANDBOX = sys.platform == "darwin"


def build(task, cache: Path, python: str, force: bool):
    src = clone(cache, task["repo"])
    git(src, "fetch", "-q", "origin", task["fix"], check=False)
    fix = git(src, "rev-parse", task["fix"]).strip()
    base = git(src, "rev-parse", task.get("base", f"{fix}^1")).strip()
    tdir = cache / "tasks" / task["id"]
    meta_path = tdir / "meta.json"
    if meta_path.exists() and not force:
        return json.loads(meta_path.read_text())
    t0 = time.time()
    lang = lang_of(task)
    tests, other = changed_files(src, base, fix, lang)
    make_template(src, base, tdir / "template", task, task.get("python") or python)   # a task may pin its Python
    hidden = tdir / "hidden"
    if hidden.exists():
        shutil.rmtree(hidden)
    for status, path in tests:
        if status != "D":
            (hidden / path).parent.mkdir(parents=True, exist_ok=True)
            (hidden / path).write_bytes(subprocess.run(["git", "-C", str(src), "show", f"{fix}:{path}"],
                                                       capture_output=True, check=True).stdout)
    named = cargo_test_targets(tdir / "template", tdir / "cargo-home") if lang == "rust" else None
    targets = targets_for(task, tests, named)
    if lang == "rust":
        warm_rust(tdir / "template", targets, tdir / "cargo-home")
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "ws"
        copy_ws(tdir / "template", ws)
        overlay(ws, hidden, tests)
        before, log_before = test_outcomes(ws, targets, lang, SANDBOX, tdir / "cargo-home")
        patch = subprocess.run(["git", "-C", str(src), "diff", "--binary", base, fix, "--", *[p for _, p in other]],
                               capture_output=True, check=True).stdout
        subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=ws, input=patch, check=True)
        after, log_after = test_outcomes(ws, targets, lang, SANDBOX, tdir / "cargo-home")
    f2p = sorted(t for t, o in after.items() if o == "PASSED" and before.get(t) != "PASSED")
    p2p = sorted(t for t, o in after.items() if o == "PASSED" and before.get(t) == "PASSED")
    meta = {"id": task["id"], "repo": task["repo"], **({"lang": lang} if lang != "python" else {}), "base": base,
            "fix": fix, "targets": targets,
            "hidden_tests": tests, "fixed_files": [p for _, p in other], "fail_to_pass": f2p, "pass_to_pass": p2p,
            "after_not_passing": sorted(t for t, o in after.items() if o not in ("PASSED", "SKIPPED", "XFAIL")),
            "valid": bool(f2p), "log_before": log_before, "log_after": log_after, "build_s": round(time.time() - t0)}
    if lang != "python":   # a test package or file that does not build or load before the fix uses a name only the
        # fix adds: a Go package, a Rust test binary, a TypeScript test file
        unit = lambda t: "::".join(t.split("::")[:2 if lang == "rust" else 1])
        pkgs = sorted({unit(t) for t in after})
        meta["unbuilt_before"] = [p for p in pkgs if not any(t.startswith(p + "::") for t in before)]
    meta_path.write_text(json.dumps(meta, indent=1))
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=".local/bugfix")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--tasks", default=None, help="task list (default tasks.json; tasks-hard.json for the hard set)")
    ap.add_argument("--python", default="3.12")
    ap.add_argument("--force", action="store_true", help="rebuild tasks that already have a meta.json")
    ap.add_argument("--no-dedup", action="store_true", help="leave the new templates' duplicate files as they are")
    a = ap.parse_args()
    cache = Path(a.cache).resolve()
    built = []
    for task in load_tasks(a.only, a.tasks):
        tdir = cache / "tasks" / task["id"]
        fresh = a.force or not (tdir / "meta.json").exists()
        try:
            m = build(task, cache, a.python, a.force)
            if fresh:
                built.append(tdir / "template")
            print(f"{task['id']:22} {'ok ' if m['valid'] else 'BAD'} fail-to-pass {len(m['fail_to_pass']):3}  "
                  f"pass-to-pass {len(m['pass_to_pass']):5}  not passing after fix {len(m['after_not_passing'])}  "
                  f"{m['build_s']}s", flush=True)
        except Exception as e:  # keep going: one broken task shouldn't stop the others
            print(f"{task['id']:22} ERROR {str(e)[-600:]}", flush=True)
    if built and not a.no_dedup and sys.platform == "darwin":   # share identical files with the other templates
        files, size = dedup(cache / "tasks", new=built)
        print(f"dedup: {files} files of the new templates now share blocks with others ({size / 2**30:.1f} GiB)", flush=True)


if __name__ == "__main__":
    main()
