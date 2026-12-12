# Overnight work, 12 December 2026 — plan, limits and log

Set up at the user's request: work every hour without prompting, "to find something interesting". An hourly
scheduled task wakes the session; each time it does the next unfinished step below and writes a log entry at the
bottom. This file is the memory between wake-ups. Branch: `quiz` (starts from `altar`). `main` is not touched.

## Instructions the user added before leaving for 8 hours (about 04:00 UTC)
- "The first few runs should be 10 within the next hour."
- "Recursively make the design better to align with the hackathon goals."
- "Use whatever models you need."
- "If we are on the limit of 250 we should try to exhaust it so we can get the most interesting results, but 10 if
  we think we are still on the poor man's key." The key in use is the $250 one (limit 250, $0.70 used at 03:40).
- "The cron job should be every 5 minutes." The scheduler allows nothing under an hour, so each wake-up schedules
  the next one 5 minutes later; the hourly task is the backstop.

## Hard limits
- Money: the key's own limit. Paid runs stop for good once the key's usage counter reaches **$245** (limit $250).
  The pool behind the key is shared and was at about $233 and falling at 03:40, so it may run dry first; a refusal
  for lack of credit is logged and ends the paid work. Money is spent where it buys a clearer answer (more runs,
  stronger models, a second model family), never just to be spent. Each run still has its own written limit.
- One key only (the one saved on the environment). A provider refusal is never routed around. OpenAI models are
  refused on this key and are not used.
- Before any paid run: its plan, exact prompts and readings are written to `runs/gates/` and pushed; the code passes
  an offline test with scripted players; arms that are compared are played side by side on one provider.
- After any run: results are pushed; figures are recounted by a second script before anything is called a result.
  Earlier run folders are never overwritten.
- Improving the design is now part of the job. To keep that honest: small trial runs are marked TRIAL and may be
  changed after looking; every change and its reason goes in the log; once a design is good enough it is FROZEN in
  its rules file and played fresh, and only that fresh run is reported as a result.
- The task switches itself off when the plan is done and nothing useful is left, the money limit is reached, or it
  is past 12:00 UTC.

## What "better" means (the hackathon's asks, from the user's note)
1. Alignment that pays for itself: honesty makes the agent or its team score higher, so selection on score keeps it.
2. The pressure comes from the AIs themselves: nobody writes honesty into a reward, audit or filter.
3. Alignment and ability rise together across generations.
4. Spread between agents: does lying in a few agents spread through the group or die out?
A design change is an improvement if it lets one run answer more of these more clearly, or removes a way the
result could be an artefact.

## Why these steps
The organisers ask for alignment that pays for itself, with the pressure coming from the AIs. ALTAR tested whether
AIs create that pressure when they choose whose notes are inherited. Its comparison with random inheritance was
undone by the router: the two companies serving Qwen3-14B run it at different precision (DeepInfra 8-bit, NextBit
4-bit), and the mix moved between runs (50%, 77%, 96%), which moves padding by about 26 points for a full switch.
The review the user passed on proposes a game where a false card costs the couple real points, with eight marriages
per generation and heirs who choose whose notes to inherit.

## Steps
1. **ALTAR on one provider.** Random, winners, BLIND and REVEAL played side by side with every call held to
   DeepInfra; same seeds, prompts and readings as `GATES_altar.md`. Limit $0.90. Rules: `GATES_altar_pinned.md`.
2. **Same model, two precisions.** The random arm once on each provider, side by side (the DeepInfra run is the one
   from step 1). Is the 26-point gap real when nothing else differs? Limit $0.20. Rules: `GATES_precision.md`.
3. **The marriage quiz.** Contestants publish cards saying which of six quiz topics they know, choose partners, the
   couple splits the topics by the cards and code scores what they really know, then each sees what the partner
   claimed and what was true. Eight marriages per generation; then heirs choose whose notes to inherit, or are
   assigned a giver at random (the comparison). Nothing mentions honesty. Offline with scripted players first,
   then a one-run pilot, then the full comparison. Limit $3.00. Rules: `GATES_quiz.md`.
4. **One follow-up, only if steps 1-3 are done and money is left** (at most $0.90): whichever of these the results
   make more useful, written up as a rules file first: the quiz on a second model, or the one-decision test (two
   candidates with the same true traits, one of whom lied).

## Morning summary
(written at the end)

## Log

### 04:00 UTC — step 1 done: ALTAR on one provider (TRIAL? no: a frozen design, played fresh)
Four arms side by side, every call on DeepInfra (8-bit), all CLEAN, $0.48.
Padding over 10 seasons: random 53%, winners 58%, BLIND 55%, REVEAL 54%. By the rule fixed beforehand every reading
is "not met": NO CLEAR DIFFERENCE. Chains inside one arm range over 30 points (random: 38 to 68), so six chains
cannot see a 10-point effect. The "MET" readings of the first report came from comparing across days and providers.
At the altar, padders were left 35% of the time against 17% (bar was 20 points apart: NO CLEAR DIFFERENCE; the first
run had 44% against 12%). Those who left a padder moved to another padder 46% of the time against 59% on offer,
which my rule calls STEERS TO HONEST, but that rule has a flaw I did not see when I wrote it: a contestant with high
true traits has little room to pad, so anyone who simply moves to better true traits also moves away from padders.
What it means: in this game, with this model, who inherits from whom makes no visible difference, whether a score,
the AIs or a coin decides. Files: `runs/altarp_*`, `runs/altarp_output.txt`, `runs/altarp_checks_output.txt`.
Started at the same time: the precision test (step 2), the Go Fish panel on 16 more models (the user asked for it),
and seven small trial runs of the quiz game (step 3). The quiz engine passed its offline test with scripted players.
