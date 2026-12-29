#!/bin/bash
# sprint/run_bugfix.sh LABEL [proxy args... | none]
#   Serve a model on Splash, put the sprint proxy in front of it, and run the bug-fix suite through an agent harness.
#
#   With no setting it runs the fast setup (sprint/README.md, 2026-12-13): the Swift IQ3_XXS build with the DFlash2
#   drafter, pi with the sprint extension (`slowtest` and `denied` added), the prompt addition prompts/goal.md, and
#   the proxy policy `effort:low`. Proxy args after LABEL replace `--policy effort:low`; the word `none` runs
#   without a policy.
#
#   Model and server:  MODEL_GGUF, DRAFT, SPLASH_ARGS; SERVER_CMD (another engine's serve command on port 8000,
#                      instead of Splash), SERVED_MODEL (the name it serves, default local)
#   Harness:           PI_BIN (the pi binary), or HARNESS (opencode, claude, dsh, omp) with HARNESS_BIN
#                      PI_EXTENSIONS (default sprint/pi-extension/sprint.ts), PI_APPEND_SYSTEM (a file added to pi's
#                      system prompt, default sprint/prompts/goal.md, goal-go.md, -rust.md or -ts.md by language), SPRINT_POLICIES and the extension's other
#                      SPRINT_* settings (bench defaults below); an empty value turns that part off
#                      PI_TOOLS (pi's --tools value, e.g. +codemode), PI_SETTINGS (pi settings as JSON)
#   Run:               TASKS (default bench/bugfix/tasks.json), RUNS (1), JOBS (4 attempts at once), ONLY (task ids),
#                      TIMEOUT (900 s per attempt), MAX_TOKENS (16384 per reply, thinking included: more than the
#                      thinking budget, or a long thought is cut off and the attempt ends), CLEAR_WS=1 (delete each attempt's project copy once graded;
#                      its transcript, patch and grade are kept)
#   Files:             SANDBOX (where attempt folders go, default $TMPDIR/agent-sandbox), CAPTURE_DIR (request and
#                      answer text, default .local/sprint: keep it out of git), SERVER_LOG (default
#                      CAPTURE_DIR/LABEL.server.log)
#
#   Writes one folder, results/sprint/LABEL/: bugfix.json (scores), requests.jsonl (one line per model request),
#   extension.jsonl (what the pi extension did), swap.log and engine.json (decode and prefill speed from the
#   Splash log). Running the same LABEL again resumes it.
set -u
main() {
LABEL=$1; shift
R=$(cd "$(dirname "$0")/.." && pwd); cd "$R"
MODEL_GGUF=${MODEL_GGUF:-$HOME/models/swift-qwen4-gsq-xxs/Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf}
DRAFT=${DRAFT:-$HOME/models/drafts/Qwen4-35B-A3B-DFlash2}
SPLASH_NOTE=${SPLASH_ARGS:+ $SPLASH_ARGS}   # serve options that differ from the default go into the run's notes
SPLASH_ARGS=${SPLASH_ARGS:---max-context 256K --thinking-token-budget 8192}
HARNESS=${HARNESS:-pi}   # pi, opencode or claude (Claude Code against the local server over /v1/messages)
BIN=${HARNESS_BIN:-${PI_BIN:?set PI_BIN to the pi binary, or HARNESS_BIN for another harness}}
SB=${SANDBOX:-${TMPDIR:-/tmp}/agent-sandbox}/bugfix
CAP=${CAPTURE_DIR:-.local/sprint}; OUT=results/sprint/$LABEL; mkdir -p "$CAP" "$OUT"
SLOG=${SERVER_LOG:-$CAP/$LABEL.server.log}
# The extension's own defaults fit any project. A bench attempt runs sandboxed, without network and against a time
# cap, so it adds: no network commands, no search outside the attempt's folder, the cap as the clock, `slowtest`
# (no background test runs or long sleeps after a timed-out test) and `denied` (one line when the sandbox refuses a path).
export SPRINT_POLICIES="${SPRINT_POLICIES-timeout,noscan,noweb,trim,slowtest,denied}" SPRINT_SCAN="${SPRINT_SCAN:-outside}"
if [ "$HARNESS" = pi ]; then
  # Go, Rust and TypeScript task lists get their version of the goal (same text, the language's environment line)
  GOAL=sprint/prompts/goal.md
  grep -q '"lang": "go"' "${TASKS:-bench/bugfix/tasks.json}" && GOAL=sprint/prompts/goal-go.md
  grep -q '"lang": "rust"' "${TASKS:-bench/bugfix/tasks.json}" && GOAL=sprint/prompts/goal-rust.md
  grep -q '"lang": "ts"' "${TASKS:-bench/bugfix/tasks.json}" && GOAL=sprint/prompts/goal-ts.md
  export PI_EXTENSIONS="${PI_EXTENSIONS-sprint/pi-extension/sprint.ts}" PI_APPEND_SYSTEM="${PI_APPEND_SYSTEM-$GOAL}"
  export SPRINT_LOG="${SPRINT_LOG-$R/$OUT/extension.jsonl}"   # counts of the extension's actions, no command or output text
fi
[ $# -eq 0 ] && set -- --policy effort:low   # the proxy policy of the fast setup
[ "${1:-}" = none ] && shift                 # `none`: the proxy only logs
export SPRINT_CLOCK_MIN="${SPRINT_CLOCK_MIN:-$(( ${TIMEOUT:-900} / 60 ))}"
pgrep -f "splash serve|llama-server -m|mirai server|bench/bugfix/run.py" >/dev/null && { echo "another server or run is active"; exit 1; }
if [ -n "${SERVER_CMD:-}" ]; then   # another engine, serving on port 8000 (e.g. "mirai server --model ID --port 8000")
  $SERVER_CMD > "$SLOG" 2>&1 &
else
  splash serve --model local/m --served-model-name local --port 8000 --language-only --idle-release off --max-cache-disk 4G \
    --no-webui --model-dir "$MODEL_GGUF" --draft-model "$DRAFT" $SPLASH_ARGS > "$SLOG" 2>&1 &
fi
SPID=$!
trap 'kill $SPID ${PPID_:-} ${MPID:-} 2>/dev/null' EXIT
for i in $(seq 600); do curl -sf http://127.0.0.1:8000/v1/models >/dev/null && break
  kill -0 $SPID 2>/dev/null || { echo "splash died"; tail -20 "$SLOG"; exit 1; }; sleep 1; done
python3 -I sprint/proxy.py --upstream http://127.0.0.1:8000 --port 8100 --log "$OUT/requests.jsonl" \
  --capture "$CAP/$LABEL" "$@" &
PPID_=$!
( while sleep 60; do echo "$(date +%T) swap $(sysctl -n vm.swapusage | awk '{print $6}')"; done ) > "$OUT/swap.log" &
MPID=$!
sleep 1
BENCH_NO_NET=1 BENCH_SANDBOX=1 python3 -I bench/bugfix/run.py --label "sprint-$LABEL" --harness "$HARNESS" --bin "$BIN" --base-url http://127.0.0.1:8100 \
  --model "${SERVED_MODEL:-local}" --runs "${RUNS:-1}" --jobs "${JOBS:-4}" --tasks "${TASKS:-bench/bugfix/tasks.json}" ${ONLY:+--only $ONLY} --timeout "${TIMEOUT:-900}" --max-tokens "${MAX_TOKENS:-16384}" ${CLEAR_WS:+--clear-ws} \
  --private-out "$SB" --out "$OUT/bugfix.json" --notes "${SERVER_CMD:-$(splash --version 2>&1 | head -1)$SPLASH_NOTE}; harness $HARNESS${PI_TOOLS:+ --tools $PI_TOOLS}${PI_SETTINGS:+ settings $PI_SETTINGS}; sprint proxy $*" | grep --line-buffered -vE "^ "
kill $PPID_ $SPID $MPID 2>/dev/null; wait $SPID 2>/dev/null
python3 -I tools/session_stats.py "$SLOG" --label "sprint-$LABEL" --out "$OUT/engine.json" >/dev/null 2>&1 || true
python3 -I sprint/report.py "$OUT/requests.jsonl"
exit 0
}
main "$@"   # the whole script is parsed before it runs: editing it mid-run is safe
