# Methodology

How the numbers in this repo were produced, and their limits.

## Machine and conditions

- Apple **M5 Pro (20-core GPU), 48 GB** unified memory, macOS 27.2, on mains power.
- **One model server at a time.** Swap (`sysctl vm.swapusage`) is recorded before and after each run; a run where
  it grew is flagged. A second model loaded next to the first can freeze a 48 GB Mac.
- Not an idle machine: a VM (~15 GB) and development tools were often running. Each finding compares setups
  measured under the same conditions, usually back to back.

## Metrics

| Metric | Source | Note |
|---|---|---|
| Decode tok/s | the engine's counter (`timings.predicted_per_second`) | engines without one are timed by the client and cross-checked with `bench/speed/raw_decode.py` (one non-streamed request) |
| Wall time to a finished answer | client clock | **the main number**: a model that thinks 3× longer at the same tok/s takes 3× longer |
| Cached tokens | `usage.prompt_tokens_details.cached_tokens` | the agent benchmarks also read the server log to count full re-reads |
| Engine stats | `tools/session_stats.py` over the Splash server log | decode, prefill, prefix-cache hits, TTFT and draft acceptance over every request of a run |
| Mini-eval | 10 Python tasks with hidden asserts, pass@1, greedy | catches broken code; does not rank models |
| Security review | `bench/security/security_review_eval.py`: 18 planted flaws and 3 clean snippets, regex-graded | review only; refusals and empty answers counted |
| 100K / 250K context | `bench/context/long_context.py`: prefill, decode at depth, recall of 8 hidden facts | |

Sampling: greedy for speed, mini-eval and long-context runs. Agent runs use what the harness sends on top of the
server's defaults; llama.cpp and DSpine servers were started with the model card's sampling.

## Agent benchmarks

A 3-turn session (explain the changes, commit them, suggest improvements) on a sandbox copy of a private project,
with no git remote and an isolated HOME. The project and its grader stay in the gitignored `.local/` folder; only
generic scores are published:

- **Turns 1–2, 9 checks** on the explanation and the commit (new files included, local config left out,
  conventional message, clean tree).
- **Turn 3, issues found of 8:** real problems in the code, each verified by hand. The grader matches keywords.

To run it on your own project: [bench/README.md](../bench/README.md#agent-benchmarks-on-your-own-project).

## Bug-fix suite

Real upstream bugs, one agent turn each in a fresh copy of the code before the fix, graded as in SWE-bench with
upstream's own regression tests, which the agent never sees ([bench/bugfix](../bench/bugfix/README.md)).

- **Main set (21) and hard set (11):** pass rate with a 95% interval; 15 min per attempt. The same model can
  swing by 3 of 21 between runs.
- **Fresh set:** a 19-task quick set to try ideas and 61 held-out tasks that no setting was picked on. A change
  counts only when the held-out tasks confirm it. Runs report **attempt-minutes** (the sum of every attempt's own
  time) next to wall time, because four attempts share the server.
- **Sandbox:** each attempt runs under `sandbox-exec`: it reads no home files but its own folder, writes nowhere
  else, and reaches only localhost. Grading runs the hidden tests, and with them the agent's code, under the same rules.
- **Grading** runs pytest in its own process group and kills the group afterwards, so worker processes left by a
  timed-out test cannot fill memory.

## Limits

- One machine. Results on other Apple Silicon chips should scale roughly with memory bandwidth; verify first.
- 1–3 agent runs per setup. Differences of 1–2 issues are run-to-run noise; timing differences of 2× or more are
  not.
- The 3-turn task never asks for code to be written, and its review score is keyword-graded.
- The bug-fix time limit with four attempts at once rewards fast decoding as well as skill.
- The fresh set is mined, not curated: 20 of its 61 held-out tasks cannot be solved from their prompt, and the
  solved ones have not been read that way. Scores on it rank setups against each other; they are not a share of "all
  bugs".
- The mini-eval and the security check are too easy to rank strong models.
