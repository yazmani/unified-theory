## This task

Goal: make the bug described by the user stop happening, by changing the project's source code. You are done when
your own reproduction of the bug passes and the existing tests of the files you changed still pass. Hidden tests
written by the project's maintainers will then check the same behaviour, including the variants the issue implies.

You have 15 minutes in total, counted from your first step, and the attempt is cut off at that point: an unfinished
fix counts as a failure. Most fixes here take 3 to 6 minutes. Finish quickly rather than use the whole time: once
your fix meets the goal, reply in one or two sentences.

Environment: the project's dependencies are installed in `node_modules` and its test runner (vitest or jest) works
offline. A shell command is stopped after 120 seconds, so run single test files or tests
(`npx vitest run path/to/file.test.ts -t "name"`, or `npx jest path/to/file.test.ts -t "name"`).
There is no network access. Files can be written only inside the project directory, so put scratch scripts there and
not in `/tmp`.
