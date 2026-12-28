# Does the agent harness matter? Cline vs Claude Code vs pi vs OpenCode

**Answer as of 2026-12-20: yes, 2–5× in time on the same model and task.** On Splash, **pi** is fastest. On real
bugs no harness changed how many get fixed. Prompt reuse on the server matters more than the harness: without it
every harness ran 2.5–5.7× slower.

## On Splash and oMLX

Inkling-2-Mini, thinking off, the same 3-turn session ([methodology](../methodology.md#agent-benchmarks)). Each
cell: total time · issues found of 8.

| Engine (wall-clock decode) | Cline | OpenCode | Claude Code | pi |
|---|---|---|---|---|
| **Splash** (116 tok/s) | 75–94 s · 6 | 139 s · 6 | 139 s · 4 | **49 s** · 4 |
| oMLX, MTP (55 tok/s) | 370 s · 6 | 268 s · 5 | 168 s · 4 | 86 s · 4 |

pi has the smallest system prompt and sends the least over a session (53K prompt tokens; OpenCode 223–323K).

## On real bugs

Hard set, one attempt at a time, same server and sandbox:

| Model | pi + [sprint](../../sprint/README.md) config | Stock CLI |
|---|---|---|
| Qwen4-35B-A3B | 9/11 at 10.3–12.3 min per solved bug | Qwen Code 0.29.4: 5/11 at 29.1 min |
| Flint 1.1 | 7/11 at 21.2 min | OpenCode 5/11 at 32.6 min; Claude Code 5/11 at 30.4 min |

Quick set of the [fresh set](../../bench/bugfix/README.md#fresh-set-mined) (20 tasks, four attempts at once,
Qwen4 IQ3_XXS; one run varies by ±2 solves):

| Harness | Solved | Attempt-min per run |
|---|---|---|
| pi 1.10.0, earlier sprint config | 9 + 9 | 137 |
| Claude Code 2.1.339 with the same prompt | 12 | 156 |
| DeepSeek Harness 0.3.0-alpha.1, stopped at 17 tasks | 9 of 17 (pi: 9 of the same 17) | — |
| pi 1.10.0, **fast setup** | 10 + 7 | **54** |
| oh-my-pi 19.8.6 with the same prompt and low effort; the 13 fair tasks, then the 29 held-out ones | 8 (fast setup 6–9); held-out 23 (23–24) | 73 (26–43); held-out 139 (56–69) |

No harness moved the solve count. Settings move time: stating the goal and the limits once in the prompt cut a
third of the attempt time, low reasoning effort another third
([sprint](../../sprint/README.md#what-was-tried)).

## How other harnesses are built

Read from source on 2026-12-06: OpenCode 2.4.5, goose, oh-my-pi (a fork of pi; run since, above).

| | OpenCode | goose | oh-my-pi | pi + sprint |
|---|---|---|---|---|
| Shell time limit | 2 min, then the command moves to the background | 300 s | 300 s | 120 s, then killed |
| Long output | head and tail kept, full text saved to a file | last 50 lines, full text saved | rules per program | head and tail kept |
| Failed edit | retries ignoring whitespace and quote style | returns the nearest match | — | error only |
| Repeated calls | none | detector exists, off | interrupts after 5 | none |
| Context | summary when 15% of the window is left | summary at 80% | drops superseded reads | none |
| Project awareness | folder, git, platform; formatter by file type | hint files per folder | check, lint and test commands from the manifest | opt-in |

- **Their guards target failures Qwen4 rarely makes**: in 2,857 tool calls, 5 of 306 edits failed to match, no
  malformed call, no identical call twice in a row.
- **Most of their savings are prompt tokens**, which cost little with a prefix cache that serves 97–99%. The
  model's own steps are what cost.

## Policies tried in our own extension

Qwen4 GSQ-RCO IQ3_S, main set (21 bugs), against two baseline runs (19 and 20 solved in 44 and 57 min):

| Policy | Solved | Minutes | Verdict |
|---|---|---|---|
| `snapshot`: project summary before the first prompt | 18 | 52 | no: the agent explores as before |
| `suite`: block pytest runs that name no file | 20 | 49 | no: every block costs a turn, requests +12–17% |
| `passnote`: a note to reply once tests pass after a source edit | 19, 19 | 37, 48 | opt-in: 17–25% fewer requests on the hard set, about one solve lower |

`passnote` ends attempts whose own tests pass, and many of those fixes are wrong: on the fresh set 11 of the 16
attempts that got the note were not solved.

## On Strata

Inkling-2-Mini SQ-15, 128K context, the same 3-turn session. With prompt reuse working (0.2.19 server with a
checkpoint engine) against stock 0.2.20, which re-read the whole conversation whenever tools were sent:

| Harness | With reuse | Without | Slowdown | Issues found (of 8) |
|---|---|---|---|---|
| OpenCode 1.19.6 | 66 s | 374 s | 5.7× | 4–5 |
| pi 1.6.0 | 88–109 s | 268 s | 2.5× | 4–5 |
| Cline 3.0.75 | 105–119 s | 330–341 s | 3.0× | 4–6 |
| Claude Code 2.1.330 | 142–326 s | 406 s | 2.9× | 5–6 |

- **A server that loses the prompt cache costs more than any harness choice.** Quality was the same on both
  servers; only time changed. Strata 0.2.23 reuses the prompt on tool turns.
- **OpenCode was fastest here because it does the least**: fewest tool calls, a review a third as long.
- **Claude Code was the most thorough and the least predictable**: one run read 43 files for the review.
- **Every harness committed without asking** under auto-approve.

## Gotcha: OpenCode trusts `$PWD`

OpenCode takes its project folder from the `PWD` environment variable, not the working directory. Started by a
script inside another repo, it edited and committed in that repo. Pass `--dir`, set `PWD` and run from a neutral
folder when scripting any agent CLI.

Configs for each harness: [connect-agents](../guides/connect-agents.md).
Raw data: [results/agents/harness](../../results/agents/harness/).
