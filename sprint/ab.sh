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
#      SPLASH_ARGS, SANDBOX, CAPTURE_DIR (default .local/sprint).
#      SEQ=1: one attempt at a time instead, task by task, alternating which arm goes first. Slower, but it measures the
#      single-user case and keeps the arms from sharing decode lanes: run side by side, an arm that writes fewer
#      tokens frees lanes for the other one too, which hides part of its gain.
# Writes results/bugfix/bugfix-sprint-LABEL-{a,b}.json, results/sprint/LABEL-{a,b}.jsonl (proxy),
#        results/sprint/LABEL-{a,b}.ext.jsonl (pi extension actions), results/sprint/LABEL.swap.log.
set -u
main() {
  LABEL=$1
  R=$(cd "$(dirname "$0")/.." && pwd); cd "$R"
  MODEL_GGUF=${MODEL_GGUF:-$HOME/models/ornith35/KAT-Ornith-HERO-35B-A3B-Fusion.i1-Q4_K_M.gguf}
  DRAFT=${DRAFT:-$HOME/models/drafts/Qwen3.6-35B-A3B-DFlash2}
  SPLASH_ARGS=${SPLASH_ARGS:---max-context 256K --thinking-token-budget 8192}
  PI_BIN=${PI_BIN:?set PI_BIN to the pi binary}
  SB=${SANDBOX:-${TMPDIR:-/tmp}/agent-sandbox}/bugfix
  SLOG=/tmp/sprint-server-$LABEL.log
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
  sysctl_swap > "results/sprint/$LABEL.swap.log" &
  PIDS+=($!)
  local arm port penv pargs
  for arm in a b; do
    port=$([ $arm = a ] && echo 8100 || echo 8101)
    pargs=$([ $arm = a ] && echo "${A_PROXY:-}" || echo "${B_PROXY:-}")
    python3 -I sprint/proxy.py --upstream http://127.0.0.1:8000 --port $port --log "results/sprint/$LABEL-$arm.jsonl" \
      --capture "${CAPTURE_DIR:-.local/sprint}/$LABEL-$arm" $pargs > "/tmp/sprint-proxy-$LABEL-$arm.log" 2>&1 &
    PIDS+=($!)
  done
  sleep 1
  rm -f "results/sprint/$LABEL-a.ext.jsonl" "results/sprint/$LABEL-b.ext.jsonl"
  if [ "${SEQ:-0}" = 1 ]; then
    local ids n=0 order
    ids=${ONLY:-$(python3 -I -c "import json,sys;t=json.load(open(sys.argv[1]));t=t if isinstance(t,list) else t.get('tasks',t);print(' '.join(x['id'] for x in t))" "${TASKS:-bench/bugfix/tasks.json}")}
    for id in $ids; do
      n=$((n + 1)); order=$([ $((n % 2)) = 1 ] && echo "a b" || echo "b a")
      for arm in $order; do
        port=$([ $arm = a ] && echo 8100 || echo 8101)
        penv=$([ $arm = a ] && echo "${A_ENV:-}" || echo "${B_ENV:-}")
        pargs=$([ $arm = a ] && echo "${A_PROXY:-}" || echo "${B_PROXY:-}")
        env SPRINT_LOG="$R/results/sprint/$LABEL-$arm.ext.jsonl" $penv \
          python3 -I bench/bugfix/run.py --label "sprint-$LABEL-$arm" --harness pi --bin "$PI_BIN" \
          --base-url http://127.0.0.1:$port --model local --runs "${RUNS:-1}" --jobs 1 \
          --tasks "${TASKS:-bench/bugfix/tasks.json}" --only $id --private-out "$SB" \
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
    env SPRINT_LOG="$R/results/sprint/$LABEL-$arm.ext.jsonl" $penv \
      python3 -I bench/bugfix/run.py --label "sprint-$LABEL-$arm" --harness pi --bin "$PI_BIN" \
      --base-url http://127.0.0.1:$port --model local --runs "${RUNS:-1}" --jobs "${JOBS:-2}" \
      --tasks "${TASKS:-bench/bugfix/tasks.json}" ${ONLY:+--only $ONLY} --private-out "$SB" \
      --notes "$(splash --version 2>&1 | head -1); A/B arm $arm; env: $penv; proxy: $pargs" \
      2>&1 | grep --line-buffered -vE "^ " | sed -u "s/^/[$arm] /" &
    RUNPIDS+=($!)
  done
  wait "${RUNPIDS[@]}"
  fi
  echo "end $(date +%T) swap $(sysctl -n vm.swapusage | awk '{print $6}')"
  kill "${PIDS[@]}" 2>/dev/null; wait "${PIDS[0]}" 2>/dev/null
  python3 -I tools/session_stats.py "$SLOG" --label "sprint-$LABEL" >/dev/null 2>&1 || true
  python3 -I sprint/compare.py "$LABEL"
  exit 0
}
main "$@"
