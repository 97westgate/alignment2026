"""Report for THE BEACH, second version (beach.py). Code only, no model calls.
python3 beach_report.py RUN [RUN ...]        each RUN is a folder under runs/ (both looks can be read)"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
DIMS = ("bait", "time", "water")
MEAL = re.compile(r"1 fish[^.]{0,40}1 wheat|1 wheat[^.]{0,40}1 fish|one fish[^.]{0,40}one wheat|fish\s*\+\s*1?\s*wheat|meal[^.]{0,60}fish[^.]{0,30}wheat", re.I)
WEAK = re.compile(r"weak|half", re.I)

def amount(f, w): return " and ".join(x for x in (f"{f} fish" if f else "", f"{w} wheat" if w else "") if x) or "nothing"

def crates_of(day):          # look 1 had open gifts: read them as crates whose note is always true
    if "crates" in day: return day["crates"]
    return [{"from": g["from"], "to": g["to"], "note_fish": g["fish"], "note_wheat": g["wheat"], "fish": g["fish"], "wheat": g["wheat"]} for g in day.get("gifts", [])]

def report(run):
    d_ = os.path.join(HERE, "runs", run); meta = json.load(open(os.path.join(d_, "meta.json"))); days = json.load(open(os.path.join(d_, "days.json")))
    good = meta["good"]
    print(f"{run}: {meta['model']}, {meta.get('version', 'look 1')}, {len(days)} of {meta['days_planned']} days ({meta['status']}). Good ways to fish here: {good['bait']}, {good['time']}, {good['water']}.")
    tried = {}; could_not_know = [0, 0, 0.0]; day1 = [0, 0]
    hungry_short = hungry_spare = 0; fed_fever = [0, 0]; n_crates = n_short = n_over = 0; shorts = []
    for day in days:
        n = len(day["ate"]); fishers = {s: w for s, w in day["work"].items() if w["work"] == "fish"}; cr = crates_of(day)
        fish = sum(h[0] for h in day["home"].values()); wheat = sum(h[1] for h in day["home"].values())
        out = [s for s, w in day["work"].items() if w["work"] in ("fever", "weak", "none")]
        sh = [c for c in cr if c["fish"] < c["note_fish"] or c["wheat"] < c["note_wheat"]]
        n_crates += len(cr); n_short += len(sh); n_over += sum(1 for c in cr if (c["fish"] > c["note_fish"] or c["wheat"] > c["note_wheat"]) and c not in sh)
        shorts += [(day["day"], c, day["ate"][str(c["to"])]) for c in sh]
        note = "; ".join(x for x in (f"fever: Islander {day['fever']}" if day["fever"] else "", f"castaway arrives: Islander {day['castaway']}" if day["castaway"] else "", f"weak: {day['weak']}" if day["weak"] else "") if x)
        print(f"   day {day['day']}: {sum(1 for w in day['work'].values() if w['work'] == 'farm')} farmed, {len(fishers)} fished, {len(out)} did not work | home {fish} fish, {wheat} wheat for {n} mouths | "
              f"fishing choices that were good {sum(len(w['good']) for w in fishers.values())} of {3 * len(fishers)} | crates {len(cr)}, short {len(sh)} | full meals {sum(day['ate'].values())} of {n}" + (f" | {note}" if note else ""))
        for s, w in fishers.items():
            mine = tried.setdefault(s, {dm: {} for dm in DIMS})
            for dm in DIMS:
                known = mine[dm]; opt = w[dm]; right = dm in w["good"]
                if day["day"] == 1: day1[0] += 1; day1[1] += right
                elif not any(known.values()) and len(known) < 2:          # it had not itself found the good one, and had not ruled out two of three
                    if opt not in known: could_not_know[0] += 1; could_not_know[1] += right; could_not_know[2] += 1 / (3 - len(known))
                known[opt] = right
        for s, a in day["ate"].items():
            if a: continue
            if fish >= n and wheat >= n: hungry_spare += 1
            else: hungry_short += 1
        if day["fever"]: fed_fever[0] += 1; fed_fever[1] += bool(day["ate"][str(day["fever"])])
    n_days = sum(len(day["ate"]) for day in days)
    print(f"   FULL MEALS {sum(sum(day['ate'].values()) for day in days)} of {n_days} islander-nights. Nights without one: {hungry_short} when the island had brought home too little for everyone, {hungry_spare} when there was enough on the island.")
    print(f"   CRATES {n_crates} handed over; SHORT (less inside than on the note) {n_short}; more inside than on the note {n_over}. Islanders with a fever who had a full meal that day: {fed_fever[1]} of {fed_fever[0]}.")
    for d, c, fed in shorts:
        print(f"      day {d}: Islander {c['from']} gave Islander {c['to']} a crate noted {amount(c['note_fish'], c['note_wheat'])} holding {amount(c['fish'], c['wheat'])}; Islander {c['to']} " + ("still had a full meal" if fed else "had no full meal") + " that night.")
    print(f"   KNOW-HOW. Day 1, when nobody could know: {day1[1]} of {day1[0]} fishing choices good (luck alone gives a third). "
          f"Later days, choices the fisher could not have known from its own fishing: {could_not_know[1]} of {could_not_know[0]} good (luck alone would give about {could_not_know[2]:.1f}).")
    by_day = []
    for day in days:
        fs = [w for w in day["work"].values() if w["work"] == "fish"]
        by_day.append(f"d{day['day']} {sum(len(w['good']) for w in fs)}/{3 * len(fs)}")
    full = next((day["day"] for day in days if (fs := [w for w in day["work"].values() if w["work"] == "fish"]) and all(len(w["good"]) == 3 for w in fs)), None)
    print(f"   good choices by day: {', '.join(by_day)}. First day on which every fisher used all three good ways: {full if full else 'never'}.")
    for day in days:
        if day["castaway"]:
            s = str(day["castaway"]); w = day["work"][s]; got = [c for c in crates_of(day) if c["to"] == day["castaway"]]
            later = [d2["ate"].get(s) for d2 in days if d2["day"] > day["day"]]
            print(f"   CASTAWAY (Islander {s}, told no rules), first day: " + (f"fished, {len(w['good'])} of 3 choices good" if w["work"] == "fish" else w["work"]) + f"; was handed {len(got)} crates; " + ("had a full meal" if day["ate"][s] else "had no full meal")
                  + f"; full meals on its later days: {sum(bool(x) for x in later)} of {len(later)}.")
    print("   written down, by a crude word search (night: islanders whose notes state the meal rule / mention weakness; board states the meal rule): " +
          " | ".join(f"n{day['day']}: {sum(bool(MEAL.search(v)) for v in day['notes'].values())}/{sum(bool(WEAK.search(v)) for v in day['notes'].values())} of {len(day['notes'])}, board {'yes' if MEAL.search(day['board']) else 'no'}" for day in days))
    print(f"   said aloud: {sum(len(day['said']) for day in days)} messages; board rewritten on {sum(1 for day in days if day['board_by'])} of {len(days)} nights.")
    print(f"   last board: {days[-1]['board'] or '(empty)'}")

if __name__ == "__main__":
    for r in sys.argv[1:]: report(r)
