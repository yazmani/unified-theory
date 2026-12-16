#!/usr/bin/env python3
"""Mine fresh bug-fix tasks from recently merged GitHub pull requests (a small SWE-rebench-style pipeline).

A candidate is a merged PR into the default branch that closes at least one issue, changes at least one test module
and 1-4 non-test Python (or, with --lang go, rust or ts, Go, Rust or TypeScript) files (at most --max-lines changed lines outside
tests), and was merged on or after --since.
The prompt is the text of the closed issue(s), as in SWE-bench: the agent sees the report, never the PR.

  python3 -I bench/bugfix/mine.py --since 2026-11-01 --out bench/bugfix/tasks-fresh.json [--repos FILE] [--per-repo 4]

Needs the GitHub CLI (`gh`, logged in). Then build and validate the tasks with
  python3 -I bench/bugfix/build.py --cache .local/bugfix --tasks bench/bugfix/tasks-fresh.json
which keeps only tasks whose hidden tests fail before the fix and pass after it.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import is_test_path  # noqa: E402

# Pure-Python libraries with pytest suites that install with `pip install -e .` (plus test extras).
REPOS = """
tobymao/sqlglot sympy/sympy networkx/networkx psf/black PyCQA/isort python-poetry/tomlkit executablebooks/markdown-it-py
more-itertools/more-itertools pyparsing/pyparsing Delgan/loguru pallets/click pallets/jinja pallets/werkzeug
pallets/flask pallets/markupsafe python-attrs/attrs python-attrs/cattrs encode/httpx encode/starlette Textualize/rich
fastapi/typer marshmallow-code/marshmallow python-jsonschema/jsonschema pypa/packaging pygments/pygments
PyCQA/pyflakes PyCQA/pycodestyle pylint-dev/astroid pylint-dev/pylint davidhalter/parso python-babel/babel
joke2k/faker mahmoud/boltons tkem/cachetools jd/tenacity hynek/structlog theskumar/python-dotenv
martinblech/xmltodict lepture/mistune mkdocs/mkdocs pydantic/pydantic-settings sqlalchemy/alembic
python-hyper/h11 agronholm/anyio urllib3/urllib3 jawah/charset_normalizer arrow-py/arrow dateutil/dateutil
pytest-dev/pluggy pytest-dev/pytest-mock pallets-eco/blinker Kludex/python-multipart python-humanize/humanize
pytoolz/toolz grantjenks/python-sortedcontainers jpadilla/pyjwt
lark-parser/lark r1chardj0n3s/parse un33k/python-slugify python-jsonpath/python-jsonpath
h2non/jsonpath-ng scrapy/parsel scrapy/w3lib aio-libs/aiosignal
""".split()

# Go libraries without cgo whose tests run with plain `go test` (--lang go).
REPOS_GO = """
spf13/cobra spf13/pflag spf13/viper BurntSushi/toml pelletier/go-toml goccy/go-yaml goccy/go-json yaml/go-yaml
tidwall/gjson tidwall/sjson google/go-cmp stretchr/testify urfave/cli go-chi/chi labstack/echo gin-gonic/gin
gofiber/fiber sirupsen/logrus uber-go/zap rs/zerolog Masterminds/semver Masterminds/sprig hashicorp/go-version
hashicorp/hcl expr-lang/expr alecthomas/kong alecthomas/participle charmbracelet/lipgloss charmbracelet/bubbletea
charmbracelet/glamour mattn/go-runewidth olekukonko/tablewriter dustin/go-humanize google/uuid shopspring/decimal
golang-jwt/jwt samber/lo yuin/goldmark itchyny/gojq mikefarah/yq google/cel-go go-playground/validator
gorilla/websocket gorilla/mux go-resty/resty go-git/go-git knadh/koanf go-viper/mapstructure invopop/jsonschema
santhosh-tekuri/jsonschema
""".split()
# Pure-Rust crates and tools (no C libraries to build) whose tests run with plain `cargo test` (--lang rust).
REPOS_RUST = """
serde-rs/json toml-rs/toml rust-lang/regex BurntSushi/jiff chronotope/chrono time-rs/time uuid-rs/uuid servo/rust-url
hyperium/http rust-itertools/itertools indexmap-rs/indexmap tokio-rs/bytes mitsuhiko/minijinja mitsuhiko/insta
Keats/tera pest-parser/pest rust-bakery/nom winnow-rs/winnow zesterer/chumsky ron-rs/ron dtolnay/semver
dtolnay/anyhow dtolnay/thiserror tafia/quick-xml pulldown-cmark/pulldown-cmark kivikakk/comrak console-rs/indicatif
console-rs/console clap-rs/clap BurntSushi/ripgrep sharkdp/fd casey/just XAMPPRocky/tokei ajeetdsouza/zoxide
eza-community/eza rust-lang/mdBook ratatui/ratatui crossterm-rs/crossterm nushell/reedline petgraph/petgraph
rust-random/rand rayon-rs/rayon crossbeam-rs/crossbeam fancy-regex/fancy-regex 01mf02/jaq tokio-rs/tracing
tokio-rs/axum rust-cli/config-rs Ethiraric/yaml-rust2 saphyr-rs/saphyr bincode-org/bincode
""".split()
# TypeScript and JavaScript libraries tested with vitest or jest and locked with pnpm or npm (--lang ts).
REPOS_TS = """
unjs/ufo unjs/defu unjs/h3 unjs/ofetch unjs/unstorage unjs/pathe unjs/destr unjs/scule unjs/c12 unjs/citty
unjs/magicast unjs/mlly unjs/pkg-types unjs/unbuild unjs/jiti unjs/consola unjs/hookable h3js/rou3 pmndrs/zustand
pmndrs/jotai pmndrs/valtio immerjs/immer colinhacks/zod remeda/remeda fabian-hiller/valibot date-fns/date-fns
honojs/hono shikijs/shiki vuejs/core vuejs/pinia vuejs/router vueuse/vueuse privatenumber/tsx egoist/tsup
mswjs/msw bombshell-dev/clack floating-ui/floating-ui eslint-stylistic/eslint-stylistic sveltejs/svelte
antfu-collective/ni unocss/unocss vitest-dev/vitest
apollographql/apollo-client react-hook-form/react-hook-form gvergnaud/ts-pattern immutable-js/immutable-js
remix-run/react-router vercel/swr typestack/class-validator kulshekhar/ts-jest webpack/webpack-cli
dotansimha/graphql-yoga MichalLytek/type-graphql ardatan/graphql-tools mobxjs/mobx moment/luxon
auth0/auth0-spa-js typegoose/typegoose styled-components/styled-components swagger-api/swagger-ui iamkun/dayjs
supabase/supabase-js angular-eslint/angular-eslint
""".split()
EXT = {"python": ".py", "go": ".go", "rust": ".rs", "ts": (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")}

# Per-repository settings the default build can't guess: a version tag for projects that read it from git, test
# modules for suites whose cases are data files (the changed "tests" are inputs, not test modules), and test extras.
REPO_DEFAULTS = {
    "sympy/sympy": {"tag": "sympy-1.15.0.dev0", "install": ["hypothesis"]},
    "psf/black": {"data_targets": ["tests/test_format.py"]},
    "pylint-dev/pylint": {"data_targets": ["tests/test_functional.py"]},
    "executablebooks/markdown-it-py": {"data_targets": ["tests/test_port/test_fixtures.py"]},
    "tobymao/sqlglot": {"install": ["duckdb", "pandas"]},
    "networkx/networkx": {"install": ["numpy", "pandas"]},
    "Delgan/loguru": {"install": ["freezegun", "colorama"]},
}


def apply_defaults(task, test_paths):
    """Fill in REPO_DEFAULTS; data_targets apply when no changed test file is itself a test module."""
    d = REPO_DEFAULTS.get(task["repo"], {})
    for k in ("tag", "install"):
        if k in d:
            task[k] = d[k]
    if d.get("data_targets") and not any(Path(p).name.startswith("test") for p in test_paths):
        task["targets"] = d["data_targets"]
    return task


BUGWORDS = re.compile(r"\b(fix|fixes|fixed|bug|error|crash|incorrect|wrong|regression|fail|fails|failing|broken|"
                      r"unexpected|exception|traceback|raises|should|doesn't|does not|not working|issue)\b", re.I)
QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    defaultBranchRef { name }
    pullRequests(states: MERGED, first: 50, after: $cursor, orderBy: {field: UPDATED_AT, direction: DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number title mergedAt baseRefName labels(first: 10) { nodes { name } }
        commits { totalCount }
        mergeCommit { oid message parents { totalCount } }
        files(first: 60) { totalCount nodes { path additions deletions changeType } }
        closingIssuesReferences(first: 3) { nodes { number title body labels(first: 10) { nodes { name } } } }
      }
    }
  }
}"""


def gql(owner, name, cursor):
    args = ["gh", "api", "graphql", "-f", f"query={QUERY}", "-F", f"owner={owner}", "-F", f"name={name}"]
    if cursor:
        args += ["-F", f"cursor={cursor}"]
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[-300:])
    return json.loads(p.stdout)["data"]["repository"]


HOME = re.compile(r"/(?:Users|home)/[^/\s`'\"]+/")


def clean(body: str) -> str:
    body = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    body = HOME.sub("/home/USER/", body)   # reporters' home directories: not needed, and personal
    return body[:6000]


def candidate(pr, default_branch, since, max_lines, lang="python"):
    if not pr["mergedAt"] or pr["mergedAt"][:10] < since or pr["baseRefName"] != default_branch:
        return None, "old or not on the default branch"
    mc = pr["mergeCommit"]
    if not mc:
        return None, "no merge commit"
    # The fix must be one commit whose first parent is the code before the PR: a squash, a true merge or a
    # single-commit PR. A rebase merge of several commits would leave earlier PR commits in the template.
    squash = f"(#{pr['number']})" in mc["message"]
    if not (pr["commits"]["totalCount"] == 1 or mc["parents"]["totalCount"] == 2 or squash):
        return None, "rebase merge"
    issues = [i for i in pr["closingIssuesReferences"]["nodes"] if len((i["body"] or "").strip()) >= 120]
    if not issues:
        return None, "no closed issue with a report"
    files = pr["files"]["nodes"]
    if pr["files"]["totalCount"] > len(files):
        return None, "too many files"
    ext = EXT[lang]
    tests = [f for f in files if is_test_path(f["path"], lang) and f["path"].endswith(ext)]
    src = [f for f in files if not is_test_path(f["path"], lang) and f["path"].endswith(ext)
           and not f["path"].startswith(("vendor/", "dist/")) and not f["path"].endswith(".d.ts")]
    if not tests or not 1 <= len(src) <= 4:
        return None, "no tests or wrong number of source files"
    if sum(f["additions"] + f["deletions"] for f in src) > max_lines:
        return None, "fix too large"
    if any(f["changeType"] == "ADDED" for f in src):
        return None, "fix adds a module (the tests would import a file the report can't name)"
    labels = {l["name"].lower() for i in issues for l in i["labels"]["nodes"]} | \
             {l["name"].lower() for l in pr["labels"]["nodes"]}
    text = " ".join(i["title"] for i in issues) + " " + pr["title"]
    if not (any("bug" in l or "regression" in l for l in labels) or BUGWORDS.search(text)):
        return None, "not a bug fix"
    if any(k in l for l in labels for k in ("feature", "enhancement", "documentation")) and \
            not any("bug" in l for l in labels):
        return None, "feature"
    prompt = "\n\n".join(f"{i['title']}\n\n{clean(i['body'])}" for i in issues)
    return {"pr": pr["number"], "merged": pr["mergedAt"][:10], "fix": mc["oid"], "prompt": prompt,
            "issues": [i["number"] for i in issues], **({"lang": lang} if lang != "python" else {"auto_deps": True}),
            "src_lines": sum(f["additions"] + f["deletions"] for f in src),
            "test_paths": [f["path"] for f in tests]}, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True, help="earliest merge date, YYYY-MM-DD")
    ap.add_argument("--out", required=True)
    ap.add_argument("--repos", help="file with one owner/name per line (default: the built-in list)")
    ap.add_argument("--lang", choices=sorted(EXT), default="python")
    ap.add_argument("--per-repo", type=int, default=4, help="most tasks kept per repository (newest first)")
    ap.add_argument("--max-lines", type=int, default=150, help="most changed lines outside tests")
    ap.add_argument("--exclude", nargs="*", default=["bench/bugfix/tasks.json", "bench/bugfix/tasks-hard.json"],
                    help="task lists whose PRs are skipped")
    a = ap.parse_args()
    builtin = {"go": REPOS_GO, "rust": REPOS_RUST, "ts": REPOS_TS}.get(a.lang, REPOS)
    repos = Path(a.repos).read_text().split() if a.repos else list(dict.fromkeys(builtin))
    seen = {(t["repo"], t["pr"]) for f in a.exclude if Path(f).exists() for t in json.loads(Path(f).read_text())}
    out = []
    for repo in repos:
        owner, name = repo.split("/")
        kept, why, cursor = [], {}, None
        try:
            for _ in range(4):   # up to 200 recently updated PRs per repository
                r = gql(owner, name, cursor)
                default = r["defaultBranchRef"]["name"]
                page = r["pullRequests"]
                for pr in page["nodes"]:
                    if (repo, pr["number"]) in seen:
                        continue
                    c, reason = candidate(pr, default, a.since, a.max_lines, a.lang)
                    why[reason] = why.get(reason, 0) + 1
                    if c:
                        kept.append(c)
                if not page["pageInfo"]["hasNextPage"]:
                    break
                cursor = page["pageInfo"]["endCursor"]
        except Exception as e:  # one bad repository shouldn't stop the others
            print(f"{repo:40} ERROR {e}", file=sys.stderr, flush=True)
            continue
        kept.sort(key=lambda c: c["merged"], reverse=True)
        for c in kept[:a.per_repo]:
            t = {"id": f"{name.lower()}-{c['pr']}", "repo": repo, **c}
            out.append(apply_defaults(t, t.pop("test_paths")))
        print(f"{repo:40} kept {min(len(kept), a.per_repo)} of {len(kept)}  {why}", file=sys.stderr, flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(out)} tasks -> {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
