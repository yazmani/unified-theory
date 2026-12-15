# unified-theory: common tasks. Run `make help`.
PY ?= python3
URL ?= http://127.0.0.1:8000
MODEL ?= local
LABEL ?= my-model

.PHONY: help check privacy links lint test test-ext summary bench-speed clear-attempts hooks

help:  ## list targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-15s %s\n", $$1, $$2}'

check: lint privacy links test test-ext  ## everything CI runs: lint, privacy and link checks, Python and extension tests, compile
	@$(PY) -m compileall -q bench tools sprint tests && echo "compile: ok"

test:  ## unit tests of the Python parts (standard library, no server or model needed)
	@$(PY) -m unittest discover -s tests -q 2>&1 | tail -n 1 | grep -q '^OK' && echo "python tests: ok" \
	  || { $(PY) -m unittest discover -s tests; exit 1; }

test-ext:  ## tests of the pi extension (no pi, no model), if node is installed
	@if command -v node >/dev/null; then \
	  node --test sprint/pi-extension/sprint.test.mjs >/dev/null 2>&1 && echo "extension tests: ok" \
	    || { node --test sprint/pi-extension/sprint.test.mjs; exit 1; }; \
	else echo "extension tests: node not installed, skipped"; fi

lint:  ## ruff (or `uvx ruff`), if installed
	@if command -v ruff >/dev/null; then ruff check bench tools sprint tests; \
	elif command -v uvx >/dev/null; then uvx -q ruff check bench tools sprint tests; \
	else echo "lint: ruff not installed, skipped (pip install ruff)"; fi

privacy:  ## fail if tracked files contain personal paths, e-mails, host names or .local/private-terms
	@$(PY) tools/check_private.py

links:  ## fail on a broken link between docs, a page past 1,000 words of prose, or a tracked working note
	@$(PY) tools/check_links.py

summary:  ## print Markdown tables from results/
	@$(PY) tools/summarize.py

bench-speed:  ## decode + long answer + mini-eval against URL (model MODEL), saved under LABEL
	$(PY) -I bench/speed/oai_bench.py --url $(URL) --model $(MODEL) --label $(LABEL) --runs 2
	$(PY) -I bench/speed/long_answer.py --url $(URL) --label $(LABEL) --extra '{"model":"$(MODEL)"}'
	$(PY) -I bench/speed/mini_eval.py --url $(URL) --label $(LABEL) --extra '{"model":"$(MODEL)"}'
	$(PY) -I bench/speed/raw_decode.py --url $(URL) --model $(MODEL) --label $(LABEL)

clear-attempts:  ## delete the project copies of graded bug-fix attempts (transcript, patch and grade are kept)
	@$(PY) -I bench/bugfix/clear.py

hooks:  ## run the privacy and link checks before every commit
	@git config core.hooksPath .githooks && echo "hooks: pre-commit privacy and link checks enabled"
