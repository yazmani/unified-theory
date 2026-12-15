#!/bin/sh
# Swift fine-tune of Qwen4-35B-A3B (GSQ-RCO IQ3_XXS) on Splash: the pick for fixing real bugs (docs/findings/models.md,
# fresh set). The model and the effort setting of the fast setup that sprint/run_bugfix.sh benchmarks: 23 of 61
# held-out bugs in 125 attempt-min, against 293 for the base model in the earlier setup (sprint/README.md).
#
#   MODEL=~/models/swift-qwen4/Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf \
#     DRAFT=~/models/drafts/Qwen4-35B-A3B-DFlash2 ./configs/splash/qwen4-agent.sh
# Model: ukisai/Swift-Qwen4-35B-A3B-GSQ-RCO-GGUF (IQ3_XXS, 15.5 GB), with the n-gram table as its second part next to
# it: ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF, ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf (21.8 GB, read from disk), saved
# or linked as ...-00002-of-00002.gguf. Drafter: RadixArk/Qwen4-35B-A3B-Dflash2.
# The same script serves the base model (ISTA's IQ3_XXS or IQ3_S, Unsloth's UD-Q4_K_M) with that drafter.
#
# EFFORT (default low) is the effort of requests that set none, which is what pi sends with configs/agents/pi-models.json.
# The benchmark set it per request through sprint/proxy.py (`--policy effort:low`); the server flag does the same:
# on two coding prompts a request without an effort thought for 151-832 tokens with the flag (167-802 when it asked
# for low itself) and for 1,114-4,015 without it. EFFORT= (empty) leaves the model's own default.
set -eu
MODEL="${MODEL:?set MODEL to the first GGUF part}"
DRAFT="${DRAFT:?set DRAFT to the Qwen4-35B-A3B-DFlash2 folder}"
EFFORT="${EFFORT-low}"
exec splash serve --model local/qwen4 --model-dir "$MODEL" --draft-model "$DRAFT" \
  --served-model-name "${NAME:-local}" --port "${PORT:-8000}" \
  ${EFFORT:+--default-reasoning-effort "$EFFORT"} \
  --thinking-token-budget "${THINKING_BUDGET:-8192}" --max-context "${CTX:-256K}" \
  --language-only --idle-release off --max-cache-disk 4G --persistent-cache
