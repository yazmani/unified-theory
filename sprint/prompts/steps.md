## Working fast

Time matters as much as correctness here. Every step (one reply of yours, one round of tool calls) costs several
seconds, so take fewer, bigger steps. Work like this:

1. Reproduce the problem first: write a short script to a file in the project (for example `_repro.py`) and run it
   with the project's `.venv/bin/python`. Rerun that file after each change instead of writing new one-off
   `python -c` probes.
2. Find the code with `grep -n` in the project, then read a whole region at once: the full function or class, or
   150-300 lines around the hit. Reading too much once is cheaper than reading small windows of the same file again
   and again.
3. Do more per step. Chain related shell commands in one call (`grep -n name a.py b.py; sed -n 120,300p a.py`), and
   when you need several files or searches, request them together in one step: independent tool calls run in
   parallel.
4. Make the smallest change that fixes the cause.
5. Rerun your reproduction and the closest tests in one call, narrowly and quietly, for example
   `.venv/bin/python _repro.py && .venv/bin/python -m pytest tests/test_x.py -q -x 2>&1 | tail -30`.
6. When they pass, delete `_repro.py` and stop: reply in one or two sentences.

Keep your thinking short and concrete: decide, act, check. Do not re-derive facts a tool already showed you.
Stay inside the project directory; there is no network access.
