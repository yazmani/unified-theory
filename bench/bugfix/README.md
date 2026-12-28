# Bug-fix suite: real upstream bugs, hidden upstream tests

Can an agent fix a real bug from its report? The agent gets the code as it was before the fix and a bug report
(never the cause or the fix). It is graded with the regression tests upstream added with the fix, which it never
sees. Results: [models](../../docs/findings/models.md#real-bugs-the-bug-fix-suite).

## Task sets

| File | Tasks | What |
|---|---|---|
| [`tasks.json`](tasks.json) | 21 | main set: hand-picked bugs fixed in October–November 2026 in 10 pure-Python libraries, hand-written prompts |
| [`tasks-hard.json`](tasks-hard.json) | 11 | hard set: changes across several files, or rules the agent has to work out |
| [`tasks-fresh.json`](tasks-fresh.json) | 93 | fresh set: mined from pull requests merged 2026-10-21 to 2026-12-11 in 33 repositories |
| [`tasks-rebench.json`](tasks-rebench.json) | 35 | public tasks from SWE-rebench, 27 repositories |
| [`tasks-go.json`](tasks-go.json) | 37 | Go set: mined like the fresh set from 15 Go libraries, merged 2026-10-23 to 2026-12-15 |
| [`tasks-go-fair.json`](tasks-go-fair.json) | 21 | the Go set without its 16 unfair tasks ([`unfair-go.json`](unfair-go.json)) |
| [`tasks-rust.json`](tasks-rust.json) | 29 | Rust set: mined the same way from 15 Rust crates and tools, merged 2026-10-15 to 2026-12-15 |
| [`tasks-rust-fair.json`](tasks-rust-fair.json) | 16 | the Rust set without its 13 unfair tasks ([`unfair-rust.json`](unfair-rust.json)) |
| [`tasks-ts.json`](tasks-ts.json) | 62 | TypeScript set: mined the same way from 20 TypeScript libraries tested with vitest or jest, merged 2026-10-17 to 2026-12-16 |
| [`tasks-ts-fair.json`](tasks-ts-fair.json) | 37 | the TypeScript set without its 25 unfair tasks ([`unfair-ts.json`](unfair-ts.json)) |

The fixes are recent, so few models can have seen them: check the cutoff. The main and hard sets are near their ceiling for the best local models (60 of 63 and 20 of 22), which is
why the fresh set exists.

### Fresh set (mined)

[`mine.py`](mine.py) takes merged pull requests that close an issue and change a test module and 1–4 library
files (at most 150 changed lines). The prompt is the issue text as reported, with home directories replaced by
`/home/USER/`. `build.py` keeps a task only if its hidden tests fail before the fix and pass after it: 93 of 150
candidates.

| File | Tasks | Use |
|---|---|---|
| [`tasks-fresh-core.json`](tasks-fresh-core.json) | 81 | comparing models: the 93 minus the 12 a screening run solved in under a minute |
| [`tasks-fresh-dev.json`](tasks-fresh-dev.json) | 20 | the quick set, for trying ideas: the core tasks on which four runs disagreed |
| [`tasks-fresh-dev-fair.json`](tasks-fresh-dev-fair.json) | 13 | the quick set without its seven unfair tasks: use it for new runs |
| [`tasks-fresh-rest.json`](tasks-fresh-rest.json) | 61 | the other core tasks, held out: no setting is picked on them |
| [`tasks-fresh-fair.json`](tasks-fresh-fair.json) | 29 | the held-out tasks that can be solved from their prompt |

- **Core:** runs before 2026-12-12 never showed nox-1223 to the agent: count them out of 80.
- **Quick set:** every task is close to a coin flip for local models, so one run varies by about ±2 solves. Rank
  setups on it, confirm winners on the held-out tasks. The fast setup solves 6–9 of the 13; in Claude Code,
  Sonnet 5.6 solves all 13 and Haiku 5.5 11 (one run each). Runs before 2026-12-28 list 19 or 20 tasks.
- **Held out:** steady where the quick set is not. Four setups of one model each solved 23 of the 61. Read 21–25 as the same model and 27 or more as a gain. On the 29 fair ones
  local builds solve 21–25: near the ceiling, so it does not rank strong models.
- **Fair:** 32 of the 61, and seven quick-set tasks, need more than their issue gives: an exact message, a new name,
  a behaviour it leaves out, or the opposite of what it asks ([`unfair.json`](unfair.json),
  [`unfair-quick.json`](unfair-quick.json)). A task is dropped for what its tests need, never for who solved it.

**Limit of a mined set.** `build.py` checks that upstream's fix passes the hidden tests, not that the issue says
enough to pass them. Read so far: the quick set and the 41 held-out tasks local models often miss.

### Go, Rust and TypeScript sets (mined)

`mine.py --lang go|rust|ts`. Go copies hold their module caches, Rust crates sit read-only beside the template so
each copy reuses its build, and TypeScript templates hold `node_modules`. All run offline, graded per test; Go and
Rust test files that build with the hidden ones are reset first. Fewer mined tasks are fair: of those the baseline
missed, 16 of 23 Go, 13 of 15 Rust and 25 of 37 TypeScript need more than their issue gives.

| Set | Fast setup solved (95% interval) | Of the fair | Attempt-min | Result |
|---|---|---|---|---|
| Go | 14 of 37 (24–54%) | 14 of 21 | 93 | [bugfix.json](../../results/sprint/gsqxxs-swift-go-stack2/bugfix.json) |
| Rust | 14 of 29 (31–66%) | 14 of 16 | 98 | [bugfix.json](../../results/sprint/gsqxxs-swift-rust-stack2/bugfix.json) |
| TypeScript | 25 of 62 (29–53%) | 25 of 37 | 168 | [bugfix.json](../../results/sprint/gsqxxs-swift-ts62-stack2/bugfix.json) |

### SWE-rebench set (public tasks)

35 tasks from the `2026_03` split of the
[SWE-rebench leaderboard set](https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard) (Nebius, CC-BY-4.0;
issues created 2026-03-02 to 2026-05-12), converted by [`rebench.py`](rebench.py). SWE-rebench grades in x86
Docker images; here the tasks are built natively, for the same sandbox.

Of the split's 110 tasks, 60 fit this suite (Python, pytest, a plain issue text, a fix of 1–4 files and at most
150 lines, no system packages). 35 of those build natively with exactly SWE-rebench's own fail-to-pass list. The
other 25: 15 run no fail-to-pass test natively, 8 do not build, 2 give a different list.

- **A score here is not a leaderboard score**: the tasks are the same; the agent, the time limit and the
  selection (the 35 easiest to build) are not.
- **The issues can be inside a model's training data**: check its cutoff.
- **Five tasks need more than their issue gives**: a class name (sqlglot-7479), an error message (hats-648), a
  behaviour the issue never mentions (eodag-2176) or a choice it leaves open (pygraphistry-1277,
  schemathesis-4087). Only the 14 the baseline missed were read.
- **Baseline**: the [fast setup](../../sprint/README.md) solved 21 of 35 (95% interval 44–74%) in 131 attempt-min,
  with no attempt at the time limit
  ([result](../../results/sprint/gsqxxs-swift-rebench-stack2/bugfix.json)).

SWE-rebench gives patches; `rebench.py convert` turns them into the task file's commits in the local clones. Run it once before building:

```sh
python3 -I bench/bugfix/rebench.py convert --split 2026_03 --cache .local/bugfix --out .local/bugfix/rebench/candidates.json
python3 -I bench/bugfix/build.py --cache .local/bugfix --tasks bench/bugfix/tasks-rebench.json
```

## Grading

As in SWE-bench: with the hidden tests in place, a task is **resolved** when every *fail-to-pass* test passes
(tests the template fails and the upstream fix passes) and no *pass-to-pass* test breaks. Tests that fail at
random ([`flaky.json`](flaky.json)) do not count. `build.py` computes both lists in the grading sandbox (no internet) and rejects a task with no fail-to-pass test. Sprint runs grade
there too: the hidden tests run the agent's code. Hand-written prompts give exact expected outputs where
the hidden tests check exact strings.

## Run

```sh
python3 -I bench/bugfix/build.py --cache .local/bugfix [--tasks bench/bugfix/tasks-hard.json]   # needs uv, git (go, cargo)
python3 -I bench/bugfix/run.py --label my-model --harness pi --bin PATH/TO/pi \
  --base-url http://127.0.0.1:8000 --model local --runs 3 [--jobs 4] [--tasks bench/bugfix/tasks-hard.json]
```

- One attempt per task per run, single turn, 15 min limit, fresh workspace each time; `run.py` resumes.
- `--jobs N` runs N attempts at once against the same server. Each attempt then decodes more slowly, so compare
  models only at the same `--jobs`.
- Results: `results/bugfix/LABEL.json` with the pass rate, its 95% interval (Wilson), and per-attempt time, tool
  calls and tokens. Transcripts stay in `--private-out`.
- Each attempt leaves a folder under `--private-out` (default `$TMPDIR/agent-sandbox/bugfix`): the transcript,
  `agent.patch`, `grade.json` and a copy of the project. `--clear-ws` deletes each copy once it is graded;
  [`clear.py`](clear.py) (`make clear-attempts`) does it afterwards.
- [`tooltime.py`](tooltime.py) `LABEL`: where the attempts' time went.
- [`../../sprint/run_bugfix.sh`](../../sprint/run_bugfix.sh) starts the server and runs the suite in one command;
  [`../../sprint/frontier.sh`](../../sprint/frontier.sh) runs the same tasks through Claude Code on a cloud model.

## Limits

- Python, Go, Rust and TypeScript (vitest or jest) only, one harness per run (pi by default).
- Three runs of 21 tasks give a margin of about ±12 points on the pass rate.
- Grading waits up to 10 minutes for a task's tests (`PYTEST_TIMEOUT` in [`common.py`](common.py)); the slowest valid
  run takes under 5.
- Some hard-set prompts name an internal API because the hidden tests call it, and one task has a shortcut the
  tests cannot catch (networkx-8938 passes with a brute-force search).
