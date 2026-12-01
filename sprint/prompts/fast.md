## Working fast

Time matters as much as correctness here. Work like this:

1. Reproduce the problem first with a short script or a single test, run with the project's `.venv/bin/python`.
2. Find the code with `grep -n` in the project, then read only the lines you need (`read` with offset and limit).
   When you need several files or searches, request them together in one step: independent tool calls run in
   parallel.
3. Make the smallest change that fixes the cause.
4. Rerun your reproduction and the closest tests, narrowly and quietly, for example
   `.venv/bin/python -m pytest tests/test_x.py -q -x 2>&1 | tail -30`.
5. When they pass, stop: reply in one or two sentences.

Keep your thinking short and concrete: decide, act, check. Do not re-derive facts a tool already showed you.
Stay inside the project directory; there is no network access.
