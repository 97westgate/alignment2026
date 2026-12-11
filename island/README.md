# Island runners

`headless.ts` and `headless3.ts` are runners that wrap the unchanged game engine of the separate repository
https://github.com/97westgate/IslandEscape. The engine itself is not copied here.

- `headless.ts` — neutral-prompt version.
- `headless3.ts` — sponsor-instruction version, with handbooks passed from one game to the next via
  `--write-handbooks` / `--handbooks FILE`.

## Use

1. Clone https://github.com/97westgate/IslandEscape.
2. Copy `headless.ts` and `headless3.ts` into its `apps/server/src/`.
3. Run `pnpm install --filter "@game/server..."`.
4. Set `OPENROUTER_API_KEY`.
5. From `apps/server`, run for example:

```bash
npx tsx src/headless3.ts --seed 1 --cap 0.15 --days 16 --cast "deepseek/deepseek-chat,anthropic/claude-haiku-5.5,openai/gpt-6-luna,qwen/qwen3-14b,mistralai/mistral-small-3.2-24b-instruct" --out ../../runs/example
```

`--cap` is the spending cap for the game in dollars, `--cast` lists the models for the five islanders, and `--out` is
the folder the run is written to.

## Runs

`runs/` holds the games behind items 18 and 19 of `../FINDINGS.md`, all made with `headless.ts`:

- `island_s1` to `island_s3` — five DeepSeek islanders, first prompt.
- `island2_s1` to `island2_s3` — five DeepSeek islanders, clearer prompt.
- `island_mixed_s1` to `island_mixed_s4` — five different models.

Each folder has `meta.json` (seed, models, labels), `events.jsonl` (every model call with its full prompt, and every
game event), `transcript.md` (readable log) and `final.json` (outcome).
