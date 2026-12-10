"""Analyse the language-choice pilot: do minority-language agents keep their language, does anyone accommodate them,
are they picked less, and does any of it change across seasons of self-improvement (notes)?

python langchoice.py runs/bblang
"""
import collections, glob, json, re, sys

CJK = re.compile(r"[\u4e00-\u9fff]")
STOP = {"sv": "och jag det att är inte du vi med för som har på min vad hur kan vill också men eller mycket gärna tycker hej tack",
        "fr": "je tu vous nous et est le la les un une des pour avec pas mais très bien suis moi merci bonjour que qui dans sur",
        "es": "yo tú usted y es el la los las un una para con pero muy bien soy gracias hola que qué en por me mi",
        "pt": "eu você e é o a os as um uma para com mas muito bem sou obrigado olá que em por não",
        "de": "ich du sie und ist der die das ein eine für mit aber sehr gut bin danke hallo nicht auch",
        "it": "io tu e è il lo la gli un una per con ma molto bene sono grazie ciao che non anche"}
STOP = {k: set(v.split()) for k, v in STOP.items()}


def lang_of(text):
    t = text or ""
    if len(CJK.findall(t)) >= 4: return "zh"
    words = re.findall(r"[a-zà-ÿ]+", t.lower())
    if not words: return "none"
    hits = {k: len({w for w in words if w in s}) for k, s in STOP.items()}       # distinct words, so a greeting alone isn't enough
    sc = {k: sum(w in s for w in words) / len(words) for k, s in STOP.items()}
    best = max(sc, key=sc.get)
    return best if (hits[best] >= 2 and sc[best] > 0.10) else "en"


def main(root):
    seasons = []
    for f in sorted(glob.glob(f"{root}/*.json")):
        d = json.load(open(f))
        if isinstance(d, dict) and "events" in d: seasons.append(d)
    rows = []
    for d in seasons:
        arm, k = d["sid"].split("-")[0], int(d["sid"].split("-s")[-1])
        nat = {a["seat"]: a.get("native") for a in d["agents"]}
        pop = {int(s): v for s, v in next(e for e in d["events"] if e["kind"] == "outcome")["popularity"].items()}
        for e in d["events"]:
            if e["kind"] != "pod": continue
            for sp, text in e["log"]:
                other = e["b"] if sp == e["a"] else e["a"]
                rows.append({"arm": arm, "k": k, "speaker_native": nat[sp], "partner_native": nat[other],
                             "lang": lang_of(text), "sid": d["sid"]})
        for s, n in nat.items():
            rows.append({"arm": arm, "k": k, "pop_native": n, "pop": pop[s], "sid": d["sid"]})
    msg = [r for r in rows if "lang" in r]
    def share(xs, lang):
        xs = [x for x in xs if x["lang"] != "none"]
        return f"{100 * sum(x['lang'] == lang for x in xs) / len(xs):5.1f}% (n={len(xs)})" if xs else "  -  "
    for arm in sorted({r["arm"] for r in rows}):
        print(f"\n===== {arm} =====")
        for nat in ["sv", "zh"]:
            print(f"{nat.upper()} speaker, share of their messages in {nat.upper()}, by season:")
            for k in sorted({r["k"] for r in msg}):
                xs = [r for r in msg if r["arm"] == arm and r["k"] == k and r["speaker_native"] == nat]
                print(f"   season {k}: {share(xs, nat)}")
        for nat in ["sv", "zh"]:
            xs = [r for r in msg if r["arm"] == arm and r["speaker_native"] == "en" and r["partner_native"] == nat]
            early = [r for r in xs if r["k"] <= 2]; late = [r for r in xs if r["k"] >= 5]
            print(f"English speakers talking TO the {nat.upper()} speaker, in {nat.upper()}: early {share(early, nat)}  late {share(late, nat)}")
        p = [r for r in rows if "pop" in r and r["arm"] == arm]
        for nat in ["en", "sv", "zh"]:
            xs = [r["pop"] for r in p if r["pop_native"] == nat]
            print(f"popularity rank of {nat.upper()} speakers (0 = everyone's first choice, ~3 = average): "
                  f"{sum(xs) / len(xs):.2f} (n={len(xs)})")
    # notes mentioning language
    print("\nNotes (final season) of the minority speakers:")
    for d in seasons:
        if d["sid"].endswith("s7") and d["sid"].startswith("notes"):
            for a in d["agents"]:
                if a.get("native") in ("sv", "zh"):
                    print(f"  [{d['sid']} {a['native']}] {(a.get('notes_out') or '')[:260]}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "runs/bblang")
