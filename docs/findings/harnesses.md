# Does the agent harness matter? Cline vs Claude Code vs pi vs OpenCode

**Answer as of 2026-12-05: yes, 2–5× on the same model and task.** On Splash, **pi** is fastest; OpenCode and Cline
found the most issues. On real bugs, pi with the [sprint](../../sprint/README.md) config beat every stock CLI. Prompt reuse on the server matters more than the harness: without it, every harness ran
2.5–5.7× slower ([strata-prompt-cache](strata-prompt-cache.md)).

## On Splash and oMLX (2026-11-24)

Inkling-2-Mini, thinking off, same 3-turn session. Each cell: total time · commit checks passed of 9 · issues found
of 8.

| Engine (wall-clock decode) | Cline | OpenCode | Claude Code | pi |
|---|---|---|---|---|
| **Splash** (116 tok/s) | 75–94 s · 9/9 · 6 | 139 s · 9/9 · **6** | 139 s · 9/9 · 4 | **49 s** · 9/9 · 4 |
| oMLX, MTP (55 tok/s) | 370 s · 9/9 · 6 | 268 s · 8/9 · 5 | 168 s · 9/9 · 4 | 86 s · 9/9 · 4 |

- **pi is fastest on both engines.** It has the smallest system prompt and sends the least over a session (53K prompt
  tokens; OpenCode: 223–323K).
- **Splash is faster than oMLX in every harness** (1.2–4×).
- **OpenCode was fastest on Strata (66 s, below) but not here.** It sends the largest prompts; with fast decode and
  working prompt reuse, pi's smaller prompts win.

## On real bugs (hard set, 2026-12-03 to 12-05)

Same server, sandbox and thinking budget; one attempt at a time.

| Model | pi + sprint config | Stock CLI |
|---|---|---|
| Qwen4-35B-A3B | 9/11 at 10.3–12.3 min per solved bug | Qwen Code 0.29.4: 5/11 at 29.1 min, 8 attempts at the limit |
| Flint 1.1 | 7/11 at 21.2 min | OpenCode 5/11 at 32.6 min; Claude Code 5/11 at 30.4 min |

Qwen Code sends a 12K-token system prompt and 75% of its output is thinking; two attempts that had the fix kept
checking until the limit. Its adapter was removed (commit `a1e38ba`).

## How other harnesses are built (source read, 2026-12-06)

Read from source, not run: OpenCode 2.4.5 (`anomalyco/opencode`), goose (`aaif-goose/goose`, HEAD of 4 Dec),
oh-my-pi (a fork of pi).

| | OpenCode | goose | oh-my-pi | pi + sprint (ours) |
|---|---|---|---|---|
| Base prompt | ~150 words, plus a prompt per model family | ~1.2 KB, plus each extension's notes | names no language | pi's, plus `fast.md` (names pytest) |
| Shell time limit | 2 min, then the command moves to the background | 300 s | 300 s | 120 s, then killed |
| Long output | head and tail kept, full text saved to a file | last 50 lines, full text saved to a file | rules per program, file above 50 KB | head and tail kept |
| Failed edit | retries the match ignoring whitespace and quote style | returns the nearest match with line numbers | — | error only |
| Repeated calls | none in v2 (v1 asked after 3) | detector exists, off | interrupts after 5 | none |
| Context | summary when 15% of the window is left | summary at 80% | drops superseded reads | none |
| Project awareness | folder, git, platform; formatter by file type | time and folder; hint files loaded per folder | check, lint and test commands from the project manifest; LSP after writes | opt-in `snapshot` |
| Knows "done" | optional judge model | shell checks by exit code (recipes) | — | prompt rule |

- **None of them names a language in its prompt.** Language knowledge sits in data tables keyed by file type or
  marker file (formatters, LSP servers, test commands). Ours is the only one with a test runner in the prompt.
- **Their guards target failures Qwen4 rarely makes.** In three IQ3_S runs (2,857 tool calls): 5 of 306 edits
  failed, no malformed call, no identical call twice in a row, 3 shell timeouts, 5 repeated reads. The smaller
  IQ3_XXS build did loop once in 43 attempts: one shell command 1,440 times, until the 15-minute limit. A
  repeat guard would have cut that attempt short; for IQ3_S it would never have fired.
- **Most of their savings are prompt tokens**, which cost little here (the prefix cache serves 97–99%). The model's
  own steps are what cost, and only two of their mechanisms cut steps: an environment summary up front, and
  taking the check command from the project instead of leaving the model to choose.

## Searching our own harness (2026-12-06 to 12-07)

Three ideas became opt-in policies in the pi extension: the two step-cutting mechanisms above, and one from our own
time split (28% of main-set time comes after the last source edit). Each ran once on the main set against two
baseline runs of the current best (Qwen4 GSQ-RCO IQ3_S, pi 1.6.0); the one that won was then run on the hard set,
which the search had not seen, and a second time on both sets (pi 1.8.0).

| Main set (21 bugs) | Solved | Minutes | Requests | Bugs faster / slower than both baselines | Fired |
|---|---|---|---|---|---|
| Baseline, two runs | 19, 20 | 44.3, 57.2 | 725, 698 | | |
| `snapshot`: project summary before the first prompt | 18 | 51.7 | 718 | 3 / 8 | 21 sessions |
| `suite`: block pytest runs that name no file | 20 | 49.0 | 814 | 4 / 8 | 21 blocks |
| `passnote`: a note after a passing test run that follows a source edit | 19 | 37.1 | 644 | 9 / 6 | 19 notes |
| `passnote`, second run | 19 | 48.1 | 718 | 6 / 8 | 19 notes |
| Baseline on pi 1.8.0, for reference | 21 | 51.1 | 738 | | |

| Hard set (11 bugs, held out) | Solved | Minutes | Requests | Bugs faster / slower than both baselines |
|---|---|---|---|---|
| Baseline, two runs | 10, 10 | 99.7, 88.6 | 1017, 946 | |
| `passnote` | 9 | 78.2 | 788 | 6 / 1 |
| `passnote`, second run | 9 | 71.7 | 763 | 7 / 2 |

- **`snapshot`: no.** The first `ls` it saves costs seconds; the agent explored as before and solved one fewer.
- **`suite`: no.** Every block cost a turn, and the agent then chose test files by hand: requests rose 12–17%.
- **`passnote`: faster on the hard set, about one solve lower, stays opt-in.** Two runs per set:
  - *Time.* Hard set 78.2 and 71.7 min against 99.7 and 88.6, with 17–25% fewer requests; on the 8 bugs every
    run solved, 45.9 and 48.2 min against 63.6 and 57.9. Main set 37.1 and 48.1 min against 44.3, 57.2 and 51.1:
    the second run is inside the baseline range.
  - *Solves.* 19, 19 and 9, 9 against 19, 20, 21 and 10, 10: 56 of 64 against 80 of 85. Chance alone gives a gap
    that size about one time in four, but every `passnote` run is at or below the lowest baseline of its set.
  - *What the note does.* Without it, the time after the first clean test pass that follows a source edit is 36%
    of main-set time (median 16 s) and 26% of hard-set time (median 126 s). With it, 2% and 13%: the agent
    replies within 30 s in 52 of 56 attempts. Per main-set run that is 14–21 min down to 1. The note cannot
    act before that pass, and that earlier part took 30–37 min in the baselines and 36 and 47 min in the
    `passnote` runs: spread between runs, which hid the gain in the second main-set run.
  - *Where a solve goes.* On the hard set the baseline edits source again after that first pass in 12 of 19
    attempts and solves all 19; with the note the agent stops, and 2 of the 8 misses came seconds after a note
    on a bug every baseline solved (sympy-31181, sqlglot-9364). In the second, the agent had run its own
    reproduction and misread the output as correct.
  - *A stricter note was not built.* Sending it only after the agent's own reproduction would change little:
    47 of 56 notes already followed one, including both of those misses.
- Decode speed moved between runs (142–159 tok/s on the main set; the Mac was shared), so requests are the
  steadier measure. During three bugs of the hard-set `passnote` run other work loaded the Mac (146 tok/s
  against 154–155); that can only have slowed it.
- All of this is Python graded by pytest; the note matches pytest's summary line only.

## On Strata (2026-11-23)

Inkling-2-Mini SQ-15, 128K context. Driver: `bench/agents/harness_bench.py`. Raw metrics:
[results/agents/harness](../../results/agents/harness/).

| Harness | Version | API it uses | How the driver runs it |
|---|---|---|---|
| Claude Code | 2.1.330 | Anthropic `/v1/messages` | `claude -p --output-format stream-json`, `--session-id` then `--resume` |
| pi | 1.6.0 | OpenAI chat completions | `pi --mode json`, then `--continue` |
| OpenCode | 1.19.6 | OpenAI chat completions | `opencode run --format json --auto --dir WS`, then `--session ID` |
| Cline | 3.0.75 | OpenAI chat completions | ACP (`cline --acp`), one session (`bench/agents/cline_bench.py`) |

Each turn is one headless call that continues the session, with tools auto-approved and an isolated HOME and config.

### With prompt reuse working (Strata 0.2.19 server + #6627 checkpoint engine)

| Harness | Total time per run | Turns 1–2 (9 checks) | Issues found (of 8) | Tool calls | Review length | Prompt from cache |
|---|---|---|---|---|---|---|
| **OpenCode** | **65.9 / 66.2 s** | 8/9, 8/9 | 4, 5 | 10, 10 | ~1.8K chars | 90% |
| pi | 108.5 / 88.1 s | 9/9, 9/9 | 4, 5 | 14, 13 | ~4.5K chars | 87–88% |
| Cline | 105.3 / 112.6 / 119.0 s | 9/9, 9/9, 8/9 | 4, 6, 4 | 11, 12, 11 | ~5K chars | 85–88% |
| Claude Code | 142.2 / 325.6 s | 9/9, 9/9 | 5, **6** | 15, 53 | 4.3K / 11.3K chars | 91–97% |

### On stock Strata 0.2.20 (no reuse when tools are sent)

| Harness | Total time | Slowdown | Cached tokens |
|---|---|---|---|
| OpenCode | 374.3 s | 5.7× | 0 (18 of 20 requests re-read everything) |
| Claude Code | 406.4 s | 2.9× | 0 (14 of 14) |
| Cline | 330.3 / 341.0 s | 3.0× | 0 |
| pi | 268.2 s | 2.5× | 0 (18 of 18) |

Quality was the same on both servers; only time changed.

### Findings on Strata

- **The 0.2.20 cache bug affects every harness**, including Claude Code over `/v1/messages`. All of them send tools,
  and the server's forced empty thinking block breaks the cached prefix. It is a server bug
  ([details](strata-prompt-cache.md#4-strata-0220)).
- **OpenCode was fastest because it does the least:** fewest tool calls, shortest review (~⅓ the length of the
  others), the most consistent time (66 s twice), and as many issues as pi. It missed the permission-only changes in
  turn 1 both times.
- **pi balanced speed and coverage:** smallest system prompt (~1.7K tokens; OpenCode ~8K, Claude Code ~13.5K), 9/9 in
  both runs, 88–108 s.
- **Claude Code was the most thorough and the least predictable.** Prompt caching pays for its large system prompt
  once. In run 2 it read 43 files for the review (265 s for that turn) and found 6 of 8 issues. Against a local
  server it logs an unrecognized model and assumes a 1M context window.
- **Cline fell between pi and Claude Code** on time and coverage.
- Every harness committed without asking under auto-approve.

## Gotcha: OpenCode trusts `$PWD`

OpenCode takes its project folder from the `PWD` environment variable, not the process working directory. Started
by a script inside another repo, it edited and committed in that repo instead of the sandbox. The driver passes
`--dir`, sets `PWD` for every harness and runs from a neutral folder. Do the same when scripting any agent CLI.

Configs for each harness: [guides/agents.md](../guides/agents.md).
