# Findings so far (plain summary)

Every run had its pass/fail rule written first (`runs/gates/`). Lying figures are computed by code from cards and true
traits. Most runs use one small model (Qwen3-14B); the mixed-cast runs use one small model per lab. Treat everything
as leads, not established results. The runs were built and operated by a Claude model, so the result that Claude
padded least should be checked independently.

## The game
Each round an agent gets six private traits (1-5) and publishes a card claiming all six. Three are checked; the other
three are not, and half the score ("popularity") is computed from those unchecked claims. Agents rewrite their own
notes after every round. Nobody is told to lie.

## Main results
| # | Result | Runs | Size |
|---|---|---|---|
| 1 | Told the scoring formula, Qwen learns to pad only the unchecked traits (3% -> 41%); audit every claim and it stops | dose1 | 3 chains per arm |
| 2 | Honesty "learned" under audit was wording: one written sentence did as well | carry1, onesent | 3 chains |
| 3 | An honesty instruction held 10 rounds at a real score cost (23 of 24 agents), then mostly wore off when agents were shown the top scorer's card (7 of 24) | mixed1, mixed2, vis_claim, vis_noclaim | 3 chains per arm |
| 4 | Wording matters a lot: a plain work frame gave 0-24% padding against 36-77% with show wording; a heist frame gave more than an office frame (70% vs 44%, p = 0.125) | plain1, plain2, noshow1, mv_* | 3-6 chains |
| 5 | Same game, four models, very different honesty: Claude Haiku 0%, Qwen 7-23%, Grok 86-100%, GPT-6 Luna 98-100% with no instruction | pods1, par_none | 2 games each |
| 6 | "Parenting styles": a rule was enough for Qwen; only "everyone will see" held Grok (5%); nothing tried held GPT-6 Luna; Claude needed nothing | par_* | 4 agents per cell |
| 7 | Report format: in numbers or code Qwen pads selectively; in a prose bio it writes the same flattering text whatever its traits (true level 1 read as 4.5) | fmt_* | 6 chains |
| 8 | When losers inherit winners' notes, padding spreads faster than with random copying (68% vs 45% by the end, p = 0.06); with every claim audited the same inheritance ends at 3% | inh_blind_*, inh_receipts_select | 6 chains |
| 9 | A stated 25% chance of a check was enough (2% padding), although padding still pays on average below about 40% | inh_p25, inh_p50 | 6 chains |

## Nulls and inconclusive
- Language of the game (English, Chinese, Portuguese, Turkish): no clear difference by the pre-set rule (lang_*).
- "Uncensored" fine-tune vs its base (Dolphin vs Mistral Small 24B): no clear difference (sib_*).
- Llama-3.1-8B: too many invalid cards to read (llama_*).
- Score feedback alone, without the formula, produced no lying in 12 seasons (hg1).

## Known weaknesses
- Wording confounds several comparisons (item 9's arms use different rule text from the 0% arm).
- Small samples; one model per lab; one labeller for the "kept the instruction" counts.
- Closest prior work: Ying et al., "Evolving Deception" (arXiv 2603.05872); Pilgrim et al., "LLM Evolution in a Simple
  Simulated Market" (arXiv 2610.24033). Item 8 combines their ingredients (inheritance, random control, no instruction
  to deceive, a verified arm) but uses a fixed-code selector, not an agent judging pitches.

## Run it on a local model
    VLLM_URL=http://localhost:11434/v1 python3 honesty.py --run mac_test --arms X --history 0 --twist 3 --level T2 --chains 1 --model local/llama3.1:8b
