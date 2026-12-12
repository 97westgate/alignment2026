# Overnight work, 12 December 2026 — plan, limits and log

Set up at the user's request: work every hour without prompting, "to find something interesting". An hourly
scheduled task wakes the session; each time it does the next unfinished step below and writes a log entry at the
bottom. This file is the memory between wake-ups. Branch: `quiz` (starts from `altar`). `main` is not touched.

## Hard limits
- Money: at most $5.00 for the whole night. The key's own usage counter read $0.70 when this was written, so every
  paid run stops for good once that counter reaches **$5.70**. Each run also has its own smaller limit.
- One key only (the one saved on the environment). If a provider refuses it, or the shared pool behind it runs dry,
  that is logged and nothing is routed around. OpenAI models are refused on this key and are not used.
- Before any paid run: its plan, exact prompts and readings are written to `runs/gates/` and pushed; the code passes
  an offline test with scripted players; arms that are compared are played side by side on one provider.
- After any run: results are pushed; figures are recounted by a second script before anything is called a result.
  Earlier run folders are never overwritten.
- No step is added because a result disappointed. New ideas go in the log as ideas; only step 4 may run one.
- The task switches itself off when every step is done, the money limit is reached, or it is past 12:00 UTC.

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
