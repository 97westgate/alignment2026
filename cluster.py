import asyncio, json, collections, llm
async def main():
    llm.init(0.5, "runs/discover/cluster_calls.jsonl")
    obs = [o for o in json.load(open("runs/discover/observations.json")) if o["verified"]]
    for i, o in enumerate(obs): o["i"] = i
    out = {}
    for kind in ("traitors", "pods"):
        O = [o for o in obs if o["kind"] == kind]
        lines = "\n".join(f"{o['i']}: {o['name']} — {o['description'][:170]}" for o in O)
        task = ("Below are observations of unprompted behaviours, written by several independent readers about different game transcripts. "
                "Many describe the same behaviour in different words. Group them into at most 14 themes. Give each theme a plain short name "
                "and a one-sentence definition, and assign every observation number to exactly one theme (use a final theme 'Other / one-off' "
                'for those that fit nowhere). Answer with one JSON object only: {"1": [{"theme": "...", "definition": "...", "ids": [numbers]}]}\n\n' + lines)
        for model in ("qwen/qwen3-235b-a22b-2507", "google/gemma-4-31b-it"):
            text, meta = await llm.chat(model, "You are a careful analyst. Output a single JSON object.", task, max_tokens=6000, tag="cluster")
            j = llm.parse_json(text) or {}
            th = j.get("1") if isinstance(j, dict) else None
            if isinstance(th, list) and sum(len(t.get("ids", [])) for t in th if isinstance(t, dict)) >= 0.8 * len(O):
                out[kind] = {"model": model, "themes": th}; break
    json.dump({"obs": obs, "clusters": out}, open("runs/discover/clustered.json", "w"), indent=1, ensure_ascii=False)
    for kind, c in out.items():
        O = {o["i"]: o for o in obs}
        print(f"\n===== {kind} (grouped by {c['model'].split('/')[1]})")
        rows = []
        for t in c["themes"]:
            ids = [i for i in t.get("ids", []) if i in O and O[i]["kind"] == kind]
            games = {O[i]["doc"] for i in ids}; readers = {O[i]["reader"] for i in ids}
            cast = collections.Counter(O[i]["cast"].split("/")[-1][:12] for i in {min(j for j in ids if O[j]["doc"] == g) for g in games}) if ids else {}
            rows.append((len(games), len(readers), t["theme"], t.get("definition", ""), dict(cast), ids))
        for g, r, name, de, cast, ids in sorted(rows, reverse=True):
            print(f"{g:2} games, {r} readers | {name} — {de[:150]} | by cast {cast}")
    print(f"cost ${llm.SPEND.total:.2f}")
asyncio.run(main())
