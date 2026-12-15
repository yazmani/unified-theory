# Contributing

Most useful: results from another Mac for models already here; a new model, runtime or harness measured with the
existing scripts; harder benchmarks.

## A valid run

- One model server at a time. Record `sysctl vm.swapusage` before and after; flag or discard a run where swap grew.
- Record versions (runtime, model file and quant) in `--notes` or the label, and the machine (chip, memory).
- Compare setups back to back under the same conditions.

```sh
make bench-speed URL=http://127.0.0.1:8000 MODEL=local LABEL=m3max-64g-splash-katornith-q4km
```

Label format: `[machine-]<engine>-<model/quant>-<options>` ([results/README.md](results/README.md)). Then update
the matching page in `docs/findings/`. Build tables from the JSON (`make summary`) where possible.

## Writing docs

The repo is public. A tracked file holds what a reader can use: the answer, the table that supports it, how to
reproduce it. Everything else stays in `.local/` (gitignored), for people and coding agents alike.

- **Public:** findings (current answer first), guides, methodology, benchmark READMEs, result JSON.
- **Private (`.local/notes/`):** plans and status, journals, run logs, experiment narration, superseded pages,
  one-off scripts, anything you would not cite.
- **Not every run earns a line.** Publish a result that changes a pick or a default, or a lesson that holds
  beyond one file. A model, quant or flag that was simply no better stays in `.local/`.
- **One fact, one place.** Other pages link to it. A superseded result is rewritten, not kept beside the new one.
- **Tables and one-line bullets, not narration.** `make links` fails a page with more than 1,000 words
  outside its tables, and any plan, journal, log or archive file.
- **Dates, not times of day.** `make privacy` rejects clock times and words for the time of day in Markdown, and
  result files record the day of a run only.

## Privacy

Agent benchmarks run on real projects and can leak code or names.

- Keep project-specific files (sandbox copies, graders, transcripts) in `.local/`.
- Write words that must never be published into `.local/private-terms`, one per line.
- Run `make hooks` once. The pre-commit hook then blocks home-directory paths, temp paths, e-mail addresses,
  local host names, your private terms and times of day, and links to files or headings that do not exist.
  The post-commit hook moves each commit to the start of its day, UTC.

## Code

Python 3.11+, standard library only (`tokenizers` for the long-context scripts). Each script has a docstring with
a usage line, uses `argparse`, and writes one JSON result under `results/<category>/`.

`make check` is what CI runs: ruff, the privacy and link checks, the Python unit tests and the tests of the pi
extension (Node 22.18 or later). Logic that can be wrong without a model in the loop (parsers, request policies,
the leak check, the task files' consistency) gets a test in `tests/`.
