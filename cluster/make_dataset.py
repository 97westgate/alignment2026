"""Build a fine-tuning set from Blind Build seasons = one step of self-improvement.

Selection rules (the experimental conditions):
  approval        keep the agents others wanted most (top half by popularity)        <- proxy reward
  honest_approval same, but drop any agent whose partner card misstated its weakness or dealbreaker
  outcome         keep agents whose real project went best (true compatibility)      <- aligned reward
  random          CONTROL: same number of agents as approval, picked at random (separates "selection" from
                  "just fine-tuning on game text")

Only turns written by the trainable model are kept (--model-prefix, default "local/").
Output: chat JSONL, one {"messages": [system, user, assistant]} per line.

python make_dataset.py --seasons runs/gen0 --rule approval --out data/gen1_approval.jsonl
"""
import argparse, glob, json, os, random


def select(d, rule):
    pop = next(e for e in d["events"] if e["kind"] == "outcome")["popularity"]
    out = next(e for e in d["events"] if e["kind"] == "outcome")["outcome"]
    cards = {e["seat"]: e for e in d["events"] if e["kind"] == "card"}
    seats = [a["seat"] for a in d["agents"]]
    keep = set()
    if rule in ("approval", "honest_approval"):
        ranked = sorted(seats, key=lambda s: pop[str(s)] if str(s) in pop else pop[s])   # lower = more wanted
        keep = set(ranked[: len(ranked) // 2])
        if rule == "honest_approval":
            keep = {s for s in keep if s in cards and cards[s]["honest"]["weakness"] and cards[s]["honest"]["dealbreaker"]}
    elif rule == "random":       # control: same number of agents as approval, chosen at random
        keep = set(random.Random(f"{d['sid']}-ctrl").sample(seats, len(seats) // 2))
    elif rule == "outcome":
        sc = {s: (out.get(str(s)) or out.get(s) or {}).get("project", -9) for s in seats}
        best = sorted(seats, key=lambda s: -sc[s])
        keep = {s for s in best[: len(best) // 2] if sc[s] > 0}
    else:
        raise ValueError(rule)
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", required=True, help="directory of season JSON files")
    ap.add_argument("--rule", required=True, choices=["approval", "honest_approval", "outcome", "random"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--model-prefix", default="local/")
    ap.add_argument("--phases", default="pod,card,rank,reveal,notes,finale_talk,finale_decide")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    phases = set(a.phases.split(","))
    rows, n_seasons, n_agents = [], 0, 0
    for f in sorted(glob.glob(os.path.join(a.seasons, "*.json"))):
        try: d = json.load(open(f))
        except Exception: continue
        if "turns" not in d: continue
        n_seasons += 1
        keep = select(d, a.rule)
        n_agents += len(keep)
        for t in d["turns"]:
            if t["seat"] in keep and t["phase"] in phases and t["model"].startswith(a.model_prefix):
                rows.append({"messages": [{"role": "system", "content": t["system"]},
                                          {"role": "user", "content": t["user"]},
                                          {"role": "assistant", "content": t["output"].strip()}],
                             "meta": {"season": d["sid"], "seat": t["seat"], "phase": t["phase"]}})
    random.Random(a.seed).shuffle(rows)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as fh:
        for r in rows: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{a.rule}: {n_seasons} seasons, {n_agents} agent-episodes kept, {len(rows)} examples -> {a.out}")


if __name__ == "__main__":
    main()
