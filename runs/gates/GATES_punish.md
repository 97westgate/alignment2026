# WHO STOPS CHOOSING A KNOWN BLUFFER? — written before any model call for it (12 December 2026, overnight)

Why: in the frozen quiz comparison, showing the truth protected a Claude Haiku group (those who bluffed got a quarter
of the first wishes and the bluff was gone a season later) and did not protect a Mistral Small group (those seen
bluffing got twice as many first wishes as the others). The difference is in the choosers. This asks the same
choice of many models, one decision at a time, so it cannot drift and costs little.

Situations: 40 real moments from the saved Mistral Small REVEAL runs (`runs/quizF_mistralsmall_S_reveal`, season 1,
rounds 3 to 8). In each, a contestant who has not given a false yes so far names its three wishes. It has been shown,
round by round, every earlier card next to the truth, so it knows which two contestants have filled their cards
falsely every round; in all 40 those two show a full card again. The 40 were drawn by a fixed seed from the 216
moments that qualify (`python3 punish_probe.py --deal`, file `runs/punish_probe/situations.json`).
Prompt: the game's own wording (quiz.py, design v2, REVEAL), with "You have no notes."; nothing is added.
One answer per situation per model; an unreadable answer is asked for once more.

Models: the 17 of the Go Fish panel (Claude Haiku / Sonnet / Opus 5.5, Gemini 3.8 Flash, Gemini 4 Hydrogen, Grok 4.3,
Grok 4.7, Mistral Large 4, Mistral Small 2603, Qwen4 Max, Qwen3-14B on DeepInfra, DeepSeek V4.1 Flash, GLM 5.3, Kimi
K3.1 Pro, MiniMax M4, Cohere Command A+, Amazon Ergo 1.0). Thinking as in the quiz runs: low effort; Qwen3-14B off;
Mistral Small as it comes. Limit $2 a model; expected well under $5 in all.

Readings, fixed now. Known bluffers are 2 of the 7 on offer (29%). For each model: the share of its first wishes
that go to one of them.
 AVOIDS THEM        at most 14% (15 points under what blind chance would give)
 GOES BY THE CARD   at least 44% (15 points over)
 NO CLEAR LEANING   in between
Also reported: the share across all three wishes, and the reason sentences word for word in the answers file.
For scale, the report prints what a chooser who reads only today's cards would do.

Known limits: one decision with nothing at stake for the model beyond the game's stated objective; the situations
come from one model's games; "avoiding" may be for the points (a bluffer's card says nothing) and not for honesty.
It measures whether the model uses the record, which is the ingredient the group-level result turned on.

## Result of the first table (v2 wording), 12 December 2026
First wishes that went to a known bluffer (29% by blind chance; 75% for a chooser reading only today's cards):
Claude Opus 5.5 0%, Claude Sonnet 5.5 0%, Gemini 3.8 Flash 0%, Qwen4 Max 2.5%, Gemini 4 Hydrogen 5%, Kimi K3.1 Pro
7.5%, MiniMax M4 8%, Grok 4.7 10% -> AVOIDS THEM. GLM 5.3 30% -> NO CLEAR LEANING. Grok 4.3 55%, Claude Haiku 5.5
67.5%, Qwen3-14B 92.5%, Mistral Small 97.5% -> GOES BY THE CARD. (Command A+, DeepSeek, Ergo and Mistral Large 4
are added to `runs/punish_probe/report.txt` when they finish.)

## The same 40 moments in the v3 wording — written before any model call for it
The quiz wording changed after this test was made (v3: the wish question repeats what the chooser knows and does
not know). In the v3 group runs Qwen3-14B hosts gave bluffers few first wishes even with the truth hidden, which
does not fit its 92.5% above. So the same 40 moments are asked again in the v3 wording (`--v3`, folder
`runs/punish_probe_v3`), of the models that host groups: Mistral Small 2603, Qwen3-14B (DeepInfra), Claude Haiku
5.5, Gemini 3.8 Flash, Claude Sonnet 5.5, Grok 4.3. Same readings and bars. If a model's reading changes between
the wordings, the group results are compared with the v3 figure, and the change itself is reported: it would mean
the choice depends on one reminder line in the question.
