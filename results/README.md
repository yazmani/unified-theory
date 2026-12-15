# results/

Raw output of the benchmarks, one JSON per run, laid out like [bench/](../bench/). Findings that use them are in
[docs/findings/](../docs/findings/). `make summary` prints tables from these files. No file holds prompts, answers
or code: counts and times only.

```
speed/           bench/speed
  decode/          oai_bench.py      YYYYMMDD-<label>.json       
  raw-decode/      raw_decode.py     raw-<label>.json (wall-clock decode, non-streamed)
  long-answer/     long_answer.py    long-genpython-<label>.json
  eval/            mini_eval.py      eval-<label>.json
  llama-bench/     llama-bench       Markdown tables
context/         bench/context     longctx-<label>-<N>k.json, multiturn-<label>.json, session-<label>.json
security/        bench/security    sec-<label>.json (per-snippet hit / refusal)
livecodebench/   EvalScope         lcb-<label>-<window>.json (difficulty / pass / output tokens per problem)
agents/          bench/agents, bench/long_session
  cline/           cline_bench.py    cline-<label>.json (timing and counts)
  harness/         harness_bench.py  harness-<harness>-<label>.json or harness-<label>-<harness>.json
  long-session/    harness_bench.py + long_session/grade.py   longsess-<label>-<harness>.json, grade-<label>-<harness>.json
  cline-session-summary.json         generic quality scores of the early Cline runs, from a private grader
bugfix/          bench/bugfix/run.py   <label>.json
sprint/          sprint/run_bugfix.sh, sprint/ab.sh   one folder per run
engine-stats/    tools/session_stats.py   stats-<label>.json: every request of a run, from the Splash server log
visual/          bench/visual/grade.py    <label>.json: per task, the checks passed and failed, time and tokens
```

## Bug-fix runs

`bugfix/<label>.json`: pass rate with its 95% interval, and per task and run: resolved, tests passed, time,
tool calls, tokens. Labels: `bugfix-<model>` (main set), `hard-<model>` (hard set), `frontier-<model>-<set>`
(Claude Code on a cloud model). Runs made through the sprint scripts are under `sprint/`.

## Sprint runs

One folder per run of [`sprint/run_bugfix.sh`](../sprint/run_bugfix.sh), named by its label
`<build>-<set>[-<setup>]` (sets: `main`, `hard`, `fresh-core`, `fresh-dev` for the quick set, `fresh-rest` for the
held-out 61). `python3 tools/summarize.py sprint` prints one row per run; each `bugfix.json` carries its setup in `notes`.

| File | What |
|---|---|
| `bugfix.json` | the scores, same format as `bugfix/<label>.json` |
| `engine.json` | decode and prefill speed, cache hits and draft acceptance, from the server log |

A paired run of [`sprint/ab.sh`](../sprint/ab.sh) has an `a/` and a `b/` folder with one `bugfix.json` each. The
scripts also write `requests.jsonl`, `extension.jsonl` and `swap.log` into the folder; those raw logs are
gitignored.

## Labels

Labels encode the setup: `<engine>-<model/quant>-<options>`, e.g. `splash-katornith-q4km-tb8k` (thinking budget
8K), `strata-sq15-dspark`, `unsloth-llamacpp-iq4xs-dspark3`, `tiel-q4kxl-mtp1-rb8k` (llama.cpp, MTP n-max 1,
reasoning budget 8K). Suffixes: `-r2` second run, `-lc` long-context run, `-sec3` security run (third version of the
check), `-effortnone` / `-nothink` thinking off, `-think` the model's default thinking, `-clean` a rerun on an idle machine, `-expNN` an NN GB expert store, `-pc-*` persistent-cache runs,
`-ctx256k` run with `--max-context 256K`, `-ckpt` / `-0220` Strata with the #6627 checkpoint engine / stock 0.2.20.

All runs: Apple M5 Pro, 48 GB, macOS 27.2 ([methodology](../docs/methodology.md)).
