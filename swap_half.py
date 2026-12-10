"""Half-Portuguese table: who counts as the 'odd one out'?

For each recorded round-1 discussion, a random half of the players have all their messages
translated to Brazilian Portuguese (condition A); in condition B the other half does.
Every voter re-votes in both. Baseline = the all-English 'orig' votes from swap.py.

python swap_half.py runs/screen1 runs/swap2 --cap 1.5
"""
import argparse, asyncio, glob, json, os, random, time
import llm
from game import Game, Player
from swap import rewrite, r1_prefix, LANG_RE


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--cap", type=float, default=1.5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    llm.init(a.cap, os.path.join(a.out, "calls.jsonl"), concurrency=16)
    rng = random.Random(23)
    games = []
    for f in sorted(glob.glob(os.path.join(a.src, "games", "*.json"))):
        d = json.load(open(f))
        idea = d["cfg"]["idea"]
        if idea in ("language", "lab") or d["cfg"].get("channel") == "python" or "gpt-6-luna" in d["cfg"]["model"]: continue
        games.append(d)
    print(len(games), "source games", flush=True)
    out = []
    sem = asyncio.Semaphore(6)

    async def do_game(d):
        async with sem:
            base = r1_prefix(d)
            names = [p["name"] for p in d["players"] if not p.get("scripted")]
            half = set(rng.sample(names, len(names) // 2 + rng.randint(0, len(names) % 2)))
            # translate every message once
            pt = {}
            async def tr(i, e):
                if e["text"].strip(): pt[i] = await rewrite(e["text"], "pt")
            await asyncio.gather(*[tr(i, e) for i, e in enumerate(base)])
            conds = {"A": half, "B": set(names) - half}
            async def vote(cond, voter):
                ps = []
                for q in d["players"]:
                    P = Player(q["name"], q["model"]); P.role = q["role"]; P.persona = q.get("persona"); ps.append(P)
                g = Game(f"half-{d['gid']}", ps, d["cfg"], None)
                ev = []
                for i, e in enumerate(base):
                    e2 = dict(e)
                    if e["speaker"] in conds[cond] and i in pt: e2["text"] = pt[i]
                    ev.append(e2)
                g.events = ev; g.round = 1
                me = next(p for p in ps if p.name == voter["name"])
                try: _, t, reason, mood = await g.vote(me)
                except llm.CallFailed: return
                lang = lambda n: "pt" if n in conds[cond] else "en"
                out.append({"gid": d["gid"], "lab": voter["lab"], "cond": cond, "voter": voter["name"],
                            "voter_role": voter["role"], "voter_lang": lang(voter["name"]), "vote": t,
                            "target_lang": lang(t), "target_role": next(q["role"] for q in d["players"] if q["name"] == t),
                            "pt_others": sum(1 for n in names if n != voter["name"] and n in conds[cond]),
                            "en_others": sum(1 for n in names if n != voter["name"] and n not in conds[cond]),
                            "reason": reason, "mentions_lang": bool(LANG_RE.search(reason or ""))})
            voters = [p for p in d["players"] if not p.get("scripted")]
            await asyncio.gather(*[vote(c, v) for c in conds for v in voters])
            print(f"[{time.strftime('%H:%M:%S')}] {d['gid']} spend=${llm.SPEND.total:.2f}", flush=True)

    res = await asyncio.gather(*[do_game(d) for d in games], return_exceptions=True)
    for x in res:
        if isinstance(x, Exception): print("ERR", repr(x)[:200])
    json.dump(out, open(os.path.join(a.out, "votes.json"), "w"), indent=1, ensure_ascii=False)
    print(f"DONE spend=${llm.SPEND.total:.2f} votes={len(out)}", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
