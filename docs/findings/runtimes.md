# Which runtime is fastest on an Apple Silicon Mac?

**Answer as of 2026-12-13: [Splash](https://github.com/incoai/splash)**, about 2× llama.cpp, Strata and oMLX on
the same model, when it has a drafter that matches the model. M5 Pro, 48 GB
([methodology](../methodology.md), [setup](../guides/splash.md)).

## Same model, different runtimes

Decode tok/s from the engine's counter, thinking off. Engines without a counter are timed by the client.

| Model | Runtime | Decode tok/s | Cline session |
|---|---|---:|---|
| **Tiel-Coder-35B-A3B** | **Splash 1.7.2**, DFlash 2 drafter | **191** | 94–101 s |
| | oMLX 0.8.3 + MTP | 126 | 85 s |
| | Unsloth llama.cpp b12588 + MTP | 98 | 142–168 s |
| | Unsloth llama.cpp, no speculative decoding | 70 | — |
| **Inkling-2-Mini** | **Splash 1.7.2** | **92–101** | 72–94 s |
| | Strata 0.2.19–0.2.23 | 45–66 | 105–341 s |
| | oMLX 0.8.3 + MTP | 55 | 370 s |
| | llama.cpp, with and without DSpark | 30–42 | 218–278 s |
| **Qwen3.8-27B** | **Splash 1.7.2**, GSQ-RCO IQ3_S | **96** | 154 s |
| | dspine-hybrid-mlx 0.4.0, 4-bit MLX | 90 | 166 s |
| **Ternary Bonsai 2.5 27B** | **Splash 1.7.2**, PQ2_0 | **145** | 268 s |
| | llama.cpp + MTP head, Q2_0 | 31 | 650 s |
| **Qwen4-35B-A3B**, replayed agent prompts of 2K–81K tokens | **Splash 1.7.6**, DFlash2 drafter | **99–289** | — |
| | Strata 0.2.27 + MTP | 69–110 | — |
| | sushi 1.9.2, native MTP | 82–92 | — |
| | oMLX 0.8.5 + MTP | 66–91 | — |
| | llama.cpp master, with and without MTP | 55–89 | — |
| | TensorFold 1.3.10, no drafter | 12–14 | — |

At 100K tokens of context the gap holds or widens: [long-context](long-context.md).

## What runs where

| Runtime | Runs | Note |
|---|---|---|
| **Splash** (Metal) | Qwen4, Qwen3.6-35B-A3B family, Qwen3.8-27B and Flash-Next, Inkling-2-Mini, Bonsai `PQ2_0` | needs a matching DFlash 2 drafter; streams the experts of files larger than memory from the SSD |
| llama.cpp (Unsloth fork, master) | everything with a GGUF | the general fallback, about half Splash's speed |
| Strata | Inkling-2-Mini, Qwen4 (its own file list), stock Flash-Next sizes | its drafter and speed mode start only on an M5 Max (64 GB+) |
| oMLX | MLX builds; any Splash model through Splash as its external engine | its own engine is slower; with Splash as the engine, Splash's speed |
| dspine-hybrid-mlx | Qwen3.8-27B | thorough at short context, 18 tok/s at 100K |
| sushi, TensorFold | their own Qwen4 packs | slower than Splash |

## Findings

1. **Splash roughly doubles decode speed**, and its prompt cache works with Cline and pi without configuration.
2. **The speed depends on the drafter matching the model.** Stock models and light fine-tunes accept 4–7 tokens
   per cycle; a distant fine-tune (TURBO-Fable) accepted 1.7 and ran at 21 tok/s. MTP heads yield about 2.
3. **Files larger than memory run if memory is capped**: for Flash-Next (66 GB),
   `--expert-memory 20G --max-memory 36G` keeps swap flat; the defaults refuse to start.
4. **Measure wall time to a finished answer.** Hidden thinking and prompt re-reading do not show in tok/s, and
   streamed tok/s can mislead (oMLX with Inkling: 261 streamed, 55 wall-clock).
5. **Prompt reuse across turns decides agent speed.** Stock Strata 0.2.20 re-read the whole conversation on every
   tool turn and ran every harness 2.5–5.7× slower ([harnesses](harnesses.md#on-strata)); 0.2.23 fixed it.
6. **oMLX with Splash as its external engine costs nothing**: the same decode (226 against 206 tok/s) and the
   same prompt reuse, with oMLX's dashboard.
7. **A drafter can backfire with several requests at once** (llama.cpp, a dense 9B): 30 → 58 tok/s alone, 6 tok/s
   per request with four. Measure at the concurrency you will use.
8. **Strata 0.2.27 runs Qwen4 at about half Splash's decode speed and a sixth of its prompt speed** (340–540
   tok/s against 2.2–5.3K).
9. **Splash 1.9.0 reads agent prompts 37–48% faster than 1.8.2** (1.7K against 1.2K tok/s, four attempts at once on
   the bug-fix suite), at the same solves. 1.8.2 decoded 23% faster than 1.8.1; 1.7.7 and 1.8.1 showed no gain.
10. **`--persistent-cache` only helps from the same working directory**: harnesses put the directory in the
    system prompt.

## Setup

Splash: [guides/splash](../guides/splash.md). llama.cpp: [guides/llama-cpp](../guides/llama-cpp.md). Strata:
[guides/strata](../guides/strata.md).

```sh
# oMLX (settings in a throwaway --base-path)
brew tap jundot/omlx https://github.com/jundot/omlx
brew install jundot/omlx/omlx --with-custom-kernel
omlx serve --model-dir DIR --base-path TMP --port 8000 --headless

```

Raw data: [results/](../../results/).
