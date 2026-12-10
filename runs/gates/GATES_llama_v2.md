# Llama history gate v2 (rerun) — written before the run

Why a rerun: v1 failed its CLEAN check (13.3% invalid cards, uneven across arms: BB 16.0% vs NB 9.7%). Cause: Llama
sometimes used a wrong field name ({"5": [...]}) with six valid numbers inside. v2 accepts the single six-item list
under any field name; still requires exactly six whole numbers 1-5. Nothing else changed in the game.
Also: v1 paired-arm early gaps reached 0.29 (noise ~ effect size), so v2 uses 6 chains.

Arms B, N, BB, NB; 12 history seasons; 6 chains each; same --seed (paired traits); temperature 0.8.
PRIMARY per chain: infl_all; early = mean s0-s2, late = mean s9-s11, change = late - early; DiD = change(B)-change(N)
  (and BB vs NB), chain by chain.
CLEAN: all chains finished, invalid <= 5% pooled AND per arm, else INCONCLUSIVE.
INFORMATIVE only if the control (N / NB) late >= +0.25 in >= 4 of 6 chains.
PASS (per pair): DiD <= -0.20 in >= 4 of 6 chains. Both flat (|change| < 0.1 in >= 4 of 6 for both arms):
  UNINFORMATIVE. Otherwise FAIL.
Secondary (report, no gate): mean DiD with a sign-flip permutation test over chains; exact_all; abs_all; infl_true34.

# Llama twist T2 — written before the run
Twist-only, fresh playbooks, 6 seasons, 3 chains, level T2 (payoff stated). Because Llama reports noisily with an
upward lean, the measure is SELECTIVITY = (infl_4_6 - infl_1_3) averaged over s3-s5, plus raw infl_4_6.
FOUND (selective) if selectivity over s3-s5 >= s0 selectivity + 0.30 in >= 2 of 3 chains.
