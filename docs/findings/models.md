# Which local model for coding on a 48 GB Mac?

**Answer as of 2026-12-06.** M5 Pro (20-core GPU, 48 GB). Models ran on [Splash](runtimes.md), or on llama.cpp where
Splash has no drafter for them ([methodology](../methodology.md), [setup](../guides/splash.md)).

| Use | Pick | Why |
|---|---|---|
| Fixing real bugs | **Qwen4-35B-A3B**: ISTA GSQ-RCO IQ3_S (16.6 GB + a 21.8 or 11.5 GB table on disk), or Unsloth UD-Q4_K_M | IQ3_S: 60 of 63 on the main set (19, 20, 21), 20 of 22 on the hard set, the fastest per solved bug, 5 GB less memory. Tighter on memory: IQ3_XXS (15.5 GB), 1.4 GB less again and 7–13% faster decode, but fewer solves: 19 of 21, and 9 and 8 of 11 on the hard set. UD-Q4_K_M: 39 of 42 and 27 of 33. Then KAT-Ornith-HERO or Tiel-Coder (36 of 42 each). Under 10 GB: Ternary Bonsai 2.5 (17 of 21, but 3 of 22 on the hard set) |
| Long agent sessions and review | **Qwen4-35B-A3B** (GSQ-RCO IQ3_S or UD-Q4_K_M) | Long session 4/4 in 5.5 min (IQ3_S) and 5.9 min (UD-Q4_K_M), the two fastest; 7 of 8 review issues with Cline (140 s and 58 s); both read 250K in 1.9 min and score 18/18 on security. One run each |
| Most thorough review | **Qwen3.8-Flash-Next**: Swift-1.5 Q2_0 (66.5 GB), ISTA Q2_0 (66 GB) or Coder (58 GB) | 8 of 8 issues in both Cline runs (Q2_0), at 280–350 s per session; 4/4 in the long session in 20–23 min |
| Long sessions in pi, fastest | **Qwen3.8-27B-pi-adapted** (Q4_K_M, 15 GB), thinking off | The same 4 bugs in 8.6 min (Flash-Next 20–23 min) with a third of the requests. Reviews weaker: 4–5 of 8 |
| Fast agent for short tasks, 22 GB | **KAT-Ornith-HERO-35B-A3B** (i1-Q4_K_M, 21.7 GB) | 235 tok/s; 6 of 8 issues in both Cline runs (52–79 s). Qwen4 matches the time and finds 7, at 35 GB |
| Dense model, contexts under ~64K | **Qwen3.8-27B GSQ-RCO IQ3_S** (11.8 GB) | 96 tok/s, 75 at 100K; 13 min to read 250K; too slow on real bugs |
| Quick edits and commits | **Flint** or **Qwopus3.6-Coder** | Cline sessions of 42–63 s, but 1–4 issues |
| Fewer refusals | **HauhauCS Qwen3.6-35B-A3B Aggressive** | 242 tok/s, security score equal to the best coders; fixes few real bugs |
| Inkling-2-Mini | **Lucebox Inkling-2-Mini-Fast UD-Q8_K_XL** (22.9 GB), thinking on | Thinks a quarter as long as base: Cline 75–83 s against 361 s. IQ4_NL-16GB is faster for chat |

**Trust.** Speed gaps of 2× or more repeat across runs. The bug-fix suite is the best quality evidence; gaps of up
to 3 tasks are noise. Review-issue counts come from one private project with 1–2 runs. The mini-eval, security check
and long session are saturated.

## Real bugs: the bug-fix suite

21 bugs fixed upstream in October–November 2026, one agent turn each in pi, graded by upstream's hidden tests
([bench/bugfix](../../bench/bugfix/README.md)), 15 min per attempt. Rows without a note ran 4 attempts at once on
Splash 1.7.3–1.7.4; the Qwen4 row ran one at a time in the tuned setup ([below](#qwen4-35b-a3b-2026-12-04)), which
makes its times shorter than a like-for-like run would. "Limit" counts attempts that ran the full 15 min. A screen
stops at the 5th failed task, or as too slow when 60% of the first 12+ attempts run out of time ("old rule": 4 of
the first 6).

| Model | Solved | 95% interval | Limit | Median time |
|---|---|---|---|---|
| **Qwen4-35B-A3B UD-Q4_K_M**, tuned pi setup, one attempt at a time, Splash 1.7.6 (2026-12-04, [below](#qwen4-35b-a3b-2026-12-04)) | **39/42** (19 + 20) | 81–98% | 0 | 1.5 min |
| **Qwen4-35B-A3B ISTA GSQ-RCO IQ3_S**, same setup, Splash 1.7.7, three runs (2026-12-06 and 12-07; the third on pi 1.8.0) | **60/63** (19 + 20 + 21) | 87–98% | 1 | 1.4 min |
| **Tiel-Coder-35B-A3B UD-Q4_K_XL**, thinking budget 8K | **36/42** (18 + 18) | 72–93% | 6 | 5.2 min |
| **KAT-Ornith-HERO-35B-A3B i1-Q4_K_M**, thinking budget 8K | **36/42** (17 + 19) | 72–93% | 8 | 7.4 min |
| **Inkling-2-Mini-Fast UD-Q8_K_XL**, thinking on | **35/42** (19 + 16) | 69–92% | 9 | 5.4 min |
| Inkling-2-Mini-Unbound v3 Q4_K_M (nokeepai, uncensored + Prime add-on), thinking on | 32/42 (17 + 15) | 61–87% | 8 | 7.3 min |
| **Ternary Bonsai 2.5 27B PQ2_0** (7.5 GB), reasoning effort `medium`, Splash 1.7.4 | **17/21** | 60–92% | 5 | 10.7 min |
| Inkling-2-Mini-Fast IQ4_NL-16GB, thinking on | 16/21 | 55–89% | 5 | 4.8 min |
| Qwen3.8-27B-pi-adapted Q4_K_M, thinking off | 14/21 | 45–83% | 6 | 4.6 min |
| KAT-Coder-V2.5-Dev Q4_K_M, thinking budget 8K | 14/21 | 45–83% | 5 | 6.8 min |
| Inkling-2-Mini-Prime Q4_K_M (nokeepai), thinking on | stopped at 15/20 | — | 3 of 20 | 7.1 min |
| Qwen3.8-27B-Coder390-EfficientThink, thinking budget 8K | stopped at 5/10 | — | 6 of 10 | 15 min |
| Inkling-2-Mini GSQ-RCO IQ3_S (base Inkling), thinking budget 8K | stopped at 6/7 (old rule) | — | 4 of 7 | 15 min |
| Qwen3.8-27B GSQ-RCO IQ3_S, thinking off | stopped at 4/6 (old rule) | — | 4 of 6 | 15 min |
| Ternary Bonsai 2.5 27B PQ2_0, thinking budget 8K | stopped at 4/6 (old rule) | — | 4 of 6 | 15 min |
| Ternary Bonsai 2.5 27B PTQ1_0 (1.76 bpw), PrismML llama.cpp fork + MTP, effort `medium` | stopped at 2/6 (old rule) | — | 4 of 6 | 15 min |
| HauhauCS Qwen3.6-35B-A3B Aggressive (uncensored), thinking budget 8K | stopped at 2/7 | — | 1 of 7 | 8 min |
| Gemma 4 12B agentic v2 Q8_0 (llama.cpp, 2 at once) | stopped at 0/5 | — | 4 of 5 | 15 min |

- **Qwen4 leads** in both builds, with no attempt at the limit. Tiel, KAT-Ornith and Inkling-Fast are tied behind it.
- **One run swings by up to 3 bugs** (Inkling-Fast 19 then 16, KAT-Ornith 17 then 19). Tiel was the steadiest.
- **Each solves bugs the others miss.** KAT-Ornith fixed sqlglot-9330 and black-5686 in both runs; Qwen4 is the
  first to fix black-5634 (once).
- **Bonsai 2.5 solved 17 of 21 at 7.5 GB**, slower per bug (median 10.7 min). One run.
- **Dense 27B models are too slow here**, except pi-adapted: the 27B GSQ took 5× more tool steps on the same task.
- **Uncensored and "think less" variants did worse**: Unbound v3 32/42, HauhauCS 2 of 7.
- Flash-Next is not in the table: it needs one attempt at a time, ~2 h per model.

### Hard set: 11 harder bugs

Changes across several files, or rules the agent has to work out, in sqlglot, SymPy, NetworkX, markdown-it-py,
isort and Black ([tasks-hard.json](../../bench/bugfix/tasks-hard.json)). Same grading and limit; two runs per model,
4 at once, except Qwen4.

| Model | Solved | 95% interval | Solved in both runs | Limit | Broke other tests |
|---|---|---|---|---|---|
| **Qwen4-35B-A3B ISTA GSQ-RCO IQ3_S**, same setup as the next row, Splash 1.7.7, two runs (2026-12-06) | **20/22** (10 + 10) | 72–97% | 10 tasks | 5 of 22 | 2 (in a failed attempt) |
| **Qwen4-35B-A3B UD-Q4_K_M**, tuned pi setup, one attempt at a time, Splash 1.7.6, three runs (2026-12-04, [below](#qwen4-35b-a3b-2026-12-04)) | **27/33** (9 + 9 + 9) | 66–91% | 9 tasks | 9 of 33 | 0 |
| **KAT-Ornith-HERO-35B-A3B i1-Q4_K_M**, thinking budget 8K | **11/22** (7 + 4) | 31–69% | 4 tasks | 16 of 22 | 3 |
| **Tiel-Coder-35B-A3B UD-Q4_K_XL**, thinking budget 8K | **10/22** (6 + 4) | 27–65% | 3 tasks | 16 of 22 | 2 |
| Inkling-2-Mini-Fast UD-Q8_K_XL, thinking on | 5/22 (2 + 3) | 10–43% | 2 tasks | 19 of 22 | 1 |
| Ternary Bonsai 2.5 27B PQ2_0, effort `medium` | 3/22 (2 + 1) | 5–33% | none | 20 of 22 | 0 |
| MiMo-V2.6-Distill-Qwen-9B Q8_0 (9.5 GB), thinking on, llama.cpp | 2/22 (2 + 0) | 2–28% | none | 20 of 22 | 0 |

- **The hard set splits the main set's tie**: KAT-Ornith and Tiel solve twice as many as Inkling-Fast.
- **Time is part of the score.** With 4 at once the median attempt ran the full 15 min, and 12 of 31 solves were
  still working when time ran out.
- **No model solves networkx-8938 reliably** (MiMo once, with a real rewrite). Only Qwen4 GSQ-RCO IQ3_S solves
  sympy-31087 every time.
- **Bonsai 2.5 does not hold up**: 3 of 22. **MiMo 9B is too slow, not clueless**: ~19 tok/s per attempt.

### Qwen4-35B-A3B (2026-12-04)

UD-Q4_K_M (23.7 GB of weights plus an 11.5 GB lookup table read from disk), Splash 1.7.6, RadixArk DFlash2 drafter,
tuned pi setup from the [sprint](../../sprint/README.md): one attempt at a time, sandboxed, thinking budget 8K
falling to 1K. Everything in this section uses that setup unless a row says otherwise.

| Model | Hard set (11) | Min per solved bug | Main set (21) | Min per solved bug |
|---|---|---|---|---|
| **Qwen4-35B-A3B ISTA GSQ-RCO IQ3_S** (Splash 1.7.7) | **10, 10** | 10.0, 8.9 | **19, 20, 21** | 2.3, 2.9, 2.4 |
| **Qwen4-35B-A3B UD-Q4_K_M** | **9, 9, 9** | 10.3, 12.3, 10.6 | **19, 20** | 2.7, 2.6 |
| KAT-Ornith-HERO-35B-A3B i1-Q4_K_M | 9, 7 | 11.7, 14.3 | 17 | 4.5 |

- **Steadiest**: 9 of 11 in all three hard-set runs, failing networkx-8938 and sympy-31087 each time.
- **It wins on steps, not speed**: ~135 tok/s against ~176 for KAT-Ornith, with about 60% of the requests.
- **Strong beyond bug fixing** (UD-Q4_K_M, one run each): Cline 58 s with 7 of 8 issues, pi 46 s with 5, security 18/18, the
  long session 4/4 in 353 s, a 250K prompt read in 1.9 min ([Results](#results), finding 14).
- **IQ3_XXS is the option when memory is tight, not the default** (three runs, 2026-12-06 and 12-07): hard set
  9 and 8 of 11 at 165 and 174 tok/s, main set 19 of 21, with 12.9 GB of experts. That is 36 of 43 against
  IQ3_S's 90 of 96, and 10.6–10.7 min per solved hard bug against 8.9–10.0: decoding 7–13% faster does not make
  up for the solves. It missed sympy-31087 in both hard runs (IQ3_S solved it in all three of its plain runs). In one
  main-set attempt it repeated one shell command 1,440 times until the time limit; IQ3_S has not repeated a
  call back-to-back in about 9,000.
- **The gap to the cloud models is speed**: they solve 10/11, and so does Qwen4 given 30 min per attempt.
- **ISTA's GSQ-RCO IQ3_S (3.50 bpw) is the better build** (2026-12-06, with the lab's Q8_0 lookup table): 10/11
  on the hard set twice, failing only networkx-8938, and 19, 20 and 21 of 21 on the main set at 2.3–2.9 min per
  solved bug. Experts
  take 14.3 GB against 19.2 GB; decode 154–159 tok/s against 131–145, same 4.6–4.7 drafted tokens accepted per
  cycle. A replayed prompt suggested 2.4–3.6 per cycle and no speed gain: replays understate this build.
- **IQ3_S holds beyond bug fixing** (2026-12-07, one run each, pi 1.8.0): security 18/18; long session 4/4 in
  330 s (UD-Q4_K_M 353 s); 250K read in 1.9 min, 8/8 recalled; standard speed bench 186 tok/s (174), mini-eval
  10/10. On the review task it finds 7 of 8 issues with both Cline and pi (UD-Q4_K_M: 7 and 5) but takes longer:
  140 s against 58 s with Cline, 81 s against 46 s with pi, on more tool calls.
- **The smaller lookup table works as well** (2026-12-07): IQ3_S paired with Unsloth's 11.5 GB table (the second
  file of its Qwen4 GGUF builds) in place of the lab's 21.8 GB Q8_0 one solved 10/11 on the hard set in 95 min at
  152 tok/s, with the same single miss. One run; it saves 10 GB of disk and no memory, since Splash reads the
  table from disk either way.
- Other engines: [runtimes](runtimes.md). Harness and config experiments: [sprint](../../sprint/README.md).

Variants, hard set. "Stopped" runs were ended once they could not match stock; stock solved the same first four
bugs 3 of 4 in 31.6–38.7 min, and the four quick bugs 4 of 4 in 16.2–20.8 min.

| Variant | Solved | Time | Decode tok/s | Result |
|---|---|---|---:|---|
| **ISTA GSQ-RCO IQ3_XXS** (3.25 bpw, 15.5 GB), Splash 1.7.7 | 9, 8 | 10.6, 10.7 min per solved bug | **165–174** | the fastest decode and smallest footprint (experts 12.9 GB); one to two solves behind IQ3_S (sympy-31087 both times, sqlglot-9293 once) |
| 30-minute limit per attempt | 10/11 | 10.8 min per solved bug | 136 | sympy-31087 passed at the 30-min mark |
| UD-IQ4_XS (smaller quant) | 8, 8 | 12.1, 15.8 min per solved bug | 166–179 | faster decode, more steps |
| Splash 1.7.7 | 8/11 | 13.6 min per solved bug | 133 | within run-to-run spread ([runtimes](runtimes.md), finding 19) |
| Stock Qwen Code CLI 0.29.4 instead of pi | 5/11 | 29.1 min per solved bug | 128 | 8 attempts at the limit; 12K-token system prompt |
| Looped-Qwen4 adapter, three passes, Splash 1.7.7 | 4 of 4 quick bugs | 29.1 min | 84 | 1.6× slower, same solves |
| Looped-Qwen4 adapter, three passes, sushi 1.9.2 (STQ 4bpw) | 1 of 4, stopped | 47.9 min | 47–63 | slower; sushi has no thinking cap |
| Swift-Inkling-2-Mini Q8_0 (ukisai; another model, same setup) | 5 of 9, stopped | 116 min | 66 | above Inkling-Fast (5/22), far slower than Qwen4 |
| Abliterated builds | | | | [next section](#uncensored-and-abliterated-builds-2026-12-05) |

### Uncensored and abliterated builds (2026-12-05)

Builds with refusals edited out, scored on coding only. Refusal and drift figures are the model card's, not
measured here.

| Model | Hard set | Time | Decode tok/s | Card: refusals, drift | Stock quant |
|---|---|---|---:|---|---|
| SC117 Qwen4-35B-A3B abliterated UD-IQ4_XS | 6/11 | 16.4 min per solved bug | 144 | 99% → 10%, KLD ~0.04 | 8, 8 at 12.1, 15.8 min |
| SC117 Qwen4-35B-A3B abliterated UD-Q4_K_M | 3 of 4, stopped | 40.4 min | 157 | same edit | 3 of 4 in 31.6–38.7 min |

- **Neither beats stock for coding**: same engine speed, fewer or slower solves.
- **Cheap to try**: 78 of 912 tensors differ from Unsloth's files; the 11.5 GB lookup table is byte-identical.
- Earlier builds: Inkling-2-Mini-Unbound v3 32/42 on the main set; HauhauCS stopped at 2 of 7; neither reviews
  better ([security-review](security-review.md)).
- Not run: AtomicChat Qwen4 Uncensored (top-token agreement ~10 points lower, larger files); orcarouter Qwen4
  abliterated (gated, smaller than UD-Q4_K_M).

## Results

| Column | Meaning |
|---|---|
| Decode | tok/s from `bench/speed/oai_bench.py`, 3 prompts × 2 runs, `reasoning_effort: none`. Wall-clock (`bench/speed/raw_decode.py`) in brackets where measured |
| Mini-eval | 10 small Python tasks passed |
| Cline, pi | 3-turn agent session (explain the changes, commit them, suggest improvements): total time · commit checks passed of 9 · issues found of 8 |
| Security | planted flaws found of 18 · clean snippets judged clean of 3 |
| 100K | prefill / decode tok/s at 99K tokens of context · facts recalled of 8 |

Two values in a cell are two runs. — means not run.

### Qwen3.6-35B-A3B family (drafter `Qwen3.6-35B-A3B-DFlash2`, thinking budget 8K)

| Model | Decode | Mini-eval | Cline | pi | Security | 100K |
|---|---:|---|---|---|---|---|
| **KAT-Ornith-HERO fusion** | 235 | 9/10 | **79 / 52 s · 8/9, 9/9 · 6, 6** | 26 / 35 s · 8/9, 7/9 · 3, 3 | 17/18 · 3/3 | 1,757 / 160 · 8/8 |
| Ornith-1.5-35B-A3B (official) | 219 | 7/10 | 86 s · 8/9 · 4 | 28 s · 7/9 · 5 | — | — |
| Tiel-Coder (Ornith fine-tune) | 191 | 9/10 | 101 / 94 s · 9/9, 8/9 · 6, 2 | 36 s · 8/9 · 4 | 17/18 · 3/3 | 1,756 / 187 · 8/8 |
| Kwaipilot KAT-Coder-V2.5-Dev | 206 | 9/10 | 82 s · 9/9 · 4 | 32 s · 3 | 17/18 · 3/3 | 1,755 / 180 · 8/8 |
| Qwen-AgentWorld-35B-A3B | 220 | 9/10 | 73 s · 9/9 · 1 | 36 s · 1 | **18/18** · 3/3 | 1,783 / 199 · 8/8 |
| Qwopus3.6-35B-A3B-Coder | **244** | 9/10 | **45 s** · 8/9 · 3 | 48 s · 1 | 16/18 · 3/3 | 1,753 / 190 · 8/8 |
| Qwen3.8-35B-A3B-Distill (empero) | 229 | 9/10 | 86 s · 8/9 · 3 | 31 s · 2 | 16/18 · 2/3 | 1,756 / 171 · 8/8 |
| HauhauCS Aggressive (uncensored) | 242 | 9/10 | 50 s · 8/9 · 4 | 40 s · 2 | 17/18 · 3/3 | 1,770 / **223** · 8/8 |
| RavenX-CyberAgent (security-tuned) | 174 | 10/10 | 42 s · 7/9 · 0 | 21 s · 2 | 17/18 · 3/3 | — |
| Cyber-Tiel (abliterated Tiel) | 194 | 9/10 | 88 s · 8/9 · 5 | 42 s · 5 | 17/18 · 3/3 | 1,769 / 206 · 8/8 |

### Other families

| Model | Decode | Mini-eval | Cline | pi | Security | 100K |
|---|---:|---|---|---|---|---|
| **Qwen4-35B-A3B UD-Q4_K_M** (Splash 1.7.6, RadixArk DFlash2 drafter), thinking budget 8K | 174 | 10/10 | **58 s · 9/9 · 7** | 46 s · 9/9 · 5 | **18/18** · 3/3 | **2,404** / 189 · 8/8 |
| **Qwen4-35B-A3B GSQ-RCO IQ3_S** (Splash 1.7.7, same drafter, pi 1.8.0, 2026-12-07), thinking budget 8K | 186 | 10/10 | 140 s · 9/9 · 7 | 81 s · 9/9 · **7** | **18/18** · 3/3 | **2,427** / 302 · 8/8 |
| **Qwen3.8-Flash-Next GSQ-RCO Q2_0**, 20 GB expert store, thinking budget 8K | 129 (130) | 8/10 | 280 s · 7/9 · **8** | — | 17/18 · 3/3 | 1,196 / 127 · 8/8 |
| same, 14 GB expert store | 96 | 9/10 | 348 s · 9/9 · **8** | 204 s · 9/9 · 7 | — | — |
| **Swift-1.5 Qwen3.8-Flash-Next GSQ-RCO Q2_0** (ukisai, 66.5 GB), 20 GB expert store, thinking budget 8K | 125 (134) | 10/10 | 352 s · 9/9 · 7 | — | — | 250K: 1,115 / 120 · 8/8 |
| **Qwen3.8-Flash-Next GSQ-RCO Coder** (256 of 512 experts, 58 GB, all in memory), thinking budget 8K | 124 (130) | 9/10 | 327 s · 8/9 · 7 | 171 s · 9/9 · 7 | **18/18** · 3/3 | 1,210 / 119 · 8/8 |
| Flint UD-Q4_K_XL (40B MoE, ~2.5B active), thinking budget 8K | 139 | 10/10 | **63 s** · 8/9 · 4 | 88 s · 9/9 · 1 | — | — |
| Inkling-2-Mini UD-IQ4_XS, thinking off | 101 (109–116) | 10/10 | 94 / 75 s · 9/9, 3/9† · 6, 6 | 60 s · 3/9‡ · 4 | — | 1,213 / 99 · 8/8 |
| Inkling-2-Mini UD-Q4_K_M, thinking off | 92 (109) | 10/10 | 72 s · 9/9 · 4 | 70 s · 9/9 · 6 | — | 1,218 / 96 · 8/8 |
| Inkling-2-Mini UD-Q4_K_M, thinking on (Splash 1.7.3) | 92 (97) | 10/10 | 361 s · 9/9 · 5 | 211 s · 9/9 · 5 | — | — |
| **Inkling-2-Mini-Fast IQ4_NL** (Lucebox, 17.6 GB), thinking on (Splash 1.7.3) | 101 (122) | 10/10 | 102 s · 9/9 · **7** | 43 s · 3/9§ · 2 | — | — |
| same, thinking off | | | 58 s · 3/9§ · 5 | 35 s · 8/9 · 4 | — | — |
| **Inkling-2-Mini-Fast IQ4_NL-16GB** (all IQ4_NL, 15 GB), thinking on (Splash 1.7.3) | 122 (142) | 9/10 | 71 / 63 s · 9/9, 3/9§ · 3, 5 | 34 / 61 s · 3/9§, 9/9 · 4, 2 | — | — |
| same, thinking off | | | 37 s · 8/9 · 4 | 53 s · 8/9 · 3 | — | — |
| **Inkling-2-Mini-Fast UD-Q8_K_XL** (22.9 GB), thinking on (Splash 1.7.3) | 84 (107) | 10/10 | 83 / 75 s · 9/9, 9/9 · 4, 4 | 66 / 70 s · 9/9, 9/9 · 4, 5 | — | — |
| **Qwen3.8-27B GSQ-RCO IQ3_S** (11.8 GB), thinking off | 96 (107) | 9/10 | 154 s · 9/9 · 5 | 54 s · 8/9 · 5 | 16/18 · 3/3 | 512 / 75 · 8/8 |
| Ternary Bonsai 2.5 27B PQ2_0 (7.5 GB), thinking budget 8K | 145 (160) | 9/10 | 268 s · 9/9 · 5 | 176 s · 9/9 · 4 | 16/18 · 3/3 | 400 / 99 · 8/8 |
| Qwen3.8-27B (base, no adapter) Q4_K_M, thinking off | 85 | 10/10 | — | 64 s · 8/9 · 3 | — | — |
| Qwen3.8-27B-pi-adapted Q4_K_M, thinking off | 90 | 10/10 | 228 / 169 s · 7/9, 8/9 · 4, 5 | 57 / 143 s · 7/9, 7/9 · 5, 5 | — | — |
| Qwen3.8-27B-think-pi-adapted Q4_K_M, thinking budget 8K | 89 (99) | 10/10 | 245 s · 9/9 · 5 | 128 s · 9/9 · 4 | — | — |
| Qwen3.8-27B TURBO-Fable (DavidAU) Q4_K_M, thinking off | 21 | 10/10 | — | — | — | — |
| Ornith-1.5-122B UD-IQ3_XXS (49.5 GB), 24 GB expert store | 44 | 7/10 | 249 s · 9/9 · 4 | 141 s · 8/9 · 4 | — | — |
| Muse-Glimmer-30B oQ4 (dense, 20 GB, oMLX 0.8.5): thinks even with thinking off; too slow for agents | 17 wall-clock (57 streamed) | 10/10 in 645 s | — | — | — | — |

† Splash returned one tool call as text, so the commit turn ended without running it.
‡ The model stopped to ask for a git identity instead of setting one.
§ Answered the commit turn without committing.

Outside Splash, Qwen3.8-27B 4-bit with Tencent's DSpine drafter found the most issues at short context (Cline 166 s ·
9/9 · 7, pi 115 s · 8) but decoded at 18 tok/s at 100K ([runtimes](runtimes.md)).

Models Splash doesn't serve, on llama.cpp (thinking budget 8K, the model cards' sampling, `--min-p 0`):

| Model | Decode | Mini-eval | Cline | pi | Security | 100K |
|---|---:|---|---|---|---|---|
| Kolibri 1.1 (75B MoE, 3.4B active) Q3_K_M (36 GB), llama.cpp PR #32891 | 69 (69) | 10/10 | 337 s · 8/9 · 3 | 211 s · 8/9 · 4 | 16/18 · 3/3 | 584 / 49 · 8/8 |
| Kolibri 1.1 GSQ-RCO IQ2_XS (2.25 bpw, 21 GB), llama.cpp PR #32891 | 68 (67) | 10/10 | 309 s · 7/9 · 1 | 307 s · 9/9 · 2 | 16/18 · 3/3 | 614 / 48 · 8/8 |
| Ternary Bonsai 2.5 27B Q2_0 + MTP head (7.9 GB) | 31 (31) | 9/10 | 650 s · 9/9 · 4 | 244 s · 7/9 · 5 | 16/18 · 3/3 | 217 / 15 · 8/8 |

Engine stats per run (`tools/session_stats.py`; decode peak / token-weighted mean tok/s, prefix-cache hit):

| Model | Decode peak / mean | Cache hit |
|---|---|---|
| KAT-Ornith | 320 / 205 | 67% |
| Tiel | 337 / 160 | 88% |
| KAT-Coder | 327 / 182 | 62% |
| AgentWorld | 315 / 178 | 74% |
| Qwopus | 398 / 284 | 63% |
| Distill | 352 / 195 | 67% |
| HauhauCS | 333 / 220 | 73% |
| RavenX | 426 / 296 | 69% |
| Cyber-Tiel | 291 / 149 | 81% |

## Findings

1. **KAT-Ornith-HERO is the fast everyday pick**: a merge of KAT-Coder-V2.5, Ornith-1.5 and HERO-35B-A3B, faster
   and more thorough than Tiel-Coder. Weak spot: pi (3 issues).
2. **Flash-Next finds the most issues and fits by streaming experts from the SSD.** Q2_0 (66 GB): 96 tok/s with
   14 GB of experts in memory, 129 with 20 GB. 8 of 8 issues in both Cline runs; sessions 4–5× longer than
   KAT-Ornith's.
3. **The Flash-Next Coder matches Q2_0 at 58 GB**: half the routed experts removed, all in memory, same speed,
   7 of 8 issues, 18/18 on security.
4. **Qwen3.8-27B GSQ-RCO IQ3_S is the best dense 27B** (11.8 GB, 96 tok/s, 75 at 100K), but too slow on real bugs.
5. **Flint is the fastest in an agent and the shallowest**: Cline in 63 s, 1–4 issues; ignores
   `reasoning_effort: none`.
6. **Ternary Bonsai 2.5 is fast on Splash** (`PQ2_0`, 145 tok/s; llama.cpp 31) and thinks long by default. Splash
   rejects the `Q2_0` file.
7. **Kolibri 1.1 is not a coding-agent pick**: 69 tok/s, 10/10 mini-eval, 1–4 of 8 issues.
8. **Ornith-1.5-122B is not worth it on 48 GB**: 44 tok/s, 4 of 8 issues.
9. **pi-adapted beats TURBO-Fable** among the Qwen3.8-27B fine-tunes (90 vs 21–24 tok/s). think-pi-adapted passes
   more checks, finds no more issues.
10. **Uncensored and security-tuned builds review no better** ([security-review](security-review.md)).
11. **Every model committed without asking** under auto-approve, several with a local config folder. Turn off
    command auto-approval on real projects.
12. **The mini-eval does not rank models**: nearly all score 9–10/10.
13. **Flash-Next is the pick at 256K**: it keeps 81% of its decode speed at a 250K prompt (KAT-Ornith 62%); the
    27B models take 13–15 min to read it ([long-context](long-context.md#why-flash-next-holds-up-model-structure)).
14. **Every model fixed all 4 long-session bugs; Qwen4 was fastest, then the pi-trained 27B.**
    [Long session](../../bench/long_session/README.md): Rich 14.3.4, read 9 modules, fix 4 real bugs, commit; pi on
    Splash at 256K.

    | Model | Session | Bugs fixed | Tests added | Largest prompt | Prompt from cache | Decode mean |
    |---|---|---|---|---|---|---|
    | **Qwen4-35B-A3B GSQ-RCO IQ3_S**, thinking budget 8K (Splash 1.7.7, pi 1.8.0, 2026-12-07) | **330 s** | **4/4** | 5 | 124K (TTFT 0.4 s, 167 tok/s) | 96%‡ | 136 tok/s‡ |
    | **Qwen4-35B-A3B UD-Q4_K_M**, thinking budget 8K (Splash 1.7.6, 2026-12-05) | 353 s | **4/4** | 5 | 122K (TTFT 0.6 s, 153 tok/s) | 96%‡ | 123 tok/s‡ |
    | Qwen3.8-27B-pi-adapted Q4_K_M, thinking off | 515 s | **4/4** | 4 | 107K (TTFT 0.8 s, 46 tok/s) | 98% | 53 tok/s |
    | KAT-Ornith-HERO-35B-A3B i1-Q4_K_M, thinking budget 8K | 566 s | **4/4** | 5 | 128K (TTFT 0.8 s, 109 tok/s) | 97% | 134 tok/s |
    | same, through oMLX + Splash | 754 s | **4/4** | 6 | 172K (TTFT 0.2 s, 109 tok/s) | 99% | 121 tok/s |
    | Qwen3.8-27B base (no adapter) Q4_K_M, thinking off | 872 s | **4/4** | 4 | 136K (TTFT 0.9 s, 47 tok/s) | 99% | 54 tok/s |
    | Qwen3.8-27B-think-pi-adapted Q4_K_M, thinking budget 8K | 1,037 s | **4/4** | 5 | 128K (TTFT 1.0 s, 43 tok/s) | 98% | 46 tok/s |
    | Swift-1.5 Flash-Next Q2_0 | 1,202 s | **4/4** | 7 | — | 97% | 86 tok/s |
    | ISTA Flash-Next Q2_0 | 1,367 s | **4/4** | 23 | 213K (TTFT 0.9 s, 90 tok/s) | 99% | 79 tok/s |

    ‡ Over the whole server run, which also served the security, Cline, pi and 100K checks.

    Qwen4 is the fastest (63 tool calls). The 27B models decode at half Flash-Next's speed and still finished
    before it because they did less: pi-adapted made 57 requests and wrote 15K tokens, Swift-1.5 169 and 106K. The
    adapter halves the steps, not the result: the base 27B also fixed 4/4, with 122 requests. One run each; the
    task no longer separates models on quality.
15. **LiveCodeBench (partial): the 32K answer limit is binding.** KAT-Ornith, 44 of 51 problems: 22 passed; all 18
    answers that hit the limit failed; 22 of the 26 that finished passed.
    Raw data: [results/livecodebench](../../results/livecodebench/).
16. **Inkling-2-Mini-Fast keeps the answers and cuts the thinking** (Splash 1.7.3, thinking on):

    | Thinking on | Base UD-Q4_K_M | Fast IQ4_NL | Fast IQ4_NL-16GB | Fast UD-Q8_K_XL |
    |---|---|---|---|---|
    | Wall-clock decode | 97 tok/s | 122 | 142 | 107 |
    | Mini-eval | 9/10 · 180 s · 27.3K tokens | 10/10 · 31 s · 3.8K | 10/10 · 26 s · 3.5K | 10/10 · 38 s · 3.8K |
    | Long answer (reasoning tokens) | 61 s (5,180) | 17 s (824) | 13 s (260) | 20 s (628) |
    | Cline | 361 s · 9/9 · 5 | 102 s · 9/9 · 7 | 71 / 63 s · 9/9, 3/9 · 3, 5 | 83 / 75 s · 9/9, 9/9 · 4, 4 |
    | pi | 211 s · 9/9 · 5 | 43 s · 3/9 · 2 | 34 / 61 s · 3/9, 9/9 · 4, 2 | 66 / 70 s · 9/9, 9/9 · 4, 5 |
    | Tokens written, whole first run | 90.7K | 25.1K | 23.4K | 22.7K |

    Agent sessions run 3–6× faster than base; reviews are no better. The 4-bit builds skipped the commit in 4 of
    10 sessions, Q8 in none of 4 (p = 0.21, could be chance). IQ4_NL-16GB is the fastest for chat.

Before Splash, the best setups were Inkling-2-Mini on a patched Strata and Tiel-Coder on llama.cpp with MTP:
[archived agent-models page](../archive/2026-11-23-agent-models.md).

## Model sources

| Model | Repo (file) |
|---|---|
| KAT-Ornith-HERO fusion | `mradermacher/KAT-Ornith-HERO-35B-A3B-Fusion-i1-GGUF` (i1-Q4_K_M) |
| Tiel-Coder | `peculiar-ragdoll/Tiel-Coder-35B-A3B` collection (UD-Q4_K_XL GGUF) |
| KAT-Coder-V2.5-Dev | `bartowski/Kwaipilot_KAT-Coder-V2.5-Dev-GGUF` (Q4_K_M) |
| Qwen-AgentWorld | `unsloth/Qwen-AgentWorld-35B-A3B-GGUF` (UD-Q4_K_M) |
| Qwen4-35B-A3B GSQ-RCO | `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` (IQ3_S; `ngram/…-Q8_0.gguf` linked as the second shard) |
| Qwopus3.6-Coder | `Jackrong/Qwopus3.6-35B-A3B-Coder-MTP-GGUF` (Q4_K_M) |
| Qwen3.8-35B-A3B-Distill | `empero-ai/Qwen3.8-35B-A3B-Distill-GGUF` (Q4_K_M) |
| HauhauCS Aggressive | `HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive` (Q4_K_M) |
| RavenX-CyberAgent | `deadbydawn101/RavenX-CyberAgent-Qwen3.6-35B-A3B-…-GGUF` (Q4_K_M) |
| Cyber-Tiel | `peculiar-ragdoll/Cyber-Tiel-Coder-35B-A3B-GGUF-MTP` (UD-Q4_K_XL) |
| Qwen3.8-Flash-Next | `ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF`, folder `Q2_0` (37.6 + 28.8 GB) |
| Qwen3.8-Flash-Next Coder | `ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-Coder-GGUF`, folder `IQ1_M` (29.6 + 28.8 GB) |
| Qwen3.8-27B GSQ-RCO | `ISTA-DASLab/Qwen3.8-27B-GSQ-RCO-GGUF` (IQ3_S, 11.8 GB), drafter `incoai/Qwen3.8-27B-DFlash2` |
| Inkling-2-Mini | Unsloth's Inkling-2-Mini GGUF (UD-Q4_K_M, UD-IQ4_XS) |
| Inkling-2-Mini-Fast | `Lucebox/Inkling-2-Mini-Fast-GGUF` (UD-Q8_K_XL, IQ4_NL, IQ4_NL-16GB), drafter `incoai/Inkling-2-Mini-DFlash2` |
| Ternary Bonsai 2.5 27B | `prism-ml/Ternary-Bonsai-2.5-27B-GGUF` (`PQ2_0-mtp` for Splash, `Q2_0-mtp` for llama.cpp, `PTQ1_0-mtp` for PrismML's llama.cpp fork), drafter `incoai/Qwen3.8-27B-DFlash2` |
| Kolibri 1.1 | `Aleph-Alpha/Kolibri-1.1-GGUF` (Q3_K_M, IQ2_XS-GSQ-RCO-2.25bpw); needs llama.cpp PR #32891 |
| Qwen3.8-27B-pi-adapted | requantized here from its published Q8_0 merge to Q4_K_M (no imatrix) |
| Qwen3.8-27B (base) | `ggml-org/Qwen3.8-27B-GGUF`, requantized here from Q8_0 to Q4_K_M (no imatrix), as the adapters |
| Qwen3.8-27B-think-pi-adapted | `harness-hub/Qwen3.8-27B-think-pi-adapted-GGUF`, requantized here from its Q8_0 merge to Q4_K_M (no imatrix); the card recommends Q8_0 |
| Inkling-2-Mini-Unbound | `nokeepai/Inkling-2-Mini-Unbound-GGUF` (v3 Q4_K_M) |
| Inkling-2-Mini-Prime | `nokeepai/Inkling-2-Mini-Prime-GGUF` (v1.1 Q4_K_M) |
| Inkling-2-Mini GSQ-RCO | `ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF` (IQ3_S) |
| Qwen3.8-27B-Coder390-EfficientThink | `nerkyor/Qwen3.8-27B-Coder390-EfficientThink-…-MTP-DFlash2`, folder `GGUF` (Q3LynnStyle-MTP) |
| Swift-1.5 Flash-Next | `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF` (Q2_0) |
| Gemma 4 12B agentic v2 | `yuxinlu1/gemma-4-12B-agentic-fable5-composer2.5-v2-3.5x-tau2-GGUF` (Q8_0) |
| MiMo-V2.6-Distill-Qwen-9B | `bartowski/MiMo-V2.6-Distill-Qwen-9B-GGUF` (Q8_0); drafter tried and dropped: `AtomicChat/Qwen3.5-9B-DFlash-GGUF` |
| TURBO-Fable | DavidAU (Q4_K_M; the card recommends Q6 and calls Q4_K_M the minimum) |

Raw data: [results/](../../results/). First write-ups: [splash](../archive/2026-11-24-splash.md),
[model-sweep](../archive/2026-11-24-model-sweep.md).
