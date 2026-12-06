# sprint: a speed layer for local coding agents

Goal: less wall time per **solved** task for a coding agent on a local model, at the same or a better solve rate.
Measured on the bug-fix suite ([bench/bugfix](../bench/bugfix/README.md)): real upstream bugs, graded by upstream's
hidden tests. One user, one Mac (M5 Pro, 48 GB).

## Current best (2026-12-06)

Qwen4-35B-A3B, ISTA GSQ-RCO IQ3_S build with its Q8_0 lookup table, on [Splash](https://github.com/incoai/splash)
1.7.7 with the RadixArk DFlash2 drafter, the
[pi](https://github.com/earendil-works/pi) agent, and the sprint config: the pi extension, the prompt addition
[`prompts/fast.md`](prompts/fast.md) and the proxy's adaptive thinking budget (`--policy adaptive:8192/1024`).
One attempt at a time, each in a sandbox.

| Model, sprint config | Main set (21) | Min per solved | Hard set (11) | Min per solved |
|---|---|---|---|---|
| **Qwen4-35B-A3B GSQ-RCO IQ3_S** (ISTA) | **19** | 2.3 | **10, 10** | 10.0, 8.9 |
| Qwen4-35B-A3B GSQ-RCO IQ3_XXS (ISTA) | — | — | 9 | 10.6 |
| Qwen4-35B-A3B UD-Q4_K_M (Unsloth) | 19, 20 | 2.7, 2.6 | 9, 9, 9 | 10.3, 12.3, 10.6 |
| KAT-Ornith-HERO-35B-A3B | 17 | 4.5 | 8, 9, 7 | 12.7, 11.7, 14.3 |
| Qwen4-35B-A3B UD-IQ4_XS | — | — | 8, 8 | 12.1, 15.8 |
| Flint 1.1 | — | — | 7 | 21.2 |
| Caveling-2-Mini | 18 | 4.6 | 6 | 20.2 |
| Claude Haiku / Sonnet / Opus (Claude Code, cloud) | — | — | 10 each | 4.5 / 2.4 / 4.5 |

Every local run fails networkx-8938; only the IQ3_S build solves sympy-31087 each time. One run moves by about
one solve.

## Where an agent's time goes

- **The model's own generation is 78–92% of wall time.** The prompt costs little: the prefix cache serves 97–99%
  of it.
- **Steps decide more than tok/s.** Qwen4 decodes at ~135 tok/s against ~176 for KAT-Ornith and still wins, with
  about 60% of the requests. Its faster quant (IQ4_XS, +22–32% tok/s) took more steps and solved fewer.
- **Output is many short steps**: 40–100 requests per attempt at a median ~250 tokens; thinking is ~79% of the
  characters.
- **Tools are cheap for Qwen4**: pytest 7.7% of wall time, Python probes 3.5% (0.52 s each). What costs is the
  thinking before each probe.
- **Tools can stall a single attempt**: two whole-disk `find` calls took 192 s of a 324 s attempt.
- **Decode is bound by memory bandwidth** (~170 tok/s for a 35B-A3B at Q4 without speculation). Splash already
  beats that with its drafter, so a new engine would not help.

## Parts

- [`run_bugfix.sh`](run_bugfix.sh): Splash + proxy + the bug-fix suite through pi, one command.
- [`pi-extension/sprint.ts`](pi-extension/sprint.ts): time cap on shell commands, no whole-disk searches, no
  network, tool output cut to head and tail; `clock` (time notes) is opt-in.
- [`proxy.py`](proxy.py) and [`policies.py`](policies.py): OpenAI-compatible pass-through that logs every request
  and applies request policies. Standard library only.
- [`prompts/fast.md`](prompts/fast.md): reproduce first, narrow reads and tests, stop when the fix is verified.
- [`report.py`](report.py), [`compare.py`](compare.py), [`ab.sh`](ab.sh), [`queue.sh`](queue.sh): time breakdown,
  paired A/B runs, the experiment queue.
- [`frontier_audit.py`](frontier_audit.py): flags tool calls that reach outside the attempt's folder.
- [`sim_suffix.py`](sim_suffix.py): offline estimate of how much output a drafter could copy.

Rules: a policy may only change the newest message (or earlier ones as a pure function of their content), so the
prefix cache keeps matching. Each change is measured alone against the baseline before it is combined.

## What was tried

Hard set unless noted; the baseline is the current best above (Qwen4: 9/11 at 10.3–12.3 min per solved bug).

**Agent config**

| Change | Result | Verdict |
|---|---|---|
| Sprint config against the extension alone (KAT-Ornith) | main 17 vs 15 solved, 4.5 vs 5.5 min; hard 8 vs 6, 12.7 vs 19.3 min | keep |
| Extension (time cap, no disk search, no network, trim) | stops hangs and fetches of upstream code | keep (safety) |
| Prompt addition | output −22%, requests −10%, peak context 27K vs 47K | keep |
| Adaptive thinking budget | thinking −17% per request | keep |
| Thinking capped at 4K per request | only 1% of requests reach 4K | no effect |
| `clock` policy (time notes at 6, 9, 12 of 15 min) | Flint: time −4%; Qwen4 Q4_K_M: no change; Qwen4 IQ4_XS: 12.1 vs 15.8 min | opt-in |
| Observation masking past ~48K tokens | prompts half the size, 4/11 vs 8/11: the agent redoes work it cannot see | no-go |
| 30-minute limit instead of 15 (Qwen4) | 10/11 at 10.8 min; the extra solve finished at the 30-min mark | 15 min stays; the gap to cloud models is speed |

**Models** ([details](../docs/findings/models.md#qwen4-35b-a3b-2026-12-04))

| Change | Result | Verdict |
|---|---|---|
| **Qwen4-35B-A3B** (UD-Q4_K_M) instead of KAT-Ornith | table above | go |
| Qwen4 ISTA GSQ-RCO IQ3_S (3.50 bpw) instead of UD-Q4_K_M, Splash 1.7.7 | hard 10/11 twice at 10.0 and 8.9 min; main 19/21 at 2.3 min; 154–159 tok/s; experts 14.3 vs 19.2 GB | **go: new best** |
| Qwen4 GSQ-RCO IQ3_XXS (3.25 bpw) instead of IQ3_S | 165 vs 154 tok/s, experts 12.9 vs 14.3 GB; 9/11 at 10.6 min (IQ3_S 10, 10 at 10.0, 8.9); one run | good smaller option; IQ3_S stays the default |
| Qwen4 UD-IQ4_XS instead of UD-Q4_K_M | 166–179 vs ~135 tok/s, 1252–1408 requests vs 904–1126; 8/11 twice | no-go |
| Abliterated Qwen4 (SC117 UD-IQ4_XS, UD-Q4_K_M) | 6/11 at 16.4 min; Q4_K_M 3 of 4 in 40.4 min (stock 31.6–38.7), stopped | no-go |
| Looped-Qwen4 adapter, three passes (Splash 1.7.7, sushi 1.9.2) | 1.6–1.7× slower decode; 4 of 4 quick bugs in 29.1 min (stock 16.2–20.8); 1 of 4 on sushi | no-go |
| Swift-Inkling-2-Mini Q8_0 | 5 of 9 in 116 min at 66 tok/s, stopped | no-go |
| Caveling-2-Mini instead of KAT-Ornith | level on the main set, 6/11, ×1.4 time | no-go |
| Flint 1.1 instead of KAT-Ornith | 7/11 at 21.2 min; keeps verifying after the fix | no-go |

**Engines** ([details](../docs/findings/runtimes.md))

| Change | Result | Verdict |
|---|---|---|
| Other engines for Qwen4 (same replayed prompts, tok/s) | Splash 99–289; Strata 0.2.27 69–110; sushi 1.9.2 82–92; oMLX 0.8.5 + MTP 66–91; llama.cpp master 55–89; TensorFold 1.3.10 12–14 | keep Splash |
| Splash 1.7.5 instead of 1.7.4 | 174 vs 178 tok/s, same cache hit | no gain |
| Splash 1.7.7 instead of 1.7.6 (one run) | 8/11 at 13.6 min; first token on tool turns 0.29 s vs 0.36–0.41 | no measurable gain |

**Harnesses**

| Change | Result | Verdict |
|---|---|---|
| Stock Qwen Code CLI 0.29.4 instead of pi + sprint config (Qwen4) | 5/11 at 29.1 min; 8 attempts at the limit | keep pi |
| Stock OpenCode or Claude Code instead of pi + sprint config (Flint 1.1) | 5/11 each at 30–33 min vs 7/11 at 21.2 | keep pi |

**Measured, not built**

| Idea | Measurement | Verdict |
|---|---|---|
| Persistent Python session tool | probes are 3.5% of wall time; at most ~8% saved | no |
| Preflight that finds the code before the agent starts | the agent names the right file a median of 4 s in | no |
| Suffix-tree drafter | copyable output 41% → 45% | not worth an engine fork |

## Lessons

- **Sandbox every attempt.** Flint 1.1 found fixed upstream copies on disk and copied from them. Since 2026-12-03
  each attempt runs under `sandbox-exec` (`BENCH_SANDBOX=1`): only its own folder is readable, only localhost
  reachable. Earlier runs were checked; no other model read an upstream copy.
- **Test one attempt at a time.** Side by side, the arms share decode lanes, which hid the prompt's 22% token cut.
- **A loaded Mac slows a 4-lane server badly**: requests waited ~4 min for a first token under memory pressure.
- **A shorter prompt is not a cheaper session**: masked context gets re-fetched.
- **Spread is large** (the same task ×0.4 to ×4.5 between attempts): small sets resolve only big effects.

Run log: [PLAN.md](PLAN.md).
