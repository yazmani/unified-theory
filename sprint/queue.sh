#!/bin/bash
# sprint/queue.sh: the experiment queue. Each line is one paired A/B run (sprint/ab.sh): main set, 1 run, 2 attempts
# at once per arm. B adds one change to A. PI_BIN must be set.
set -u
main() {
  cd "$(dirname "$0")/.."
  local E=PI_EXTENSIONS=sprint/pi-extension/sprint.ts
  ab() { local label=$1; echo "=== $label $(date +%T)"; env "${@:2}" bash sprint/ab.sh "$label" > "/tmp/sprint-ab-$label.out" 2>&1
    sed -n '/^== /,$p' "/tmp/sprint-ab-$label.out" | head -6; }
  ab hygiene A_ENV= B_ENV=$E
  ab budget4k A_ENV=$E B_ENV=$E B_PROXY="--policy budget:4096"
  ab prompt A_ENV=$E B_ENV="$E PI_APPEND_SYSTEM=sprint/prompts/fast.md"
  ab adaptive A_ENV=$E B_ENV=$E B_PROXY="--policy adaptive:8192/1024"
  echo "=== done $(date +%T)"
  exit 0
}
main "$@"
