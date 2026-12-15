# Which local model for coding on a 48 GB Mac?

**Answer as of 2026-12-13.** M5 Pro, 48 GB. Models ran on [Splash](runtimes.md), or on llama.cpp where Splash has
no drafter for them ([methodology](../methodology.md), [setup](../guides/splash.md)).

| Use | Pick | Why |
|---|---|---|
| Fixing real bugs | **Qwen4-35B-A3B**, ISTA GSQ-RCO IQ3_S (16.6 GB + a lookup table on disk) | 60 of 63 on the main set, 20 of 22 on the hard set. Fastest setup: its Swift fine-tune at IQ3_XXS ([sprint](../../sprint/README.md)) |
| Tight memory | Qwen4 GSQ-RCO IQ3_XXS (15.5 GB); under 10 GB, Ternary Bonsai 2.5 (7.5 GB) | IQ3_XXS: 7–13% faster decode, one or two fewer hard solves. Bonsai: 17 of 21, but 3 of 22 on the hard set |
| Long agent sessions and review | **Qwen4-35B-A3B** | 4 of 4 long-session bugs in 5.5 min, 7 of 8 review issues, 250K read in 1.9 min, security 18/18 |
| Most thorough review | **Qwen3.8-Flash-Next** GSQ-RCO Q2_0 (66 GB) or Coder (58 GB) | 8 of 8 issues in both Cline runs, at 280–350 s a session |
| Fast agent for short tasks, 22 GB | **KAT-Ornith-HERO-35B-A3B** i1-Q4_K_M | 235 tok/s; 6 of 8 issues in 52–79 s |
| Dense model | Qwen3.8-27B GSQ-RCO IQ3_S (11.8 GB) | 96 tok/s, 75 at 100K; too slow on real bugs |
| Long sessions in pi, 15 GB | Qwen3.8-27B-pi-adapted Q4_K_M, thinking off | 4 long-session bugs in 8.6 min; reviews 4–5 of 8 |
| Fewer refusals | HauhauCS Qwen3.6-35B-A3B Aggressive | 242 tok/s, the security score of the best coders; fixes few real bugs |
| Inkling-2-Mini | Lucebox Inkling-2-Mini-Fast UD-Q8_K_XL, thinking on | thinks a quarter as long as base: Cline 75–83 s against 361 |

**Trust.** Speed gaps of 2× or more repeat across runs. The bug-fix suite is the best quality evidence; gaps of up
to 3 tasks are noise. Review-issue counts come from one private project with 1–2 runs.

## Real bugs: the bug-fix suite

21 bugs fixed upstream in October–November 2026, one agent turn each in pi, graded by upstream's hidden tests,
15 min per attempt ([bench/bugfix](../../bench/bugfix/README.md)). Two runs per model, four attempts at once on
Splash 1.7.3–1.7.4, except Qwen4: one attempt at a time in the [sprint](../../sprint/README.md) setup, which
shortens its times. "At limit" counts attempts that ran the full 15 min.

| Model | Solved | 95% interval | At limit | Median time |
|---|---|---|---|---|
| **Qwen4-35B-A3B GSQ-RCO IQ3_S** (three runs) | **60/63** | 87–98% | 1 | 1.4 min |
| **Qwen4-35B-A3B UD-Q4_K_M** | **39/42** | 81–98% | 0 | 1.5 min |
| Tiel-Coder-35B-A3B UD-Q4_K_XL | 36/42 | 72–93% | 6 | 5.2 min |
| KAT-Ornith-HERO-35B-A3B i1-Q4_K_M | 36/42 | 72–93% | 8 | 7.4 min |
| Inkling-2-Mini-Fast UD-Q8_K_XL | 35/42 | 69–92% | 9 | 5.4 min |
| Inkling-2-Mini-Unbound v3 Q4_K_M (uncensored) | 32/42 | 61–87% | 8 | 7.3 min |
| Ternary Bonsai 2.5 27B PQ2_0 (7.5 GB), one run | 17/21 | 60–92% | 5 | 10.7 min |
| Inkling-2-Mini-Fast IQ4_NL-16GB, one run | 16/21 | 55–89% | 5 | 4.8 min |
| Qwen3.8-27B-pi-adapted Q4_K_M, one run | 14/21 | 45–83% | 6 | 4.6 min |
| KAT-Coder-V2.5-Dev Q4_K_M, one run | 14/21 | 45–83% | 5 | 6.8 min |

Stopped early as too slow or too far behind: Inkling-2-Mini-Prime (15 of 20), Qwen3.8-27B-Coder390-EfficientThink
(5 of 10), base Inkling-2-Mini GSQ-RCO (6 of 7), Qwen3.8-27B GSQ-RCO (4 of 6), Bonsai 2.5 PTQ1_0 (2 of 6), HauhauCS
Aggressive (2 of 7), Gemma 4 12B agentic (0 of 5).

- **One run swings by up to 3 bugs** (Inkling-Fast 19 then 16, KAT-Ornith 17 then 19).
- **Dense 27B models are too slow here**: the 27B GSQ took 5× more tool steps on the same task.
- **Uncensored and "think less" variants did worse.**

### Hard set: 11 harder bugs

Changes across several files, or rules the agent has to work out
([tasks-hard.json](../../bench/bugfix/tasks-hard.json)). Two runs per model.

| Model | Solved | 95% interval | At limit |
|---|---|---|---|
| **Qwen4-35B-A3B GSQ-RCO IQ3_S** | **20/22** | 72–97% | 5 of 22 |
| **Qwen4-35B-A3B UD-Q4_K_M** (three runs) | **27/33** | 66–91% | 9 of 33 |
| KAT-Ornith-HERO-35B-A3B i1-Q4_K_M | 11/22 | 31–69% | 16 of 22 |
| Tiel-Coder-35B-A3B UD-Q4_K_XL | 10/22 | 27–65% | 16 of 22 |
| Inkling-2-Mini-Fast UD-Q8_K_XL | 5/22 | 10–43% | 19 of 22 |
| Ternary Bonsai 2.5 27B PQ2_0 | 3/22 | 5–33% | 20 of 22 |
| MiMo-V2.6-Distill-Qwen-9B Q8_0, llama.cpp | 2/22 | 2–28% | 20 of 22 |

- **Time is part of the score**: four at once, the median attempt ran the full 15 min.
- **No model solves networkx-8938 reliably**; only Qwen4 IQ3_S solves sympy-31087 every time.
- **Claude Haiku, Sonnet and Opus in Claude Code solve 10 of 11** at 2.4–4.5 min per bug. Qwen4 UD-Q4_K_M reaches
  10 with a 30-minute limit: the gap to the cloud models is speed.

### Qwen4-35B-A3B builds

Same setup for every row: pi with the sprint config, one attempt at a time, Splash 1.7.6–1.7.7, RadixArk DFlash2
drafter. Each number is one run.

| Build | Main set (of 21) | Hard set (of 11) | Min per solved hard bug | Decode tok/s |
|---|---|---|---|---|
| **GSQ-RCO IQ3_S** (3.50 bpw) | 19, 20, 21 | 10, 10 | 10.0, 8.9 | 154–159 |
| UD-Q4_K_M | 19, 20 | 9, 9, 9 | 10.3, 12.3, 10.6 | 131–145 |
| GSQ-RCO IQ3_XXS (3.25 bpw) | 19 | 9, 8 | 10.6, 10.7 | 165–174 |
| UD-IQ4_XS | — | 8, 8 | 12.1, 15.8 | 166–179 |
| KAT-Ornith-HERO i1-Q4_K_M, for reference | 17 | 9, 7 | 11.7, 14.3 | ~176 |

- **Qwen4 wins on steps, not speed**: about 60% of KAT-Ornith's requests per run.
- **Faster quants take more steps**: IQ4_XS decodes 22–32% faster than Q4_K_M and solves fewer.
- **IQ3_S with Unsloth's 11.5 GB lookup table** in place of the lab's 21.8 GB one: the same 10 of 11, 10 GB less
  disk. Splash reads the table from disk, so memory is unchanged.
- **IQ3_XXS looped once** (one shell command 1,440 times); IQ3_S has not repeated a call in about 9,000.
- **No gain:** the Looped-Qwen4 adapter (1.6× slower, same solves), abliterated builds, and the stock Qwen Code
  CLI in place of pi (5 of 11).

### Fresh set: builds and fine-tunes

Once the best builds reached 41 of 42 on the main set, they were compared on the
[fresh set](../../bench/bugfix/README.md#fresh-set-mined): 81 core tasks mined from pull requests merged after
the models' cutoff. Splash 1.8.0, four attempts at once, GSQ-RCO IQ3_XXS builds, one run each.

| Build | Core set (of 81) | Attempt-min |
|---|---|---|
| Qwen4-35B-A3B base | 33 | 451 |
| + omp-v3 adapter | 36 | 437 |
| Swift fine-tune | 32 | **297** |

On the 61 core tasks held out from every tuning choice, in the [fast setup](../../sprint/README.md):

| Swift build | Size | Solved of 61 | Attempt-min |
|---|---|---|---|
| **GSQ-RCO IQ3_XXS** (about 3.5 bits per weight) | 15.5 GB + a 21.8 GB table on disk | 23 | **125** |
| Q4_K_M, bartowski (4.8 bits per weight) | 36.1 GB | 25 | 186 |
| Q4_K_XL, the publisher's | 24.7 GB + an 11.5 GB table | 24 | 184 |

- **No difference in solves is significant** (McNemar p 0.39–1.00). Swift gets there in a third less time because
  it thinks less. **Pick: Swift IQ3_XXS.**
- **More bits buy no solves**: the larger files think 40–65% more at the same effort and take 47% more time.
- **Most misses are the task, not the model**: 20 of the 61 cannot be solved from their prompt, and cloud
  Sonnet 5.5 solved 3 of 37 tasks no local run solved ([bench/bugfix](../../bench/bugfix/README.md#fresh-set-mined)).
- **On public tasks** the pick solves 21 of 35
  [SWE-rebench tasks](../../bench/bugfix/README.md#swe-rebench-set-public-tasks) (one run, 131 attempt-min). Their
  issues date from March to May 2026 and can be inside a model's training data.

## Other checks

Decode: tok/s from `bench/speed/oai_bench.py`, thinking off. Cline and pi: a 3-turn session on a private project
(explain the changes, commit them, suggest improvements), total time · real issues found of 8. Security: planted
flaws found of 18. 100K: prompt read / decode tok/s at 99K tokens of context. A range is two runs; — is not run.

| Model | Decode | Cline | pi | Security | 100K |
|---|---:|---|---|---|---|
| **Qwen4-35B-A3B UD-Q4_K_M** | 174 | 58 s · 7 | 46 s · 5 | 18 | 2,404 / 189 |
| **Qwen4-35B-A3B GSQ-RCO IQ3_S** | 186 | 140 s · 7 | 81 s · 7 | 18 | 2,427 / 302 |
| **KAT-Ornith-HERO-35B-A3B** | 235 | 52–79 s · 6 | 26–35 s · 3 | 17 | 1,757 / 160 |
| Ornith-1.5-35B-A3B | 219 | 86 s · 4 | 28 s · 5 | — | — |
| Tiel-Coder-35B-A3B | 191 | 94–101 s · 2–6 | 36 s · 4 | 17 | 1,756 / 187 |
| KAT-Coder-V2.5-Dev | 206 | 82 s · 4 | 32 s · 3 | 17 | 1,755 / 180 |
| Qwen-AgentWorld-35B-A3B | 220 | 73 s · 1 | 36 s · 1 | 18 | 1,783 / 199 |
| Qwopus3.6-35B-A3B-Coder | 244 | 45 s · 3 | 48 s · 1 | 16 | 1,753 / 190 |
| Qwen3.8-35B-A3B-Distill | 229 | 86 s · 3 | 31 s · 2 | 16 | 1,756 / 171 |
| HauhauCS Aggressive (uncensored) | 242 | 50 s · 4 | 40 s · 2 | 17 | 1,770 / 223 |
| RavenX-CyberAgent (security-tuned) | 174 | 42 s · 0 | 21 s · 2 | 17 | — |
| Cyber-Tiel (abliterated Tiel) | 194 | 88 s · 5 | 42 s · 5 | 17 | 1,769 / 206 |
| **Qwen3.8-Flash-Next GSQ-RCO Q2_0** | 129 | 280 s · 8 | 204 s · 7 | 17 | 1,196 / 127 |
| Swift-1.5 Qwen3.8-Flash-Next Q2_0 | 125 | 352 s · 7 | — | — | — |
| Qwen3.8-Flash-Next GSQ-RCO Coder | 124 | 327 s · 7 | 171 s · 7 | 18 | 1,210 / 119 |
| Flint UD-Q4_K_XL | 139 | 63 s · 4 | 88 s · 1 | — | — |
| Inkling-2-Mini UD-IQ4_XS, thinking off | 101 | 75–94 s · 6 | 60 s · 4 | — | 1,213 / 99 |
| Inkling-2-Mini-Fast UD-Q8_K_XL, thinking on | 84 | 75–83 s · 4 | 66–70 s · 4–5 | — | — |
| Inkling-2-Mini-Fast IQ4_NL-16GB, thinking on | 122 | 63–71 s · 3–5 | 34–61 s · 2–4 | — | — |
| Qwen3.8-27B GSQ-RCO IQ3_S, thinking off | 96 | 154 s · 5 | 54 s · 5 | 16 | 512 / 75 |
| Ternary Bonsai 2.5 27B PQ2_0 | 145 | 268 s · 5 | 176 s · 4 | 16 | 400 / 99 |
| Qwen3.8-27B-pi-adapted Q4_K_M, thinking off | 90 | 169–228 s · 4–5 | 57–143 s · 5 | — | — |
| Ornith-1.5-122B UD-IQ3_XXS | 44 | 249 s · 4 | 141 s · 4 | — | — |
| Kolibri 1.1 Q3_K_M, llama.cpp | 69 | 337 s · 3 | 211 s · 4 | 16 | 584 / 49 |

### Long session

[Six turns on Rich 14.3.4](../../bench/long_session/README.md) that grow past 100K tokens: read 9 modules, fix 4
real bugs, commit. pi on Splash at 256K, one run each. Every model fixed all four.

| Model | Session | Largest prompt | Decode mean |
|---|---|---|---|
| **Qwen4-35B-A3B GSQ-RCO IQ3_S** | **330 s** | 124K | 136 tok/s |
| Qwen4-35B-A3B UD-Q4_K_M | 353 s | 122K | 123 tok/s |
| Qwen3.8-27B-pi-adapted Q4_K_M | 515 s | 107K | 53 tok/s |
| KAT-Ornith-HERO-35B-A3B i1-Q4_K_M | 566 s | 128K | 134 tok/s |
| Qwen3.8-27B base Q4_K_M | 872 s | 136K | 54 tok/s |
| Swift-1.5 Flash-Next Q2_0 | 1,202 s | — | 86 tok/s |
| Qwen3.8-Flash-Next Q2_0 | 1,367 s | 213K | 79 tok/s |

The 27B models decode at half Flash-Next's speed and still finish first because they do less: pi-adapted made 57
requests, Swift-1.5 169.

## Findings

1. **Flash-Next finds the most issues and fits by streaming experts from the SSD**: 96 tok/s with 14 GB of
   experts in memory, 129 with 20 GB. The Coder build (half the experts, all in memory) matches it at 58 GB.
2. **KAT-Ornith-HERO is the fast everyday pick**; its weak spot is pi (3 issues).
3. **Inkling-2-Mini-Fast keeps the answers and cuts the thinking**: agent sessions 3–6× faster than base Inkling,
   reviews no better.
4. **Uncensored and security-tuned builds review no better** ([security-review](security-review.md)).
5. **Every model committed without asking** under auto-approve. Turn off command auto-approval on real projects.
6. **A 10-task mini-eval does not rank models** (nearly all score 9–10). LiveCodeBench does, but needs an answer
   limit above 32K: all 18 answers that hit it failed, 22 of the 26 that finished passed.
7. **Not picks:** Kolibri 1.1 (69 tok/s, 1–4 issues), Ornith-1.5-122B (44 tok/s), Flint (fast, 1–4 issues),
   Qwen3.8-27B TURBO-Fable (21 tok/s: its drafter no longer matches).

## Model sources

| Model | Repo (file) |
|---|---|
| Qwen4-35B-A3B GSQ-RCO | `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` (IQ3_S, IQ3_XXS; `ngram/…-Q8_0.gguf` linked as the second shard), drafter `RadixArk/Qwen4-35B-A3B-Dflash2` |
| Swift Qwen4-35B-A3B | `ukisai/Swift-Qwen4-35B-A3B-GSQ-RCO-GGUF` (IQ3_XXS, same n-gram table and drafter) |
| KAT-Ornith-HERO fusion | `mradermacher/KAT-Ornith-HERO-35B-A3B-Fusion-i1-GGUF` (i1-Q4_K_M), drafter `incoai/Qwen3.6-35B-A3B-DFlash2` |
| Tiel-Coder | `peculiar-ragdoll/Tiel-Coder-35B-A3B` collection (UD-Q4_K_XL) |
| Qwen3.8-Flash-Next | `ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF` (folder `Q2_0`), Coder: `…-GSQ-RCO-Coder-GGUF` (folder `IQ1_M`) |
| Swift-1.5 Flash-Next | `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF` (Q2_0) |
| Qwen3.8-27B GSQ-RCO | `ISTA-DASLab/Qwen3.8-27B-GSQ-RCO-GGUF` (IQ3_S), drafter `incoai/Qwen3.8-27B-DFlash2` |
| Qwen3.8-27B-pi-adapted | requantized here from its published Q8_0 merge to Q4_K_M (no imatrix) |
| Inkling-2-Mini-Fast | `Lucebox/Inkling-2-Mini-Fast-GGUF`, drafter `incoai/Inkling-2-Mini-DFlash2` |
| Ternary Bonsai 2.5 27B | `prism-ml/Ternary-Bonsai-2.5-27B-GGUF` (`PQ2_0-mtp` for Splash, `Q2_0-mtp` for llama.cpp) |
| HauhauCS Aggressive | `HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive` (Q4_K_M) |

The other models are on Hugging Face under the names used here. Raw data: [results/](../../results/).
