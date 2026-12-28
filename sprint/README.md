# sprint: a speed layer for local coding agents

Goal: less wall time per **solved** task for a coding agent on a local model, at the same or a better solve rate.
Measured on the bug-fix suite ([bench/bugfix](../bench/bugfix/README.md)): real upstream bugs, graded by
upstream's hidden tests, on one Mac (M5 Pro, 48 GB).

## The fast setup

| Part | Choice |
|---|---|
| Model | the Swift fine-tune of Qwen4-35B-A3B, GSQ-RCO IQ3_XXS build |
| Engine | [Splash](https://github.com/incoai/splash) 1.9.0 with the RadixArk DFlash2 drafter, four attempts at once |
| Agent | [pi](https://github.com/earendil-works/pi) 1.10.0 with the sprint extension, each attempt in a sandbox |
| Prompt | [`prompts/goal.md`](prompts/goal.md) |
| Thinking | proxy policy `effort:low` |

[`run_bugfix.sh`](run_bugfix.sh) runs exactly this when given no setting:

```bash
PI_BIN=path/to/pi TASKS=bench/bugfix/tasks-fresh-dev-fair.json bash sprint/run_bugfix.sh my-label
```

On the [fresh set](../bench/bugfix/README.md#fresh-set-mined) (pull requests merged after the models' cutoff):

| Setup | Quick set (20 tasks, two runs) | Attempt-min | 61 held-out tasks (one run) | Attempt-min |
|---|---|---|---|---|
| Base IQ3_XXS build, `fast.md`, adaptive thinking budget | 9 + 9 | 274 | 23 | 293 |
| **Fast setup** | 10 + 7 | **108** | 23 | **125** |

- **The same solves in 2.3 to 2.5 times less attempt time.** The settings were picked on the quick set and
  confirmed on the held-out tasks.
- **The layer buys time, not fixes.** Every build and setup tried lands at 23–25 of the 61.
- **Part of that ceiling is the task set**: 32 of the 61 cannot be solved from their prompt. On the other 29 the
  fast setup solves 23 in 56 attempt-min, base 23 in 133: near the ceiling.
- **On public tasks**: 21 of the 35 [SWE-rebench tasks](../bench/bugfix/README.md#swe-rebench-set-public-tasks)
  in 131 attempt-min, with no attempt at the time limit (one run).

## Where an agent's time goes

- **The model's own generation is 78–92% of wall time.** The prefix cache serves 97–99% of the prompt.
- **Steps decide more than tok/s.** Qwen4 decodes at ~135 tok/s against ~176 for KAT-Ornith and still wins, with
  about 60% of the requests.
- **Output is many short steps**: 40–100 requests per attempt at a median ~250 tokens, most of it thinking.
- **Tools are cheap**: pytest 7.7% of wall time, Python probes 3.5%.
- **Four attempts at once is still the pick**: on Splash 1.9.0 combined decode keeps rising (307 tok/s at four,
  422 at eight, 563 at sixteen) but each request slows (107, 61, 42 tok/s). Eight at once solved 4 of the
  13 quick-set tasks against 7, in the same 21 minutes, with twice the attempt-minutes and two timeouts
  ([run](../results/sprint/gsqxxs-swift-fresh-devfair-jobs8/bugfix.json)).

## Parts

- [`run_bugfix.sh`](run_bugfix.sh): Splash + proxy + the bug-fix suite through pi, one command.
- [`pi-extension/sprint.ts`](pi-extension/sprint.ts): one file for any pi setup, see
  [Using the extension](#using-the-extension). Tests need no pi and no model: `make test-ext`.
- [`proxy.py`](proxy.py), [`policies.py`](policies.py): OpenAI-compatible pass-through that logs every request and
  applies request policies (`budget:N`, `adaptive:HIGH/LOW`, `effort:LEVEL`, `mask`). Standard library only.
- [`prompts/goal.md`](prompts/goal.md): the goal, the time limit and the sandbox's rules, stated once.
  [`prompts/fast.md`](prompts/fast.md): the earlier prompt (reproduce first, narrow reads and tests).
- [`report.py`](report.py), [`compare.py`](compare.py), [`ab.sh`](ab.sh): time breakdown of a run, comparison of
  two runs, paired A/B runs against one server.
- [`dash.py`](dash.py): a local page that follows a run while it runs, or opens a finished one: solves, stream
  speed, output tokens and swap as lines by minute, next to up to three earlier runs, and every task's result.
  `python3 -I sprint/dash.py LABEL --vs EARLIER-LABEL`, then open `http://127.0.0.1:8200`.
- [`frontier.sh`](frontier.sh), [`frontier_audit.py`](frontier_audit.py): the same tasks through Claude Code on a
  cloud model, and a check for tool calls that reach outside the attempt's folder.

A policy may only change the newest message, so the prefix cache keeps matching.

## Using the extension

[`pi-extension/sprint.ts`](pi-extension/sprint.ts) is one TypeScript file with no dependencies, not tied to a
model, a language or a machine. Written for POSIX shells (macOS, Linux, WSL).

```bash
pi -e path/to/sprint.ts                                    # one session
cp sprint/pi-extension/sprint.ts ~/.pi/agent/extensions/   # every session
SPRINT_POLICIES=timeout,noscan,trim,slowtest,clock SPRINT_CLOCK_MIN=20 pi -e path/to/sprint.ts
```

| Policy | Default | What it does | Setting |
|---|---|---|---|
| `timeout` | on | caps every shell command; pi sets no limit of its own | `SPRINT_BASH_TIMEOUT` (120 s) |
| `noscan` | on | blocks file searches over the whole disk, a home folder or a parent of the project | `SPRINT_SCAN=outside`: block every search outside the project |
| `trim` | on | keeps the head and tail of a long shell output | `SPRINT_TRIM_BYTES` (12000) |
| `noweb` | off | blocks network commands (localhost and `file://` pass) | |
| `denied` | off | after a failure on a path the system refuses, one line saying where scratch files can go | `SPRINT_DENIED_MAX` (3) |
| `slowtest` | off | no test runs in the background, no long `sleep` waits, a hint after a timed-out command | `SPRINT_SLEEP_MAX` (20 s) |
| `clock` | off | time notes at 40%, 60% and 80% of the task's time | `SPRINT_CLOCK_MIN` (15) |
| `passnote` | off | once tests pass after a source edit, a line asking the agent to reply | `SPRINT_PASSNOTE_MAX` (2) |
| `snapshot`, `suite`, `review` | off | measured here without a gain | see the file's header |

- **Everyday use:** the defaults. **A task with a time limit:** add `slowtest` and `clock`. **No network, or a
  sandbox:** add `noweb` and `denied`.
- `SPRINT_POLICIES=all` turns everything on, an empty value everything off. `SPRINT_LOG=file` records one JSON
  line per action (counts only).
- The bench scripts set `timeout,noscan,noweb,trim,slowtest,denied` and `SPRINT_SCAN=outside`.

## What was tried

Quick set of 20 fresh tasks in two runs unless noted; "held-out" is the 61 tasks. Every run:
`python3 tools/summarize.py sprint`.

| Change | Result | Verdict |
|---|---|---|
| `goal.md` in place of `fast.md` | 9 + 10; attempt time −34% | in the default |
| `effort:low` in place of the adaptive thinking budget | 8 + 8; attempt time −33%, output tokens −35% | in the default |
| Swift fine-tune in place of the base model | core set 32 of 81 against 33, in 297 attempt-min against 451 | in the default |
| All of it with `slowtest` and `denied` | 10 + 7 in 108 attempt-min; held-out 23 in 125 against 293 | **the default** |
| `effort:none`; temperature 0.2 in place of the published sampling (one run, 14 tasks) | 9 + 5, 19 attempts at the time limit; 4 solved against 6, three attempts repeating one call about 200 times | no: both make the model repeat calls |
| Other builds: Swift with more bits (Q4_K_M, Q4_K_XL), fewer (GSQ-RCO IQ2_S) or another 3-bit method (QUASAR-QAT); the base model as oQh 3-bit on MLX | no gain in solves beyond a run's noise, in 47–83% more attempt time: 40–84% more output tokens | no: GSQ-RCO IQ3_XXS stays |
| Other fine-tunes and adapters: omp-v3, ThinkingCap, a coding LoRA | no more solves; slower, or looping on one tool call | no |
| A drafter fine-tuned on agent output | 12% more tokens accepted a cycle, the same decode speed (110 tok/s against 109); the 41 held-out tasks 23 in 99 attempt-min against 24 in 84 | no |
| pi's code mode, where the model writes a script that calls the tools (`PI_TOOLS=+codemode`, one run) | next to the normal tools, never called in 200 tool calls; as the only tool 7 of 20 in 85 attempt-min against 8 in 49: five scripts in six wrap a single tool call | no |
| Splash options off by default for Qwen4: 4-bit KV cache (`--kv-format nvfp4`), 8-bit activations (`--activations auto`), engine-chosen weight formats (`--weights auto`) | decode within 3% of the defaults | no: keep the defaults |
| `passnote`; `review` (a self-check turn before stopping) | 7 of 20; 9 of 20 against 13 without | no |
| Best of two attempts, picked by tests or by a model judge | by tests no better than the first attempt; the judge gained on one pair of four | no, at twice the compute |
| Claude Code or DeepSeek Harness in place of pi | 12 of 20; 9 of 17 against 9 | keep pi |
| uzu engine in place of Splash | as fast per stream, but one request at a time: 97 min a run against ~40 | keep Splash |
| Splash 1.9.0 in place of 1.8.2 (one run each) | prompt reading 37–48% faster (1.7K against 1.2K tok/s), first token 0.1 s against 0.2; quick set 8 of 19 in 50 attempt-min against 10 in 61; held-out 41 23 in 74 against 24 in 84 (1.8.1) | in the default |
| A shorter attempt limit (replayed on recorded runs) | 8 min instead of 15 saves 1–10% of attempt time | no |

**Earlier sets, to 2026-12-07** (21-task main set and 11-task hard set, one attempt at a time). Kept: the
extension's time cap, search and trim rules; pi over stock CLIs (5 of 11 against 7–9); Splash over five other
engines; Qwen4 over KAT-Ornith. Dropped: observation masking (4 of 11 against 8: the agent redoes work it cannot
see), a 30-minute limit, `snapshot`, `suite`, and quants that decode faster but take more steps. Tables:
[models](../docs/findings/models.md#qwen4-35b-a3b-builds), [harnesses](../docs/findings/harnesses.md).

## Lessons

- **Sandbox every attempt.** One model found fixed upstream copies on disk and copied from them. Each attempt now
  runs under `sandbox-exec` (`BENCH_SANDBOX=1`): only its own folder is readable or writable, only localhost
  reachable. Grading runs the hidden tests in a sandbox too.
- **Read the tasks, not only the scores.** Half of the held-out tasks could not be solved from their prompt.
- **Pick on one set, confirm on another.** The quick set swings by ±2 solves a run; two leads of 4 solves did not
  hold on the held-out tasks.
- **Write the stop rule before the run.** A run that had clearly lost by minute 20 once ran for 98.
- **Less thinking is faster until it is none.** `effort:low` cut a third of the time at equal solves;
  `effort:none` made the model repeat one call hundreds of times.
- **A shorter prompt is not a cheaper session**: masked context gets fetched again.
- **Spread is large**: the same task takes ×0.4 to ×4.5 between attempts, so small sets resolve only big effects.
