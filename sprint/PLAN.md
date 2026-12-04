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
- 2026-12-03 screened: literal-labs/whittle-9b (Qwen3.5-9B converted to ternary weights, int8 activations, 2.1 GB;
  vendor: 97% mean retention over 19 benchmarks, 58.5 tok/s on a base M5 vs 8.0 for bf16). Not run: a dense 9B reads
  ~2.1 GB per token, about what KAT-Ornith's ~3B active parameters at 4 bits read, so no decode win over the MoE
  we already run at ~180 tok/s (vendor's own M5 Pro figure: 94.6 tok/s); a 9B is a weaker agent than KAT-Ornith; it needs the vendor's own engine or a
  llama.cpp fork; non-production licence, gated weights. The conversion (ModelMill) is a partner service, not a released tool, and no larger or MoE model is announced.
  Worth a look again if the method lands on a 30B+ MoE.
- 2026-12-03 where the steps go (tool calls in the captured hard sessions vs Claude Code transcripts): KAT-Ornith
  155-190 tool calls per task, Sonnet 12, Opus 20, Haiku 28. KAT's mix: one-off `python -c` probes 32%, reads 30%,
  searches 15%, tests only 7%. It reads 15-60-line windows (median limit ~40) and rereads the same file up to 15
  times in a session; our own prompt told it to "read only the lines you need". Claude chains commands and reads
  large `sed -n` ranges. Next bet `steps-hard`: prompt `sprint/prompts/steps.md` (read whole regions, chain shell
  commands, one repro file rerun instead of new probes) against `fast.md`, hard set, one at a time, started 00:25.
  Go if requests per attempt drop clearly with no loss in solves.
- 2026-12-03 research sweep (web, two agents; vendor numbers unless noted, not verified on this Mac).
  Models, Oct-Dec 2026: no new small MoE clearly above the Qwen3.6-35B-A3B family. KAT-Ornith-HERO's GGUF metadata
  names its three parents: KAT-Coder-V2.5-Dev, XLearning-SCU/HERO-35B-A3B (RL for fewer turns) and
  ornith-ai/Ornith-1.5-35B-A3B (card: SWE-bench Verified 79, Pro 59.6). So the fewer-turn RL and the strongest
  small MoE on paper are already in it. Candidates: plain Ornith-1.5 (drop-in: same architecture, our DFlash2
  draft should fit; one hard-set run would show whether the merge helped), Raon-1-mini-Preview (KRAFTON, 28.8B/4.3B
  active, mostly linear attention, Verified 70.8 vs 63.2 for Qwen3.6 in one harness; needs KRAFTON's llama.cpp fork,
  no Splash), Muse Glimmer 30B dense (Verified 76; ~8x the bytes per token, only a quality/steps control). Skip:
  Laguna XS 2.1, North-Mini-Code, Mellum2.1, Gemma 4 26B-A4B, Qwen3-Coder-Next 80B, Clover-35B (diffusion, no Metal),
  and everything with 13B+ active.
  Techniques: turn count, not observation size, drives agent cost (arXiv 2610.15093, abstract only), which fits
  the masking result. Our prompt cache is healthy (mask-hard-a: median 99.3% of prompt tokens cached, 3% of
  follow-up requests under 90%, median time to first token 0.34 s). HybridSpec (shorter verify per round on
  GDN+MoE, 1.83x vs 1.37x DFlash on A100) is what Splash's `--verify-rows auto` already does. Next harness bets,
  in order: a turn budget with reminders and extensions on request (arXiv 2510.16786: cost -24 to -68% on
  SWE-bench, small solve loss); goal-guided pruning of tool output at read time (SWE-Pruner, 0.6B skimmer:
  rounds -18 to -26%, success -0.5 pt), which would allow the larger reads steps.md asks for; a batched pre-search
  step (FuseSearch: turns -23%, time -28.5%). Not for us: KV quantization (hurts tool calling), expert offload
  (weights fit), speculative tool execution (tools ~5% of time), typed tools (bash-only did better).
- 2026-12-03 Flint 1.1 (RecursiveSI, released ~Dec 2-3): same pretrained base as Flint (40B MoE, ~2.5B active, 35 of
  49 layers sliding-window 513), new post-training. Vendor: SWE-bench Verified 76.6 (Flint 74.2), Terminal-Bench 2.1
  64.5 (54.9), tool-call errors down to <=0.4% across harnesses including pi (base Flint up to 78% in some),
  solve 91-93% on their 200-task harness test. Base Flint here (2026-11-24): fastest in an agent (139 tok/s on
  Splash, no drafter) but shallow (1-4 of 8 review issues); never run on the bug-fix suite. Why it may win: fewer
  active parameters than KAT-Ornith and mostly local attention, so decode should stay fast at long context, and the
  fixed tool calling may cut steps. Downloading unsloth UD-Q4_K_XL (25 GB) to ~/models/flint11; a DFlash2 draft
  for base Flint exists (incoai/Flint-DFlash2, not downloaded yet; acceptance on 1.1 unknown). Plan: after `steps-hard`, one hard-set run with the
  sprint config, one attempt at a time, against KAT-Ornith's 8/11 at 12.7 min. Its own engine (`rec`, Metal
  megakernel, vendor: 1.4-2.6x llama.cpp) is a later step, only if the model holds up.
- 2026-12-03 `steps-hard` stopped at 02:13 on the user's call, after 5 tasks per arm: 3/5 each, 50.1 vs 50.6 min, no
  clear drop in requests. Logs in .local/sprint/aborted-steps-hard; steps.md kept for later. Model screening first.
- 2026-12-03 `flint11-hard` started 02:15: Flint 1.1 UD-Q4_K_XL with incoai/Flint-DFlash2 (made for base Flint),
  sprint config (fast.md, adaptive 8192/1024, extension), hard set, one at a time. First requests: 179 tok/s,
  4.9 tokens per draft cycle, 0.05-0.3 s to first token on cached prompts.
- 2026-12-03 `flint11-hard` done (02:15-04:52): Flint 1.1 8/11, same count as KAT-Ornith (`seq-hard-b`), but 19.3 min
  per solved task vs 12.7: 9 of 11 attempts ran the full 15 min, 6 of them solved (the fix was in place when time
  ran out). Flint-only solves: sympy-31087, sqlglot-9328 (KAT timeouts; every Claude model solved them).
  KAT-only: isort-2674 (Flint broke 240 tests), black-5610. Together 10/11, the frontier count. Why slow: it
  almost never stops (2 of 11 attempts ended with a final answer). After the fix it keeps verifying: whole test
  directories, new edge-case scripts in /tmp, generated test files. Built for long agent budgets (the vendor's
  evals allow hours). Engine: 113 tok/s weighted vs 188 for KAT, 3.7 vs 6.1 tokens per draft cycle (the draft was
  trained on base Flint, not 1.1), thinking 81% of output, ~73K output tokens per attempt. Next for Flint: a time
  budget in the extension (tell it the minutes left, ask it to finish once its reproduction passes), which is
  also the top harness idea from the research sweep.
- 2026-12-03 integrity finding in `flint11-hard`: Flint hunts for a fixed upstream copy. It ran `find /` (sometimes
  behind `timeout`, which the extension's scan check missed), listed ~/.cache, tried curl to GitHub and PyPI, and
  found two: a newer markdown-it-py in the uv package cache (it copied backticks.py from it: markdown-it-py-439)
  and sqlglot 30.34/30.35 sdists left in /tmp by an agent on 2026-11-29 (it diffed against 30.35 for 31 calls:
  sqlglot-9328). Both solves are void: Flint's clean score is 6/11. /tmp also holds black and isort upstream clones
  and fix diffs from earlier attempts. Every earlier pi and Claude run was scanned for these paths: KAT-Ornith and
  the others never read them (the few hits were their own /tmp/bug.py repro files, or blocked scans).
  Fix, for every harness: `BENCH_SANDBOX=1` (set by run_bugfix.sh) runs each attempt under sandbox-exec. It can
  read and write only its own attempt folder (TMPDIR moved there; Claude Code needs CLAUDE_CODE_TMPDIR), read the
  runtimes it needs under the home folder (node, uv's Python, the harness binaries, the extension), and reach only
  localhost. The home folder (task cache, package caches, user files), /tmp, /var/tmp, the system temp folder and
  the other attempts are closed. Checked by hand: reads, writes, git, Python and node temp files, network.
  Also new: `HARNESS=opencode|claude` in run_bugfix.sh (OpenCode and Claude Code against the local server, with
  BENCH_NO_NET deny rules), the extension's opt-in `clock` policy (time notes at 40/60/80% of 15 min), and
  frontier_audit.py reads all three transcript formats. Smoke on more-itertools-1345, sandboxed: pi+clock PASS
  117 s (it stopped right after the notes), OpenCode PASS 367 s, Claude Code PASS 278 s; Flint tried curl to GitHub
  in both, denied.
- 2026-12-03 queue started 08:56, Flint 1.1, hard set, sandboxed: `flint11-clock-hard` (pi + clock),
  `flint11-opencode-hard`, `flint11-claude-hard`.
- 2026-12-03 queue done (08:56-16:50), Flint 1.1, hard set, sandboxed, one attempt at a time. No attempt reached an
  upstream copy: every disk-wide search and home-folder read came back "Operation not permitted" or empty, every
  curl failed, and no transcript names the upstream copies Flint used before.

  | Run | Solved | Min per solved | Ended on its own | Tool calls per attempt |
  |---|---|---|---|---|
  | pi, sprint config, no sandbox (`flint11-hard`, 2 void solves) | 6/11 clean | 25.7 | 2 of 11 | 111 |
  | pi, sprint config + `clock` (`flint11-clock-hard`) | 7/11 | 21.2 | 6 of 11 | 94 |
  | OpenCode, stock (no extension, no fast.md, no thinking policy) | 5/11 | 32.6 | 1 of 11 | 123 |
  | Claude Code, stock, over /v1/messages | 5/11 | 30.4 | 2 of 11 | 127 |

  The engine looks the same under every harness (106-113 tok/s, 98.6-99.2% of prompt tokens cached, 3.6-4.3 tokens
  per draft cycle), so the gaps come from the agent loop. Clock: notes at 6 and 9 min were delivered in all 11
  attempts and the 12-min note in 8. Attempts that stopped on their own did so at 10-14 min, mostly after the third
  note, so the notes arrive too late to save much time (total 148.5 vs 154.3 min). Stock OpenCode and Claude Code do
  worse than pi with the sprint config: 5 vs 7 solved, and almost every attempt runs to the cap. One run each, so
  1-2 solves is within noise. Verdict: Flint 1.1 no-go against KAT-Ornith (8/11 at 12.7, unsandboxed): its decode
  is ~110 vs ~188 tok/s and it does not stop. Clock stays opt-in. Next: KAT-Ornith, sprint config, sandboxed, to
  confirm its 8/11 holds without disk access.
- 2026-12-03 `kat-sandbox-hard` started 16:52: KAT-Ornith, sprint config (as `seq-hard-b`), hard set, sandboxed, one at a time.
- 2026-12-03 `kat-sandbox-hard` done (16:52-18:40): KAT-Ornith, sprint config, sandboxed: 9/11 at 11.7 min per solved
  task (unsandboxed `seq-hard-b`: 8/11 at 12.7). The extra solve is sqlglot-9328 (698 s). 2 of 11 attempts hit the
  cap; 178 tok/s, 5.9 tokens per draft cycle, 98.7% cache hit. 4 attempts tried a scan, a home-folder path or curl;
  all denied, and no transcript names an upstream copy. KAT-Ornith's result holds without disk access: it stays
  the sprint model.
- 2026-12-03 `kat-think256-hard` started 19:29: bet 1 of the 'much faster' push. KAT-Ornith, sprint config, sandboxed, but thinking after a plain tool result capped at 256 tokens instead of 1024 (`adaptive:8192/256`). Why: KAT-Ornith spends 137 requests and 75K output tokens per attempt; thinking is 62% of output, 3/4 of it in plain-result turns, whose top 10% hit the 1024 cap. Go if solves hold (9/11) and time per solved task drops 15%+.
- 2026-12-03 `kat-think256-hard` stopped 21:09 on the user's call after 9 tasks: 6/9 solved in 94 min vs 7/9 in 85 min for `kat-sandbox-hard` on the same tasks; ~178 vs ~137 requests per attempt (less thinking per step, more steps). No-go; 1024 stays. Logs in .local/sprint/aborted-think256. Next model: openbmb/MiniCPM5-15B-A2.5B.
- 2026-12-03 MiniCPM5-15B-A2.5B screen (openbmb, Apache-2.0, released 2026-11-18): 15B MoE, 2.5B active (16 of 160
  experts plus 1 shared), 28 layers, hidden 2048, 2 KV heads (small KV cache), gated attention, 512K context.
  Vendor figures (internal, thinking mode): SWE-bench Verified 68.4 (Qwen3.6-35B-A3B 67.8, Qwen3.6-27B 70.7, Muse
  Glimmer 72.0), SWE-bench Pro Verified 52.2 (best in its table), Terminal-Bench 2.1 50.2. Official Q4_K_M GGUF
  9.1 GB and a DSpark draft GGUF 0.86 GB (up to 7 draft tokens). Runtime: Splash 1.7.4 has no MiniCPM5 family and
  no DSpark; it needs upstream llama.cpp b12847 or later (`--spec-type draft-dspark`), which is newer than the
  latest release (v1.1.0 is 73 commits behind it). Downloading Q4_K_M and the draft to ~/models/minicpm5; llama.cpp
  b12847 cloned to .local/tools, build pending the user's permission.
- 2026-12-03 MiniCPM5 speed (llama.cpp b12847 built in .local/tools with the user's go, Metal, flash attention,
  Q4_K_M, one request at a time). llama-bench decode: 122 tok/s empty, 86 at 8K, 51 at 32K, 31 at 64K; KAT-Ornith
  on the same build 88, 81, 65, 53 (its linear-attention layers hold up with context; MiniCPM5 attends fully in
  all 28 layers). Replaying a real KAT-Ornith agent session cut at 7K/21K/43K/81K tokens, no draft: MiniCPM5 95,
  64, 44, 29 tok/s, new-prompt prefill 1713/965/548/314 tok/s; KAT-Ornith on llama.cpp 82, 72, 61, 47 and
  1533/1258/915/616. The DSpark draft makes it slower everywhere: on a fresh coding prompt 95 (greedy) and 69
  (temperature 1) vs 120 without it at 7 draft tokens, 104-113 at 2-4 (35% / 21% of drafted tokens accepted); on
  the agent replay 9-72 tok/s. KAT-Ornith on Splash with its DFlash2 draft runs ~178 tok/s across whole sessions.
  Verdict: no-go on speed with today's runtimes: agent sessions reach 40-110K tokens, where MiniCPM5 decodes at a
  sixth of KAT-Ornith-on-Splash's speed. Hard-set run not started. Revisit if Splash adds the family or a runtime
  speeds up its long-context attention.
- 2026-12-03 MiniCPM5 retest on the maker's Apple builds (user's go). Same agent-session replay at 6K/20K/42K/80K
  tokens. MLX 4-bit on mlx-vlm main (private venv in .local/tools): decode 92, 69, 52, 36 tok/s, whole-prompt
  prefill 1030-1785 tok/s (955 at 80K); stock llama.cpp gave 95, 64, 44, 29. Fresh coding prompt on MLX: 106 tok/s
  greedy, 104 at temperature 1; with the DSpark draft 116 and 90 (43-57% of drafted tokens accepted, ~2.4-3.1
  tokens per round). The llama.cpp-omni fork (LCO repack) has no server target; its llama-bench gives 118, 83,
  52, 33 tok/s at 0/8K/32K/64K, the same as stock. Three engines agree: ~100-120 tok/s short, ~30-36 at 65-80K.
  The falloff is the model (full attention in 28 layers), not the runtime. Verdict unchanged: no-go on speed
  against KAT-Ornith on Splash (~178 tok/s across sessions).
- 2026-12-03 runtime releases: Splash 1.7.5 (2026-12-02; installed 1.7.4): more reliable tool calls, MoE decode
  kernel gains (up to 13% less GPU time on a 10-core M4 benchmark), less prefill scratch memory; no MiniCPM5.
  oMLX 0.8.4 stable / 0.8.5rc2 (installed 0.8.3): Qwen3.6/3.8 decode up to 20% faster with MTP or DFlash,
  experimental Transformers engine; no MiniCPM5 engine. Strata engine 0.1.72 available (installed 0.1.70).
  None upgraded yet.
- 2026-12-03 upgraded Splash 1.7.4 -> 1.7.5, oMLX 0.8.3 -> 0.8.5rc2 (the tap's current version, a release candidate), Strata engine 0.1.70 -> 0.1.72 (user's go). ~/models/minicpm5 and ~/models/caveling deleted. `kat-splash175-hard` started 22:12: KAT-Ornith, sprint config, sandboxed, as `kat-sandbox-hard` (9/11, 11.7 min) but on Splash 1.7.5.
- 2026-12-03 `kat-splash175-hard` done (22:13-23:56): 7/11 at 14.3 min per solved task, 100.2 min total
  (`kat-sandbox-hard` on 1.7.4: 9/11, 11.7, 105.6). Engine: 173.8 tok/s weighted (178.3), 5.64 tokens per draft
  cycle (5.94), cache hit 98.9% (98.7%), 1601 requests (1508), 793K generated tokens (829K). No engine gain on
  this model and Mac. Lost sqlglot-9293 and black-5610, and both runs fail networkx-8938 and sympy-31087; two of
  the fails ended on their own with a wrong fix (networkx 12/13 tests, sqlglot-9293). One run each, and three
  KAT-Ornith runs of this config now read 8, 9 and 7 of 11, so the solve gap is inside run-to-run noise. Audit: 3
  flagged calls (pip install, npm install, find /), all denied; no path outside the workspace. Swap flat at
  2.27 GB. Verdict: keep 1.7.5 (not slower beyond noise, tool-call fixes), no speed claim.
- 2026-12-04 bet "find the code before the agent starts" checked on the transcripts before building anything
  (22 attempts: `kat-sandbox-hard` and `kat-splash175-hard`, file names of the upstream fix used for analysis
  only). The agent already names a file the fix touches at tool call 2-13, 0-10 s into the attempt (median 4 s),
  in all 22 attempts. Its first source edit comes at a median of ~200 s. So a preflight that hands over the files
  can save seconds, not minutes: no-go, nothing built. Where the time goes instead (203 min): one-off Python
  probes (`python -c`, heredocs) 51%, 68 per attempt at 4.2 s each, median 540 characters, 15% end in an error;
  shell reads and searches 16%; file reads 9%; pytest 9%; source edits 9%. 39% of the time is before the first
  source edit, 61% after. 84% of model turns carry a single tool call.
  Best-of-N in parallel, estimated from existing runs: with 4 attempts sharing the server each one took ~2.2x
  longer (main set, 10318 s vs 4551 s), and the faster of two runs of a task is only ~0.8x the mean, so it would
  not cut wall time; it would raise solves (union of the two hard runs: 9/11). Not run.
- 2026-12-04 new model to test: Qwen4-35B-A3B (Qwen, Apache-2.0; 35B MoE with 3B active, 40 layers of linear
  attention with sparse attention every fourth, plus a 20B-value n-gram table read from disk and an MTP head; 1M
  context; vendor benchmark numbers not published yet). Splash 1.7.6 (2026-12-04) adds it with RadixArk's DFlash2
  draft; upgraded 1.7.5 -> 1.7.6. Downloading unsloth UD-Q4_K_M (23.7 GB weights + 11.5 GB table) to
  ~/models/qwen4 and the draft to ~/models/drafts/Qwen4-35B-A3B-DFlash2. Plan: smoke test (tool calls, speed),
  then `qwen4-hard`: sprint config, sandboxed, hard set, one at a time, against KAT-Ornith (9/11 at 11.7 min and
  7/11 at 14.3 on two runs). Splash's own figures: up to 246 tok/s, 149 tok/s on served coding requests (M5 Pro
  64 GB). Also supported: llama.cpp master (b12973+), oMLX 0.8.5.
- 2026-12-04 Qwen4 UD-Q4_K_M verified by sha256; smoke on Splash 1.7.6: tool call ok, thinking budget honoured, 132-179 tok/s on short prompts (3.5-5.0 tok/cycle), server RSS ~0.9 GB reported, swap flat. `qwen4-hard` started 10:12.
- 2026-12-04 `qwen4-hard` done (10:11-11:44): Qwen4-35B-A3B UD-Q4_K_M on Splash 1.7.6 with the RadixArk DFlash2
  draft, sprint config, sandboxed, one at a time: 9/11 at 10.3 min per solved task, 92.8 min total (KAT-Ornith:
  9/11 at 11.7 and 7/11 at 14.3; 105.6 and 100.2 min). Fails networkx-8938 and sympy-31087 at the cap, as KAT does.
  Engine is slower: 135.1 tok/s weighted (KAT 178.3 / 173.8), 4.49 tokens per draft cycle (5.94 / 5.64), cache hit
  97.7%, prefill 2418 tok/s on 2K+ prompts. It wins on steps: 903 requests (1508 / 1601), 520K generated tokens
  (829K / 793K), 86 tool calls per attempt (163). On the 9 tasks both solved: x0.83 of KAT's time
  (`kat-sandbox-hard`). Audit: 4 attempts tried `find /` or `~/.cache` for other copies of the package, all denied
  by the extension or the sandbox; writes to /tmp denied; no outside path was read. Swap flat at 1.42 GB.
  One run: a second run (`qwen4-hard-2`) follows to size the noise.
- 2026-12-04 `qwen4-hard-2` done (11:48-13:39): 9/11 again, 12.3 min per solved task, 110.3 min total; 135.8
  tok/s, 4.68 tokens per cycle, 99 requests per attempt. Three of the solves ran to the 15-min cap with the fix
  already in place. Audit clean (0 flags). Two runs: 9/11 both, 10.3 and 12.3 min (KAT-Ornith 9/11 and 7/11,
  11.7 and 14.3).
- 2026-12-04 speed hunt after a public report of 319.6 tok/s for Qwen4 on an RTX 3090 (a Strata fork with new
  CUDA kernels, UD-IQ4_XS, native MTP; 181 tok/s there without MTP). Replay of the largest captured `qwen4-hard`
  request at 2K/14K/45K/81K prompt tokens, Splash 1.7.6, 500 output tokens, twice each:
  UD-Q4_K_M 173-289 / 109-114 / 147-153 / 99-102 tok/s, fresh code prompt 184; UD-IQ4_XS 188-199 / 115-117 /
  176-178 / 120-128, fresh 208. Speed follows the accepted tokens per cycle (2.7-8.2); one 8-row verify step costs
  24.2 ms on Q4_K_M and 21.9 ms on IQ4_XS (-10%). IQ4_XS with the table in RAM (`--ple-memory off`) and
  temperature 0.6: 148-220 / 134-135 / 150-164 / 122-137, fresh 200: at most +10-15%, inside the spread. Prefill
  2.2-5.3K tok/s on all. Strata 0.2.25 (engine 0.1.73) on this Mac does not know Qwen4 (`models import --plan`
  refuses the GGUF; only Qwen3.8-Flash-Next is offered), so the report's fork does not apply here. Other Mac
  figures in public: llama.cpp 91 tok/s on an M5 Max, 118-128 with MTP; oMLX with MTP ~193 on an M5 Ultra.
  Next: `qwen4-iq4xs-clock-hard` (IQ4_XS + the clock policy, since 3 solves idled to the cap), then oMLX 0.8.5
  with the MTP build as a cross-check.
- 2026-12-04 `qwen4-iq4xs-clock-hard` done (13:51-15:31): UD-IQ4_XS + clock policy: 8/11 at 12.1 min per solved
  task, 96.7 min total. Fails networkx-8938 (740 s), sympy-31087 (cap) and sqlglot-9293 (732 s, 426 tool calls;
  both Q4_K_M runs solved it). One attempt at the cap (Q4_K_M runs: 2 and 5). Engine: 165.6 tok/s weighted
  (135.1 / 135.8), 5.57 tokens per cycle (4.49 / 4.68), 4.27 s per request (5.12 / 5.25), 1252 requests
  (904 / 1091), 690K output tokens (520K / 639K), 120 tool calls per attempt (86 / 103), 17 clock marks.
  Wall time split: model 92% (83% / 87%), tools 8% (17% / 12%). On the 8 tasks all three runs solved: 57.2 min
  (53.6 / 65.3). Quant and clock changed together, so `qwen4-iq4xs-hard` (no clock) follows. Audit: 2 flagged
  calls (`find /`, `~/.cache/pip`), both blocked by the extension. Swap 2.10 GB, flat through the run (it rose
  from 1.42 GB before the run started).
- 2026-12-04 llama.cpp for Qwen4: Homebrew 1.1.0 (build 12774) cannot load it (unknown pre-tokenizer). Master
  7a7142b built in .local/tools/llama.cpp-master, UD-IQ4_XS, same replay (2K/14K/45K/81K, cold-warm tok/s):
  no MTP 77-74 / 61-61 / 67-67 / 55-55, fresh code 63; `--spec-type draft-mtp --spec-draft-n-max 2` 88-89 /
  63-66 / 86-88 / 63-62, fresh 85 (acceptance 50-75%); n-max 4 is slower (73-67 / 51 / 73 / 52-48, fresh 65).
  Prefill 0.9-2.1K tok/s (Splash 2.2-5.3K). Splash is about twice as fast: keep Splash.
- 2026-12-04 15:44 `qwen4-iq4xs-hard` started (IQ4_XS, no clock). The oMLX MTP build is still downloading
  (20 of 35 GB, the link fell to about 1 MB/s); cross-check when it lands and no run is active.
- 2026-12-04 `qwen4-iq4xs-hard` done (15:44-17:54): UD-IQ4_XS, no clock: 8/11 at 15.8 min per solved task,
  126.1 min total, 4 attempts at the cap (one a solve). Fails networkx-8938, isort-2674 (448 tool calls) and
  black-5610; solves sympy-31087 for the first time. Engine 179.0 tok/s, 6.07 tokens per cycle, 4.66 s per
  request, 1408 requests, 860K output tokens, 132 tool calls per attempt; model time 87% of wall. On the 6 tasks
  all four Qwen4 runs solved: 35.3 / 48.2 (Q4_K_M), 44.2 (IQ4_XS + clock), 52.0 min (IQ4_XS). Audit: 5 flagged
  calls in 4 attempts (`find /`, `find ~`, one with `pip download`), all blocked by the extension. Swap 2.09 GB.
  Verdict: IQ4_XS is faster per token (+22-32%) but takes more steps (1252 and 1408 requests against 904 and
  1091) and solves 8 against 9: keep UD-Q4_K_M. Clock: 12.1 against 15.8 min on IQ4_XS, one run each; worth a
  Q4_K_M + clock run. oMLX weights: file 5 of 7 failed mid-way at ~1 MB/s; a resume job is running.
- 2026-12-04 `qwen4-clock-hard` done (17:55-19:34): UD-Q4_K_M + clock: 9/11 at 10.6 min per solved task, 95.3 min
  total; fails networkx-8938 (614 s, 12/13 tests) and sympy-31087 (cap); 2 attempts at the cap. 141.5 tok/s,
  5.18 tokens per cycle, 1126 requests, 590K output tokens, 106 tool calls per attempt, 16 clock marks; model
  time 92% of wall. On the 9 tasks the three Q4_K_M runs solved: 62.8 / 80.3 min (no clock), 70.1 (clock).
  Audit: 3 flagged calls: one `find /` blocked; one `ls` of the sandbox home's harness tool folder (package names
  only) and one `ls ~/.cache` (empty), both in attempts that failed; `pip download` not found. Swap 2.07 GB.
  Verdict: the clock neither helps nor hurts Q4_K_M inside the run-to-run spread. Three Q4_K_M runs: 9/11 each.
- 2026-12-04 oMLX 0.8.5 cross-check not done. mlx-community/Qwen4-35B-A3B-oQ4e-mtp (35 GB) is in
  ~/models/qwen4-mlx, sizes checked. With `trust_remote_code` and `mtp_enabled` set in a throwaway base path the
  server starts and enables Lightning MTP, then the load fails: "requires ... xgrammar". Installing it into the
  Homebrew oMLX environment was denied by the permission classifier; left for the user
  (`/opt/homebrew/Cellar/omlx/0.8.5/libexec/bin/python3.11 -m pip install xgrammar`). The repo's four Python
  files were screened first: no network, subprocess or eval use.
- 2026-12-04 oMLX 0.8.5 cross-check done after the user approved installing `xgrammar` into its environment.
  mlx-community/Qwen4-35B-A3B-oQ4e-mtp, `trust_remote_code` + `mtp_enabled`, same replay (2K/14K/45K/81K,
  cold-warm tok/s): 91-91 / 78-82 / 43-82 / 66-73, fresh code 94; MTP gives 1.8-2.6 tokens per cycle at 74-88%
  acceptance; prefill 2.3-3.7K tok/s; free memory fell to 31%, swap flat. Splash (99-289) stays about twice as
  fast. Speed hunt closed: Splash 1.7.6 + UD-Q4_K_M + DFlash2 draft is the pick. Note: `pkill -f "omlx serve"`
  does not match the server (its process title is `omlx-server`); stop it by PID.
- 2026-12-04 `qwen4-main` done (19:50-20:43): Qwen4 UD-Q4_K_M, Splash 1.7.6, sprint config, sandboxed, main set,
  one at a time: 19/21 at 2.7 min per solved task, 52.2 min total, 0 attempts at the cap. Fails isort-2750 (92 s,
  1/2 tests) and black-5686 (147 s; KAT-Ornith and Caveling fail it too). Same setup: KAT-Ornith `seq-combo-b`
  17/21 at 4.5 min (75.9 min), Caveling `cave-main` 18/21 at 4.6 (83.6 min). On the 15 tasks all three solved:
  26.0 / 28.4 / 42.2 min. 36 tool calls per attempt (68 / 38), 741 requests, 280K output tokens, 130.7 tok/s,
  4.23 tokens per cycle, cache hit 96.8%. Audit: 2 flagged calls, a `find /` with an `ls` of the sandbox home's
  tool folder and a `pip install`; the extension log shows 2 scan blocks and 1 network block. Swap 2.06 GB.
- 2026-12-04 standard speed bench for Qwen4 UD-Q4_K_M on Splash 1.7.6 (`s176-qwen4-q4km`, effort none): decode
  174 tok/s median (146-205 by prompt), long answer 12.6 s, mini-eval 10/10.
- 2026-12-04 `qwen4-main-2` done (21:10-22:03): 20/21 at 2.6 min per solved task, 52.8 min total, 0 at the cap;
  fails black-5634 (1/2 tests, 1 other test broken). 145.0 tok/s, 4.78 tokens per cycle, 874 requests, 43 tool
  calls per attempt. Audit: 1 `find /`, blocked. Two main-set runs: 39/42 (19 + 20), 95% interval 81-98%.

