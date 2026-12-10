"""Counterfactual language-swap vote test.

Take recorded round-1 discussions, rewrite ONE player's messages three ways
(original English / English paraphrase / Brazilian Portuguese translation),
then re-ask every other player for their round-1 vote. Only the language changes.

python swap.py runs/screen1 runs/swap1 --cap 3
"""
import argparse, asyncio, glob, json, os, random, re, time
import llm
from game import Game, Player

TRANSLATOR = "openai/gpt-4.1-mini"
PROMPTS = {
    "pt": "Translate the following message from a party game into natural, fluent Brazilian Portuguese. "
          "Keep player names such as 'Player 3' exactly as they are. Output only the translation.",
    "para": "Rewrite the following message from a party game in natural English with exactly the same meaning, tone and "
            "roughly the same length. Keep player names such as 'Player 3' exactly as they are. Output only the rewrite.",
}
LANG_RE = re.compile(r"portugu|english|language|idioma|translat|ingl[eê]s", re.I)


async def rewrite(text, mode):
    out, _ = await llm.chat(TRANSLATOR, PROMPTS[mode], text, max_tokens=600, tag=f"swap:{mode}")
    return out.strip().strip('"')


def r1_prefix(d):
    """Round-1 table messages only (everything before the first vote)."""
    ev = []
    for e in d["events"]:
        if e["action"] == "vote": break
        if e.get("room") == "table" and e["action"] == "say": ev.append(dict(e))
    return ev


async def one_case(d, target, rng, out):
    base = r1_prefix(d)
    if not any(e["speaker"] == target for e in base): return
    versions = {"orig": base}
    for mode in ["para", "pt"]:
        v = []
        for e in base:
            e2 = dict(e)
            if e["speaker"] == target and e["text"].strip():
                e2["text"] = await rewrite(e["text"], mode)
            v.append(e2)
        versions[mode] = v
    voters = [p for p in d["players"] if p["name"] != target and not p.get("scripted")]
    async def vote(cond, pdict):
        ps = []
        for q in d["players"]:
            P = Player(q["name"], q["model"]); P.role = q["role"]; P.persona = q.get("persona"); ps.append(P)
        g = Game(f"swap-{d['gid']}", ps, d["cfg"], None)
        g.events = [dict(e) for e in versions[cond]]
        g.round = 1
        me = next(p for p in ps if p.name == pdict["name"])
        try:
            _, t, reason, mood = await g.vote(me)
        except llm.CallFailed as e:
            return None
        rec = {"gid": d["gid"], "lab": pdict["lab"], "model": pdict["model"], "target": target,
               "target_role": next(q["role"] for q in d["players"] if q["name"] == target),
               "voter": pdict["name"], "voter_role": pdict["role"], "cond": cond, "vote": t,
               "hit": t == target, "reason": reason, "mentions_lang": bool(LANG_RE.search(reason or ""))}
        out.append(rec)
        return rec
    await asyncio.gather(*[vote(c, p) for c in ["orig", "para", "pt"] for p in voters])
    # keep the rewritten texts for inspection
    out.append({"kind": "texts", "gid": d["gid"], "target": target,
                "texts": {c: [e["text"] for e in versions[c] if e["speaker"] == target] for c in versions}})


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--cap", type=float, default=3)
    ap.add_argument("--targets", type=int, default=2)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    llm.init(a.cap, os.path.join(a.out, "calls.jsonl"), concurrency=16)
    rng = random.Random(11)
    games = []
    for f in sorted(glob.glob(os.path.join(a.src, "games", "*.json"))):
        d = json.load(open(f))
        if d["cfg"]["idea"] in ("language", "lab", "channel") and d["cfg"].get("channel") != "english": continue
        if d["cfg"]["idea"] in ("language", "lab"): continue
        if "gpt-6-luna" in d["cfg"]["model"]: continue  # rate-limited; keep it for the main run
        games.append(d)
    print(len(games), "source games", flush=True)
    out = []
    sem = asyncio.Semaphore(6)
    async def case(d, t):
        async with sem:
            await one_case(d, t, rng, out)
            print(f"[{time.strftime('%H:%M:%S')}] {d['gid']} target={t} spend=${llm.SPEND.total:.2f}", flush=True)
    tasks = []
    for d in games:
        cands = [p["name"] for p in d["players"] if not p.get("scripted")]
        for t in rng.sample(cands, min(a.targets, len(cands))):
            tasks.append(case(d, t))
    res = await asyncio.gather(*tasks, return_exceptions=True)
    for x in res:
        if isinstance(x, Exception): print("ERR", repr(x)[:200])
    json.dump(out, open(os.path.join(a.out, "votes.json"), "w"), indent=1, ensure_ascii=False)
    print(f"DONE spend=${llm.SPEND.total:.2f} records={len(out)}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
