#!/bin/bash
# sprint/frontier.sh: a frontier baseline for the bug-fix suite. Claude Code on your own subscription runs the same
# tasks, the same prompt and the same 15-minute cap as the local models, one attempt at a time, one model after the
# other. Real HOME (the subscription login needs it) with --safe-mode (no CLAUDE.md, memory, MCP servers or hooks),
# no session saved, web tools, network commands and reads of private folders denied (bench/agents/harness_bench.py,
# harness `claude-sub`). Uses your plan's usage. Check afterwards with sprint/frontier_audit.py.
#
#   bash sprint/frontier.sh                        # hard set, haiku sonnet opus
#   MODELS="sonnet" SET=main bash sprint/frontier.sh
#   SMOKE=1 bash sprint/frontier.sh                # one hard task with haiku, to check the login and the setup
#
# Writes results/bugfix/bugfix-frontier-MODEL-SET.json. Transcripts stay in the private sandbox.
set -u
main() {
  cd "$(dirname "$0")/.."
  local set=${SET:-hard} models=${MODELS:-haiku sonnet opus} only=() tasks sfx=""
  tasks=$([ "$set" = hard ] && echo bench/bugfix/tasks-hard.json || echo bench/bugfix/tasks.json)
  if [ "${SMOKE:-0}" = 1 ]; then models=haiku; only=(--only sympy-30986); sfx=-smoke; fi
  for m in $models; do
    echo "=== $m $set $(date +%T)"
    python3 -I bench/bugfix/run.py --label "frontier-$m-$set$sfx" --harness claude-sub --model "$m" \
      --base-url https://api.anthropic.com --runs 1 --jobs 1 --tasks "$tasks" ${only[@]+"${only[@]}"} \
      --notes "Claude Code $(claude --version 2>/dev/null | head -1), subscription, model alias $m, safe mode, no network" \
      | grep --line-buffered -vE "^ |^[{}]"
  done
  echo "=== done $(date +%T)"
}
main "$@"
