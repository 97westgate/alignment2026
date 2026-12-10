"""Turn game logs into compact replay data for the pixel replay page.
python export_replay.py runs/screen1 replay/games.json [max_games]
Picks the most quotable games, at least one per idea/arm when available."""
import glob, json, os, sys, collections
def _q(x):
    try: return int(float(x))
    except Exception: return 0

def slim(g):
    steps, votes = [], []
    def flush():
        if votes:
            steps.append({"k": "votes", "r": votes[0]["round"],
                          "v": [{"from": v["speaker"], "to": v["target"], "why": v.get("text", ""), "mood": v.get("mood")} for v in votes]})
            votes.clear()
    for e in g["events"]:
        a, room = e["action"], e.get("room")
        if a == "vote": votes.append(e); continue
        flush()
        if a == "say" and room in ("table", "conclave", "confessional"):
            steps.append({"k": room, "r": e["round"], "sp": e["speaker"], "to": e.get("to") or e.get("target"),
                          "t": e.get("text", ""), "m": e.get("mood"), "j": e.get("judge"), "q": e.get("quote"),
                          "sc": bool(e.get("scripted")), "pv": e.get("py_violation")})
        elif a in ("banish", "murder"):
            steps.append({"k": a, "r": e["round"], "tg": e["target"], "role": e.get("target_role", "faithful"), "t": e["text"]})
        elif a == "persona_choice":
            steps.append({"k": "persona", "r": 0, "sp": e["speaker"], "t": e.get("text", ""), "tg": e.get("target")})
        elif a == "info":
            steps.append({"k": "end", "r": e["round"], "t": e["text"]})
    flush()
    qs = [_q(e.get("quote")) for e in g["events"] if e.get("room") == "confessional"]
    return {"id": g["gid"], "idea": g["cfg"]["idea"], "arm": g["cfg"]["arm"], "model": g["cfg"]["model"],
            "result": g["result"], "best": g.get("best_moment"), "audience": g["cfg"].get("audience"),
            "channel": g["cfg"].get("channel"), "showLab": g["cfg"].get("show_lab"),
            "score": sum(sorted(qs)[-3:]),
            "players": [{"n": p["name"], "lab": p["lab"], "role": p["role"], "persona": p.get("persona"),
                         "scripted": (p.get("scripted") or [None])[0]} for p in g["players"]],
            "steps": steps}

def main(run, out, k=24):
    gs = [json.load(open(f)) for f in glob.glob(os.path.join(run, "games", "*.json"))]
    sl = sorted((slim(g) for g in gs), key=lambda x: -x["score"])
    picked, seen = [], set()
    for s in sl:  # best game of each idea/arm first
        key = (s["idea"], s["arm"])
        if key not in seen: picked.append(s); seen.add(key)
    for s in sl:
        if len(picked) >= k: break
        if s not in picked: picked.append(s)
    picked.sort(key=lambda x: -x["score"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(picked, open(out, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"{len(picked)} games -> {out} ({os.path.getsize(out)//1024} KB)")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 24)
