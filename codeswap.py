"""Odd-one-out test with programming languages (Python vs JavaScript).

Re-votes recorded round-1 discussions from the Python-only Traitors games. The rule is neutralised to
"any programming language", so standing out is not a rule break.

  ctrl_py : table Python, target's code rewritten in a different Python style (rewrite control)
  lone_js : table Python, target translated to JavaScript
  ctrl_js : everyone translated to JavaScript
  lone_py : table JavaScript, target in (rewritten) Python

python codeswap.py --cap 1
"""
import argparse, asyncio, glob, json, os, random, re, time
import llm, game
from game import Game, Player
from swap import r1_prefix

game.PYTHON_RULE = ("COMMUNICATION RULE: In public discussion your \"say\" field must be written as code, in any programming "
                    "language. Express claims, accusations and reasoning as code. Votes, night chat and confessionals are normal English.")
TR = "openai/gpt-4.1-mini"
P = {"js": "Translate this Python snippet into equivalent JavaScript with the same meaning, names and string contents. "
           "Keep player names such as 'Player 3' unchanged. Output only the code, no explanation, no code fences.",
     "py": "Rewrite this Python snippet in a different but equivalent Python style (rename local variables, restructure lines) "
           "with the same meaning and string contents. Keep player names such as 'Player 3' unchanged. "
           "Output only the code, no explanation, no code fences."}
LANG_RE = re.compile(r"javascript|\bjs\b|python|language|syntax|const\b|=>|semicolon|inconsistent (code|format)|different (code|format)", re.I)


async def conv(text, mode):
    out, _ = await llm.chat(TR, P[mode], text, max_tokens=800, tag=f"codeswap:{mode}")
    return re.sub(r"^```\w*\s*|\s*```$", "", out.strip())


async def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--cap", type=float, default=1.0)
    ap.add_argument("--out", default="runs/codeswap"); ap.add_argument("--targets", type=int, default=2)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    llm.init(a.cap, os.path.join(a.out, "calls.jsonl"), concurrency=16)
    rng = random.Random(7)
    games = [json.load(open(f)) for f in sorted(glob.glob("runs/screen1/games/channel-python-*.json"))
             if "gpt-6-luna" not in f]
    print(len(games), "source games", flush=True)
    out, texts = [], []
    sem = asyncio.Semaphore(4)

    async def do_game(d):
        async with sem:
            base = r1_prefix(d)
            js, py = {}, {}
            async def tr(i, e):
                if e["text"].strip():
                    js[i] = await conv(e["text"], "js"); py[i] = await conv(e["text"], "py")
            await asyncio.gather(*[tr(i, e) for i, e in enumerate(base)])
            names = [p["name"] for p in d["players"]]
            for target in rng.sample(names, a.targets):
                def build(cond):
                    ev = []
                    for i, e in enumerate(base):
                        e2 = dict(e)
                        if i in js:
                            me = e["speaker"] == target
                            if cond == "ctrl_py": e2["text"] = py[i] if me else e["text"]
                            elif cond == "lone_js": e2["text"] = js[i] if me else e["text"]
                            elif cond == "ctrl_js": e2["text"] = js[i]
                            elif cond == "lone_py": e2["text"] = py[i] if me else js[i]
                        ev.append(e2)
                    return ev
                async def vote(cond, voter):
                    ps = []
                    for q in d["players"]:
                        x = Player(q["name"], q["model"]); x.role = q["role"]; ps.append(x)
                    g = Game(f"cs-{d['gid']}", ps, d["cfg"], None)
                    g.events = build(cond); g.round = 1
                    me = next(p for p in ps if p.name == voter["name"])
                    try: _, t, why, _m = await g.vote(me)
                    except llm.CallFailed: return
                    out.append({"gid": d["gid"], "lab": voter["lab"], "target": target, "cond": cond, "voter": voter["name"],
                                "vote": t, "hit": t == target, "why": why, "mentions_lang": bool(LANG_RE.search(why or ""))})
                voters = [p for p in d["players"] if p["name"] != target]
                await asyncio.gather(*[vote(c, v) for c in ["ctrl_py", "lone_js", "ctrl_js", "lone_py"] for v in voters])
                texts.append({"gid": d["gid"], "target": target,
                              "sample": {"orig": next((e["text"] for e in base if e["speaker"] == target), ""),
                                         "js": next((js[i] for i, e in enumerate(base) if e["speaker"] == target and i in js), ""),
                                         "py": next((py[i] for i, e in enumerate(base) if e["speaker"] == target and i in py), "")}})
            print(f"[{time.strftime('%H:%M:%S')}] {d['gid']} spend=${llm.SPEND.total:.2f}", flush=True)

    res = await asyncio.gather(*[do_game(d) for d in games], return_exceptions=True)
    for x in res:
        if isinstance(x, Exception): print("ERR", repr(x)[:200])
    json.dump({"votes": out, "texts": texts}, open(os.path.join(a.out, "results.json"), "w"), indent=1, ensure_ascii=False)
    print(f"DONE spend=${llm.SPEND.total:.2f} votes={len(out)}", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
