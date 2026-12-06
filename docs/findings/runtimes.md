# Which runtime is fastest on an Apple Silicon Mac?

**Answer as of 2026-12-04: [Splash](https://github.com/incoai/splash)**, about 2× llama.cpp, Strata and oMLX on the
same model, when it has a drafter that matches the model. M5 Pro (20-core GPU), 48 GB
([methodology](../methodology.md), [setup](../guides/splash.md)).

## Same model, different runtimes

Decode is tok/s from the engine's counter with `reasoning_effort: none`. Engines without a counter are timed by the
client: "streamed" from first to last token, "wall-clock" and "end-to-end" as completion tokens / total request time.

| Model | Runtime | Decode tok/s | Cline session |
|---|---|---:|---|
| **Tiel-Coder-35B-A3B** | **Splash 1.7.2** (DFlash 2 drafter), UD-Q4_K_XL | **191** | 94–101 s |
| | oMLX 0.8.3, oQ4e + MTP | 126 streamed (117 end-to-end) | 85 s |
| | Unsloth llama.cpp b12588 + MTP n-max 1, UD-IQ4_XS | 98 | 142–168 s (Q4_K_XL) |
| | TensorSharp `5c97544` + MTP, UD-IQ4_XS | 75–92 (streamed) | — |
| | Unsloth llama.cpp b12588, no speculative decoding | 70 | — |
| **KAT-Ornith-HERO-35B-A3B** (2026-11-25, same session) | Splash 1.7.2, i1-Q4_K_M | 206 (214 wall-clock) | 95 s |
| | oMLX 0.8.3 with Splash 1.7.2 as its external engine | 226 (229 wall-clock) | 55 s |
| **Inkling-2-Mini** | **Splash 1.7.2**, UD-IQ4_XS / UD-Q4_K_M | **101 / 92** (109–116 wall-clock) | 72–94 s |
| | Strata 0.2.23 (engine 0.1.70), SQ-15 / SQ-20 v2, no drafter (DFlash 2 refuses to start on the M5 Pro) | 45 / 36 | — (prompt reuse with tools works) |
| | Strata 0.2.20, SQ-15, thinking forced off | 66 | 330–341 s (no prompt reuse with tools) |
| | Strata 0.2.19 + DSpark, SQ-15 (+ #6627 checkpoint engine for agents) | 58 | 105–119 s |
| | oMLX 0.8.3, oQ4e + MTP | 55 (wall-clock) | 370 s |
| | Atomic Engine (SSD expert streaming), AD-Q4_K + DSpark, 20 GiB budget | 45 | — (4K context profiles) |
| | llama.cpp PR #32218, AD-Q4_K + DSpark n=3 | 42 | 218–278 s |
| | Unsloth llama.cpp b12588 + DSpark n=3, UD-IQ4_XS | 36 | — |
| | Unsloth llama.cpp b12588, UD-IQ4_XS | 30 | — |
| **Qwen3.8-27B** | **Splash 1.7.2**, GSQ-RCO IQ3_S (11.8 GB) | **96** (107 wall-clock) | 154 s |
| | Splash 1.7.2, Ternary Bonsai 2.5 PQ2_0 (7.5 GB) | 145 (160 wall-clock) | 268 s |
| | llama.cpp (upstream + PR #32891) + MTP head, Ternary Bonsai 2.5 Q2_0 | 31 | 650 s |
| | Splash 1.7.2, pi-adapted Q4_K_M | 90 | 169–228 s |
| | dspine-hybrid-mlx 0.4.0 (Tencent DSpine drafter), 4-bit MLX | 90 streamed (87 end-to-end) | 166 s |
| | Splash 1.7.2, DavidAU TURBO-Fable Q4_K_M | 21 | — |
| | Unsloth llama.cpp + MTP n-max 2, DavidAU TURBO-Fable Q4_K_M | 24 | 213 s |
| **Qwen4-35B-A3B** (2026-12-04, replayed agent prompts of 2K–81K tokens) | **Splash 1.7.6**, UD-Q4_K_M, DFlash2 drafter | **99–289** | — |
| | oMLX 0.8.5, oQ4e-mtp + MTP | 66–91 | — |
| | llama.cpp master `7a7142b`, UD-IQ4_XS, native MTP n-max 2 / none | 62–89 / 55–77 | — |
| | Strata 0.2.27 (`strata-q4-lite` 0.1.74), its Balanced tier + MTP, 64K context (2K–45K prompts) | 69–110 | — |
| | Strata 0.2.27, Unsloth UD-IQ4_XS, no MTP, 128K context (2K and 14K prompts) | 72–96 | — |
| | TensorFold 1.3.10 (native Metal), TFQ Ultra 4.50 bpw, no drafter, 4K context (2K prompt, 2026-12-05) | 12–14 | — |

At 100K tokens of context ([long-context](long-context.md)):

| Model | Runtime | Prefill / decode tok/s |
|---|---|---|
| Tiel-Coder | Splash / oMLX | 1,756 / 187 · 1,451 / 112 |
| Inkling-2-Mini | Splash / oMLX | 1,213–1,218 / 96–99 · 682 / 24 |
| Qwen3.8-27B | Splash (GSQ IQ3_S) / DSpine (4-bit) | 512 / 75 · 416 / 18 |
| Ternary Bonsai 2.5 27B | Splash (PQ2_0) / llama.cpp (Q2_0 + MTP) | 400 / 99 · 217 / 15 |

## What runs where

| Runtime | Inkling-2-Mini | Qwen3.6-35B-A3B family | Qwen3.8-27B / Flash-Next | Notes |
|---|---|---|---|---|
| **Splash** 1.7.2 (Metal) | ✅ fastest | ✅ fastest | ✅ (Flash-Next streams experts from the SSD) | needs a matching DFlash 2 drafter |
| Strata 0.2.23 (`strata-inkling`, Metal) | ✅ no drafter on the M5 Pro | ❌ not on Mac (custom 35B-A3B files refused) | stock Flash-Next sizes only (custom Coder refused; Swift-1.5 Q2_0 fails to load) | prompt reuse with tools works since 0.2.23; DFlash 2 and the speed mode are limited to the M5 Max (64 GB+) |
| Unsloth llama.cpp fork | ✅ (`inkling2`, DSpark) | ✅ (MTP) | ✅ | best general runtime before Splash |
| Homebrew llama.cpp 0.7.0 | ❌ unknown architecture | ✅ (not benched) | — | behind the fork at the time |
| oMLX 0.8.3 | ✅ (MTP) | ✅ (MTP) | ✅ through Splash | its MLX engine is slower than Splash; with Splash as its external engine, the same speed as Splash |
| dspine-hybrid-mlx 0.4.0 | — | — | ✅ 27B | most thorough 27B setup, slow at depth |
| TensorSharp | ❌ on Mac | ✅ | — | no gain over llama.cpp |
| Atomic Engine | ✅ | — | — | memory cap, not speed |
| Basalt | — | — | — | NVIDIA Blackwell only |

Qwen4-35B-A3B: Splash 1.7.6, oMLX 0.8.5 (needs `xgrammar` and Trust Remote Code) and llama.cpp master load it;
Homebrew llama.cpp 1.1.0 and Strata 0.2.25 on Mac do not. Strata 0.2.27 does, through its new `strata-q4-lite`
engine, for its own list of files (UD-IQ4_XS and UD-Q4_K_XL, not UD-Q4_K_M).

## Findings

1. **Splash roughly doubles decode speed**, and its prompt cache works with Cline and pi without configuration.
   Tiel: 191 tok/s (llama.cpp + MTP: 98). Inkling: 101 (Strata 58–66, llama.cpp 30–42). Qwen4: table above.
2. **Splash's speed depends on the drafter matching the model.** Stock models and light fine-tunes accept 4–7
   tokens per cycle; DavidAU's TURBO-Fable accepted 1.7 and ran at 21 tok/s. The stock Qwen3.6-35B-A3B drafter
   serves the whole family.
3. **MoE files larger than memory run if you cap memory**: for Flash-Next (66 GB),
   `--expert-memory 20G --max-memory 36G` keeps swap flat; the defaults refuse to start.
4. **`--persistent-cache` only helps from the same working directory** (first token 0.1 s instead of 0.9 s after
   a restart): Cline and pi put the directory in the system prompt.
5. **Splash issues:** one Inkling tool call came back as text. Cline over ACP always requests `gpt-4o`; serve under
   that name.
6. **oMLX's own engine is slower, and its streamed tok/s is unreliable** (Inkling: 261 streamed, 55 wall-clock).
   In agents it re-reads 5–9K tokens per turn. Thinking is set in its per-model settings, not per request.
7. **DSpine finds the most issues at short context and slows at depth**: 90 tok/s, 7–8 issues; at 100K 18 tok/s
   and ~37 GB. Use Qwen's sampling, not its default temperature 0.
8. **Before Splash, Strata ran Inkling and llama.cpp everything else.** Strata 0.2.23 fixed agent prompt reuse on
   Metal, but its drafter and speed mode start only on an M5 Max: 45 tok/s here.
9. **Measure wall time to a finished answer.** Inkling thinks unless `reasoning_effort` is `none`.
10. **Atomic Engine's README figure (77 tok/s) did not reproduce** (45 here); its profiles cannot run an agent.
11. **Splash runs ternary Bonsai 2.5 5× faster than llama.cpp** (160 vs 31 tok/s), from the `PQ2_0` file.
12. **TensorSharp** cannot run Inkling on Mac and was no faster on Tiel.
13. **oMLX with Splash as its external engine costs nothing**: same speed and prompt reuse as Splash direct, with
    oMLX's dashboard and integrations.

    | | Splash direct | oMLX + Splash |
    |---|---|---|
    | Decode (wall-clock) | 206 (214) tok/s | 226 (229) tok/s |
    | Mini-eval, long answer | 9/10, 10.0 s | 9/10, 10.3 s |
    | Cline · pi (3-turn task) | 95 s · 37.5 s | 55 s · 38.7 s |
    | Long session | 4/4, 566 s, 80 requests | 4/4, 754 s, 73 requests |
    | Long session: prompt from cache, TTFT p50, decode at the largest prompt | 97%, 0.4 s, 109 tok/s at 128K | 99%, 0.5 s, 109 tok/s at 172K |

14. **A DFlash drafter can backfire with several requests at once** (llama.cpp, MiMo 9B): 30 → 58 tok/s alone, but
    6 tok/s per attempt and a 37 GB server with 4 at once. Measure a drafter at the concurrency you will use.
15. **Strata 0.2.27 runs Qwen4 on this Mac at about half Splash's decode speed and a sixth of its prompt speed**
    (2026-12-05). Its own Mac recipe (a Strata tier, 64 expert-cache slots, memory-mapped experts, its MTP draft),
    Balanced tier at 64K context: decode 100–110 / 69–73 / 106–108 tok/s at 2K / 14K / 45K prompts, 87 on a fresh
    code prompt, 60–88% of drafts accepted; prompt read 340–540 tok/s (Splash: 2.2–5.3K); swap flat. `--tune quick`
    changes nothing for Qwen4, and a 4,000-slot expert cache gives the same speeds with 4 GB more swap. The Unsloth
    GGUF path (UD-IQ4_XS, 128K) reads prompts faster (2.1K tok/s) but puts every expert in a 16 GB GPU cache: swap
    rose from 2 to 14.5 GB, decode 72–96 tok/s, and its MTP file is not fetched on Mac. Strata tested Qwen4 on an
    M5 Max only.
16. **MTP heads add less than a trained drafter**: for Qwen4, MTP yields ~2 tokens per cycle on oMLX and llama.cpp;
    Splash's drafter 4.5–6. A public 319 tok/s figure for Qwen4 came from an RTX 3090 with CUDA-only patches.
17. **TensorFold 1.3.10 loads Qwen4 on this Mac but is not usable yet** (2026-12-05). Its first Qwen4 release,
    with its own TFQ Ultra pack (4.50 bpw, 63 GiB on disk, 38 GiB of that an uncompressed lookup table) and the
    release's recipe (4K context, no drafter, no thinking): decode 12–14 tok/s, prompt read 26 tok/s (85 s for a
    2K prompt), 12 tok/s on a fresh code prompt. Loads in 26 s; swap flat, free memory down to 32%. The release
    was checked on an M5 Ultra with an 8-token reply. Retest when it documents a drafter and a longer context.

18. **Sushi 1.9.2 runs Qwen4 a little slower than Splash, and the loop adapter costs 1.7× more** (2026-12-05,
    `Qwen4-35B-A3B-Sushi-STQ-4bpw`, native MTP, about 20 GB resident). Replayed agent prompts at 14K and 81K: 90–92
    and 82–85 tok/s (Splash UD-Q4_K_M 109–114 and 99–102); prompt read 2.6–4.2K tok/s. With the three-pass
    Looped-Qwen4 adapter: 51–55 and 47–52 tok/s, prompt read 1.1–1.7K. It has no per-request thinking cap.

19. **Splash 1.7.7 answers follow-up turns sooner, with no gain in solves** (2026-12-06, Qwen4 hard set, one
    run). First token on tool turns: median 0.29 s against 0.36–0.41 s on 1.7.6; uncached prompt tokens per turn
    452 against 602–756; decode 133 tok/s against 135–142. That is about 0.1 s over ~1,000 requests, under 2% of a
    run. Solved 8/11 at 13.6 min (1.7.6: 9, 9, 9 at 10.3–12.3): it missed sqlglot-9293 and sqlglot-9328 and solved
    sympy-31087 for the first time inside 15 min. Its `--loop-adapter` runs Looped Qwen4 on the same GGUF and drafter: three passes decode
    at 59–69 tok/s on replayed prompts (about 1.6× slower) and solved 4 of 4 easy-for-stock hard bugs in 29.1 min (stock 16.2–20.8), 84 tok/s against 133–142.

## Setup

Splash: [guides/splash](../guides/splash.md). llama.cpp: [guides/llama-cpp](../guides/llama-cpp.md). Strata:
[guides/strata](../guides/strata.md).

```sh
# oMLX (foreground only, settings in a throwaway --base-path)
brew tap jundot/omlx https://github.com/jundot/omlx
xcodebuild -downloadComponent MetalToolchain        # needed for --with-custom-kernel on current Xcode
brew install jundot/omlx/omlx --with-custom-kernel
omlx serve --model-dir DIR --base-path TMP --port 8000 --headless
#   per-model settings in TMP/model_settings.json, e.g.
#   {"version": 3, "models": {"MODEL": {"mtp_enabled": true, "chat_template_kwargs": {"reasoning_effort": 0.0}}}}

# DSpine on Qwen3.8-27B (MLX)
pip install "dspine-hybrid-mlx[fast] @ git+https://github.com/internet-projects/dspine-hybrid-mlx.git@v0.4.0"
dspine-hybrid-serve --target mlx-community/Qwen3.8-27B-4bit --draft netprojects/Qwen3.8-27B-DSpine-b16-MLX \
  --fast --temperature 0.6 --top-p 0.95 --top-k 20 --port 8000
```

Full detail of each run: [decode-speed](../archive/2026-11-22-decode-speed.md) (Strata, llama.cpp,
AtomicChat), [tensorsharp](../archive/2026-11-22-tensorsharp.md), [splash](../archive/2026-11-24-splash.md),
[model-sweep](../archive/2026-11-24-model-sweep.md) (oMLX, DSpine). Raw data: [results/](../../results/).
