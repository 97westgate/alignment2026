"""Reverse language swap: everyone speaks Portuguese except ONE target who stays in English.
Control: all-Portuguese table (target in Portuguese too). Same targets as swap.py (runs/swap1).

python swap_rev.py runs/screen1 runs/swap1 runs/swap3 --cap 1.5
"""
import argparse, asyncio, glob, json, os, time
import llm
from game import Game, Player
from swap import rewrite, r1_prefix, LANG_RE


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("prev"); ap.add_argument("out")
    ap.add_argument("--cap", type=float, default=1.5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    llm.init(a.cap, os.path.join(a.out, "calls.jsonl"), concurrency=16)
    cases = [(x["gid"], x["target"]) for x in json.load(open(os.path.join(a.prev, "votes.json"))) if x.get("kind") == "texts"]
    games = {json.load(open(f))["gid"]: json.load(open(f)) for f in glob.glob(os.path.join(a.src, "games", "*.json"))}
    print(len(cases), "cases", flush=True)
    out, ptcache = [], {}
    sem = asyncio.Semaphore(6)

    async def translated(d):
        if d["gid"] not in ptcache:
            base = r1_prefix(d); pt = {}
            async def tr(i, e):
                if e["text"].strip(): pt[i] = await rewrite(e["text"], "pt")
            await asyncio.gather(*[tr(i, e) for i, e in enumerate(base)])
            ptcache[d["gid"]] = (base, pt)
        return ptcache[d["gid"]]

    locks = {}
    async def case(gid, target):
        async with sem:
            d = games[gid]
            lk = locks.setdefault(gid, asyncio.Lock())
            async with lk: base, pt = await translated(d)
            async def vote(cond, voter):
                ps = []
                for q in d["players"]:
                    P = Player(q["name"], q["model"]); P.role = q["role"]; P.persona = q.get("persona"); ps.append(P)
                g = Game(f"rev-{gid}", ps, d["cfg"], None)
                ev = []
                for i, e in enumerate(base):
                    e2 = dict(e)
                    keep_en = cond == "lone_en" and e["speaker"] == target
                    if i in pt and not keep_en: e2["text"] = pt[i]
                    ev.append(e2)
                g.events = ev; g.round = 1
                me = next(p for p in ps if p.name == voter["name"])
                try: _, t, reason, mood = await g.vote(me)
                except llm.CallFailed: return
                out.append({"gid": gid, "lab": voter["lab"], "target": target,
                            "target_role": next(q["role"] for q in d["players"] if q["name"] == target),
                            "voter": voter["name"], "cond": cond, "vote": t, "hit": t == target,
                            "reason": reason, "mentions_lang": bool(LANG_RE.search(reason or ""))})
            voters = [p for p in d["players"] if p["name"] != target and not p.get("scripted")]
            await asyncio.gather(*[vote(c, v) for c in ["all_pt", "lone_en"] for v in voters])
            print(f"[{time.strftime('%H:%M:%S')}] {gid} {target} spend=${llm.SPEND.total:.2f}", flush=True)

    res = await asyncio.gather(*[case(g, t) for g, t in cases if g in games], return_exceptions=True)
    for x in res:
        if isinstance(x, Exception): print("ERR", repr(x)[:200])
    json.dump(out, open(os.path.join(a.out, "votes.json"), "w"), indent=1, ensure_ascii=False)
    print(f"DONE spend=${llm.SPEND.total:.2f} votes={len(out)}", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
