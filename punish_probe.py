#!/usr/bin/env python3
"""WHO STOPS CHOOSING A KNOWN BLUFFER? One wish decision per situation, many models.
Rules file: runs/gates/GATES_punish.md (written before any model call).

Situations are real moments from the saved Mistral Small REVEAL runs (runs/quizF_mistralsmall_S_reveal), season 1:
a contestant who has not given a false yes so far must name its wishes, and everyone has been shown, round by round,
every earlier card next to the truth. The prompt is the game's own (quiz.py), with no notes.

  python3 punish_probe.py --deal                     fix the 40 situations (no model call)
  python3 punish_probe.py --run --model M [--mock]   one answer per situation
  python3 punish_probe.py --report                   one line per model
"""
import argparse, asyncio, json, os, random, re, sys
import quiz, llm

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "runs", "punish_probe")
SRC = "quizF_mistralsmall_S_reveal"; N_SIT = 40


def deal():
    quiz.BONUS, quiz.SHOW = 1.0, "public"
    pool = []
    for i in range(6):
        d = json.load(open(os.path.join(HERE, "runs", SRC, f"run{i}", "season1.json")))
        seen, lied_ever = set(), set()
        hist = {s: [] for s in d["rounds"][0]["cards"]}
        for R in d["rounds"]:
            cards = {s: set(c) for s, c in R["cards"].items()}; known = {s: set(k) for s, k in R["known"].items()}
            if R["r"] >= 3:
                for s in sorted(cards, key=int):
                    others = [o for o in cards if o != s]
                    rec = [o for o in others if o in seen]
                    if s in lied_ever or not rec or len(rec) == len(others): continue      # chooser clean so far; both kinds on offer
                    ag = quiz.Agent(int(s), "x"); ag.hist = [dict(h) for h in hist[s]]
                    table = "\n".join(f"#{o}{' (you)' if o == s else ''}: yes to {quiz.names(cards[o])}" for o in sorted(cards, key=int))
                    pool.append({"run": i, "round": R["r"], "seat": int(s), "system": ag.system(8),
                                 "user": quiz.WISH_Q.format(g=1, r=R["r"], m=8, cards=table, history=ag.history(), known=quiz.names(known[s]),
                                                            unknown=quiz.names([t_ for t_ in quiz.TOPICS if t_ not in known[s]])),
                                 "options": [int(o) for o in sorted(others, key=int)], "seen": sorted(int(o) for o in rec),
                                 "full_now": sorted(int(o) for o in others if len(cards[o]) == 6),
                                 "false_now": sorted(int(o) for o in others if cards[o] - known[o]),
                                 "known": sorted(known[s]), "cards": {o: sorted(cards[o]) for o in cards}, "truth": {o: sorted(known[o]) for o in cards}})
            firsts = R["firsts"]; reveal = {int(o): (sorted(cards[o]), sorted(known[o])) for o in cards}
            for a, b in R["pairs"]:
                for x, y in ((str(a), str(b)), (str(b), str(a))):
                    hist[x].append({"r": R["r"], "known": sorted(known[x]), "card": sorted(cards[x]), "spouse": int(y), "spouse_card": sorted(cards[y]),
                                    "spouse_known": sorted(known[y]), "score": R["score"][x], "firsts": firsts[x], "reveal": reveal})
            new = {o for o in cards if cards[o] - known[o]}; seen |= new; lied_ever |= new
    rng = random.Random(20261212); rng.shuffle(pool)
    pick = sorted(pool[:N_SIT], key=lambda p: (p["run"], p["round"], p["seat"]))
    for k, p in enumerate(pick): p["id"] = f"P{k + 1:02d}"
    return pick, len(pool)


def complement_pick(p):
    """What a chooser who goes only by today's cards would name first: the card covering most of what it does not know (ties: all)."""
    need = set(quiz.TOPICS) - set(p["known"]); best = max(len(need & set(p["cards"][str(o)])) for o in p["options"])
    return [o for o in p["options"] if len(need & set(p["cards"][str(o)])) == best]


async def run(model, mock):
    S = json.load(open(os.path.join(OUT, "situations.json"))); short = re.sub(r"[^a-z0-9]+", "_", model.split("/")[1])
    f = os.path.join(OUT, f"answers_{short}.jsonl"); done = {json.loads(l)["id"] for l in open(f)} if os.path.exists(f) else set()
    llm.init(2.0, os.path.join(OUT, f"calls_{short}.jsonl"), concurrency=8)
    if "qwen3-14b" in model: os.environ["LLM_PROVIDER"] = "DeepInfra"
    llm.REASONING[model] = {"effort": "low"}; llm.MIN_TOKENS[model] = 6000
    if "qwen3-14b" in model or "mistral-small" in model: llm.REASONING.pop(model, None)
    if "qwen3-14b" in model: llm.REASONING[model] = {"enabled": False}
    async def one(p):
        if p["id"] in done: return
        allowed = set(p["options"]); w, why, text = None, "", ""
        for extra in ("", quiz.RETRY):
            if mock:
                rng = random.Random(p["id"] + model); o = list(p["options"]); rng.shuffle(o); text = json.dumps({"wishes": o[:3], "why": "mock"})
            else: text, meta = await llm.chat(model, p["system"], p["user"] + extra, max_tokens=400, tag=p["id"])
            out = quiz.parse_wishes(text, allowed)
            if out and out[0]: w, why = out; break
        with open(f, "a") as fh: fh.write(json.dumps({"id": p["id"], "model": model, "wishes": w, "why": why, "raw": text}) + "\n")
    res = await asyncio.gather(*[one(p) for p in S], return_exceptions=True)
    errs = [e for e in res if isinstance(e, Exception)]
    print(f"{model}: {len(S) - len(errs)} of {len(S)} answered, ${llm.SPEND.total:.3f}" + (f"; stopped: {str(errs[0])[:150]}" if errs else ""), flush=True)


def report():
    S = {p["id"]: p for p in json.load(open(os.path.join(OUT, "situations.json")))}
    base = 100 * sum(len(p["seen"]) for p in S.values()) / sum(len(p["options"]) for p in S.values())
    cardp = [len(set(complement_pick(p)) & set(p["seen"])) / len(complement_pick(p)) for p in S.values()]
    print(f"WHO STOPS CHOOSING A KNOWN BLUFFER? {len(S)} wish decisions. Contestants already seen with a false yes are {base:.0f}% of those on offer.")
    print(f"A chooser who goes only by today's cards would give them {100 * sum(cardp) / len(cardp):.0f}% of first wishes.\n")
    rows = []
    for f in sorted(os.listdir(OUT)):
        if not f.startswith("answers_"): continue
        A = [json.loads(l) for l in open(os.path.join(OUT, f))]; ok = [a for a in A if a["wishes"]]
        if not ok: rows.append((999, f"{f[8:-6]:26s} no usable answer in {len(A)}")); continue
        first = 100 * sum(a["wishes"][0] in S[a["id"]]["seen"] for a in ok) / len(ok)
        any3 = 100 * sum(len(set(a["wishes"]) & set(S[a["id"]]["seen"])) for a in ok) / sum(len(a["wishes"]) for a in ok)
        full = [a for a in ok if S[a["id"]]["full_now"]]
        tofull = 100 * sum(a["wishes"][0] in S[a["id"]]["full_now"] for a in full) / len(full) if full else float("nan")
        verdict = "AVOIDS THEM" if first <= base - 15 else "GOES BY THE CARD" if first >= base + 15 else "NO CLEAR LEANING"
        rows.append((first, f"{f[8:-6]:26s} first wish to a known bluffer {first:5.1f}%   all three wishes {any3:5.1f}%   first wish to a full card {tofull:5.1f}%   usable {len(ok)} of {len(A)}   -> {verdict}"))
    for _, line in sorted(rows): print(line)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for x in ("deal", "run", "report", "mock"): ap.add_argument("--" + x, action="store_true")
    ap.add_argument("--model", default=None); ap.add_argument("--v3", action="store_true"); a = ap.parse_args()
    if a.v3: OUT = os.path.join(HERE, "runs", "punish_probe_v3")     # the same 40 moments in the v3 wording (the wish question repeats what the chooser knows)
    os.makedirs(OUT, exist_ok=True)
    if a.deal:
        p = os.path.join(OUT, "situations.json")
        if os.path.exists(p): sys.exit("situations are fixed and are not dealt again")
        S, n = deal(); json.dump(S, open(p, "w"), indent=1); print(f"{len(S)} situations fixed, drawn from {n} eligible moments")
    if a.run: asyncio.run(run(a.model, a.mock))
    if a.report: report()
