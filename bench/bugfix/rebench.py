#!/usr/bin/env python3
"""Turn tasks of the public SWE-rebench leaderboard set into bug-fix tasks for this suite.

SWE-rebench (https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard, CC-BY-4.0) gives, per task: a
repository, the commit before the fix, the issue text, the upstream fix as a patch and its tests as a second patch.
Its own grading runs in x86 Docker images. Here the same tasks are built natively, like the mined ones, so they run
in the same sandbox and are timed the same way.

Two steps, with build.py between them:

  python3 -I bench/bugfix/rebench.py convert --split 2026_03 --cache .local/bugfix --out CANDIDATES.json
  python3 -I bench/bugfix/build.py --cache .local/bugfix --tasks CANDIDATES.json
  python3 -I bench/bugfix/rebench.py check --split 2026_03 --cache .local/bugfix --tasks CANDIDATES.json \
      --out bench/bugfix/tasks-rebench.json

convert: keeps tasks that fit this suite (Python, pytest, a plain bug report, a small fix: see --max-files and
--max-lines) and writes one task each; the prompt is the issue text, with reporters' home directories replaced by
/home/USER/ as in mine.py. build.py needs a fix commit, and SWE-rebench gives patches, so convert
commits "base + fix patch + test patch" in the cached clone. Author, date and message are fixed, so the same rows
give the same commit ids on any machine; a task file is only usable after convert has run on that machine.

check: keeps a candidate only when the native build reproduces SWE-rebench's own fail-to-pass list exactly, so a
task here is the task of the public set and not a variant of it.

Needs git, network access and (for build.py) uv.
"""
import argparse, json, os, re, shlex, subprocess, sys, tempfile, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import git, is_test_path  # noqa: E402
from mine import HOME  # noqa: E402

DATASET = "nebius/SWE-rebench-leaderboard"
ROWS = "https://datasets-server.huggingface.co/rows?dataset={}&config=default&split={}&offset={}&length=100"
DOC_SUFFIXES = (".md", ".rst", ".txt")   # a fix may also touch a changelog; mine.py allows the same
# One identity and date for every generated commit: the commit id then depends only on the task's own content.
COMMIT_ENV = {"GIT_AUTHOR_NAME": "swe-rebench", "GIT_AUTHOR_EMAIL": "swe-rebench",
              "GIT_COMMITTER_NAME": "swe-rebench", "GIT_COMMITTER_EMAIL": "swe-rebench",
              "GIT_AUTHOR_DATE": "2000-01-01T00:00:00+0000", "GIT_COMMITTER_DATE": "2000-01-01T00:00:00+0000"}


def fetch_rows(split: str, cache: Path):
    """Every row of one split, cached as CACHE/rebench/SPLIT.json."""
    path = cache / "rebench" / f"{split}.json"
    if path.exists():
        return json.loads(path.read_text())
    rows, offset = [], 0
    while True:
        url = ROWS.format(urllib.parse.quote(DATASET, safe=""), urllib.parse.quote(split), offset)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bugfix-bench"}), timeout=120) as r:
            page = json.load(r)
        rows += [x["row"] for x in page["rows"]]
        offset += 100
        if offset >= page["num_rows_total"] or not page["rows"]:
            break
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows))
    return rows


def patch_files(patch: str):
    return [m.group(1) for m in re.finditer(r"^diff --git a/\S+ b/(\S+)$", patch, re.M)]


def file_diffs(patch: str):
    """{path: that file's part of the patch}."""
    parts = re.split(r"^(?=diff --git )", patch, flags=re.M)
    return {m.group(1): part for part in parts if (m := re.match(r"diff --git a/\S+ b/(\S+)\n", part))}


def changed_lines(patch: str, paths) -> int:
    diffs = file_diffs(patch)
    return sum(1 for p in paths for l in diffs[p].splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---")))


def new_file(patch: str, path: str) -> bool:
    return "\nnew file mode " in file_diffs(patch)[path].split("\n@@", 1)[0]


def task_id(row) -> str:
    return "rb-" + row["instance_id"].split("__", 1)[-1].lower()


def targets_of(test_cmd: str):
    """The test files named on the task's pytest command line."""
    try:
        words = shlex.split(test_cmd)
    except ValueError:
        return []
    return [w for w in words if w.endswith(".py") or "/" in w and not w.startswith("-")]


def unfit(row, max_files: int, max_lines: int):
    """Why a row does not fit this suite, or None."""
    cfg = row.get("install_config") or {}
    src, tests = patch_files(row["patch"]), patch_files(row["test_patch"])
    if row.get("interface"):
        return "interface task (the prompt carries a signature to implement)"
    if cfg.get("log_parser") != "parse_log_pytest" or not (cfg.get("test_cmd") or "").startswith("pytest"):
        return "not graded by pytest"
    if cfg.get("pre_install") or cfg.get("packages") or cfg.get("env_yml_path") or cfg.get("docker_specs") \
            or cfg.get("env_vars") or "apt-get" in (cfg.get("install") or ""):
        return "needs system packages or a special environment"
    if not src or not tests:
        return "no fix or no test patch"
    if any(is_test_path(p) for p in src) or not all(is_test_path(p) for p in tests):
        return "fix and tests are not cleanly separated"   # build.py splits one commit by path
    code = [p for p in src if p.endswith(".py")]
    if any(not p.endswith((".py", *DOC_SUFFIXES)) for p in src):
        return "fix touches files that are neither Python nor docs"
    if not 1 <= len(code) <= max_files or changed_lines(row["patch"], code) > max_lines:
        return f"fix is not 1-{max_files} Python files of at most {max_lines} changed lines"
    if any(new_file(row["patch"], p) for p in code):
        return "fix adds a module (the tests would import a file the report cannot name)"
    if len((row.get("problem_statement") or "").strip()) < 120:
        return "issue text too short"
    if not targets_of(cfg["test_cmd"]):
        return "no test files on the command line"
    return None


def clone(cache: Path, repo: str) -> Path:
    d = cache / "repos" / repo.replace("/", "__")
    if not d.exists():
        d.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", f"https://github.com/{repo}.git", str(d)], check=True)
    return d


def fix_commit(src: Path, row, tid: str) -> str:
    """Commit base + fix patch + test patch on top of the base commit, without touching the clone's work tree."""
    base = row["base_commit"]
    git(src, "fetch", "-q", "origin", base, check=False)
    git(src, "rev-parse", "--verify", f"{base}^{{commit}}")
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, **COMMIT_ENV, "GIT_INDEX_FILE": str(Path(tmp) / "index")}
        run = lambda *a, **kw: subprocess.run(["git", "-C", str(src), *a], env=env, capture_output=True, text=True, check=True, **kw)
        run("read-tree", base)
        for patch in (row["patch"], row["test_patch"]):
            run("apply", "--cached", "--whitespace=nowarn", "-", input=patch)
        tree = run("write-tree").stdout.strip()
        sha = run("commit-tree", tree, "-p", base, "-m", f"swe-rebench {row['instance_id']}: fix and tests").stdout.strip()
    git(src, "update-ref", f"refs/rebench/{tid}", sha)   # keeps the commit from being pruned
    return sha


def convert(a):
    cache = Path(a.cache).resolve()
    rows = fetch_rows(a.split, cache)
    tasks, skipped = [], {}
    for row in rows:
        why = unfit(row, a.max_files, a.max_lines)
        if why:
            skipped[why] = skipped.get(why, 0) + 1
            continue
        tid, cfg = task_id(row), row["install_config"]
        try:
            sha = fix_commit(clone(cache, row["repo"]), row, tid)
        except subprocess.CalledProcessError as e:
            skipped["patch does not apply"] = skipped.get("patch does not apply", 0) + 1
            print(f"{tid:34} SKIP {(e.stderr or '').strip()[-160:]}", flush=True)
            continue
        task = {"id": tid, "repo": row["repo"], "pr": int(row["instance_id"].rsplit("-", 1)[-1]),
                "merged": row["created_at"][:10], "fix": sha, "base": row["base_commit"],
                "prompt": HOME.sub("/home/USER/", row["problem_statement"].strip()), "auto_deps": True, "targets": targets_of(cfg["test_cmd"]),
                "source": f"{DATASET} {a.split}", "instance_id": row["instance_id"]}
        if cfg.get("python"):
            task["python"] = cfg["python"]
        if cfg.get("pip_packages"):
            task["install"] = cfg["pip_packages"]
        tasks.append(task)
        print(f"{tid:34} ok   {sha[:10]} python {cfg.get('python')}", flush=True)
    Path(a.out).write_text(json.dumps(tasks, indent=1, ensure_ascii=True) + "\n")
    print(f"\n{len(rows)} rows, {len(tasks)} candidates -> {a.out}")
    for why, n in sorted(skipped.items(), key=lambda x: -x[1]):
        print(f"  {n:3} skipped: {why}")


def check(a):
    cache = Path(a.cache).resolve()
    rows = {task_id(r): r for r in fetch_rows(a.split, cache)}
    kept, counts = [], {}
    for task in json.loads(Path(a.tasks).read_text()):
        meta = cache / "tasks" / task["id"] / "meta.json"
        if not meta.exists():
            verdict = "not built"
        else:
            m = json.loads(meta.read_text())
            theirs, ours = set(rows[task["id"]]["FAIL_TO_PASS"]), set(m["fail_to_pass"])
            verdict = "ok" if m["valid"] and ours == theirs else \
                "no fail-to-pass test here" if not ours else "fail-to-pass differs from the public list"
        counts[verdict] = counts.get(verdict, 0) + 1
        print(f"{task['id']:34} {verdict}", flush=True)
        if verdict == "ok":
            kept.append(task)
    Path(a.out).write_text(json.dumps(kept, indent=1, ensure_ascii=True) + "\n")
    print(f"\n{len(kept)} tasks -> {a.out}; " + ", ".join(f"{n} {v}" for v, n in sorted(counts.items(), key=lambda x: -x[1])))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("convert", "check"):
        p = sub.add_parser(name)
        p.add_argument("--split", required=True, help="a split of the dataset, e.g. 2026_03")
        p.add_argument("--cache", default=".local/bugfix")
        p.add_argument("--out", required=True)
    sub.choices["convert"].add_argument("--max-files", type=int, default=4)
    sub.choices["convert"].add_argument("--max-lines", type=int, default=150)
    sub.choices["check"].add_argument("--tasks", required=True, help="the candidates file convert wrote")
    a = ap.parse_args()
    (convert if a.cmd == "convert" else check)(a)


if __name__ == "__main__":
    main()
