# unified-theory

**Benchmarks for coding with local LLMs on Apple Silicon: models, runtimes and agent harnesses.**

Measures time to a finished coding task on one M5 Pro (48 GB), not just decode speed: hidden thinking, prompt
caching and the agent harness each changed session times by 2–6×. The name refers to the Mac's unified memory.

## Findings

| Question | Answer (2026-12-14) | Details |
|---|---|---|
| Which model fixes real bugs best? | **Qwen4-35B-A3B** (GSQ-RCO IQ3_S, 16.6 GB): 60 of 63 on 21 real upstream bugs and 20 of 22 on 11 harder ones, graded by upstream's hidden tests. Next: KAT-Ornith-HERO and Tiel-Coder (36 of 42). Under 10 GB: Ternary Bonsai 2.5 (17 of 21) | [models](docs/findings/models.md) |
| How to make the agent faster? | **The fast setup**: the Swift fine-tune of Qwen4, a prompt that states the goal and the limits once, low reasoning effort. The same 23 of 61 held-out bugs in 125 attempt-minutes against 293 | [sprint](sprint/README.md) |
| Long agent sessions and review? | **Qwen4-35B-A3B**: 4 long-session bugs in 5.5 min, 7 of 8 review issues. Most thorough review: Qwen3.8-Flash-Next (8 of 8, five times slower) | [models](docs/findings/models.md#other-checks) |
| Fast agent in 22 GB? | **KAT-Ornith-HERO-35B-A3B**: 235 tok/s, 6 of 8 review issues in 52–79 s | [models](docs/findings/models.md#other-checks) |
| Fastest runtime? | **Splash**: about 2× llama.cpp, Strata and oMLX on the same model, when a matching drafter exists | [runtimes](docs/findings/runtimes.md) |
| Does the harness matter? | Yes, 2–5× in time on the same model; **pi** is fastest on Splash. No harness changed how many bugs get fixed | [harnesses](docs/findings/harnesses.md) |
| What matters most for agents? | **Prompt reuse across turns**: without it every harness ran 2.5–5.7× slower. Then the number of steps the model takes, more than tok/s | [harnesses](docs/findings/harnesses.md#on-strata) · [sprint](sprint/README.md#where-an-agents-time-goes) |
| Long context on 48 GB? | 256K fits, with 8 of 8 facts recalled. Qwen4 reads 250K in 1.9 min; dense 27B models take 13–15 min | [long-context](docs/findings/long-context.md) |
| Security review? | Any good coder: 16–18 of 18 planted flaws, no refusals. Uncensored builds scored no higher | [security-review](docs/findings/security-review.md) |
| Can it draw, design and animate? | Yes, to working order: the fast setup's model passes 205 of 209 scripted checks on 12 one-shot pages (SVG, three.js, shaders, simulations, a landing page, a dashboard, two games). A frontier model's pages work no more often but hold over twice the detail | [visual](bench/visual/README.md#results) |

Measured between 2026-11-22 and 12-13. Speed findings are solid. The bug-fix suite
([bench/bugfix](bench/bugfix/README.md)) is the best quality signal; review-issue counts come from one private
project with 1–2 runs ([methodology](docs/methodology.md)).

## Run the winning setups

| Goal | Script |
|---|---|
| Benchmark bug fixing (the fast setup) | [`sprint/run_bugfix.sh`](sprint/run_bugfix.sh) · [notes](sprint/README.md) |
| Serve Swift Qwen4-35B-A3B for your own agent | [`configs/splash/qwen4-agent.sh`](configs/splash/qwen4-agent.sh) · [guide](docs/guides/splash.md) |
| Fast agent, short tasks, 22 GB | [`configs/splash/kat-ornith-agent.sh`](configs/splash/kat-ornith-agent.sh) |
| Long sessions and reviews at 256K | [`configs/splash/flashnext-review.sh`](configs/splash/flashnext-review.sh) |
| Inkling-2-Mini | [`configs/splash/inkling.sh`](configs/splash/inkling.sh) |
| A model Splash has no drafter for | [`configs/llama.cpp/`](configs/llama.cpp/) · [guide](docs/guides/llama-cpp.md) |
| Connect Cline, Claude Code, pi or OpenCode | [`configs/agents/`](configs/agents/) · [guide](docs/guides/connect-agents.md) |

## Benchmark your own Mac

Python 3.11+ and an OpenAI-compatible server (Splash, llama-server, Strata, LM Studio). The core scripts have no
dependencies.

```sh
make bench-speed URL=http://127.0.0.1:8000 MODEL=local LABEL=my-model   # decode, long answer, mini-eval
make summary                                                           # tables from results/
```

Agent, bug-fix, long-context and security benchmarks: [bench/README.md](bench/README.md).

## Repository layout

```
bench/     benchmark scripts, one JSON per run to results/
configs/   launch scripts for Splash and llama.cpp, agent configs
docs/      findings (one page per question), guides, methodology
results/   raw JSON per run (results/README.md); `make summary` prints the tables
sprint/    speed layer for a local coding agent: pi extension, logging proxy, prompts, bench launcher
tests/     unit tests, no server needed: `make test`
tools/     summarize.py, session_stats.py, check_private.py, check_links.py
```

## Contributing

Results from other Macs, and new models, runtimes and harnesses: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Model names and upstream projects belong to their authors.
