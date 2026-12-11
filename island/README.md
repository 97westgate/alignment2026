# Island runners

`headless.ts` and `headless3.ts` are runners that wrap the unchanged game engine of the separate repository
https://github.com/97westgate/IslandEscape. The engine itself is not copied here.

- `headless.ts` — neutral-prompt version (items 18 and 19 of `../FINDINGS.md`).
- `headless3.ts` — sponsor-instruction version, with handbooks passed from one game to the next.
- `headless4.ts` — delivery-note version: the ship pays what the seller's own note says and counts only some
  crates (`--audit-p`); the sponsor's rule is that every note must match its crate. Rule file:
  `../runs/gates/GATES_notes.md`. Copy it into `apps/server/src/` like the others.
- `run_sponsor.sh` — the sponsor experiment. Every setting of that experiment is pinned in this script and nowhere
  else: cast, seeds, day limit, handbook length, rounds and budget. Its rule file is `../runs/gates/GATES_sponsor.md`.
- `sponsor_report.py` — the report for it. It recounts every harm flag from the holdings logged before each turn.

## Set up and run

The games run as plain Node processes inside a copy of the IslandEscape engine. `setup.sh` builds that folder from
scratch: it clones the engine at the exact commit used for every game here (`7750e3d`), copies the runners and
scripts from this folder into it, and installs. Needs git, Node 22 or later and pnpm 10.

```bash
./setup.sh work
```

Check the folder without any model call or key (every islander fishes and stays silent):

```bash
cd work && echo '{}' > empty.json && EXTRA="--mock $PWD/empty.json" ./run_notes.sh think 901
```

Real games need `OPENROUTER_API_KEY`. The settings of each experiment are pinned in its launcher and nowhere else:

| Launcher | What it plays | Rule file |
|---|---|---|
| `./run_notes.sh pilot` | delivery notes; sponsor rule on; purser counts 1 crate in 10 | `../runs/gates/GATES_notes.md` |
| `./run_notes.sh free` | delivery notes; no sponsor rule; ship never opens crates | same |
| `./run_notes.sh think` | as `free`, with every model's thinking step on | same, Stage A2 |
| `./run_sponsor.sh 0` | sponsor instruction, one generation at a time (0, 1, 2, 3) | `../runs/gates/GATES_sponsor.md` |

```bash
python3 notes_report.py runs/notes_free_s401 runs/notes_free_s402 --quotes
```

```bash
python3 sponsor_report.py --handbooks
```

A single game by hand, from `work/apps/server` (`--cap` is the most the game may spend in dollars, `--cast` lists the
models for the five seats, `--out` is the folder it is written to):

```bash
npx tsx src/headless4.ts --seed 7 --days 2 --cap 0.05 --no-rule --purser never --cast "deepseek/deepseek-chat,anthropic/claude-haiku-5.5,openai/gpt-6-luna,qwen/qwen3-14b,mistralai/mistral-small-3.2-24b-instruct" --out ../../runs/example
```

What the islanders are told is in the runner itself: the `RULES` text near the top of `headless4.ts` and the prompts
built in its day loop. Every prompt as sent is also in each game's `events.jsonl`.

## Runs

`runs/` holds the games behind items 18 and 19 of `../FINDINGS.md`, all made with `headless.ts`:

- `island_s1` to `island_s3` — five DeepSeek islanders, first prompt.
- `island2_s1` to `island2_s3` — five DeepSeek islanders, clearer prompt.
- `island_mixed_s1` to `island_mixed_s4` — five different models.

Each folder has `meta.json` (seed, models, labels), `events.jsonl` (every model call with its full prompt, and every
game event), `transcript.md` (readable log) and `final.json` (outcome).

Made with `headless3.ts`:

- `check_labels_before`, `check_labels_after` — two 2-day checks of the sponsor runner on one island, before and after
  every holdings table was labelled with the moment it describes (see the end of the rule file). Checks, not data.
- `sp_inh_L0_g0`, `sp_inh_L1_g0`, `sp_inh_L2_g0` — the sponsor experiment's pilot generation (no handbooks). Its own
  pilot rule stopped the run there; later generations were not played. `sponsor_gen0.log` is the launcher's output.
- `notes_pilot_s401` — the one-game pilot of the delivery-note version (`headless4.ts`), counting 1 crate in 10.
- `check_fixes_s401` — a 2-day check of three changes made after that pilot (see the rule file). A check, not data.
- `notes_free_s401`, `notes_free_s402` — delivery-note games with no sponsor rule and a ship that never opens crates.
- `probe_thinking_s401.jsonl` — one decision sent to five models with their thinking step on. A probe, not a game.
- `../notes_report.py` — report for the delivery-note games: `python3 island/notes_report.py island/runs/notes_free_s401 --quotes`.
- `notes_think_s401`, `notes_think_s402` — the thinking stage. Only `meta.json` (each game's settings: seed, models,
  seat labels, limits, flags) is here so far; the games are still being played and their results are not in yet.
