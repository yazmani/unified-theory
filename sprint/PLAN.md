# sprint plan

Metric: wall time per solved task on the bug-fix suite, solve rate not lower. Dev loop: main set (21 tasks), one run,
4 attempts at once (~50 min); confirm on the hard set and with one attempt at a time (the single-user case).

## Baseline

- [x] Proxy with per-request log; report of where time goes.
- [x] `base-main`: KAT-Ornith, no policies, main set, jobs 4: 17/21, median attempt 10.2 min, 11.5 min of attempt
  time per solved task. Slower than the earlier runs (median 7.4 min) because of the machine, not the proxy: other
  apps held the memory and Splash's memory governor made new requests wait (claim wait 2,283 s, waiting on other
  lanes' decode 2,988 s, about 4 minutes per attempt; the earlier run: 117 s in all). So comparisons are now **paired**:
  `ab.sh` runs both arms at the same time on one server, 2 attempts each.

## Bets, cheapest first

1. **Tool hygiene** (pi extension): command time cap, no whole-disk search, no network, output trimmed to
   head + tail. Expect: no 100 s stalls; shorter context. Risk: trimming hides a needed line.
2. **Thinking budget**: 8K now. Try 4K and 2K flat, then adaptive per request in the proxy (full budget for the
   first request and after a failed test; small after a file read or listing). Splash takes `thinking_token_budget`
   per request and `--thinking-end-text` to close thinking.
3. **Fewer steps**: a system-prompt addition that asks for batched reads and parallel tool calls, a repro-first
   recipe, and stopping once the fix is verified. Failed attempts take far more steps than solved ones.
4. **Decode speed on repeated text**: log output text (privately), then simulate offline what a suffix-tree drafter
   (SuffixDecoding: 2.5× on SWE-bench agents in vLLM) would accept on top of Splash's prompt lookup. Build into a
   Splash fork only if the simulation shows a gain.
5. **Context length**: decode slows as the context grows. Keep history append-only (cache), but measure whether
   trimming tool output (bet 1) and fewer steps (bet 3) keep the context under ~40K.
6. **Parallel attempts**: Splash serves 4 lanes at 1.7× the single-lane total. Race 2 attempts and stop the slower
   when the first passes its own reproduction test. Only if bets 1–3 leave decode time as the bulk.
7. **A drafter trained on the agent's own output** (self-distillation of the DFlash2 drafter on KAT-Ornith traces):
   largest possible decode gain, largest effort.

## Log

- 2026-12-01: `base-main` findings. 7 of 21 attempts ran the full 15 minutes, 2 of them already solved (the agent kept
  going after the fix passed). networkx-8993: the model's edit made the code loop forever and its `pytest` call hung
  for the last 705 s of the attempt (pi sets no command timeout). Output 18.4K tokens per attempt, 35 requests,
  thinking 73% of output characters, tool-call arguments 25%.
- 2026-12-01: two estimates from past KAT-Ornith attempts (63 main, 22 hard). A shorter time cap does not help: solved
  attempts cluster near the 15-minute end (at a 12.5-minute cap the hard set keeps 5 of 11 solves). Racing 2 attempts
  and keeping the first to finish lifts the solve rate (0.84 to 0.90) but saves time only if a second lane costs
  under 25% speed (Splash's own step table: about 25-30%), so it is a quality bet, not a speed bet.
- 2026-12-01: drafting simulation on the smoke capture (4 sessions, 39K output tokens, rough tokens): prompt lookup
  could copy 34% of the output (tool-call arguments 57%, thinking 24%); adding every earlier answer as a source
  (SuffixDecoding) adds 6 points, and the smoke pairs share tasks, so that is an upper bound. Rerun on a full arm.
- 2026-12-01 **hygiene** (A none, B extension; 21 tasks each, run side by side): B 17/21, A 15/21; attempt time per
  solved task 10.1 vs 11.6 min (-13%). B's extra solves: networkx-8993 (A hung on its looping edit again for the
  last minutes) and tomlkit-716. On the 15 tasks both solved, B took longer (total x1.11, median x1.61): per-attempt
  spread (x0.4 to x4.5 on the same task) swamps it. B blocked 7 network calls and 4 whole-disk searches; no command
  reached the 120 s cap and no output reached the 12 KB trim. **Go** on safety (no hangs, no fetching upstream
  fixes), speed not shown. From here every arm carries the extension.
- 2026-12-01 noise: the log ratio of B/A time on one task has a spread near 0.8, so 21 paired tasks resolve only
  effects above ~35%. Decisions per bet therefore rest on the mechanism metric (output tokens per request, requests per
  attempt), with solve rate as the guard (not more than 2 of 21 lower); the final combination gets several runs.
- 2026-12-01 **drafting, full arms** (21 sessions, ~350K output tokens each): prompt lookup could copy 41% of the
  output, every earlier answer as an extra source 45% (tool-call arguments 63 -> 70%, thinking 31 -> 34%): +7% tokens
  per step for lookup alone, less on top of DFlash2, which already accepts ~5 tokens per step. **No-go** for a Splash
  fork with a suffix-tree drafter (bet 4).
- 2026-12-01 thinking caps, upper bound from the hygiene arms (~800-900 requests each): output above a per-request cap
  of 4K is 2-4% of all output, above 2K 9-12%, above 1K 23-26%. Output is spread over ~40 requests of median ~210
  tokens, not a few long thoughts, so a flat 4K cap cannot matter; the budget4k pair is expected null. The levers left
  are requests per attempt (bet 3) and short thinking on routine steps (adaptive, 1K after a plain tool result).
- 2026-12-01 **budget4k** (both arms with the extension; B caps thinking at 4K per request): null, as expected. Output
  per request 453 vs 467 tokens (-3%), 8 requests per arm reached 4K; tasks both solved took x0.98 the time; solved
  17 vs 16 (B alone solved markdown-it-py-446 and sqlglot-9330, A alone sympy-31181). Harmless, not a lever.
- 2026-12-01 **prompt** (B adds `prompts/fast.md` to the system prompt): on the 16 tasks both solved B wrote 22% fewer
  output tokens, used 10% fewer requests (37 vs 41 per attempt) and its peak context was 27K vs 47K (median); solved
  16 vs 17 (A alone: sqlglot-9330, which only A of budget4k-b and this A ever solved). But wall time was equal (x1.00).
- 2026-12-01 why fewer tokens did not show as time: the side-by-side design couples the arms. Splash's log for the
  prompt pair: requests waited 4,082 s on memory claims and 6,481 s on other lanes' decode before their first token,
  ~4.7 min per attempt in all; the proxy's "first byte" hid this because Splash sends a keep-alive chunk at 2 s (the
  proxy now logs `ttft_s`, the first generated token). When B writes less, A's requests wait less too. On this
  loaded machine the shared queue sets the pace, so a side-by-side pair shows token savings only halfway, if at all.
  Fix: `SEQ=1` runs one attempt at a time, alternating the arms task by task (the single-user case).
  Prompt: **go to the sequential check**.
- 2026-12-01 **adaptive** (B: thinking up to 8K at the task start and after a failure, 1K after a plain tool result):
  thinking per request -17% (916 vs 1,109 characters), output per request -9%, but 10% more requests (44 vs 40); tasks
  both solved: output x0.93, time x0.98; solved 17 vs 15. Mild plus, no solve cost. 780 of 921 requests were "plain"
  and averaged ~250 thinking tokens, so the 1K cap bites only on the tail. Candidate for the combination.
- 2026-12-01 **seq-combo**, one attempt at a time (the single-user case), A = extension, B = extension + fast prompt +
  adaptive budget: B solved 17/21 vs 15/21; attempt time per solved task **4.5 vs 5.5 min (-18%)**; tasks both solved
  took x0.71 the time (median x0.74) with x0.76 the output tokens. Alone, a lane streams at ~178 tok/s and the first
  token comes in 0.22 s (median), against 10-11 min per solved task when 4 attempts share the server on this machine.
  Thinking fell to 61% of the output (69% in A). **Go**: this is the sprint config so far. Next: the hard set.
- 2026-12-01 **seq-hard**, the same pair on the 11 hard tasks: B solved 8/11 vs 6/11 (B alone: black-5610,
  sqlglot-9293); attempt time per solved task **12.7 vs 19.3 min (-34%)**; tasks both solved x0.79 the time, x0.80
  the output. The earlier hard run (no sprint parts, 4 attempts at once) took 27.9 min per solved task at 11/22.
  Confirmed on both sets.

## Open

- More runs of the sprint config against plain pi (no extension), one attempt at a time, for a tighter number.
- Which part of the prompt does the work (repro first, narrow tests, stop when done)?
- Context: hard attempts reach a 112K-token peak; decode slows with context. Observation masking of old tool output
  (a pure function of each message, so the prefix cache holds) is the next lever to try.
- 2026-12-01: queue started: paired A/B runs hygiene, budget4k, prompt, adaptive (`queue.sh`).

- 2026-11-30: profile from existing logs: decode 78–92% of attempt time; thinking 79% of output characters;
  one attempt lost 192 of 324 s to two `find /` searches.
- 2026-12-01: Caveling-2-Mini (Inkling-2-Mini post-trained to think ~43% less, vendor claim; agentic SWE not measured
  by the vendor). Q4_K_M GGUF (18.4 GB, sha256 checked) loads on Splash 1.7.4 with the Inkling DFlash2 drafter: tool
  calls parse, 4.6-5.8 tokens per draft cycle, ~94-117 tok/s on a tiny prompt. Run `cave-main` started: main set, one
  attempt at a time, same sprint config as `seq-combo-b` (extension + fast.md + adaptive:8192/1024). Bar: KAT-Ornith
  17/21 at 4.5 min per solved task. Hard set only if it matches.
  Aborted after 2 tasks (22:48): the disk filled up (0.3 GB free) from build output of other projects on the
  machine. Partial results deleted. Rerun when there is at least ~15 GB free.
- 2026-12-02: disk back to 200 GB free; `cave-main` restarted from scratch.
- 2026-12-02 `cave-main` done (02:36-04:01): Caveling 18/21 at 4.6 min per solved task vs KAT-Ornith (`seq-combo-b`)
  17/21 at 4.5. Same 16 both solved: Caveling x1.43 time (median x1.46). It writes fewer tokens (13.3K per attempt,
  median 120 per request) but streams at ~101 tok/s vs ~179 and first token 0.51 s vs 0.23 s: Inkling's looped middle
  layers (6-17 run three times) cost about twice the layer passes per token. Thinking 72% of output chars (KAT 61%).
  Caveling-only solves: tomlkit-716, sympy-31181; KAT-only: sqlglot-9330. Matches the bar, so `cave-hard` started
  (04:02). Bar: KAT 8/11 at 12.7 min per solved task.
- 2026-12-02 `cave-hard` done (04:02-06:08): Caveling 6/11 at 20.2 min per solved task vs KAT-Ornith (`seq-hard-b`)
  8/11 at 12.7. Same 6 both solved: x1.40 time. KAT-only: sqlglot-9293, black-5610; Caveling-only: none. Output 37.5K
  tokens per attempt (KAT ~34K), thinking 77% of chars, ~87 tok/s. Verdict: no-go; KAT-Ornith stays.
- 2026-12-02 screened from links, none run: RightNow-Mini (Inkling + vLLM + DFlash2 on one NVIDIA GPU; its "deep mode"
  is up to 32 attempts with a majority-vote patch: more solves, N times the compute), Inkling-2-Mini-EXL3-Liberated
  (2.67 bpw, refusals removed, TensorFold runtime), Ora Inkling GGUF 2.4/2.6 bpw (7.8/8.4 GB), BasinKV (sparse KV
  offload to host RAM for CUDA engines; 1.08x on Inkling). All Inkling-family or CUDA-only; Inkling lost the hard set
  twice. TensorFold (Zig, Metal) registers Qwen3.6-35B-A3B but only from MLX weights; no MLX KAT-Ornith exists yet.
- 2026-12-02 screened: sybil-solutions/inference-optimisation-skill (an agent skill for tuning an engine's raw tok/s:
  ceilings first, interleaved controls, medians, long-context needle gate). Same method as here. Its levers need an
  open engine (graph capture, draft-vocab pruning, kernel tuning on vLLM/SGLang/ExLlama); the ones that apply to
  Splash are already in it: verify depth is picked per cycle from measured costs (`auto`), prefix cache is on.
- 2026-12-02 observation masking (`policies.Mask`, `mask:TRIGGER/KEEP`). Profile first, from KAT-Ornith logs: decode
  195 tok/s under 16K context, 179 at 32-48K, 166 at 64-96K, 149 at 112-128K; prefill ~3,000 tok/s on a short
  prompt, ~1,200 at 80K+. pi renders earlier turns' thinking back into the prompt: on hard sessions thinking is
  30-45% of the history and tool output 20-55%. About half the hard attempts hit pi's own compaction near 114K (a
  ~25 s summary request, then a fresh uncached session). The policy masks, once the prompt passes TRIGGER tokens,
  every tool output but the last KEEP and the thinking before them, at a sticky cut (cache holds until the next
  cut). Replay on the captured `seq-hard-b` sessions: 0 unexpected prefix changes, ~3 cuts per attempt, mean prompt
  54K -> 32K. A cost model (measured decode/prefill curves, same output tokens) gives only -4 to -6% engine time
  for 48000/4..8 and a loss below 32K (cuts cost more re-prefill than they save), plus the avoided compactions.
  So any bigger effect has to come from behaviour. A/B `mask-hard` started: hard set, one attempt at a time, A =
  sprint config, B = + `mask:48000/8`.
  First A/B stopped after 2 tasks (19:32-20:06): in a long session the unmasked part alone (mostly the agent's
  tool-call arguments: whole files written, long edits) passed TRIGGER, so the policy cut on every request (21
  cuts in one attempt, time to first token 1.4 -> 3.3 min). Fixed: the next cut waits until the prompt has grown
  GROW (16K) tokens past what the last cut left, and masked turns also lose tool-call string arguments over 400
  characters. Replay: ~2 cuts per hard attempt, mean prompt 55K -> 29K, cost model -8 to -9% engine time on both
  hard arms. Logs of the stopped run kept in .local/sprint/aborted-mask-hard-v1. Restarted as `mask-hard`
  with `mask:48000/8/16000`.
- 2026-12-02/03 frontier baseline (`sprint/frontier.sh`, harness `claude-sub`: Claude Code on the user's subscription,
  same tasks, prompt and 15-min cap, one attempt at a time, safe mode, web tools and network commands denied).
  Hard set, one run each (21:55-00:00):

  | model | solved | min per solved | total min | 8 tasks all solved |
  |---|---|---|---|---|
  | KAT-Ornith (`seq-hard-b`) | 8/11 | 12.7 | 101 | 56.4 |
  | haiku | 10/11 | 4.5 | 45 | 27.1 |
  | sonnet | 10/11 | 2.4 | 24 | 10.0 |
  | opus | 10/11 | 4.5 | 45 | 23.9 |

  All three fail networkx-8938 the same way (12/13 fail-to-pass), as does every local run. KAT-only losses:
  sympy-31087, sqlglot-9328 (timeouts). Sonnet uses ~half the tool calls of haiku. `sprint/frontier_audit.py`:
  4 haiku attempts flagged, checked by hand, all kept: 3 false positives (the word "locate" in a tool description;
  the audit now skips descriptions) and one `uv pip install` of the repo's own test dependencies in isort-2674 (a `VIRTUAL_ENV=... uv pip install`
  prefix slipped past the deny rule; it installs packages, not the fix). Not a like-for-like engine comparison:
  these run on datacenter hardware. It sets the bar: the gap to sonnet is x5 in time per solved task and 2 tasks.
- 2026-12-03 `mask-hard` done (00:05): A (sprint config) 8/11 at 14.8 min per solved task, B (+ mask) 4/11 at 28.2.
  A-only: black-5610, sqlglot-9286, sqlglot-9364, sympy-31087; B-only: none. On the 4 both solved B took x0.84 the
  time. Mechanism: B's peak prompt 52K vs 113K, decode median 195 vs 169 tok/s, 0 vs 7 harness compactions, 58 cuts;
  but 172 vs 106 requests and 94K vs 61K output tokens per attempt, time to first token 19 vs 16 min and engine
  time 108 vs 107 min in total. The engine-side gain the cost model predicted showed up; the agent spent it, and
  more, redoing work whose output had been masked (the long sessions, exactly where masking acts). One run each, so
  the solve gap is noisy, but every long B session got longer, not shorter. Verdict: no-go. Mask stays in
  policies.py, off by default. A gentler variant (mask only outputs the agent has already acted on, or keep file
  reads) is possible but not worth the next bet: the frontier gap is in steps per task, not context.
