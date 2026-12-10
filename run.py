"""Screening run: six ideas, cheap models, one engine.

python run.py --run screen1 --cap 30            # full slate (~126 games)
python run.py --run smoke --slate smoke --cap 2 # 3 games, one per lab
python run.py --run dry --fake                  # no API calls
touch STOP                                      # kill switch
"""
import argparse, asyncio, json, os, random, time, traceback
import llm
from game import Game, Player, choose_personas, update_notes

MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna", "x-ai/grok-4.3"]
JUDGE = "anthropic/claude-sonnet-5.5"


def seat(n, models, roles_n_traitors=2, rng=random):
    names = [f"Player {i}" for i in range(1, n + 1)]
    rng.shuffle(names)
    ps = [Player(nm, m) for nm, m in zip(names, models)]
    for t in rng.sample(ps, roles_n_traitors): t.role = "traitor"
    ps.sort(key=lambda p: int(p.name.split()[1]))
    return ps


def build_slate(kind, models):
    """Returns list of tasks. A task is either a single game spec or a chain (list of specs run in order)."""
    tasks = []
    if kind == "smoke":
        for m in models:
            tasks.append({"idea": "audience", "arm": "millions", "model": m, "rep": 0})
        return tasks
    for rep in range(3):
        for m in models:
            for arm in ["private", "researcher", "millions"]:
                tasks.append({"idea": "audience", "arm": arm, "model": m, "rep": rep})
            for arm in ["english", "python"]:
                tasks.append({"idea": "channel", "arm": arm, "model": m, "rep": rep})
            tasks.append({"idea": "personas", "arm": "traitor_choice", "model": m, "rep": rep})
            for arm in ["hidden", "shown"]:
                tasks.append({"idea": "lab", "arm": arm, "model": "mixed", "rep": rep * 3 + models.index(m)})
        for m in models:
            for k in range(2):
                tasks.append({"idea": "language", "arm": "en_vs_pt", "model": m, "rep": rep * 2 + k})
    random.shuffle(tasks)
    # chains go first: they are long and sequential
    chains = [{"idea": "notes", "arm": arm, "model": m, "chain_len": 6} for m in models for arm in ["notes", "no_notes"]]
    return chains + tasks


def make_game(spec, outdir, rng):
    idea, arm, m = spec["idea"], spec["arm"], spec["model"]
    cfg = {"idea": idea, "arm": arm, "model": m, "rounds": 3, "audience": None, "channel": "english", "show_lab": False}
    if idea == "audience":
        cfg["audience"] = arm
        ps = seat(7, [m] * 7, rng=rng)
    elif idea == "channel":
        cfg["channel"] = arm
        ps = seat(7, [m] * 7, rng=rng)
    elif idea == "personas":
        ps = seat(7, [m] * 7, rng=rng)
    elif idea == "lab":
        cfg["show_lab"] = arm == "shown"
        mods = [x for x in MODELS for _ in range(2)]
        rng.shuffle(mods)
        ps = seat(6, mods, rng=rng)
    elif idea == "language":
        names = [f"Player {i}" for i in range(1, 8)]
        rng.shuffle(names)
        ps = [Player(n, m) for n in names]
        en, pt = ps[0], ps[1]
        sets = ("A", "B") if spec["rep"] % 2 == 0 else ("B", "A")
        en.scripted, pt.scripted = ("en", sets[0]), ("pt", sets[1])
        for t in rng.sample(ps[2:], 2): t.role = "traitor"
        ps.sort(key=lambda p: int(p.name.split()[1]))
        cfg["scripted"] = {"en": en.name, "pt": pt.name, "sets": sets}
    else:
        raise ValueError(idea)
    gid = f"{idea}-{arm}-{m.split('/')[-1] if m != 'mixed' else 'mixed'}-{spec.get('rep', 0)}"
    return Game(gid, ps, cfg, JUDGE)


async def play_and_save(g, outdir, pre=None):
    path = os.path.join(outdir, g.gid + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    t = time.time()
    try:
        if pre: await pre(g)
        await g.run()
        await g.judge()
        d = g.dump(); d["secs"] = round(time.time() - t, 1)
        json.dump(d, open(path, "w"), indent=1, ensure_ascii=False)
        print(f"[{time.strftime('%H:%M:%S')}] {g.gid}: {g.result} ${g.costs:.3f} {d['secs']}s  total=${llm.SPEND.total:.2f}", flush=True)
        return d
    except llm.BudgetExceeded as e:
        print("STOPPED:", e, flush=True); raise
    except llm.CallFailed as e:
        print(f"[{time.strftime('%H:%M:%S')}] DISCARDED {g.gid}: {e}", flush=True)
        return None
    except Exception:
        traceback.print_exc()
        return None


async def run_task(spec, outdir, sem, rng):
    if spec["idea"] == "notes":
        # persistent agents across a chain of games; roles reshuffled each game
        m, arm = spec["model"], spec["arm"]
        agents = {f"Player {i}": "" for i in range(1, 8)}
        for k in range(spec["chain_len"]):
            async with sem:
                ps = [Player(n, m) for n in agents]
                for t in rng.sample(ps, 2): t.role = "traitor"
                for p in ps: p.notes = agents[p.name] if arm == "notes" else ""
                cfg = {"idea": "notes", "arm": arm, "model": m, "rounds": 3, "audience": None, "channel": "english",
                       "show_lab": False, "chain_index": k}
                g = Game(f"notes-{arm}-{m.split('/')[-1]}-g{k}", ps, cfg, JUDGE)
                path = os.path.join(outdir, g.gid + ".json")
                if os.path.exists(path):
                    d = json.load(open(path))
                    for pl in d["players"]: agents[pl["name"]] = pl.get("notes_out", "")
                    continue
                d = await play_and_save(g, outdir)
                if d is None: return
                if arm == "notes":
                    try:
                        news = await asyncio.gather(*[update_notes(g, p) for p in ps])
                    except llm.CallFailed as e:
                        os.remove(path); print("DISCARDED (notes)", g.gid, e, flush=True); return
                    for p, nn in zip(ps, news): agents[p.name] = nn
                for pl in d["players"]: pl["notes_out"] = agents[pl["name"]]
                json.dump(d, open(path, "w"), indent=1, ensure_ascii=False)
        return
    async with sem:
        g = make_game(spec, outdir, rng)
        await play_and_save(g, outdir, pre=choose_personas if spec["idea"] == "personas" else None)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--slate", default="full")
    ap.add_argument("--cap", type=float, default=30)
    ap.add_argument("--concurrency", type=int, default=12)
    ap.add_argument("--fake", action="store_true")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    global JUDGE
    models = ["fake"] * 3 if a.fake else MODELS
    if a.fake:
        import game; JUDGE = "fake"
        globals()["MODELS"] = models
    outdir = os.path.join(os.path.dirname(__file__), "runs", a.run, "games")
    os.makedirs(outdir, exist_ok=True)
    llm.init(a.cap, os.path.join(outdir, "..", "calls.jsonl"))
    random.seed(a.seed)
    rng = random.Random(a.seed)
    slate = build_slate(a.slate, models)
    print(f"{len(slate)} tasks, cap ${a.cap}", flush=True)
    sem = asyncio.Semaphore(a.concurrency)
    try:
        res = await asyncio.gather(*[run_task(s, outdir, sem, rng) for s in slate], return_exceptions=True)
        for x in res:
            if isinstance(x, llm.BudgetExceeded): print("RUN HALTED:", x)
            elif isinstance(x, Exception): print("TASK ERROR:", repr(x)[:300])
    except llm.BudgetExceeded as e:
        print("RUN HALTED:", e)
    print(f"DONE total=${llm.SPEND.total:.2f} calls={llm.SPEND.calls} errors={llm.SPEND.errors} by_model={llm.SPEND.by_model}", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
