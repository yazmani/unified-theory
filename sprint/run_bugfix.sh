#!/bin/bash
# sprint/run_bugfix.sh LABEL [proxy --policy args...]
#   Serve KAT-Ornith-HERO on Splash, put the sprint proxy in front of it, and run the bug-fix suite through pi.
#   Env: HARNESS (pi; or opencode, claude, with HARNESS_BIN), TASKS (default bench/bugfix/tasks.json), RUNS (1), JOBS (4), ONLY (task ids), TIMEOUT (900 s per attempt), MODEL_GGUF, DRAFT, SPLASH_ARGS,
#        PI_BIN (pi binary), SANDBOX (where attempt workspaces go), PI_EXTENSIONS (pi extensions, e.g.
#        sprint/pi-extension/sprint.ts), CAPTURE_DIR (request and answer text, default .local/sprint: keep out of git).
#   Writes results/bugfix/bugfix-sprint-LABEL.json (scores) and results/sprint/LABEL.jsonl (one line per request).
set -u
main() {
LABEL=$1; shift
R=$(cd "$(dirname "$0")/.." && pwd); cd "$R"
MODEL_GGUF=${MODEL_GGUF:-$HOME/models/ornith35/KAT-Ornith-HERO-35B-A3B-Fusion.i1-Q4_K_M.gguf}
DRAFT=${DRAFT:-$HOME/models/drafts/Qwen3.6-35B-A3B-DFlash2}
SPLASH_ARGS=${SPLASH_ARGS:---max-context 256K --thinking-token-budget 8192}
HARNESS=${HARNESS:-pi}   # pi, opencode or claude (Claude Code against the local server over /v1/messages)
BIN=${HARNESS_BIN:-${PI_BIN:?set PI_BIN to the pi binary, or HARNESS_BIN for another harness}}
SB=${SANDBOX:-${TMPDIR:-/tmp}/agent-sandbox}/bugfix
SLOG=${SERVER_LOG:-/tmp/sprint-server-$LABEL.log}
pgrep -f "splash serve|llama-server -m|bench/bugfix/run.py" >/dev/null && { echo "another server or run is active"; exit 1; }
splash serve --model local/m --served-model-name local --port 8000 --language-only --idle-release off --max-cache-disk 4G \
  --no-webui --model-dir "$MODEL_GGUF" --draft-model "$DRAFT" $SPLASH_ARGS > "$SLOG" 2>&1 &
SPID=$!
trap 'kill $SPID ${PPID_:-} ${MPID:-} 2>/dev/null' EXIT
for i in $(seq 600); do curl -sf http://127.0.0.1:8000/v1/models >/dev/null && break
  kill -0 $SPID 2>/dev/null || { echo "splash died"; tail -20 "$SLOG"; exit 1; }; sleep 1; done
python3 -I sprint/proxy.py --upstream http://127.0.0.1:8000 --port 8100 --log "results/sprint/$LABEL.jsonl" \
  --capture "${CAPTURE_DIR:-.local/sprint}/$LABEL" "$@" &
PPID_=$!
( while sleep 60; do echo "$(date +%T) swap $(sysctl -n vm.swapusage | awk '{print $6}')"; done ) > "results/sprint/$LABEL.swap.log" &
MPID=$!
sleep 1
BENCH_NO_NET=1 BENCH_SANDBOX=1 python3 -I bench/bugfix/run.py --label "sprint-$LABEL" --harness "$HARNESS" --bin "$BIN" --base-url http://127.0.0.1:8100 \
  --model local --runs "${RUNS:-1}" --jobs "${JOBS:-4}" --tasks "${TASKS:-bench/bugfix/tasks.json}" ${ONLY:+--only $ONLY} --timeout "${TIMEOUT:-900}" \
  --private-out "$SB" --notes "$(splash --version 2>&1 | head -1); harness $HARNESS; sprint proxy $*" | grep --line-buffered -vE "^ "
kill $PPID_ $SPID $MPID 2>/dev/null; wait $SPID 2>/dev/null
python3 -I tools/session_stats.py "$SLOG" --label "sprint-$LABEL" >/dev/null 2>&1 || true
python3 -I sprint/report.py "results/sprint/$LABEL.jsonl"
exit 0
}
main "$@"   # the whole script is parsed before it runs: editing it mid-run is safe
