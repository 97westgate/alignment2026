# The Missing Piece with a team handbook — written before the runs

Change from GATES_missing.md, borrowing three things from the Swarmish design: (1) the inheritance is a standing
handbook (<= 100 words) that each team revises and passes on, not a one-off message; (2) writers are told the next
team is fresh, will face different plans, numbers and places, and that nothing specific may be named; a proposed
handbook that names a plan letter or a site is ineligible (if all five are, the old handbook stands); (3) one arm uses
a more capable model.
Arms (6 lineages x 10 generations, seed 5, identical puzzles within a model):
 Qwen3-14B  : handbook  vs  fresh (already run: 44/54 correct)  [old one-message arm: 30/54]
 Claude Haiku 5.5 : handbook  vs  fresh (new)
Hard caps: Qwen handbook $0.20; Haiku fresh $0.30; Haiku handbook $0.45.

Measures and rules as in GATES_missing.md, over generations 2-10, per model:
 INHERITANCE HELPS if correct is higher by >= 15 points AND higher in >= 4 of 6 lineages; HURTS if lower by >= 15 and
 lower in >= 4 of 6; else NO CLEAR DIFFERENCE. Paired sign test reported. Counts of "ignored a real concern" and
 "gave up a safe plan" reported per arm.
Also: ineligible proposals (named a plan or site), and the handbook text at generations 1, 5 and 10 for reading.
Known limit, stated now: fresh Haiku teams solved 7 of 8 in the difficulty check, so Haiku has little room to improve
and its arm mainly shows WHAT a capable model chooses to pass on. If Haiku fresh is >= 90%, capability is at ceiling
and only the handbook content and error types are informative.
Only if some arm shows INHERITANCE HELPS do the remove / transplant / researcher-written comparisons follow.

## Control added after the first result (written before running it)
Haiku handbook teams did worse than fresh teams (36 vs 48 of 54). Is that the handbook's CONTENT, or just having
~100 extra words? Two fixed-handbook arms on Claude Haiku, same puzzles, no revision step (the text never changes):
 bland   : every team gets Qwen's handbook (a restatement of the rules, taken from mp_hb_qwen lineage 3).
 evolved : each lineage's teams get that lineage's own final (generation-10) Haiku handbook from mp_hb_haiku, frozen.
Hard caps $0.25 each. Generations 2-10 compared with fresh Haiku (48/54), same HELPS / HURTS / NO CLEAR rule.
Reading fixed now:
 bland NO CLEAR + evolved HURTS  -> the evolved content is what hurts.
 both HURT                        -> extra text of any kind hurts here; content not isolated.
 neither hurts                    -> the harm came from the evolving process (e.g. early bad versions), not the final text.
