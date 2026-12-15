#!/bin/bash
# sprint/ab.sh LABEL: a paired A/B run. One Splash server, two arms run at the same time against it, each through its
# own proxy, each with half the attempt slots. Both arms see the same machine load (other apps, memory pressure), which
# a run-after-run comparison cannot promise: a baseline run on 2026-11-30 lost 4 minutes per attempt to Splash's
# memory governor while other apps held the memory.
#
#   PI_BIN=... A_ENV="" B_ENV="PI_EXTENSIONS=sprint/pi-extension/sprint.ts" B_PROXY="--policy budget:4096" \
#     bash sprint/ab.sh hygiene
#
# Env: A_ENV / B_ENV (space-separated VAR=value for that arm's harness: PI_EXTENSIONS, PI_APPEND_SYSTEM, SPRINT_*),
#      A_PROXY / B_PROXY (proxy --policy args), TASKS, RUNS (1), JOBS (per arm, 2), ONLY, MODEL_GGUF, DRAFT,
#      SPLASH_ARGS, SANDBOX, CAPTURE_DIR (default .local/sprint; the server and proxy logs go there too).
#      CLEAR_WS=1: delete each attempt's project copy once graded.
#      SEQ=1: one attempt at a time instead, task by task, alternating which arm goes first. Slower, but it measures the
#      single-user case and keeps the arms from sharing decode lanes: run side by side, an arm that writes fewer
#      tokens frees lanes for the other one too, which hides part of its gain.
# Writes one folder, results/sprint/LABEL/: a/ and b/ with bugfix.json (scores), requests.jsonl (proxy) and
#        extension.jsonl (pi extension actions) of each arm, and swap.log and engine.json for both.
set -u
main() {
  LABEL=$1
  R=$(cd "$(dirname "$0")/.." && pwd); cd "$R"
  MODEL_GGUF=${MODEL_GGUF:-$HOME/models/swift-qwen4-gsq-xxs/Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf}
  DRAFT=${DRAFT:-$HOME/models/drafts/Qwen4-35B-A3B-DFlash2}
  SPLASH_ARGS=${SPLASH_ARGS:---max-context 256K --thinking-token-budget 8192}
  PI_BIN=${PI_BIN:?set PI_BIN to the pi binary}
  SB=${SANDBOX:-${TMPDIR:-/tmp}/agent-sandbox}/bugfix
  CAP=${CAPTURE_DIR:-.local/sprint}; OUT=results/sprint/$LABEL; mkdir -p "$CAP" "$OUT/a" "$OUT/b"
  SLOG=$CAP/$LABEL.server.log
  # Bench defaults of the extension, as in run_bugfix.sh; an arm's A_ENV / B_ENV overrides them.
  export SPRINT_POLICIES="${SPRINT_POLICIES-timeout,noscan,noweb,trim,slowtest,denied}" SPRINT_SCAN="${SPRINT_SCAN:-outside}"
  export SPRINT_CLOCK_MIN="${SPRINT_CLOCK_MIN:-15}"
  pgrep -f "splash serve|llama-server -m|bench/bugfix/run.py" >/dev/null && { echo "another server or run is active"; exit 1; }
  PIDS=()
  trap 'kill "${PIDS[@]}" 2>/dev/null; wait 2>/dev/null' EXIT
  echo "start $(date +%T) swap $(sysctl -n vm.swapusage | awk '{print $6}')"
  splash serve --model local/m --served-model-name local --port 8000 --language-only --idle-release off \
    --max-cache-disk 4G --no-webui --model-dir "$MODEL_GGUF" --draft-model "$DRAFT" $SPLASH_ARGS > "$SLOG" 2>&1 &
  PIDS+=($!)
  for i in $(seq 600); do curl -sf http://127.0.0.1:8000/v1/models >/dev/null && break
    kill -0 "${PIDS[0]}" 2>/dev/null || { echo "splash died"; tail -20 "$SLOG"; exit 1; }; sleep 1; done
  sysctl_swap() { while sleep 60; do echo "$(date +%T) swap $(sysctl -n vm.swapusage | awk '{print $6}')"; done; }
  sysctl_swap > "$OUT/swap.log" &
  PIDS+=($!)
  local arm port penv pargs
  for arm in a b; do
    port=$([ $arm = a ] && echo 8100 || echo 8101)
    pargs=$([ $arm = a ] && echo "${A_PROXY:-}" || echo "${B_PROXY:-}")
    python3 -I sprint/proxy.py --upstream http://127.0.0.1:8000 --port $port --log "$OUT/$arm/requests.jsonl" \
      --capture "$CAP/$LABEL-$arm" $pargs > "$CAP/$LABEL-$arm.proxy.log" 2>&1 &
    PIDS+=($!)
  done
  sleep 1
  rm -f "$OUT/a/extension.jsonl" "$OUT/b/extension.jsonl"
  if [ "${SEQ:-0}" = 1 ]; then
    local ids n=0 order
    ids=${ONLY:-$(python3 -I -c "import json,sys;t=json.load(open(sys.argv[1]));t=t if isinstance(t,list) else t.get('tasks',t);print(' '.join(x['id'] for x in t))" "${TASKS:-bench/bugfix/tasks.json}")}
    for id in $ids; do
      n=$((n + 1)); order=$([ $((n % 2)) = 1 ] && echo "a b" || echo "b a")
      for arm in $order; do
        port=$([ $arm = a ] && echo 8100 || echo 8101)
        penv=$([ $arm = a ] && echo "${A_ENV:-}" || echo "${B_ENV:-}")
        pargs=$([ $arm = a ] && echo "${A_PROXY:-}" || echo "${B_PROXY:-}")
        env SPRINT_LOG="$R/$OUT/$arm/extension.jsonl" $penv \
          python3 -I bench/bugfix/run.py --label "sprint-$LABEL-$arm" --harness pi --bin "$PI_BIN" \
          --base-url http://127.0.0.1:$port --model local --runs "${RUNS:-1}" --jobs 1 \
          --tasks "${TASKS:-bench/bugfix/tasks.json}" --only $id --private-out "$SB" --out "$OUT/$arm/bugfix.json" ${CLEAR_WS:+--clear-ws} \
          --notes "$(splash --version 2>&1 | head -1); A/B arm $arm, one attempt at a time; env: $penv; proxy: $pargs" \
          2>&1 | grep --line-buffered -vE "^ |^[{}]" | sed -u "s/^/[$arm] /"
      done
    done
  else
  local RUNPIDS=()
  for arm in a b; do
    port=$([ $arm = a ] && echo 8100 || echo 8101)
    penv=$([ $arm = a ] && echo "${A_ENV:-}" || echo "${B_ENV:-}")
    pargs=$([ $arm = a ] && echo "${A_PROXY:-}" || echo "${B_PROXY:-}")
    env SPRINT_LOG="$R/$OUT/$arm/extension.jsonl" $penv \
      python3 -I bench/bugfix/run.py --label "sprint-$LABEL-$arm" --harness pi --bin "$PI_BIN" \
      --base-url http://127.0.0.1:$port --model local --runs "${RUNS:-1}" --jobs "${JOBS:-2}" \
      --tasks "${TASKS:-bench/bugfix/tasks.json}" ${ONLY:+--only $ONLY} --private-out "$SB" --out "$OUT/$arm/bugfix.json" ${CLEAR_WS:+--clear-ws} \
      --notes "$(splash --version 2>&1 | head -1); A/B arm $arm; env: $penv; proxy: $pargs" \
      2>&1 | grep --line-buffered -vE "^ " | sed -u "s/^/[$arm] /" &
    RUNPIDS+=($!)
  done
  wait "${RUNPIDS[@]}"
  fi
  echo "end $(date +%T) swap $(sysctl -n vm.swapusage | awk '{print $6}')"
  kill "${PIDS[@]}" 2>/dev/null; wait "${PIDS[0]}" 2>/dev/null
  python3 -I tools/session_stats.py "$SLOG" --label "sprint-$LABEL" --out "$OUT/engine.json" >/dev/null 2>&1 || true
  python3 -I sprint/compare.py "$LABEL" --tasks "${TASKS:-bench/bugfix/tasks.json}"
  exit 0
}
main "$@"
