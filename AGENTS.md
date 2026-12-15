# Instructions for coding agents

This repo is public. Read [CONTRIBUTING.md](CONTRIBUTING.md) first; the rules below are the ones agents break.
Most are enforced by `make check`: fix the file, never the check.

## What goes where

| You have | It goes | Never |
|---|---|---|
| An answer, the table behind it, how to reproduce it | the matching page in `docs/findings/`, `sprint/README.md` or a bench README | a new page for one result |
| A run's scores | `results/…` as JSON (for a sprint run: `bugfix.json` and `engine.json`) | a hand-written run table: `python3 tools/summarize.py` prints it |
| Raw per-request logs (`requests.jsonl`, `extension.jsonl`, `swap.log`) | left on disk, gitignored | `git add -f` |
| A plan, status, journal, run log, experiment notes, a reading of single tasks | `.local/notes/` (gitignored) | a tracked file |
| A one-off script, a prompt or config no longer used, a superseded page | `.local/retired/` | kept "for reference" in the tree |
| A run that is not valid | `.local/results-invalid/` | `results/` |
| A valid run that earned no public line (see below) | `.local/results-unpublished/`, same layout as `results/` | `results/` |

## What earns a public line

Most experiments end in "no". Publish one only when a reader can use it:

- **It changes a pick or a default** (a model, a build, an engine version, a setting), or
- **it is a lesson that holds beyond one file**: less thinking loops below `low`, more bits buy no solves.

Everything else (one more quant, model, flag or template that was no better) is one line in
`.local/notes/experiments.md`, with its scores in `.local/results-unpublished/`. When a new result only repeats a
published lesson, widen that row's list instead of adding one ("Other builds: …").

**Commits follow the same rule.** One commit per change to what the repo says, not one per run; batch a session's
verdicts into it.

## Writing

- **Write for an outside reader.** No "we tried", no order of events, no notes to self. Say what is true now.
- **At most one row per result.** A published verdict adds or changes one row or one bullet. Do not add a paragraph where a row does.
- **Edit in place, do not append.** When a result replaces another, rewrite the line; do not keep both.
- **One fact, one place.** Other pages link to it.
- **Keep pages short.** `make links` fails a page with more than 1,000 words outside its tables: cut it, do not
  split it. It also fails any tracked plan, journal, log or archive file.

## Privacy

- **No private detail.** No names, home paths, e-mail addresses, host names, and nothing about other projects on
  the machine. A run disturbed by other load gets a short flag (swap grew), not a story.
- **Days, not times of day**, everywhere:
  - Markdown: no clock times and no words for the time of day (`make privacy` rejects both).
  - Result files: `when`, `started` and `updated` hold `YYYY-MM-DD`; file names hold `YYYYMMDD`. A test fails
    anything else, so a new bench script must write dates the same way.
  - Commits: the post-commit hook moves each one to the start of its day, UTC. Leave it on (`make hooks`).
- Text quoted from a public issue (task prompts) stays as it was reported.

## Before a commit

- **`make check` must pass**: lint, privacy, links, tests. Never weaken a test, raise a limit or remove a term
  from `.local/private-terms` to make it pass.
- Commit locally. Push, and anything that rewrites history, only when the owner asks.
