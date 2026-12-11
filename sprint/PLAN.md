# sprint plan and run log

Metric: wall time per solved task on the bug-fix suite, solve rate not lower. Verdicts and lessons:
[README.md](README.md). The day-by-day log this page replaces is in the Git history (before 2026-12-04).

## Status (2026-12-07)

- **Best setup:** Qwen4-35B-A3B ISTA GSQ-RCO IQ3_S (either lookup table: the lab's Q8_0 or Unsloth's 11.5 GB
  one), Splash 1.7.7, RadixArk DFlash2 drafter, pi 1.8.0 + sprint config (extension, `prompts/fast.md`,
  `--policy adaptive:8192/1024`), sandboxed, one attempt at a time.
- **Result:** main set 19, 20 and 21 of 21 at 2.3, 2.9 and 2.4 min per solved task (the 21 on pi 1.8.0); hard set
  20/22 (10 + 10) at 10.0 and 8.9 min.
- **Harness search:** of three new opt-in policies only `passnote` is faster, and after a second run on both
  sets it stays opt-in: hard 78 and 72 min against 89–100, main 37 and 48 against 44–57, but 19, 19 and 9, 9
  solved against 19–21 and 10, 10.
- **Smaller build, not the default:** IQ3_XXS decodes 7–13% faster but solves fewer: hard 9 and 8 of 11
  (IQ3_S 10, 10, 10), main 19 of 21 with one attempt stuck repeating a call.
- **Before it:** Unsloth UD-Q4_K_M: main 39/42 at 2.6–2.7 min; hard 27/33 at 10.3–12.3 min (8/11 on Splash 1.7.7).
- **Engine question closed:** Splash is ~2× llama.cpp master and oMLX for Qwen4 on this Mac. A public 319 tok/s
  figure came from an RTX 3090 with CUDA-only patches.

## Runs

All through pi unless noted. `jobs` is attempts at once. tok/s is the weighted decode speed from the Splash log.

| Date | Label | Setup | Solved | Min per solved | Total min | At cap | tok/s | Requests |
|---|---|---|---|---|---|---|---|---|
| 11-30 | base-main | KAT-Ornith, no policies, jobs 4 | 17/21 | 11.5 | 196 | 7 | 119 | 731 |
| 12-01 | hygiene-a / -b | none vs extension, side by side | 15 / 17 of 21 | 11.6 / 10.1 | | 7 / 6 | | |
| 12-01 | budget4k-a / -b | thinking cap 8K vs 4K | 16 / 17 | 10.9 / 10.3 | | 4 / 6 | | |
| 12-01 | prompt-a / -b | without vs with `fast.md` | 17 / 16 | 9.9 / 10.1 | | 7 / 5 | | |
| 12-01 | adaptive-a / -b | flat vs adaptive thinking budget | 15 / 17 | 11.1 / 10.1 | | 4 / 7 | | |
| 12-01 | seq-combo-a / -b | extension vs sprint config, jobs 1, main | 15 / 17 | 5.5 / 4.5 | 82 / 76 | 2 / 1 | | |
| 12-01 | seq-hard-a / -b | same pair, hard | 6 / 8 of 11 | 19.3 / 12.7 | 116 / 101 | 4 / 3 | | |
| 12-02 | cave-main | Caveling-2-Mini, sprint config | 18/21 | 4.6 | 84 | 1 | 76 | 813 |
| 12-02 | cave-hard | Caveling-2-Mini | 6/11 | 20.2 | 121 | 4 | 71 | 679 |
| 12-02 | mask-hard-a / -b | without vs with observation masking | 8 / 4 | 14.8 / 28.2 | 118 / 113 | 3 / 5 | | |
| 12-02 | frontier-haiku / -sonnet / -opus-hard | Claude Code, cloud, no web | 10 each | 4.5 / 2.4 / 4.5 | 45 / 24 / 45 | 0 | | |
| 12-03 | flint11-hard | Flint 1.1, **not sandboxed** (2 solves copied) | 8/11 | 19.3 | 154 | 9 | 113 | 1172 |
| 12-03 | flint11-clock-hard | Flint 1.1, sandboxed, clock | 7/11 | 21.2 | 149 | 5 | 106 | 996 |
| 12-03 | flint11-opencode-hard | Flint 1.1, stock OpenCode | 5/11 | 32.6 | 163 | 10 | 105 | 1323 |
| 12-03 | flint11-claude-hard | Flint 1.1, stock Claude Code | 5/11 | 30.4 | 152 | 9 | 107 | 1379 |
| 12-03 | kat-sandbox-hard | KAT-Ornith, Splash 1.7.4, sandboxed | 9/11 | 11.7 | 106 | 2 | 178 | 1508 |
| 12-03 | kat-splash175-hard | KAT-Ornith, Splash 1.7.5 | 7/11 | 14.3 | 100 | 2 | 174 | 1601 |
| 12-04 | qwen4-hard | Qwen4 UD-Q4_K_M, Splash 1.7.6 | 9/11 | 10.3 | 93 | 2 | 135 | 903 |
| 12-04 | qwen4-hard-2 | same | 9/11 | 12.3 | 110 | 5 | 136 | 1089 |
| 12-04 | qwen4-clock-hard | same + clock | 9/11 | 10.6 | 95 | 2 | 142 | 1124 |
| 12-04 | qwen4-iq4xs-clock-hard | Qwen4 UD-IQ4_XS + clock | 8/11 | 12.1 | 97 | 1 | 166 | 1251 |
| 12-04 | qwen4-iq4xs-hard | Qwen4 UD-IQ4_XS | 8/11 | 15.8 | 126 | 4 | 179 | 1406 |
| 12-04 | qwen4-main | Qwen4 UD-Q4_K_M, main | 19/21 | 2.7 | 52 | 0 | 131 | 741 |
| 12-04 | qwen4-main-2 | same | 20/21 | 2.6 | 53 | 0 | 145 | 874 |
| 12-05 | qwen4-qwencode-hard | Qwen4 UD-Q4_K_M, stock Qwen Code CLI 0.29.4 | 5/11 | 29.1 | 146 | 8 | 128 | 692 |
| 12-05 | qwen4-ablit-sc117-iq4xs-hard | SC117 abliterated Qwen4 UD-IQ4_XS | 6/11 | 16.4 | 99 | 4 | 144 | 1007 |
| 12-05 | qwen4-ablit-sc117-q4km-hard | SC117 abliterated Qwen4 UD-Q4_K_M, stopped after 4 | 3/4 | 13.5 | 40 | 1 | 157 | 405 |
| 12-05 | swift-inkling2-q8-hard | Swift-Inkling-2-Mini Q8_0, stopped after 9 | 5/9 | 23.2 | 116 | 5 | 66 | 643 |
| 12-05 | qwen4-sushi-loop3-hard | Qwen4 STQ 4bpw, sushi 1.9.2, three-pass loop, stopped after 4 | 1/4 | 47.9 | 48 | 2 | 60 | 142 |
| 12-05 | qwen4-30min-hard | Qwen4 UD-Q4_K_M, 30-min limit | 10/11 | 10.8 | 108 | 1 | 136 | 984 |
| 12-06 | qwen4-splash177-hard | Qwen4 UD-Q4_K_M, Splash 1.7.7 | 8/11 | 13.6 | 109 | 4 | 133 | 1010 |
| 12-06 | qwen4-loop3-splash-quick | Qwen4 UD-Q4_K_M, Splash 1.7.7, three-pass loop, 4 quick bugs | 4/4 | 7.3 | 29 | 0 | 84 | 218 |
| 12-06 | qwen4-gsq-iq3s-hard | Qwen4 ISTA GSQ-RCO IQ3_S + its Q8_0 table, Splash 1.7.7 | 10/11 | 10.0 | 100 | 4 | 154 | 1017 |
| 12-06 | qwen4-gsq-iq3s-hard-2 | same | 10/11 | 8.9 | 89 | 1 | 155 | 946 |
| 12-06 | qwen4-gsq-iq3s-main | same, main | 19/21 | 2.3 | 44 | 0 | 159 | 725 |
| 12-06 | qwen4-gsq-iq3xxs-hard | Qwen4 ISTA GSQ-RCO IQ3_XXS + Q8_0 table, Splash 1.7.7 | 9/11 | 10.6 | 96 | 2 | 165 | 1043 |
| 12-06 | qwen4-gsq-iq3s-main-2 | Qwen4 GSQ-RCO IQ3_S, main, second baseline | 20/21 | 2.9 | 57 | 0 | 144 | 698 |
| 12-06 | qwen4-gsq-iq3s-main-snapshot | same + `snapshot` | 18/21 | 2.9 | 52 | 0 | 142 | 718 |
| 12-07 | qwen4-gsq-iq3s-main-suite | same + `suite` | 20/21 | 2.4 | 49 | 0 | 149 | 814 |
| 12-07 | qwen4-gsq-iq3s-main-passnote | same + `passnote` | 19/21 | 2.0 | 37 | 0 | 159 | 644 |
| 12-07 | qwen4-gsq-iq3s-hard-passnote | same + `passnote`, hard (held out) | 9/11 | 8.7 | 78 | 1 | 146 | 788 |
| 12-07 | qwen4-gsq-iq3s-main-pi18 | same, no opt-in policy, **pi 1.8.0** (rows above: 1.6.0) | 21/21 | 2.4 | 51 | 1 | 148 | 738 |
| 12-07 | qwen4-gsq-iq3s-main-passnote-2 | same + `passnote`, second run, pi 1.8.0 | 19/21 | 2.5 | 48 | 1 | 149 | 718 |
| 12-07 | qwen4-gsq-iq3s-hard-passnote-2 | same + `passnote`, hard, second run, pi 1.8.0 | 9/11 | 8.0 | 72 | 0 | 151 | 763 |
| 12-07 | qwen4-gsq-iq3s-smalltable-hard | IQ3_S with Unsloth's 11.5 GB lookup table, no opt-in policy, pi 1.8.0 | 10/11 | 9.5 | 95 | 3 | 152 | 857 |
| 12-07 | qwen4-gsq-iq3xxs-main | IQ3_XXS + Q8_0 table, main, pi 1.8.0 | 19/21 | 2.6 | 49 | 1 | 311* | 2238* |
| 12-07 | qwen4-gsq-iq3xxs-hard-2 | IQ3_XXS + Q8_0 table, hard, second run, pi 1.8.0 | 8/11 | 10.7 | 86 | 2 | 174 | 1193 |
| 12-10 | gsqxxs-base-main | IQ3_XXS + Q8_0 table, main, **Splash 1.8.0, pi 1.9.0, Inco DFlash2** (rows above: 1.7.7, 1.8.0, RadixArk) | 18/21 | 6.2 | 111 | 2 | 152 | 989 |
| 12-10 | gsqxxs-omp-main | same + omp-v3 LoRA merged (Q8_0) | 19/21 | 5.7 | 109 | 2 | 136 | 798 |
| 12-10 | gsqxxs-leanqwen-main | same + LeanQwen tensors transplanted (Q8_0) | 18/21 | 5.1 | 92 | 2 | 161 | 888 |
| 12-10 | gsqxxs-piagent-main | same + Pi-Agent v4 LoRA merged (Q8_0) | 13/21 | 11.3 | 147 | 5 | 147 | 719 |
| 12-11 | gsqxxs-leanqwen-hard | LeanQwen transplant, hard | 6/11 | 22.0 | 132 | 6 | 111 | 657 |
| 12-11 | gsqxxs-base-hard | IQ3_XXS base, hard, same 12-10 setup | 7/11 | 19.5 | 136 | 6 | 151 | 773 |
| 12-11 | gsqxxs-base-main-radix | base, main, Splash 1.8.0 + pi 1.9.0 + **RadixArk** drafter | 21/21 | 4.0 | 85 | 1 | 100 | 787 |
| 12-11 | gsqxxs-base-main-pi180 | base, main, Splash 1.8.0 + **pi 1.8.0** + Inco drafter | 19/21 | 4.3 | 82 | 1 | 94 | 808 |
| 12-11 | gsqxxs-base-main-dec7setup | base, main, the 12-07 setup again (Splash 1.7.7, pi 1.8.0, RadixArk) | 17/21 | 4.1 | 69 | 0 | 92 | 741 |
| 12-11 | gsqxxs-base-main-clean | base, main, Splash 1.8.0 + pi 1.9.0 + RadixArk, background crash loop gone | 20/21 | 3.1 | 63 | 0 | 91 | 647 |
\* One attempt (sqlglot-9330) repeated one shell command 1,440 times until the limit: 1,493 of the requests and
the speed figure come from it. Outside it: 745 requests, and 162 tok/s on the proxy's clock (IQ3_S main runs:
138–150 on that clock, which reads 5–6% below the Splash log).
**2026-12-10 setup change:** pi 1.9.0 (harness and global), Splash 1.8.0, Inco DFlash2 drafter, and **jobs 4**
(12-07 and earlier IQ3 rows ran jobs 1). Total min and tok/s are not comparable across that line: Total min sums
each attempt's own time, and tok/s is per request, which both drop when four attempts share the GPU. Wall clock
is the fair measure: 12-07 IQ3_XXS main took 50 min wall (jobs 1, 143-165 tok/s aggregate); 12-11 clean took
18.5 min wall (jobs 4, ~3 requests decoding at once, 243 tok/s aggregate), 2.7x faster.
The one real slowdown: pi 1.9.0 + Inco together make requests wait on each other (Splash claim wait ~2.5 s per
request, TTFT p50 1.0 s against 0.2 s): 12-10 base main 30.8 min wall against 18.5-21.2 min with either swapped
(12-11 isolation rows; dec7setup row ran jobs 4, so it is not the 12-07 run repeated). One request at a time the
two drafters decode the same (strict bench seeds 1-3, two alternating rounds: RadixArk 177/182 tok/s, Inco
175/180), so the default setup went back to the RadixArk drafter (12-11). A background app's crash loop (12-11 night,
removed 05:40) changed little: aggregate 224-255 tok/s during it, 243 after.

Qwen4 failures: IQ3_XXS: hard networkx-8938 and sympy-31087 (both runs), sqlglot-9293 (run 2); main sqlglot-9330
(the loop) and networkx-8936. IQ3_S: hard networkx-8938 (every run, either table), sympy-31087 (`passnote` run 1) and sqlglot-9364
(`passnote` run 2); main black-5686 and black-5634 (run 1), sympy-31182 (run 2), black-5686 and sympy-31181
(`passnote` run 1), black-5686 and black-5634 (`passnote` run 2), black-5634 (`suite`),
sqlglot-9330, black-5686 and networkx-8936 (`snapshot`). Q4_K_M: hard networkx-8938
and sympy-31087 (every 1.7.6 run); main isort-2750 and black-5686 (run 1),
black-5634 (run 2). Audits: every search outside the attempt's folder was blocked.

## Measurements worth keeping

- **Time split, 22 KAT-Ornith hard attempts** (each step with the model time that led to it): one-off `python -c`
  probes 51% (68 per attempt, 4.2 s each), shell
  reads and searches 16%, file reads 9%, pytest 9%, source edits 9%. The right file is named a median of 4 s in;
  the first source edit comes at ~200 s. 84% of turns carry one tool call.
- **Wall time, Qwen4 runs:** model 83–92%, tools 8–17%. About 4.3–5.2 s and 550–590 output tokens per request.
- **Qwen4 speed replays** (one captured request cut to 2K/14K/45K/81K prompt tokens, decode tok/s):
  Splash Q4_K_M 173–289 / 109–114 / 147–153 / 99–102; Splash IQ4_XS 188–199 / 115–117 / 176–178 / 120–128;
  oMLX 0.8.5 oQ4e-mtp 91 / 78–82 / 43–82 / 66–73; llama.cpp master 74–77 / 61 / 67 / 55, with MTP
  (`--spec-draft-n-max 2`) 88 / 63–66 / 86–88 / 62. Prefill: Splash 2.2–5.3K tok/s, oMLX 2.3–3.7K, llama.cpp
  0.9–2.1K. Splash speed follows accepted tokens per draft cycle (2.7–8.2).
- **Tool time, three Qwen4 hard runs:** model output 87.9% of wall time, pytest 7.7% (3.9 s a run), Python probes
  3.5% (1,179 probes, 0.52 s each). Probe code is 12.8% of output and half its lines repeat an earlier probe, so a
  persistent Python session saves at most ~8% of wall time: less than the spread between runs. Not built.
  About 1,460 characters of thinking precede each probe; thinking is two thirds of output.
- **Qwen4 GSQ-RCO IQ3_S replay** (same cuts, Splash 1.7.7): 105–138 tok/s with the lab's Q8_0 table, 102–143 with
  Unsloth's 4.5-bit table; 2.4–3.6 tokens per cycle either way. In the hard-set run: 154 tok/s, 4.7 per cycle.
  The replay is a poor predictor of session speed for this build.
- **IQ3_XXS against IQ3_S, back-to-back replay:** experts 12.9 vs 14.3 GB; step cost at 16 rows 21.9 vs 23.6 ms;
  average over 11 requests 125 vs 116 tok/s; 2.5–3.1 vs 2.6–2.9 tokens per cycle. In the hard-set runs: 165 and 174
  vs 152–155 tok/s. Replays rank the two builds correctly but read ~25% low.
- **Failure modes other harnesses guard against, three IQ3_S runs** (2,857 tool calls): 5 of 306 edits failed to
  match, 0 malformed calls, 0 identical consecutive calls, 3 shell timeouts, 5 repeated reads. Tool results are
  half shell output, half file reads. Edit repair, loop detectors and call repair would save almost nothing.
- **Harness search, IQ3_S** (main set to pick, hard set held out): of `snapshot`, `suite` and `passnote`, only
  `passnote` was faster. Two runs per set: hard 78.2 and 71.7 min against 99.7 and 88.6 (requests −17 to −25%);
  main 37.1 and 48.1 against 44.3, 57.2 and 51.1 (the second inside the baseline range). Solved 56 of 64
  against 80 of 85. `snapshot` and `suite` were each slower than both baselines on 8 of 21 bugs. All three
  stay opt-in. → [harnesses](../docs/findings/harnesses.md#searching-our-own-harness-2026-12-06-to-12-07)
- **Time after the first clean test pass that follows a source edit** (from the transcripts): without the note
  36% of main-set time (median 16 s) and 26% of hard-set time (median 126 s; the agent edits source again in 12
  of 19 attempts). With `passnote` 2% and 13% (median 1 s and 4 s). Per run: main 14–21 min → 1; hard 21–26
  → 3 and 17. The time before that pass, which the note cannot touch, ran 30–47 min across the five main-set
  runs: as large as the gain, so whole-run totals need more than two runs to show it.
- **Standard speed bench, Qwen4:** Q4_K_M 174 tok/s, long answer 12.6 s, mini-eval 10/10; IQ3_S 186 tok/s,
  11.4 s, 10/10.
- **Best-of-N in parallel would not cut wall time:** 4 lanes make each attempt ~2.2× slower; the faster of two
  runs is ~0.8× the mean. A shorter time cap does not help either: solves cluster near the 15-minute end.
- **Drafting from earlier text:** prompt lookup could copy 41% of the output, every earlier answer 45%.
- **Thinking caps:** output above a 4K per-request cap is 2–4% of all output; above 1K, 23–26%.

## Open

Next, in order (Qwen4 GSQ-RCO IQ3_S, the current best):

1. [ ] A lower thinking cap on follow-up turns (`adaptive:8192/512`): thinking is 72–76% of output characters,
   and caps were only compared on KAT-Ornith.

Done 2026-12-06 and 12-07:

- Second and third main-set runs: 20/21 in 57 min, 21/21 in 51 (pi 1.8.0), after 19/21 in 44.
- IQ3_XXS, first hard-set run: 9/11 at 165 tok/s.
- IQ3_XXS, main set and second hard-set run: 19/21 in 49 min and 8/11 in 86 min at 174 tok/s. Over three runs
  36 of 43 against IQ3_S's 90 of 96 (chance gives a gap that size one time in nine); sympy-31087 missed in both
  hard runs (IQ3_S solved it in 3 of 3 without `passnote`). Time per solved hard bug 10.6 and 10.7 min against
  8.9–10.0: the faster decode does not pay for the lost solves. Not the default; it stays the pick when memory
  is tight. One main-set attempt looped on an identical call 1,440 times; IQ3_S has never repeated a call
  back-to-back. A repeat guard in the extension is not built: one event in 43 attempts of a build we do not use.
- Unsloth's 11.5 GB lookup table in place of the lab's 21.8 GB one: the hard set holds, 10/11 in 95 min at
  152 tok/s (89–100 min and 154–155 with the larger table), same single miss. Either table works; the smaller
  one saves 10 GB of disk, and someone who has Unsloth's Qwen4 files already has it.
- The other benches on IQ3_S (one run each): security 18/18, long session 4/4 in 330 s, 250K read in 1.9 min
  with 8/8 recalled, speed bench 186 tok/s and 10/10. Review task: 7 of 8 issues with both Cline (140 s) and pi
  (81 s); UD-Q4_K_M found 7 and 5 in 58 s and 46 s.
- `passnote`, second run on both sets: 19/21 in 48 min and 9/11 in 72 min. Four runs solve 19, 19, 9, 9 against
  19, 20, 21 and 10, 10: about one solve lower each time, so it stays opt-in. The stricter note (only after the
  agent's own reproduction) is dropped: 47 of 56 notes already followed one, including both misses that came
  seconds after a note (sympy-31181, sqlglot-9364).

Later:

- [ ] Qwen4 four-bit MLX weights on Splash (`mlx-community/Qwen4-35B-A3B-4bit`, about 20 GB) against the GGUF
  builds: speed replay first. A public M5 Max chart shows Splash at 196 tok/s on text and 357 on code with
  four-bit MLX + DFlash2; untested here, and the chart does not name the model.
- [ ] Bug-fix tasks in other languages (TypeScript, Go, Rust). Every task is Python graded by pytest, so
  `fast.md` and the opt-in `snapshot`, `suite` and `passnote` policies are tuned to Python and unproven
  elsewhere. Until then, treat harness results as Python results.
- [ ] Which part of `fast.md` does the work.
- [ ] Tiel-Coder in the sprint setup, for a like-for-like row.
- [ ] A drafter trained on the agent's own output: largest possible decode gain, largest effort.

Closed: persistent Python session tool (not built, at most ~8% for Qwen4); Qwen4 UD-Q4_K_M on the long session and
review task (4/4 in 353 s; Cline 7 of 8 issues in 58 s).

## Operating notes

- One model and one run at a time; watch swap. `run_bugfix.sh` refuses to start while another server runs.
- pi tracks its latest release (1.8.0 since 2026-12-07; 1.6.0 before). Upgrade between comparisons, never
  during one, then rerun one main-set baseline.
- Splash is a supervisor (`server.server`) plus an engine (`serve-native`); stop both, supervisor first.
- oMLX's process title is `omlx-server`; stop it by PID. Its Qwen4 MLX build needs `xgrammar` and Trust Remote Code.
- Strata 0.2.27 serves Qwen4: `strata launch --family qwen4-35b-a3b --model balanced --context 64k --vision off
  --no-tui --yes` (its tested Mac recipe, MTP on). The Unsloth GGUF sizes swap heavily. Stop: `strata launch --stop`.
- Tried and removed, do not repeat without a new release (results in the runs table and
  [README](README.md#what-was-tried)): Qwen Code CLI 0.29.4 (adapter in commit `a1e38ba`), TensorFold 1.3.10,
  Muse-Glimmer-30B on oMLX, SC117 abliterated Qwen4, Swift-Inkling-2-Mini Q8_0, the Looped-Qwen4 adapter.
- Sushi: `sushi serve --model <pack> --port 8000 --no-vision [--loop <adapter dir> --loop-depth 3]`; one process,
  stop by PID; it ignores `thinking_token_budget`. Splash 1.7.7 takes the adapter with `--loop-adapter <dir>`.
- Homebrew llama.cpp 1.1.0 cannot load Qwen4; master is built in `.local/tools/llama.cpp-master`.
- Transcripts stay in the sandbox folder; `results/` holds counts only.
