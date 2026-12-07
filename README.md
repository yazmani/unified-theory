# unified-theory

**Benchmarks for coding with local LLMs on Apple Silicon: models, runtimes and agent harnesses.**

Measures time to a finished coding task on one M5 Pro (48 GB), not just decode speed: hidden thinking, prompt
caching and the agent harness each changed session times by 2–6×. The name refers to the Mac's unified memory.

## Findings

| Question | Answer (2026-12-06) | Details |
|---|---|---|
| Which model fixes real bugs best? | **Qwen4-35B-A3B**. ISTA's GSQ-RCO IQ3_S build (16.6 GB): 60 of 63 on 21 real upstream bugs (three runs) and 20 of 22 on 11 harder ones, graded by upstream's hidden tests. Unsloth's UD-Q4_K_M: 39 of 42 and 27 of 33. Next: **KAT-Ornith-HERO** and **Tiel-Coder** (36 of 42 each). Under 10 GB: **Ternary Bonsai 2.5** (17 of 21) | [models](docs/findings/models.md#real-bugs-the-bug-fix-suite) |
| Best model for long agent sessions and review? | **Qwen4-35B-A3B**: all 4 long-session bugs in 5.9 min (the fastest), 7 of 8 review issues in a 58 s Cline session, one run each. Most thorough review: **Qwen3.8-Flash-Next** (8 of 8, at 280–350 s) | [models](docs/findings/models.md) |
| Fastest good agent for short tasks? | **KAT-Ornith-HERO-35B-A3B on Splash** at 22 GB: 235 tok/s, Cline session 52–79 s, 6 of 8 review issues. Qwen4 matches it at 35 GB | [models](docs/findings/models.md) |
| Best dense model? | **Qwen3.8-27B GSQ-RCO IQ3_S** (11.8 GB): 96 tok/s, but slow past ~64K context. On real bugs **Ternary Bonsai 2.5** (7.5 GB) did better | [models](docs/findings/models.md) |
| Fastest runtime? | **Splash**: ~2× llama.cpp, Strata and oMLX on the same model, when a matching drafter exists | [runtimes](docs/findings/runtimes.md) |
| Does the harness matter? | Yes, 2–5× on the same model. Fastest on Splash: **pi** | [harnesses](docs/findings/harnesses.md) |
| What matters most for agents? | **Prompt reuse across turns.** Without it every harness ran 2.5–5.7× slower. Then the number of steps the model takes, more than tok/s | [strata-prompt-cache](docs/findings/strata-prompt-cache.md) · [sprint](sprint/README.md) |
| Long context on 48 GB? | 256K fits; every model recalled 8 of 8 facts at 99–250K. **Qwen4** reads 250K in 1.9 min, Flash-Next in 3.7, KAT-Ornith in 4.4; dense 27B models take 13–15 min | [long-context](docs/findings/long-context.md) |
| Best model for security review? | Any good coder: 16–18 of 18 planted flaws, no refusals (Qwen4: 18). Uncensored builds scored no higher | [security-review](docs/findings/security-review.md) |

Speed findings are solid. Review-issue counts come from one private project with 1–2 runs, so differences of 1–2
are noise ([methodology](docs/methodology.md#agent-benchmarks)). The public bug-fix suite
([bench/bugfix](bench/bugfix/README.md)) is the better quality signal.

<details>
<summary>Speed leaderboard (decode tok/s, M5 Pro 48 GB)</summary>

| Model | Runtime | Decode tok/s | Long answer | Mini-eval |
|---|---|---:|---|---|
| Qwopus3.6-35B-A3B-Coder Q4_K_M | Splash 1.7.2 | **244** | 25 s | 9/10 |
| HauhauCS Qwen3.6-35B-A3B Aggressive Q4_K_M | Splash 1.7.2 | 242 | 6 s | 9/10 |
| KAT-Ornith-HERO-35B-A3B Fusion i1-Q4_K_M | Splash 1.7.2 | 235 | 9 s | 9/10 |
| Ornith-1.5-35B-A3B Q4_K_M | Splash 1.7.2 | 219 | 8 s | 7/10 |
| Tiel-Coder-35B-A3B UD-Q4_K_XL | Splash 1.7.2 | 191 | 8 s | 9/10 |
| Qwen4-35B-A3B GSQ-RCO IQ3_S (16.6 GB + a lookup table on disk) | Splash 1.7.7 | 186 | 11 s | 10/10 |
| Qwen4-35B-A3B UD-Q4_K_M (23.7 GB + 11.5 GB lookup table on disk) | Splash 1.7.6 | 174 | 13 s | 10/10 |
| Flint UD-Q4_K_XL (thinks even with effort none) | Splash 1.7.2 | 139 | 42 s | 10/10 |
| Swift-1.5 Qwen3.8-Flash-Next GSQ-RCO Q2_0 (66.5 GB, 20 GB expert store) | Splash 1.7.2 | 125 | 7 s | 10/10 |
| Qwen3.8-Flash-Next GSQ-RCO Q2_0 (66 GB, 20 GB expert store) | Splash 1.7.2 | 129 | 10 s | 8/10 |
| Qwen3.8-Flash-Next GSQ-RCO Coder (58 GB, all in memory) | Splash 1.7.2 | 124 | 9 s | 9/10 |
| Inkling-2-Mini-Fast IQ4_NL-16GB (Lucebox) | Splash 1.7.3 | 122 | 9 s | 9/10 |
| Inkling-2-Mini-Fast IQ4_NL (Lucebox) | Splash 1.7.3 | 101 | 9 s | 10/10 |
| Inkling-2-Mini-Fast UD-Q8_K_XL (Lucebox) | Splash 1.7.3 | 84 | 10 s | 10/10 |
| Inkling-2-Mini UD-IQ4_XS | Splash 1.7.2 | 101 | 24 s | 10/10 |
| Ternary Bonsai 2.5 27B PQ2_0 (7.5 GB) | Splash 1.7.2 | 145 | 10 s | 9/10 |
| Qwen3.8-27B GSQ-RCO IQ3_S (11.8 GB) | Splash 1.7.2 | 96 | 14 s | 9/10 |
| Qwen3.8-27B-pi-adapted Q4_K_M | Splash 1.7.2 | 90 | 22 s | 10/10 |
| Qwen3.8-27B base Q4_K_M | Splash 1.7.2 | 85 | 16 s | 10/10 |
| Qwen3.8-27B-think-pi-adapted Q4_K_M | Splash 1.7.2 | 89 | 15 s | 10/10 |
| Ornith-1.5-122B UD-IQ3_XXS (24 GB expert store) | Splash 1.7.2 | 44 | 41 s | 7/10 |
| Tiel-Coder-35B-A3B UD-IQ4_XS + MTP | Unsloth llama.cpp | 98 | 26 s | 10/10 |
| Kolibri 1.1 Q3_K_M (36 GB) | llama.cpp PR #32891 | 69 | 11 s | 10/10 |
| Kolibri 1.1 GSQ-RCO IQ2_XS (21 GB) | llama.cpp PR #32891 | 68 | 10 s | 10/10 |
| Ternary Bonsai 2.5 27B Q2_0 + MTP | llama.cpp | 31 | 44 s | 9/10 |
| Tiel-Coder-35B-A3B UD-IQ4_XS, no speculative decoding | Unsloth llama.cpp | 70 | 42 s | — |
| Inkling-2-Mini SQ-15 (thinking off) | Strata 0.2.20 | 66 | — | 9/10 |
| Inkling-2-Mini SQ-15 + DSpark | Strata 0.2.19 | 58 | 54 s | 10/10 |
| Inkling-2-Mini oQ4e-mtp (wall-clock) | oMLX 0.8.3 | 55 | 54 s | 10/10 |
| Inkling-2-Mini SQ-20 + DSpark | Strata 0.2.19 | 48 | 72 s | 10/10 |
| Inkling-2-Mini UD-IQ4_XS + DSpark | Unsloth llama.cpp | 36 | 57 s | 10/10 |
| Inkling-2-Mini UD-IQ4_XS | Unsloth llama.cpp | 30 | 148 s | — |

Long answer: wall time to a complete answer for one fixed coding prompt (8,000-token cap). Regenerate from raw data with `make summary`.
</details>

## Run the winning setups

| Goal | Script |
|---|---|
| Fixing real bugs (Qwen4-35B-A3B, tuned pi setup) | [`sprint/run_bugfix.sh`](sprint/run_bugfix.sh) · [notes](sprint/README.md) |
| Fast agent, short tasks | [`configs/splash/kat-ornith-agent.sh`](configs/splash/kat-ornith-agent.sh) · [guide](docs/guides/splash.md) |
| Long agent sessions and reviews (256K) | [`configs/splash/flashnext-review.sh`](configs/splash/flashnext-review.sh) · [guide](docs/guides/splash.md) |
| Inkling-2-Mini (the Fast fine-tune, thinking on) | [`configs/splash/inkling.sh`](configs/splash/inkling.sh) |
| A model Splash has no drafter for | [`configs/llama.cpp/`](configs/llama.cpp/) · [guide](docs/guides/llama-cpp.md) |
| Connect Cline, Claude Code, pi or OpenCode | [`configs/agents/`](configs/agents/) · [guide](docs/guides/agents.md) |

## Benchmark your own Mac

Requires Python 3.11+ and an OpenAI-compatible server (Splash, llama-server, Strata, LM Studio). The core scripts
have no dependencies.

```sh
make bench-speed URL=http://127.0.0.1:8000 MODEL=local LABEL=my-model   # decode, long answer, mini-eval, wall-clock decode
make summary                                                           # tables from results/
```

Agent, long-context and security benchmarks: [bench/README.md](bench/README.md). Measurement details and limits:
[docs/methodology.md](docs/methodology.md).

## Repository layout

```
bench/        benchmark scripts, one JSON per run to results/: speed/, agents/, bugfix/, long_session/, context/,
              security/
configs/      launch scripts (splash/, llama.cpp/, strata/) and agent configs (agents/)
docs/
  findings/   one page per question, current answer first
  guides/     setup for Splash, llama.cpp, Strata and the agents
  archive/    findings pages as written on the day (superseded)
  methodology.md, journal.md
results/      raw JSON by benchmark (see results/README.md)
sprint/       speed layer for a local coding agent: pi extension, logging proxy, prompt, A/B runs
tools/        summarize.py (tables from results/), session_stats.py (engine stats from a Splash log),
              check_private.py (leak check)
.local/       private files, gitignored: grader, sandbox project, transcripts
```

## Contributing

Results from other Macs, and new models, runtimes and harnesses: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Model names and upstream projects belong to their authors.
