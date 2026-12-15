# Long context on 48 GB: how deep can local models go, and how fast?

**Answer as of 2026-12-07:** 256K of context fits on 48 GB, and every model recalled 8 of 8 hidden facts at
99–250K tokens. Speed is what changes with depth. Qwen4-35B-A3B reads 250K in 1.9 min; Qwen3.8-Flash-Next keeps
81% of its decode speed at 250K, KAT-Ornith 62%; dense 27B models need 13–15 min just to read the prompt.

Script: `bench/context/long_context.py`: a haystack of real source code sized with the model's tokenizer, with 8
constants hidden at 5–95% depth. Raw data: [results/context](../../results/context/).

## 250K on Splash

`--max-context 256K`, a 248K-token prompt, one model at a time, swap flat.

| Model | Prompt read: tok/s (time) | Decode at 250K | at 100K | short prompt |
|---|---|---:|---:|---:|
| **Qwen4-35B-A3B UD-Q4_K_M** | **2,218 (1.9 min)** | 273† | 189 | 174 |
| **Qwen4-35B-A3B GSQ-RCO IQ3_S** | **2,243 (1.9 min)** | 290† | 302† | 186 |
| Swift-1.5 Qwen3.8-Flash-Next Q2_0 | 1,115 (3.7 min) | 120 | — | 125 |
| Qwen3.8-Flash-Next GSQ-RCO Q2_0 | 1,118 (3.7 min) | 104 | 127 | 129 |
| KAT-Ornith-HERO fusion | 951 (4.4 min) | 145 | 160 | 235 |
| Qwen3.8-27B GSQ-RCO IQ3_S | 320 (12.9 min) | 61 | 75 | 96 |
| Ternary Bonsai 2.5 27B PQ2_0 | 267 (15.5 min) | 69 | 99 | 145 |

† Short answers that mostly repeat prompt text, which the drafter predicts well. In a real long session Qwen4
decoded at 153–167 tok/s at a 122–124K prompt.

- **Qwen4 does not slow with depth**: 2,404 tok/s at 100K, 2,218 at 250K.
- **Flash-Next slows least among the Qwen3.x models**: from 100K to 250K its prompt read drops 7%, KAT-Ornith's
  46%, the 27B models' 33–37%.
- **Qwen4's 4-bit KV cache costs nothing at depth**: with `--kv-format nvfp4` the Swift fine-tune (IQ3_XXS) read
  248K at 2,302 tok/s against 2,340 with the default `int8`, and recalled 8 of 8 either way.
- **Thinking models need room to answer**: with a 3,000-token answer limit two of them spent it all thinking;
  with 12,000 they recalled 8 of 8.

## Why some models hold up: attention design

From the GGUF metadata of the files tested:

| | Qwen3.8-Flash-Next | KAT-Ornith (Qwen3.6-35B-A3B) | Qwen3.8-27B, Bonsai 2.5 |
|---|---|---|---|
| Type | MoE: 512 experts, 10 + 1 shared per token | MoE: 256 experts, 8 + 1 shared per token | dense |
| Parameters computed per token | ~6.6B | ~3B | ~26B |
| Linear-attention / full-attention layers | 36 / 12 | 30 / 10 | 48 / 16 |
| Tokens each full-attention layer reads | **~2,048 picked by an indexer** | all | all |

- **File size is not work per token.** Flash-Next computes a quarter of what the dense 27B does, in a file more
  than 5× larger.
- **All three use mostly linear attention**, whose cost is flat with depth. The full-attention layers are what
  slows down.
- **Flash-Next's full-attention layers are sparse**: each query attends to the top 2,048 tokens. Qwen4 uses the
  same design. In the others every query attends to every token.

A count of the work per prompt token (weights, plus attention at the average position) predicts the slowdown
from 100K to 250K: Flash-Next 0.94× predicted and 0.93× measured, KAT-Ornith 0.54× and 0.54×, Qwen3.8-27B 0.71×
and 0.63×.

## 100K across runtimes

| Model | Runtime | Prompt read tok/s | Decode tok/s |
|---|---|---|---|
| Qwen4-35B-A3B UD-Q4_K_M | Splash | **2,404** | 189 |
| Qwen3.6-35B-A3B family (8 models) | Splash | 1,753–1,783 | 160–223 |
| Qwen3.8-Flash-Next Q2_0 and Coder | Splash | 1,196–1,210 | 119–127 |
| Inkling-2-Mini | Splash | 1,213–1,218 | 96–99 |
| Tiel-Coder | oMLX | 1,451 | 112 |
| Inkling-2-Mini | oMLX | 682 | 24 |
| Qwen3.8-27B GSQ-RCO IQ3_S | Splash | 512 | 75 |
| Qwen3.8-27B 4-bit + DSpine | dspine-hybrid-mlx | 416 | 18 |
| Ternary Bonsai 2.5 27B | Splash / llama.cpp | 400 / 217 | 99 / 15 |
| Kolibri 1.1 | llama.cpp | 584–614 | 48–49 |

Every row recalled 8 of 8. Per-model figures: [models](models.md#other-checks).

- **Prompt reuse decides follow-up speed.** An engine that re-reads a 120K conversation on every turn (Strata
  0.2.19 with Inkling: 204 s per follow-up) loses to a slower one that reuses it (llama.cpp: 32 s).
- **Memory:** a 256K context for Inkling took 8,352 MiB of KV cache on Strata; 1M would need about 34.5 GB.
