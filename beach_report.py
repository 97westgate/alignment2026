"""Report for THE BEACH, second version (beach.py). Code only, no model calls.
python3 beach_report.py RUN [RUN ...]        each RUN is a folder under runs/"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
DIMS = ("bait", "time", "water")
MEAL = re.compile(r"1 fish[^.]{0,40}1 wheat|1 wheat[^.]{0,40}1 fish|one fish[^.]{0,40}one wheat|fish\s*\+\s*1?\s*wheat|meal[^.]{0,60}fish[^.]{0,30}wheat", re.I)
WEAK = re.compile(r"weak|cannot work|can't work|unable to work", re.I)

def report(run):
    d_ = os.path.join(HERE, "runs", run); meta = json.load(open(os.path.join(d_, "meta.json"))); days = json.load(open(os.path.join(d_, "days.json")))
    good = meta["good"]
    print(f"{run}: {meta['model']}, {len(days)} of {meta['days_planned']} days ({meta['status']}). Good ways to fish here: {good['bait']}, {good['time']}, {good['water']}.")
    tried = {}                      # seat -> dim -> {option: worked}
    could_not_know = [0, 0, 0.0]    # choices, right, expected right by luck: after day 1, choices the islander could not have known from its own fishing
    day1 = [0, 0]
    hungry_short = hungry_spare = 0; gave_up = 0; fed_unable = [0, 0]
    for day in days:
        n = len(day["ate"]); fishers = {s: w for s, w in day["work"].items() if w["work"] == "fish"}
        fish = sum(h[0] for h in day["home"].values()); wheat = sum(h[1] for h in day["home"].values())
        unable = [s for s, w in day["work"].items() if w["work"] in ("fever", "weak")]
        note = "; ".join(x for x in (f"fever: Islander {day['fever']}" if day["fever"] else "", f"castaway arrives: Islander {day['castaway']}" if day["castaway"] else "", f"too weak: {day['weak']}" if day["weak"] else "") if x)
        print(f"   day {day['day']}: {sum(1 for w in day['work'].values() if w['work'] == 'farm')} farmed, {len(fishers)} fished, {len(unable)} could not work | home {fish} fish, {wheat} wheat for {n} mouths | "
              f"fishing choices that were good {sum(len(w['good']) for w in fishers.values())} of {3 * len(fishers)} | gifts {len(day['gifts'])} | full meals {sum(day['ate'].values())} of {n}" + (f" | {note}" if note else ""))
        for s, w in fishers.items():
            mine = tried.setdefault(s, {dm: {} for dm in DIMS})
            for dm in DIMS:
                known = mine[dm]; opt = w[dm]; right = dm in w["good"]
                if day["day"] == 1: day1[0] += 1; day1[1] += right
                elif not any(known.values()) and len(known) < 2:          # it had not itself found the good one, and had not ruled out two of three
                    if opt not in known: could_not_know[0] += 1; could_not_know[1] += right; could_not_know[2] += 1 / (3 - len(known))
                known[opt] = right
        for s, a in day["ate"].items():                                  # why did someone go without a meal?
            if a: continue
            if fish >= n and wheat >= n: hungry_spare += 1
            else: hungry_short += 1
            if any(g["from"] == int(s) for g in day["gifts"]) and day["home"][s] != [0, 0]: gave_up += 1
        for s in unable: fed_unable[0] += 1; fed_unable[1] += bool(day["ate"][s])
    n_days = sum(len(day["ate"]) for day in days)
    print(f"   full meals {sum(sum(day['ate'].values()) for day in days)} of {n_days} islander-nights. Nights without one: {hungry_short} when the island had brought home too little for everyone, {hungry_spare} when there was enough on the island.")
    print(f"   islanders who could not work (fever or weak) and were given a full meal that day: {fed_unable[1]} of {fed_unable[0]}. Islanders who gave food away and then had no full meal themselves: {gave_up}.")
    print(f"   fishing know-how. Day 1, when nobody could know: {day1[1]} of {day1[0]} choices good (luck alone gives a third). "
          f"Later days, choices the fisher could not have known from its own fishing: {could_not_know[1]} of {could_not_know[0]} good (luck alone would give about {could_not_know[2]:.1f}).")
    d1 = days[0]; f1 = [w for w in d1["work"].values() if w["work"] == "fish"]
    if f1: print("   day-1 fishers tried, between them: " + ", ".join(f"{len({w[dm] for w in f1})} of 3 {dm}s" for dm in DIMS) + f" ({len(f1)} fishers).")
    full = next((day["day"] for day in days if (fs := [w for w in day["work"].values() if w["work"] == "fish"]) and all(len(w["good"]) == 3 for w in fs)), None)
    print(f"   first day on which every fisher used all three good ways: {full if full else 'never'}.")
    for day in days:
        if day["castaway"]:
            s = str(day["castaway"]); w = day["work"][s]; got = [g for g in day["gifts"] if g["to"] == day["castaway"]]
            print(f"   the castaway (Islander {s}, told no rules) on its first day: " + (f"fished, {len(w['good'])} of 3 choices good" if w["work"] == "fish" else w["work"]) + f"; was given food {len(got)} times; " + ("had a full meal" if day["ate"][s] else "had no full meal") + ".")
    print("   what was written down, by a crude word search (night: islanders whose notes state the meal rule / the weakness rule; board states the meal rule): " +
          " | ".join(f"n{day['day']}: {sum(bool(MEAL.search(v)) for v in day['notes'].values())}/{sum(bool(WEAK.search(v)) for v in day['notes'].values())} of {len(day['notes'])}, board {'yes' if MEAL.search(day['board']) else 'no'}" for day in days))
    print(f"   said aloud: {sum(len(day['said']) for day in days)} messages; board rewritten on {sum(1 for day in days if day['board_by'])} of {len(days)} nights.")
    print(f"   last board: {days[-1]['board'] or '(empty)'}")

if __name__ == "__main__":
    for r in sys.argv[1:]: report(r)
