# sprint: a speed layer for local coding agents

Goal: less wall time per **solved** task for a coding agent running on a local model, with the same or a better
solve rate. Measured on this repo's bug-fix suite ([bench/bugfix](../bench/bugfix/README.md)): real upstream bugs,
graded by upstream's hidden tests. Tokens per second only count when they move that number.

Target setup: one user, one Mac (M5 Pro, 48 GB, 307 GB/s), KAT-Ornith-HERO-35B-A3B on [Splash](https://github.com/incoai/splash)
with its DFlash2 drafter, the [pi](https://github.com/earendil-works/pi) coding agent.

## Why not a faster engine

Decode on Apple Silicon is bound by memory bandwidth: each token reads the active weights. KAT-Ornith at Q4 reads
about 1.8 GB per token, so 307 GB/s allows about 170 tok/s without speculation. Splash already does 210–235 with its
drafter and copies repeated context spans (prompt lookup, since 1.7.0). A new engine would at best match it. The
time goes elsewhere.

## Where an agent's time goes

From the Splash server logs of the bug-fix runs (4 attempts at once) and the sprint proxy:

| Run | Decode | Prompt (TTFT) | Tools and harness | Output per attempt | Requests per attempt |
|---|---|---|---|---|---|
| KAT-Ornith, hard set | 88% | 6% | 6% | 49.5K tokens | 77 |
| KAT-Ornith, main set (run 2) | 78% | 5% | 17% | 11.4K | 25 |
| Inkling-Fast Q8, hard set | 92% | 7% | 1% | 26.0K | 46 |

- **Decode is 78–92% of the time.** The prompt costs little: the prefix cache serves 97–99% of it (TTFT median
  0.2–0.3 s at a 40–50K prompt).
- **Thinking is most of the output**: 79% of the characters in a traced session, tool-call arguments 18%, text 3%.
- **With 4 attempts at once each gets ~70 tok/s**; one attempt alone gets ~130–210. A single user runs one.
- **One attempt alone, tools can dominate**: in a traced session two `find / -name …` searches of the whole disk
  took 88 s and 105 s, 192 s of a 324 s attempt.

So the levers, in order: write fewer tokens (thinking, steps), decode them faster, keep the context short (decode
slows as the context grows: KAT-Ornith 235 tok/s empty, 160 at 100K), and keep tools from stalling.

## Parts

- [`proxy.py`](proxy.py): OpenAI-compatible pass-through between the harness and the engine. Logs every request
  (thinking, text and tool-call output, time to first byte, the gap before the next request) and applies request
  policies ([`policies.py`](policies.py)). Standard library only.
- [`pi-extension/sprint.ts`](pi-extension/sprint.ts): harness-side policies in pi: a time cap on shell commands,
  no whole-disk searches, no network, and tool output cut to head and tail.
- [`report.py`](report.py): where a run's time went, from the proxy log.
- [`run_bugfix.sh`](run_bugfix.sh): Splash + proxy + the bug-fix suite through pi, one command.
- [`prompts/fast.md`](prompts/fast.md): the system-prompt addition (reproduce first, narrow reads and tests, stop
  when the fix is verified).
- [`ab.sh`](ab.sh) and [`compare.py`](compare.py): a paired A/B run. Both arms run at the same time on one server, so
  both see the same machine load, then a task-by-task comparison. [`queue.sh`](queue.sh) is the experiment queue.
- [`sim_suffix.py`](sim_suffix.py): offline estimate of how much output a drafter could copy from the prompt, or from
  every earlier answer, from the proxy's private text capture.

## Rules

- A policy may change only the newest message, or edit earlier ones as a pure function of their content, so the
  engine's prefix cache keeps matching.
- Each policy is measured alone against the baseline on the same tasks before it is combined with others: wall time
  per solved task, solve rate, output tokens.

## Results so far (2026-12-01)

The sprint config: the pi extension, the system-prompt addition [`prompts/fast.md`](prompts/fast.md) and the
proxy's adaptive thinking budget (`--policy adaptive:8192/1024`). Measured one attempt at a time (a single user),
alternating with the extension alone, task by task, KAT-Ornith-HERO on Splash 1.7.4:

| Set | Extension alone | Sprint config | Time on tasks both solved |
|---|---|---|---|
| Main (21) | 15 solved, 5.5 min per solved task | 17 solved, **4.5 min** | x0.71 |
| Hard (11) | 6 solved, 19.3 min | 8 solved, **12.7 min** | x0.79 |

Each change alone, two arms side by side on one server (4 attempts at once):

| Change | Effect | Verdict |
|---|---|---|
| Extension (time cap, no disk-wide search, no network, trim) | 17 vs 15 solved; stops hangs and fetches of upstream code | keep (safety) |
| Thinking capped at 4K per request | output -3%; only 1% of requests reach 4K | no effect |
| Prompt addition | output -22%, requests -10%, peak context 27K vs 47K | keep |
| Adaptive thinking budget | thinking -17% per request | keep |
| Suffix-tree drafter (offline estimate) | copyable output 41% -> 45% beyond prompt lookup | not worth an engine fork |
| Caveling-2-Mini instead of KAT-Ornith (Inkling-2-Mini trained to think less), sprint config, one at a time | main 18/21 at 4.6 min per solved task (KAT 17/21, 4.5); hard 6/11 at 20.2 min (KAT 8/11, 12.7); x1.4 time on tasks both solved: ~101 vs ~179 tok/s, and no less thinking on hard tasks | no-go |
| Observation masking in the proxy (`mask:48000/8/16000`: past ~48K tokens, old tool output, thinking and long tool-call arguments become one-line notes), hard set, one at a time | 4/11 vs 8/11 solved, 28.2 vs 14.8 min per solved task; prompts half the size (peak 52K vs 113K), decode 195 vs 169 tok/s, no harness compactions, but 172 vs 106 requests and 94K vs 61K output tokens per attempt: the agent redoes work it can no longer see | no-go |
| Flint 1.1 instead of KAT-Ornith (RecursiveSI, 40B MoE, ~2.5B active, UD-Q4_K_XL, Flint-DFlash2 draft), sprint config, hard set, one at a time | unsandboxed 8/11, but 2 solves copied from upstream copies it found on disk: 6/11 clean at 25.7 min per solved task; sandboxed with the `clock` policy 7/11 at 21.2 min (KAT 8/11, 12.7); ~110 vs ~188 tok/s, 3.7 vs 6.1 tokens per draft cycle; it keeps verifying after the fix and rarely stops | no-go |
| `clock` extension policy (time notes at 6, 9 and 12 of 15 min: stop once the fix works), Flint 1.1, sandboxed | attempts that end on their own 6/11 vs 2/11, solved 7 vs 6 clean; most stop only after the 12-min note, so total time -4% | opt-in |
| Stock OpenCode and stock Claude Code (over `/v1/messages`) instead of pi + sprint config, Flint 1.1, sandboxed | both 5/11, 32.6 and 30.4 min per solved task (pi + sprint config + clock: 7/11, 21.2); same engine speed and cache hit under all three; 9-10 of 11 attempts run to the cap | pi + sprint config |
| Splash 1.7.5 instead of 1.7.4 (release notes: MoE decode kernel up to 13% less GPU time), KAT-Ornith, sprint config, sandboxed, hard set | 173.8 vs 178.3 tok/s, 5.6 vs 5.9 tokens per draft cycle, same cache hit; 7/11 at 14.3 min per solved task vs 9/11 at 11.7 (one run each; three runs of this config read 8, 9, 7) | no engine gain; keep 1.7.5 |
| Harness preflight that finds the code before the agent starts (checked on 22 hard-set transcripts, not built) | the agent names a file of the real fix within 2-13 tool calls, a median of 4 s into the attempt; 51% of attempt time is one-off Python probes (68 per attempt), 39% is before the first source edit | no-go: nothing to save |
| Qwen4-35B-A3B instead of KAT-Ornith (Qwen, 35B MoE with 3B active, UD-Q4_K_M, RadixArk DFlash2 draft, Splash 1.7.6), sprint config, sandboxed, hard set, one at a time | 9/11 at 10.3 min per solved task (KAT 9/11 at 11.7 and 7/11 at 14.3); engine slower, 135 vs ~176 tok/s and 4.5 vs 5.8 tokens per draft cycle, but 82 vs 137 requests and 47K vs 75K output tokens per attempt; x0.83 time on the 9 tasks both solved | go: new best (two runs: 9/11 both, 10.3 and 12.3 min) |
| Qwen4 UD-Q4_K_M on the main set (21 bugs), same setup | 19/21 at 2.7 min per solved task, 52.2 min total, no attempt at the cap (KAT-Ornith 17/21 at 4.5, Caveling 18/21 at 4.6); 36 tool calls per attempt (68 and 38); 130.7 tok/s | go: best on the main set too (second run: 20/21 at 2.6 min; 39/42 over both) |
| Clock policy on Qwen4 UD-Q4_K_M, same setup | 9/11 at 10.6 min per solved task, 95.3 min total (no clock: 10.3 and 12.3 min); 2 attempts at the cap (2 and 5); 141.5 tok/s, 1126 requests | no clear gain or loss on Q4_K_M (one run); helped on IQ4_XS (12.1 against 15.8 min) |
| Qwen4 UD-IQ4_XS instead of UD-Q4_K_M, plus the clock policy, same setup | 8/11 at 12.1 min per solved task, 96.7 min total; engine 165.6 vs ~135 tok/s (5.57 vs ~4.6 tokens per draft cycle), 4.27 vs ~5.2 s per request, but 1252 requests against 904 and 1091; the model's own time is 83-92% of wall time, so step count decides | no-go: keep UD-Q4_K_M (IQ4_XS without the clock: 8/11 at 15.8 min, 1408 requests, 179 tok/s; two IQ4_XS runs solve 8, two Q4_K_M runs solve 9, and IQ4_XS takes more steps) |
| Other Mac engines for Qwen4, replay of one captured agent request at 2K-81K prompt tokens | llama.cpp master (7a7142b): 55-77 tok/s, 62-89 with native MTP (`--spec-draft-n-max 2`; 4 is slower), prefill 0.9-2.1K tok/s; Splash 1.7.6: 99-289 tok/s, prefill 2.2-5.3K; oMLX 0.8.5 with the MLX oQ4e-mtp build and Lightning MTP: 66-91 tok/s, 94 on a fresh code prompt, prefill 2.3-3.7K; Strata 0.2.25 on Mac does not load Qwen4 | keep Splash |

Frontier bar, same 11 hard tasks, same prompt and cap, Claude Code with web and network denied (datacenter hardware, so not an engine comparison): Haiku, Sonnet and Opus each solve 10/11, at 4.5, **2.4** and 4.5 min per solved task (KAT-Ornith, sprint config: 8/11 at 12.7). All of them fail networkx-8938, as every local run does.

Lessons:

- **Sandbox every attempt.** Flint 1.1 searched the whole disk and the package caches for a fixed upstream
  copy and copied from what it found. Since 2026-12-03 `run_bugfix.sh` runs each attempt under `sandbox-exec`
  (`BENCH_SANDBOX=1`): only its own folder and the runtimes it needs are readable, only localhost is reachable.
  Earlier runs were checked: no other model read an upstream copy. KAT-Ornith rerun under the sandbox: 9/11 at
  11.7 min per solved task (8/11 at 12.7 before), so its result holds.
- **One run at a time is the honest test.** Side by side, the arms share Splash's decode lanes: an arm that writes
  less frees time for the other, which hid the prompt's 22% token cut completely.
- **A loaded Mac slows a 4-lane server badly.** With other apps holding memory, Splash's memory governor made
  requests wait ~4 min per attempt before their first token. One attempt alone streams at ~178 tok/s with a first
  token in 0.2 s; the same config took about half the time per solved task.
- **Output is many short steps, not long thoughts**: ~40-100 requests per attempt at a median ~250 tokens. Capping
  thinking hard does little; fewer steps and less thinking on routine steps do more.
- **Context the agent can't see gets re-fetched.** Masking halved the prompt and sped up decode, yet the agent made
  60% more requests and solved half as many hard tasks. A shorter prompt is not a cheaper session.
- **Attempt-to-attempt spread is large** (the same task x0.4 to x4.5), so 21 paired tasks resolve only big effects.

Details and the full log: [PLAN.md](PLAN.md).
