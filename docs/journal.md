# Journal

What was done, by day, one line each. Results live under [findings/](findings/); superseded write-ups under
[archive/](archive/).

## 2026-11-22

- Inkling-2-Mini on Strata 0.2.19 against Unsloth's llama.cpp fork; Tiel-Coder with MTP. → [decode-speed](archive/2026-11-22-decode-speed.md)
- Rule: one model at a time (an auto-serving `strata install` next to a benchmark pushed swap to 28 GB). → [methodology](methodology.md)
- Long context at 30K–240K: recall 8/8, but Strata re-read the whole prompt every turn. → [long-context](findings/long-context.md)
- TensorSharp built from source: no gain. → [tensorsharp](archive/2026-11-22-tensorsharp.md)
- Strata prompt re-reads: an engine checkpoint cut an 8-turn session from 333 s to 163 s. → [strata-prompt-cache](findings/strata-prompt-cache.md)

## 2026-11-23

- Cline agent benchmark on a 3-turn session. → [agent-models](archive/2026-11-23-agent-models.md)
- Strata 0.2.20: faster chat, agents ~3× slower (no prompt reuse with tools on Metal). Reported as
  [#6904](https://github.com/Niko1221/Strata/issues/6904); fix proposed in [PR #6914](https://github.com/Niko1221/Strata/pull/6914)
  (Cline session 408 s → 146–155 s). → [strata-prompt-cache](findings/strata-prompt-cache.md#4-strata-0220)
- Harness comparison: Cline, Claude Code, pi, OpenCode. → [harnesses](findings/harnesses.md)

## 2026-11-24

- Splash 1.7.2: faster than every earlier setup (Tiel 191 tok/s, Inkling 101). → [splash](archive/2026-11-24-splash.md)
- KAT-Ornith-HERO on Splash: 235 tok/s, Cline 52–79 s, 6/8 issues. The everyday pick.
- Qwen3.8-Flash-Next Q2_0 (66 GB, expert streaming): first model to find 8/8 issues, 280–348 s per session.
- Flint: fastest Cline session (63 s), 1–4 of 8 issues. Ornith-1.5-122B: not worth it on 48 GB.
- Model sweep of seven 35B-A3B variants: none beat KAT-Ornith. → [model-sweep](archive/2026-11-24-model-sweep.md)
- oMLX's own engine: 55 tok/s wall-clock on Inkling (its streamed 261 was bursty output). Added `raw_decode.py`.
- AtomicChat quant and Atomic Engine on Inkling: behind Strata.
- Agent sandboxes moved outside the repo after a model committed into this repo.

## 2026-11-25

- Docs restructured by question, current answer first.
- GSQ-RCO models: Flash-Next Coder ties Q2_0; Qwen3.8-27B IQ3_S (11.8 GB) is the best dense setup. → [models](findings/models.md)
- Ternary Bonsai 2.5 and Kolibri 1.1: neither beats KAT-Ornith or the 27B GSQ in agents.
- 250K context on Splash: all four models 8/8. Flash-Next becomes the long-session pick. → [long-context](findings/long-context.md)
- New long-session benchmark (Rich, 4 upstream bugs): Flash-Next 4/4 at a 213K prompt. → [bench/long_session](../bench/long_session/README.md)
- pi-adapted Qwen3.8-27B: the same 4/4 in 515 s with half the base model's steps.
- oMLX with Splash as its engine: same speed as Splash direct. → [runtimes](findings/runtimes.md)
- Harness CLIs moved outside the repo after a model followed a documentation path into the private grader folder
  (run discarded; earlier sessions audited clean).

## 2026-11-26

- Splash 1.7.3: same speed.
- Inkling-2-Mini-Fast: same answers in a quarter of the thinking time; Q8 is the agent pick. → [models](findings/models.md)
- Review of the benchmarks: speed results are solid, quality results are not. Next: a public bug-fix suite.

## 2026-11-27

- Bug-fix suite: 21 recent upstream bugs, hidden tests, `--jobs 4`. → [bench/bugfix](../bench/bugfix/README.md)
- First screens: Inkling-Fast Q8 19/21, KAT-Ornith 17, KAT-Coder 14, pi-adapted 14.

## 2026-11-28

- Screens: Tiel-Coder 18/21, Inkling-Fast IQ4_NL-16GB 16. Stopped early as too slow or failing: Bonsai, Coder390,
  HauhauCS, Gemma 4 12B, the 27B GSQ. → [models](findings/models.md#real-bugs-the-bug-fix-suite)
- Strata 0.2.23: prompt reuse on tool turns works on Metal; drafter and speed mode are M5 Max only. → [runtimes](findings/runtimes.md)
- `harness_bench.py` now kills the agent's process group (runaway test scripts had grown to 66 GB).

## 2026-11-29

- Bonsai 2.5 PQ2_0 run in full: 17/21 at 7.5 GB. The too-slow rule now judges after 12+ attempts.
- Second runs: Tiel 18 + 18, KAT-Ornith 17 + 19, Inkling-Fast Q8 19 + 16. Three-way tie.

## 2026-11-30

- Hard set of 11 bugs: KAT-Ornith 11/22, Tiel 10, Inkling-Fast Q8 5, Bonsai 3, MiMo 9B 2. → [models](findings/models.md#hard-set-11-harder-bugs)
- Grading now runs pytest in its own process group (parallel sqlglot grading had pushed swap to 40 GB).

## 2026-12-01

- New [`sprint/`](../sprint/README.md): pi extension, logging proxy, prompt addition. Against the extension alone,
  KAT-Ornith: main 17 vs 15 solved at 4.5 vs 5.5 min; hard 8 vs 6 at 12.7 vs 19.3 min.
- Comparisons now run one attempt at a time: side-by-side arms share decode lanes and hide token savings.
- Caveling-2-Mini: level on the main set, 6/11 on the hard set. KAT-Ornith stays.

## 2026-12-02

- Observation masking: prompts half the size, 4/11 against 8/11. No-go.
- Frontier bar on the hard set (Claude Code): Haiku, Sonnet, Opus 10/11 each at 4.5, 2.4, 4.5 min per solved bug.

## 2026-12-03

- Flint 1.1 copied two fixes from upstream copies on disk. Every attempt now runs under `sandbox-exec`; earlier
  runs audited clean. Sandboxed: Flint 7/11 at 21.2 min; KAT-Ornith 9/11 at 11.7.
- Stock OpenCode and Claude Code on Flint 1.1: 5/11 each. pi + sprint config stays.
- Splash 1.7.5: no engine gain. MiniCPM5-15B: too slow at depth, not run.

## 2026-12-04

- **Qwen4-35B-A3B** (UD-Q4_K_M, Splash 1.7.6): hard set 9/11 three times (10.3–12.3 min per solved bug), main set
  19 + 20 of 21 (2.6–2.7 min). New best. Slower engine than KAT-Ornith (135 vs 176 tok/s), fewer steps.
  → [models](findings/models.md#qwen4-35b-a3b-2026-12-04)
- Qwen4 UD-IQ4_XS: 22–32% faster decode, more steps, 8/11 twice. Q4_K_M stays.
- Engines for Qwen4 on the same replayed prompts: Splash 99–289 tok/s, oMLX 0.8.5 with MTP 66–91, llama.cpp
  master 55–89, Strata does not load it. A public 319 tok/s figure was an RTX 3090 with CUDA-only patches.
- Code-finding preflight not built: the agent names the right file a median of 4 s in. Half of attempt time is
  one-off Python probes.

## 2026-12-05

- Qwen4 on the other benches, one run each: security 18/18; Cline 58 s · 9/9 · 7 of 8 issues; pi 46 s · 9/9 · 5;
  long session 4/4 in 353 s (fastest); 100K read at 2,404 tok/s, 250K in 1.9 min, recall 8/8 at both.
  → [models](findings/models.md), [long-context](findings/long-context.md)
- Strata 0.2.27 with its new Qwen4 engine: Balanced tier + MTP 69–110 tok/s decode and 340–540 tok/s prompt
  read (Splash 99–289 and 2.2–5.3K). The Unsloth GGUF path swapped to 14.5 GB. → [runtimes](findings/runtimes.md)
- Stock Qwen Code CLI 0.29.4 with Qwen4 on the hard set: 5/11 at 29.1 min per solved bug (pi + sprint config:
  9/11 at 10.3–12.3). → [models](findings/models.md#qwen4-35b-a3b-2026-12-04)
- TensorFold 1.3.10 with its Qwen4 TFQ Ultra pack: 12–14 tok/s decode, 26 tok/s prompt read. Not usable yet.
  → [runtimes](findings/runtimes.md)
- Muse-Glimmer-30B oQ4 on oMLX: 17 tok/s wall-clock, mini-eval 10/10 in 645 s. Too slow for agents.
- All three removed from disk; results kept so they are not repeated.
- New uncensored category: SC117 abliterated Qwen4 UD-IQ4_XS 6/11 at 16.4 min (stock 8/11); UD-Q4_K_M slower
  than stock on its first four bugs, stopped. → [models](findings/models.md#uncensored-and-abliterated-builds-2026-12-05)
- Swift-Inkling-2-Mini Q8_0: 5 of 9 hard bugs in 116 min, stopped.
- Looped-Qwen4 adapter on sushi 1.9.2: 47–63 tok/s (82–100 without the loop), 1 of 4 hard bugs, stopped.
  → [runtimes](findings/runtimes.md)
- Qwen4 hard set at a 30-minute limit: 10/11 at 10.8 min per solved bug (9/11 at 15 min). `run_bugfix.sh` takes
  `TIMEOUT`.
- Persistent Python session tool measured and not built: probes run in 0.52 s (3.5% of wall time); at most ~8%.
  → [sprint plan](../sprint/PLAN.md)

## 2026-12-06

- Splash 1.7.7: follow-up turns start 0.1 s sooner (0.29 s against 0.36–0.41), decode unchanged; Qwen4 hard set
  8/11 at 13.6 min in one run. No measurable gain. → [runtimes](findings/runtimes.md)
- Looped-Qwen4 on Splash 1.7.7 (`--loop-adapter`, three passes): 4 of 4 quick hard bugs in 29.1 min (stock
  16.2–20.8), 84 tok/s against 133–142. No loop.
- **Qwen4 ISTA GSQ-RCO IQ3_S** (3.50 bpw, released today) on Splash 1.7.7: hard set 10/11 at 10.0 min per solved
  bug, then 10/11 at 8.9; main set 19/21 at 2.3 min. 154–159 tok/s, 5 GB less memory than UD-Q4_K_M. New best. The lookup table's precision
  (Unsloth 4.5-bit against the lab's Q8_0) changed neither speed nor drafter acceptance.
  → [models](findings/models.md#qwen4-35b-a3b-2026-12-04)
- Qwen4 GSQ-RCO IQ3_XXS: 165 tok/s (IQ3_S 154), hard set 9/11 at 10.6 min, experts 12.9 GB. The smaller option;
  IQ3_S stays the default.
- Docs tidied: Qwen4 variants in one table, sprint experiments grouped by kind, engine findings shortened.
- Read how OpenCode 2.4.5, goose and oh-my-pi are built. None names a language in its prompt, and their guards
  (edit repair, loop detectors, call repair) target failures Qwen4 rarely makes: 5 of 306 edits failed, no
  malformed or repeated call in 2,857 tool calls. → [harnesses](findings/harnesses.md#how-other-harnesses-are-built-source-read-2026-12-06)
- Second main-set baseline for IQ3_S: 20/21 in 57 min (19/21 in 44 before).

## 2026-12-07

- **Harness search on the pi extension** (main set to pick, hard set held out, Qwen4 IQ3_S): three opt-in
  policies. `snapshot` (project summary up front) 18/21 in 52 min and `suite` (no whole-suite pytest) 20/21 in
  49 min with 12–17% more requests: both no-go. `passnote` (a note after a passing test run that follows an
  edit): main 19/21 in 37 min, hard 9/11 in 78 min against 10/11 in 89–100, requests −8 to −23%. Faster, but one
  main-set miss follows a note, so it stays opt-in until a second run.
  → [harnesses](findings/harnesses.md#searching-our-own-harness-2026-12-06-to-12-07)
- pi 1.6.0 → 1.8.0; the bench now tracks pi's latest release. Main-set baseline on 1.8.0: **21/21** in 51 min
  (2.4 min per solved bug; on 1.6.0: 19 in 44, 20 in 57), 738 requests, 148 tok/s. The first clean main set for
  a local model; within one solve of the earlier runs, so no measurable change from the upgrade.
- **`passnote`, second run on both sets:** main 19/21 in 48 min (first run 37; baselines 44–57), hard 9/11 in
  72 min (first run 78; baselines 89–100). Four runs solve 56 of 64 against 80 of 85 for the baselines. The note
  does what it was built for (time after the first passing test run: 26–36% of the total down to 2–13%), but two
  misses came seconds after a note on bugs every baseline solved. It stays opt-in; the stricter variant is
  dropped (47 of 56 notes already followed the agent's own reproduction).
  → [harnesses](findings/harnesses.md#searching-our-own-harness-2026-12-06-to-12-07)
- Qwen4 IQ3_S with Unsloth's 11.5 GB lookup table in place of the lab's 21.8 GB one: hard set 10/11 in 95 min at
  152 tok/s, the same as with the larger table. Either works; the smaller saves 10 GB of disk.
- Qwen4 IQ3_S on the other benches (one run each): security 18/18, long session 4/4 in 330 s (UD-Q4_K_M 353 s),
  250K read in 1.9 min with 8/8, speed bench 186 tok/s and 10/10. Review task: 7 of 8 issues with Cline and
  with pi, in 140 s and 81 s (UD-Q4_K_M: 7 and 5 in 58 s and 46 s). Nothing lost against the larger build.
  → [models](findings/models.md#qwen4-35b-a3b-2026-12-04)
- Qwen4 IQ3_XXS, main set and a second hard-set run: 19/21 in 49 min and 8/11 in 86 min (174 tok/s). With the
  first hard run, 36 of 43 against IQ3_S's 90 of 96; faster decode, slower per solved bug. One attempt repeated
  a shell command 1,440 times until the limit. IQ3_S stays the default.

## Open threads

- [ ] Second runs of Qwen4 on the Cline, pi and long-session tasks; Tiel-Coder in the sprint setup.
- [ ] A lower thinking cap on follow-up turns for Qwen4 (thinking is two thirds of output).
- [ ] Bug-fix tasks beyond Python: the suite and the harness tuning are Python and pytest only.
- [ ] Qwen4 four-bit MLX weights on Splash against the GGUF builds.
- [ ] Harder long session: every model fixes 4/4.
- [ ] Harder security set: every model scores 16–18/18.
- [ ] LiveCodeBench with a 64–96K answer limit.
- [ ] More models: Qwen3-Coder-30B-A3B, GigaChat 4 37B-A4B, LongCat-Flash-Lite-Sparse,
  Kimi-Linear, NariQ 3-bit once a stock runtime loads it.
- [ ] LM Studio and mlx-lm on the same models; session stats for oMLX and DSpine logs.
- [ ] Splash: Inkling tool call returned as text once; report upstream with a repro.
- [ ] Memory-bandwidth roofline: GB read per token against measured tok/s.
