# Journal

What was done, in order, with links to the write-ups. New work gets a line here; its results go into the matching
page under [findings/](findings/).

## 2026-11-22

- Benched Inkling-2-Mini on Strata 0.2.19 (SQ-10/15/20) against Unsloth's llama.cpp fork, plus Tiel-Coder-35B-A3B
  with MTP. → [decode-speed](archive/2026-11-22-decode-speed.md)
- One model at a time from now on: an auto-serving `strata install` next to `llama-bench` pushed swap to 28 GB. → [methodology](methodology.md), [guides/strata](guides/strata.md)
- Long context at 30K / 120K / 240K: recall 8/8, but Strata re-read the whole prompt every turn.
  → [long-context](findings/long-context.md)
- Built TensorSharp from source: no Inkling on Mac, no gain for Tiel. → [tensorsharp](archive/2026-11-22-tensorsharp.md)
- Wrote a server-side fix for Strata's Inkling re-reads, then measured the engine checkpoint posted on #6627, which
  won (8-turn session 333 s → 163 s). Added PR #6665's reporting. Found the tag-leak bug (#6675).
  → [strata-prompt-cache](findings/strata-prompt-cache.md)

## 2026-11-23

- Cline agent benchmark on a real 3-turn session: Inkling vs Tiel-Coder variants, MTP and reasoning-budget settings.
  → [agent-models](archive/2026-11-23-agent-models.md)
- Strata 0.2.20: faster plain chat (thinking forced off), but agents ~3× slower (no reuse with tools).
  → [strata-prompt-cache §4](findings/strata-prompt-cache.md#4-strata-0220)
- Harness comparison: Cline, Claude Code, pi, OpenCode on the same model and task.
  → [agent-harnesses](findings/harnesses.md)
- Repo restructured into findings / guides / configs, with a privacy check.
- Mixed setup (0.2.20 engine under the 0.2.19 server): 344 s, no better. Cause: 0.2.20 has prompt checkpoints for
  CUDA/CPU only, none on Metal. → [strata-prompt-cache §4](findings/strata-prompt-cache.md#4-strata-0220)
- Reported both 0.2.20 gaps upstream with a repro: [Niko1221/Strata#6904](https://github.com/Niko1221/Strata/issues/6904).
- Opened [PR #6914](https://github.com/Niko1221/Strata/pull/6914): Metal prompt-end checkpoint. With #6827, Cline
  session 408.5 s → 145.7–154.8 s on `main`.

## 2026-11-24

- AtomicChat AD-Q4_K quant + Atomic Engine (SSD expert streaming fork) on Inkling: AD-Q4_K on llama.cpp PR #32218
  is the best llama.cpp option (42 tok/s, Cline 218–278 s), still behind Strata. Atomic Engine: 45 tok/s on real
  prompts (README's 77 is a repetitive 64-token fixture); its profiles are 4K context with no prompt reuse.
  → [decode-speed](archive/2026-11-22-decode-speed.md#atomicchat-ad-quants-and-atomic-engine-2026-11-24),
  [agent-models](archive/2026-11-23-agent-models.md)

- Splash 1.7.2 (Metal engine with DFlash 2 drafters): Tiel-Coder 191 tok/s and Cline 94–101 s, Inkling 101 tok/s
  and Cline 75–94 s, both faster than every earlier setup. Qwen3.8-27B fine-tunes: pi-adapted (90 tok/s on Splash)
  beats DavidAU's TURBO-Fable (21–24 tok/s, weaker in both harnesses). Basalt is NVIDIA-only.
  → [splash](archive/2026-11-24-splash.md)
- Agent sandboxes moved outside the repo after a model `cd`-ed from its sandbox up into this repo and committed there
  (undone, not pushed).
- Qwen3.8-Flash-Next Q2_0 (66 GB) on Splash with SSD expert streaming: 96–129 tok/s, and the first model to find
  all 8 issues in Cline (twice, no false claims), at 280–348 s per session. Defaults tried to load every expert and
  pushed swap to 7 GB; set `--expert-memory`. → [splash](archive/2026-11-24-splash.md)
- Flint (40B MoE, ~2.5B active) on Splash: 139 tok/s and a 63 s Cline session (fastest yet), but only 1–4 of 8
  issues found. Ornith-1.5-122B IQ3_XXS with expert streaming: 44 tok/s, 249 s Cline, 4/8 issues, 7/10 mini-eval;
  not worth it on 48 GB. → [splash](archive/2026-11-24-splash.md)
- Ornith-35B family (Tiel's base) on Splash: **KAT-Ornith-HERO fusion 235 tok/s, Cline 52–79 s with 6/8 issues**
  (both runs), the new everyday pick over Tiel. Stock Ornith-1.5-35B: 219 tok/s, weaker. The Ornith DFlash2 drafter
  from jzinno doesn't load in Splash. → [splash](archive/2026-11-24-splash.md)
- Model sweep: KAT-Coder-V2.5, AgentWorld, Qwopus3.6-Coder, Qwen3.8-35B-Distill, HauhauCS, RavenX, Cyber-Tiel on Splash;
  none beat KAT-Ornith in agents. New security review check (all 16–18/18) and per-session engine stats; 100K runs:
  every Qwen3.6-35B 8/8 at ~160–223 tok/s decode. oMLX (Inkling 261 tok/s, slow in agents) and DSpine on Qwen3.8-27B
  (90 tok/s, 7–8 issues, 18 tok/s at 100K). → [model-sweep](archive/2026-11-24-model-sweep.md)
- Correction: oMLX Inkling is 55 tok/s wall-clock, not 261 (bursty streaming fooled the streamed benchmark; new
  `bench/speed/raw_decode.py`). Harness comparison on Inkling: pi fastest on Splash (49 s) and oMLX (86 s); Splash faster
  in every harness. Deleted the models that lost (KAT-Coder, AgentWorld, Qwopus, Distill, RavenX, oMLX Tiel).
- oMLX removed (no gain on this Mac). Splash 1.7.2 follow-ups: Inkling UD-Q4_K_M = UD-IQ4_XS in speed (109 tok/s);
  `--persistent-cache` restores the system prompt after a restart (TTFT 0.9 → 0.1 s) when the working directory is
  the same. → [splash](archive/2026-11-24-splash.md)

## 2026-11-25

- Docs restructured by question: [models](findings/models.md), [runtimes](findings/runtimes.md),
  [harnesses](findings/harnesses.md), [long-context](findings/long-context.md),
  [security-review](findings/security-review.md), each with the current answer first. The dated pages moved to
  [archive/](archive/). New [guides/splash](guides/splash.md) and `configs/splash/` launch scripts; agent configs
  now default to Splash on :8000. Results: wall-clock decode moved to `results/raw-decode/`, Splash engine stats to
  `results/engine-stats/` (they shared folders with other scripts' output).
- ISTA-DASLab GSQ-RCO models on Splash. Flash-Next Coder (half the experts pruned, 58 GB, all in memory): 130 tok/s
  wall-clock like Q2_0, Cline 327 s · 7 issues, pi 171 s · 7, security 18/18, 100K at 1,210 / 119 tok/s; a tie with
  Q2_0 (17/18, 1,196 / 127 at 100K). Qwen3.8-27B IQ3_S (11.8 GB): 96 tok/s, Cline 154 s · 9/9 · 5, pi 54 s, 75 tok/s
  at 100K: the best 27B setup here. → [models](findings/models.md)
- Ternary Bonsai 2.5 27B and Kolibri 1.1 (both released 2026-11-24). Bonsai on Splash (`PQ2_0`, 7.5 GB): 160 tok/s
  wall-clock, Cline 268 s · 5 issues, 100K at 400 / 99 tok/s; on llama.cpp with its MTP head: 31 tok/s, 650 s.
  Splash rejects the `Q2_0` file. Kolibri on llama.cpp PR #32891: 69 tok/s, 10/10 mini-eval, but 1–4 of 8 issues in
  agents. Neither beats KAT-Ornith or the 27B GSQ. → [models](findings/models.md)
- LiveCodeBench v6 (February 2025, EvalScope) on KAT-Ornith, stopped at 44 of 51: 22 passed, 22 of 26 when the answer
  finished; all 18 answers cut at the 32K limit failed. → [models](findings/models.md)
- 250K context on Splash (`--max-context 256K`): all four models 8/8 with swap flat. Flash-Next 104 tok/s and 3.7 min
  to read the prompt; KAT-Ornith 145 tok/s, 4.4 min; the 27B models 13–15 min. GGUF metadata explains it:
  Flash-Next's full-attention layers attend to 2,048 indexer-picked tokens. Flash-Next becomes the pick for long agent
  sessions; the KAT-Ornith and Flash-Next scripts and agent configs now default to 256K.
  → [long-context](findings/long-context.md)
- New public long-session benchmark ([bench/long_session](../bench/long_session/README.md)): Rich 14.3.4, read 9
  modules, fix 4 bugs fixed upstream in v15.0.0, commit; graded with upstream's regression tests. Flash-Next Q2_0 on
  pi: 4/4, 1,367 s, largest prompt 213K at 99% cache hit. → [models](findings/models.md)
- Swift-1.5 Flash-Next Q2_0 (ukisai, coding/agent post-training): 125 tok/s, 10/10, Cline 352 s · 9/9 · 7, 250K at
  1,115 / 120 tok/s, long session 4/4 in 1,202 s. Hugging Face search for similar long-context designs that fit 48 GB:
  LongCat-Flash-Lite-Sparse, Ling-3.2-air, Kimi-Linear-48B, Nemotron-3.5-Lightning (not tested; no Splash support).
  → [long-context](findings/long-context.md)
- harness-hub's Qwen3.8-27B pi adapters (trained with RL to drive pi) on the long session, Q4_K_M requantized from
  their Q8_0 merges: pi-adapted (thinking off) 4/4 in 515 s, think-pi-adapted (released 2026-11-23, thinking budget
  8K) 4/4 in 1,037 s, against 1,202–1,367 s for Flash-Next. They took far fewer steps (57 requests and 15K tokens
  written vs 169 and 106K for Swift-1.5), so the 27B's slow prompt read didn't matter at 98% cache hit. think-pi:
  89 tok/s, 10/10, Cline 245 s · 9/9 · 5, pi 128 s · 9/9 · 4. All four models scored 4/4: the long session needs
  harder bugs to rank quality. → [models](findings/models.md)
- Control: base Qwen3.8-27B (ggml-org Q8_0 requantized to Q4_K_M, as the adapters), thinking off. Long session 4/4
  in 872 s with 122 requests (pi-adapted: 515 s, 57), same decode speed. The pi adapter halves the steps; it doesn't
  change the result. pi-adapted at Q8_0 (the card's recommended file): 57 tok/s vs 90 at Q4_K_M, and its agent runs pushed swap to
  10 GB with other work running; stopped, and Q4_K_M kept as the setup.
- oMLX 0.8.3 with Splash 1.7.2 as its external engine, against Splash direct on KAT-Ornith, back to back: same
  speed (226 vs 206 tok/s), same prompt reuse (99 vs 97% in the long session), both 4/4 on the long session
  (754 vs 566 s, the model's variance). KAT-Ornith's long session: 4/4 in 566 s, second to pi-adapted.
  → [runtimes](findings/runtimes.md)
- Harness fix: in the first oMLX long session the model followed pi's documentation path (pi was installed in this
  repo's `.local/tools/`) into the private benchmark folder, read the grader's upstream copy and edited the template
  instead of its sandbox. Graded 0/4 and discarded; the template was restored and checked against v14.3.4, and an
  audit of every earlier long session found no access outside the sandbox. Fixes: harness CLIs now live outside the
  repo, and `harness_bench.py` rewrites the copied venv's paths so the template location never reaches the agent.
- `bench/` reorganized into speed/, agents/, long_session/, context/ and security/; `session_stats.py` moved to
  tools/.

## 2026-11-26

- Splash upgraded to 1.7.3: same speed on KAT-Ornith (217 tok/s wall-clock).
- Lucebox Inkling-2-Mini-Fast (concise-reasoning fine-tune, IQ4_NL and IQ4_NL-16GB) against base UD-Q4_K_M, with
  thinking on: same answers in a quarter of the time, agent sessions 3–6× faster, reviews no better
  → [models](findings/models.md), finding 16
- Inkling-2-Mini-Fast UD-Q8_K_XL: the 4-bit builds skipped the commit in 4 of 10 agent sessions, Q8 in none of 4
  (p = 0.21, could be chance); reviews the same (4–5 of 8). Q8 is the agent pick, IQ4_NL-16GB the fastest for chat.
- Benchmark review: speed results are solid, quality results are not. The 3-turn task is one private project graded
  by keywords with 1–2 runs; the mini-eval, security check and long session are saturated. Claims softened; next is
  a public bug-fix suite (recent upstream fixes, hidden regression tests, 3 runs per setup).
- A first pass ran while other jobs (compiles, containers) used the Mac: swap reached 13.6 GB and base Inkling's
  agent sessions took 2–6× longer. Discarded and rerun with the Mac idle; swap stayed flat through the rerun.
- NariQ 3-bit (Qwen3.8-27B) needs nari-labs' llama.cpp fork; stock llama.cpp, Ollama and LM Studio don't load it yet.

## 2026-11-27

- Bug-fix suite committed: 21 recent upstream bugs, graded with upstream's hidden tests. One-run calibration on
  KAT-Ornith: 16/21. → [bench/bugfix](../bench/bugfix/README.md)
- Checked the model cards before deciding what to keep: ISTA's Flash-Next Coder keeps the base model's coding
  scores, ISTA's Q2_0 loses 6 points on LiveCodeBench, and KAT-Ornith-HERO has no published scores at all.
- `run.py --jobs 4`: four attempts at once on one Splash server, 21 tasks in ~45 min instead of ~80. Flash-Next
  Coder queued at 4 (~16 s wait per request) and was stopped; it needs `--jobs 1`.
- Screens, one run each: Inkling-2-Mini-Fast Q8 19/21, KAT-Ornith 17, KAT-Coder 14, pi-adapted 14.
  → [models](findings/models.md#real-bugs-the-bug-fix-suite)

## 2026-11-28

- Screens: Tiel-Coder 18/21, Inkling-Fast IQ4_NL-16GB 16/21 (same speed as Q8). The Inkling and Qwen3.8-27B
  GSQ-RCO IQ3_S files were dropped as too slow (most attempts out of time); for the 27B it is the model's many small
  tool steps, not the engine, and thinking on didn't fix it.
- Strata 0.2.23: prompt reuse on tool turns now works on Metal (upstream added its own prompt-end checkpoint, so PR
  #6914 is superseded). On the M5 Pro the DFlash 2 drafter and the Mac speed mode refuse to start (M5 Max only), and
  Inkling SQ-15 decodes at 45 tok/s (0.2.20: 66). Custom GGUF files on Mac: only the stock Flash-Next sizes load.
  → [runtimes](findings/runtimes.md)
- A model's runaway test scripts outlived the 15 min limit and grew to 66 GB (swap 33 GB): `harness_bench.py` now
  kills the agent's process group and anything left in the run folder. The screen they disturbed was rerun.
- Screens stopped early (too slow, or 5 failures): Bonsai 4/6, Coder390 3/6, HauhauCS 2/7, Gemma 4 12B v2 0/5. Every
  dense 27B but pi-adapted runs out of time. Flash-Next Coder and Swift-1.5 left out: ~2 h each at one attempt at a
  time. → [models](findings/models.md#real-bugs-the-bug-fix-suite)
- nokeepai's Inkling-2-Mini variants (Q4_K_M): Unbound v3 17/21, Prime stopped at 6/10 (too slow). Not run:
  Kintsugi-Inkling-2-Mini (no Apple Silicon engine) and Kintsugi-27B (dense 27B, its own MLX kit).
- Bonsai 2.5 again after reports of near-Qwen3.8-27B quality: PQ2_0 at `medium` effort 3/6 and PTQ1_0 on PrismML's
  llama.cpp fork 2/6, both stopped as too slow (4 of 6 bugs out of time). PTQ1_0: 35 tok/s, Splash can't load it.

## 2026-11-29

- Splash 1.7.4: same decode speed as 1.7.3 (Inkling-Fast Q8 87 tok/s, Bonsai PQ2_0 135 on the decode benchmark).
- Bonsai 2.5 PQ2_0 run in full at `medium` effort: 17/21, at 7.5 GB, median 10.7 min per bug. The too-slow rule had
  stopped it at 3/6 because the first tasks are the hard sqlglot bugs. The rule now judges after 12+ attempts (60%
  out of time).
- Rescreened under the new rule: Coder390 stopped at 5/10 (6 of 10 out of time), Inkling-2-Mini-Prime at 15/20.
- Second runs of the top four: Tiel-Coder 18 + 18, KAT-Ornith 17 + 19, Inkling-Fast Q8 19 + 16, Unbound v3 17 + 15.
  The top three are tied (35–36 of 42). → [models](findings/models.md#real-bugs-the-bug-fix-suite)

## 2026-11-30

- Hard set of 11 bugs added to the bug-fix suite (`--tasks bench/bugfix/tasks-hard.json`), two runs per model:
  KAT-Ornith 7 + 4, Tiel-Coder 6 + 4, Inkling-Fast Q8 2 + 3, Bonsai 2.5 (`medium`) 2 + 1. It splits the main set's
  three-way tie: Inkling-Fast drops to half the other two. Most attempts ran the full 15 min.
  → [models](findings/models.md#hard-set-11-harder-bugs)
- Tiel's second run stalled the engine for an hour: swap reached 40 GB. Several sqlglot tasks graded at once (its
  optimizer tests start one process per CPU, ~4 GB in all), and a timed-out grading run left its workers alive.
  Grading now runs pytest in its own process group and kills the group afterwards, and the task list spreads the
  sqlglot tasks apart. The attempts that ran during the stall were dropped and rerun; swap then stayed near 4 GB
  for the rest of the queue.
- MiMo-V2.6-Distill-Qwen-9B Q8_0 on the hard set (llama.cpp, 4 slots × 128K): 2 + 0 of 22, 20 attempts out of time,
  but the only model to solve networkx-8938. A first run with the Qwen3.5-9B DFlash drafter was discarded:
  acceptance fell to 7% with 4 attempts at once (21% alone), decode to 6 tok/s per attempt, and the server grew to
  37 GB with 15 GB of swap. Without the drafter: ~19 tok/s per attempt, 23 GB.

## 2026-12-01

- New project [`sprint/`](../sprint/README.md): a speed layer for a local coding agent (a pi extension, a logging and
  policy proxy in front of the engine, a system-prompt addition). One attempt at a time with KAT-Ornith on Splash, the
  sprint config against the extension alone: main set 17 vs 15 solved at 4.5 vs 5.5 min per solved task, hard set
  8 vs 6 at 12.7 vs 19.3 min. A flat 4K thinking cap did nothing; a suffix-tree drafter would add little over Splash's
  prompt lookup and drafter, so no engine fork.
- Side-by-side A/B runs on one server hide token savings: the arms share decode lanes. With other apps holding
  memory, Splash's memory governor also made requests wait ~4 min per attempt at 4 attempts at once. Comparisons in
  sprint/ now run one attempt at a time, alternating the arms.
- Caveling-2-Mini (Inkling-2-Mini post-trained to think ~43% less, vendor figures) with the sprint config, one
  attempt at a time: main set 18/21 at 4.6 min per solved task against KAT-Ornith's 17/21 at 4.5; hard set 6/11 at
  20.2 min against 8/11 at 12.7. It streams at ~101 tok/s against ~179 (Inkling's looped middle layers), so fewer
  tokens on easy bugs do not buy time, and on hard bugs it wrote as many. KAT-Ornith stays the sprint model.

## 2026-12-02

- Observation masking in the sprint proxy: past ~48K prompt tokens, old tool output, the thinking of earlier turns and
  long tool-call arguments become one-line notes, at sticky cut points so the engine cache holds between cuts. Hard
  set, one attempt at a time: 4/11 solved against 8/11, 28.2 against 14.8 min per solved task. Peak prompt halved
  (52K vs 113K) and decode rose to 195 tok/s from 169, but the agent made 172 requests per attempt against 106 and
  wrote 94K tokens against 61K, redoing work whose output it could no longer see. No-go.
- Frontier bar on the same 11 hard tasks (Claude Code, same prompt and 15-min cap, web and network denied, one run
  each): Haiku, Sonnet and Opus all 10/11, at 4.5, 2.4 and 4.5 min per solved task; KAT-Ornith with the sprint config
  8/11 at 12.7. Every model and every local run fails networkx-8938 (12/13 target tests).

## 2026-12-03

- Flint 1.1 (RecursiveSI, 40B MoE with ~2.5B active) on the bug-fix hard set with the sprint config: 8/11, but two
  solves came from fixed upstream copies it found on disk (a newer markdown-it-py in a package cache, sqlglot
  releases left in /tmp). Clean score 6/11 at 25.7 min per solved task, against KAT-Ornith's 8/11 at 12.7. Every
  earlier run was checked for the same paths: none used them.
- Every bug-fix attempt now runs under a macOS sandbox (`sandbox-exec`, `BENCH_SANDBOX=1` in sprint/run_bugfix.sh):
  it reads and writes only its own folder, reads the runtimes it needs, and reaches only localhost.
- Sandboxed Flint 1.1, one run each: pi with the sprint config and a time-check policy 7/11 at 21.2 min per solved
  task (6 of 11 attempts ended on their own, against 2 without the notes); stock OpenCode 5/11 at 32.6; stock Claude
  Code against the local server 5/11 at 30.4. Same engine speed under all three (~110 tok/s). No-go for Flint.
- KAT-Ornith rerun under the sandbox with the sprint config: 9/11 at 11.7 min per solved task (8/11 at 12.7
  before). Its result holds without disk access.
- MiniCPM5-15B-A2.5B screened on speed only: about 100-120 tok/s on a short prompt, 30-36 at 65-80K of context,
  the same on stock llama.cpp, MLX and the maker's fork. No-go against KAT-Ornith on Splash; no hard-set run.
- Splash 1.7.4 -> 1.7.5, oMLX 0.8.3 -> 0.8.5rc2, Strata engine 0.1.70 -> 0.1.72. KAT-Ornith rerun on Splash 1.7.5:
  173.8 tok/s (178.3 before), 7/11 at 14.3 min per solved task (9/11 at 11.7). No engine gain; the solve gap is
  inside run-to-run noise (8, 9, 7 of 11 over three runs of this config).

## 2026-12-04

- A harness step that finds the code before the agent starts was checked on 22 hard-set transcripts and not built:
  KAT-Ornith names a file of the real fix a median of 4 s into an attempt. Half of the attempt time is one-off
  Python probes (68 per attempt).
- Qwen4-35B-A3B (UD-Q4_K_M, Splash 1.7.6, RadixArk DFlash2 draft) on the bug-fix hard set, sprint config, sandboxed:
  9/11 at 10.3 min per solved task, against KAT-Ornith's 9/11 at 11.7 and 7/11 at 14.3. Slower engine (135 vs
  ~176 tok/s) but far fewer steps (82 vs 137 requests per attempt). It looked for other copies of the package
  outside its folder in 4 attempts; the sandbox denied all of them.
  A second run: 9/11 again at 12.3 min, audit clean.
- Speed check after a public 319.6 tok/s report for Qwen4 (RTX 3090, a Strata fork with new CUDA kernels,
  UD-IQ4_XS, native MTP). On this Mac, replaying one captured agent request at 2K to 81K prompt tokens:
  Splash 1.7.6 gives 99-289 tok/s (UD-Q4_K_M) and 115-199 (UD-IQ4_XS, each verify step about 10% cheaper);
  llama.cpp master gives 55-77, and 62-89 with native MTP; Strata 0.2.25 on Mac does not load the model.
- Qwen4 UD-IQ4_XS with the clock policy on the hard set: 8/11 at 12.1 min per solved task. The engine is 22%
  faster over the run (165.6 vs ~135 tok/s) but the run used more requests (1252 vs 904 and 1091). The model's own
  time is 83-92% of wall time; the number of steps decides the result more than the engine speed.
  The same quant without the clock: 8/11 at 15.8 min (179 tok/s, 1408 requests, 4 attempts at the cap). Two runs
  each: IQ4_XS solves 8 and 8, Q4_K_M 9 and 9, in fewer steps. Q4_K_M stays the pick; the clock looks useful
  (12.1 against 15.8 min, one run each).
- Qwen4 UD-Q4_K_M with the clock policy: 9/11 at 10.6 min per solved task. Three Q4_K_M runs now: 9/11 each, at
  10.3, 12.3 and 10.6 min. oMLX 0.8.5 with the MLX MTP build (it needs `xgrammar` added to the Homebrew oMLX
  environment, and Trust Remote Code): 66-91 tok/s on the same replay, about half of Splash.
- Qwen4 UD-Q4_K_M on the main bug-fix set, sprint config, sandboxed, one at a time: 19/21 at 2.7 min per solved
  task (KAT-Ornith 17/21 at 4.5, Caveling 18/21 at 4.6 in the same setup). Fails isort-2750 and black-5686.
  Second run: 20/21 at 2.6 min (fails black-5634). 39/42 over both; the tables in the README and the model
  findings now carry Qwen4 rows (speed bench: 174 tok/s, long answer 13 s, mini-eval 10/10).

## Open threads

- [ ] Long session on the 27B GSQ, and a second run of each model (KAT-Ornith and the pi adapters done, one run each).
- [ ] Harder long session: every model so far fixed 4/4. Bugs that need several modules, or a hidden-test feature.
- [ ] pi-adapted in Cline or OpenCode on the long session, to separate harness training from model quality.
- [ ] Swift-1.5 IQ2_XS (the card's recommended file at this size); LongCat-Flash-Lite-Sparse and Kimi-Linear on MLX or llama.cpp.
- [ ] LiveCodeBench with a 64–96K answer limit for Flash-Next, KAT-Ornith, the 27B GSQ and Bonsai.
- [ ] Harder security set: every model scores 16–18/18 on the current one.
- [ ] LM Studio (MLX engine) and mlx-lm on the same models (oMLX done: [runtimes](findings/runtimes.md)).
- [ ] Session stats parser for oMLX and DSpine server logs (Splash only so far).
- [ ] DSpine on the Qwen3.8-27B coding fine-tunes (pi-adapted) and with `--copy` for edits.
- [ ] More models: Qwen3-Coder-30B-A3B; SenseNova-Loop-9B (looped, needs OpenSenseNova's llama.cpp fork); NariQ
  3-bit Qwen3.8-27B once a stock runtime loads it.
- [ ] Inkling-2-Mini-Fast Q8 on the long session.
- [ ] KAT-Ornith in stock OpenCode and Claude Code on the bug-fix hard set (sandboxed run done: 9/11).
- [ ] Bug-fix hard set: a 30-min limit, to see how much of the gap is speed; Flash-Next at `--jobs 1` if time allows.
- [ ] Flash-Next: thinking off, to trade some quality for session time; a second Cline run of the Coder to settle Coder vs Q2_0.
- [ ] Splash: Inkling tool call returned as text once; report upstream with a repro.
- [ ] The harness comparison on Tiel-Coder (llama.cpp).
- [ ] Re-run the decode table with no VM running, to measure what it cost.
- [ ] Tiel-Coder MTP `--spec-draft-n-max` sweep beyond 1 and 3.
- [ ] Memory-bandwidth roofline: GB read per token vs measured tok/s, to see the headroom left.
- [ ] More models for the bug-fix hard set: Muse Glimmer 30B (Meta, dense, own DFlash drafter, llama.cpp) and
  GigaChat 4 37B-A4B (Sber, needs llama.cpp PR #32767, non-commercial licence), at a 30-min limit.
- [x] Harder quality set: the bug-fix hard set ([models](findings/models.md#hard-set-11-harder-bugs)).
- [x] A long agent session (150K+ tokens of context) on Flash-Next ([models](findings/models.md), finding 14).
- [x] Bug-fix suite: second runs of the top three (tied at 35–36 of 42).
- [x] Bug-fix suite: harder tasks to separate the top three (KAT-Ornith 11, Tiel 10, Inkling-Fast 5 of 22).
- [x] Qwen3.8-Flash-Next on Splash with SSD expert streaming ([models](findings/models.md)).
