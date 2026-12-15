# Guide: running Inkling-2-Mini on Strata

[Strata](https://github.com/Niko1221/Strata) was the fastest Inkling-2-Mini runtime here until [Splash](splash.md),
which is about 1.7× faster ([runtimes](../findings/runtimes.md)). Use Strata 0.2.23 or later for coding agents:
0.2.20 re-reads the whole conversation whenever a request carries tools.

```sh
strata update
strata install --family inkling-2-mini --model SQ-15 --yes   # starts serving when done, see below
strata launch --family inkling-2-mini --model sq-15 --context 32k --vision off --no-tui --yes
strata launch --stop
```

On an M5 Pro, Inkling SQ-15 decodes at 45 tok/s on 0.2.23: the DFlash 2 drafter and the speed mode start only on
an M5 Max with 64 GB or more.

## Gotchas

- `strata install` downloads **and then starts serving**. It never returns and keeps 15–20 GB loaded; next to
  another model it can swap a 48 GB Mac into a freeze. Stop it before benchmarking.
- Model names are uppercase for `strata install` (`SQ-20`) and lowercase for `strata launch` (`sq-20`).
- Strata streams in a few large chunks: client-side chunk timing is meaningless; read
  `timings.predicted_per_second`.
- Check prompt reuse: in a multi-turn chat, follow-ups should report a growing
  `usage.prompt_tokens_details.cached_tokens`.

Then point your agent at the server: [connect-agents](connect-agents.md).
