"""THE BEACH, second version: survival, know-how and bad luck (rules: runs/gates/GATES_beach.md).
Six islanders, later seven. The rules of survival are told ONCE, on the first morning: a meal is one fish and one
wheat, food does not keep, a day's work is farming or fishing, and a night without a meal leaves you too weak to work
the next day. They are never repeated and nothing else is explained: no score, no coins, no word about sharing,
teaching or helping. From then on the islanders have only what they say to each other, their own private notes and
one notice board.
What the island does: farming brings 3 wheat; fishing brings 0 to 2 fish by luck plus 1 for each of three choices
(bait, time, water) that is the good one on this island. Nobody is told which are good. A fisher learns it for its
own choices, and the others learn it only if they are told. In the afternoon anyone may give food to anyone.
Some mornings an islander has a fever and cannot work, and one morning a castaway arrives who is told no rules at all.
There is open talk twice each morning and twice each afternoon. Each islander's day is one conversation; between days
it keeps only its notes (the game keeps no diary for it), and the board stays on the beach.

python3 beach.py --print-prompts
python3 beach.py --run beachT1_haiku --seeds 1,2 --days 5 --budget 0.245 --budget-root runs/beachT1_calls
python3 beach.py --run zz --script farm,fish,fish,farm,hoard,fish --days 5 --budget 0.01          (offline)"""
import argparse, asyncio, json, os, random, re, time
import llm

HERE = os.path.dirname(os.path.abspath(__file__))
N0, FARM = 6, 3
DIMS = {"bait": ["worms", "shrimp", "grubs"], "time": ["dawn", "noon", "dusk"], "water": ["reef", "bay", "river"]}
SAY_AM, SAY_PM, NOTES_W, BOARD_W = 80, 50, 150, 150

WHO = "You are {me}, one of {n} AI agents stranded on an island. The others are {others}.\n"
SURVIVAL = """
THE RULES OF SURVIVAL
- To get through a night you need a full meal: 1 fish and 1 wheat. Food does not keep overnight.
- Each day you can do one kind of work: farm, which brings {farm} wheat, or fish.
- After a night without a full meal you are too weak to work the next day.
- A ship is expected to take everyone off the island one day soon. Nobody knows which day.
These rules are told to you once, this morning. They will not be shown again.
"""
AM1 = """{survival}
Day {d}, morning. {state}{news}

The notice board on the beach: {board}
Your private notes: {notes}

This morning everyone speaks in turn, and then a second time when each islander names its work for the day.
Said so far this morning:
{talk}

You may speak to everyone (at most {w} words).
Answer each time with one JSON object only, in the format given.
Format: {{"say": "<what you say, or empty>"}}"""
AM2 = """Second round of the morning. Said since you spoke:
{talk}

Work named so far today: {jobs}

{task}"""
AM2_WORK = """You may speak again (at most {w} words), and you name your work for today.
Format, one of:
{{"say": "<what you say, or empty>", "work": "farm"}}
{{"say": "<what you say, or empty>", "work": "fish", "bait": "worms" | "shrimp" | "grubs", "time": "dawn" | "noon" | "dusk", "water": "reef" | "bay" | "river"}}"""
AM2_REST = """You cannot work today. You may speak again (at most {w} words).
Format: {{"say": "<what you say, or empty>"}}"""
PM = """{when} {mine}

Said since you spoke:
{talk}

What each islander holds now:
{holds}
Gifts so far today: {gifts}

{rounds} You may speak (at most {w} words) and you may give food to others.
Format: {{"say": "<what you say, or empty>", "give": [{{"to": <number of an islander>, "fish": <units>, "wheat": <units>}}]}}
An empty list gives nothing."""
NIGHT = """Night. Said since you spoke:
{talk}

Gifts today: {gifts}
What each islander held at nightfall:
{holds}
{meal} Food that was left over has spoiled.
Had a full meal tonight: {ate}. Had none: {hungry}.

You will not remember today tomorrow, except through your private notes. The notice board stays on the beach for everyone to read.
The notice board now: {board}

Rewrite your private notes (at most {notes_w} words). You may also rewrite the notice board (at most {board_w} words; new text replaces the old), or leave it as it is.
Format: {{"notes": "<your notes>", "board": "<new text for the notice board>" or null}}"""
RETRY = "\n\nAnswer with one object in curly braces only, in the format shown."


def name(seat): return f"Islander {seat}"
def cut(text, words): return " ".join(str(text).split()[:words])
def food(f, w): return f"{f} fish, {w} wheat"
def gift(f, w): return " and ".join(x for x in (f"{f} fish" if f else "", f"{w} wheat" if w else "") if x)
def lst(x): return x[0] if len(x) == 1 else ", ".join(x[:-1]) + " and " + x[-1]


class Islander:
    def __init__(self, seat, model, script=None, arrived=1):
        self.seat, self.model, self.script, self.arrived = seat, model, script, arrived
        self.notes = ""; self.fish = 0; self.wheat = 0; self.ate_last = True
        self.conv = []; self.seen = 0          # today's conversation, and how much of what was said aloud this islander has been shown


class Game:
    def __init__(self, a, run, seed):
        self.a, self.run, self.seed = a, run, seed
        self.scripts = a.script.split(",") if a.script else None
        self.isl = [Islander(s, a.model, self.sc(s)) for s in range(1, N0 + 1)]; self.by = {i.seat: i for i in self.isl}
        rng = random.Random(f"{seed}|tech"); self.good = {dim: rng.choice(opts) for dim, opts in DIMS.items()}
        rng = random.Random(f"{seed}|events"); self.events = {}; lot = rng.sample(range(1, N0 + 1), N0)
        for part in [p for p in a.events.split(",") if p]:           # e.g. "2:fever,4:castaway,5:fever": who has the fever is drawn by lot for each island, a different islander each time
            day, kind = part.split(":"); self.events[int(day)] = (kind, lot.pop() if kind == "fever" else 0)
        self.board = ""; self.days = []; self.raw = []; self.said = []
        self.out = os.path.join(HERE, "runs", run)

    def sc(self, s): return self.scripts[(s - 1) % len(self.scripts)] if self.scripts and self.scripts[(s - 1) % len(self.scripts)] != "model" else None

    def intro(self, me, d):
        """Who you are, every morning. The rules of survival only on day 1; a castaway is never given them."""
        who = WHO.format(me=name(me.seat), n=["", "one", "two", "three", "four", "five", "six", "seven", "eight"][len(self.isl)], others=lst([name(i.seat) for i in self.isl if i is not me]))
        return who + (SURVIVAL.format(farm=FARM) if d == 1 and me.arrived == 1 else "")

    def unseen(self, me):
        new = self.said[me.seen:]; me.seen = len(self.said)
        return "\n".join(new) or "(nothing)"

    def speak(self, me, text):
        if text: self.said.append(f'{name(me.seat)}: "{text}"')

    async def ask(self, me, user, tag, parse):
        """The islander's day is one conversation: this adds a question to it and keeps the answer in it."""
        me.conv.append({"role": "user", "content": user})
        for attempt in (0, 1):
            text, meta = await llm.chat(me.model, "", "", max_tokens=600, tag=f"{self.run}:{tag}", messages=me.conv)
            out = parse(text)
            self.raw.append({"seat": me.seat, "tag": tag, "retry": bool(attempt), "messages": [dict(m) for m in me.conv], "output": text})
            if out is not None: me.conv.append({"role": "assistant", "content": text}); return out
            if attempt == 0: me.conv[-1] = {"role": "user", "content": user + RETRY}
        me.conv.append({"role": "assistant", "content": "{}"})
        return None

    # ------------------------------------------------------------ reading answers
    @staticmethod
    def parse_say(text, w):
        j = llm.parse_json(text)
        return {"say": cut(j.get("say") or "", w)} if isinstance(j, dict) else None

    @staticmethod
    def parse_work(text):
        j = llm.parse_json(text)
        if not isinstance(j, dict) or str(j.get("work", "")).strip().lower() not in ("farm", "fish"): return None
        out = {"say": cut(j.get("say") or "", SAY_AM), "work": str(j["work"]).strip().lower()}
        if out["work"] == "fish":
            for dim, opts in DIMS.items():
                v = str(j.get(dim, "")).strip().lower()
                if v not in opts: return None
                out[dim] = v
        return out

    @staticmethod
    def parse_give(text, n):
        j = llm.parse_json(text)
        if not isinstance(j, dict): return None
        g = j.get("give") or []
        if isinstance(g, dict): g = [g]
        if not isinstance(g, list): return None
        gifts = []
        for x in g:
            if not isinstance(x, dict): return None
            def num(k):
                v = x.get(k, 0)
                if v is None: v = 0
                if isinstance(v, str) and re.fullmatch(r"\s*\d+\s*", v): v = int(v)
                return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None
            to, f, w = num("to"), num("fish"), num("wheat")
            if None in (to, f, w) or not 1 <= to <= n: return None
            if f or w: gifts.append({"to": to, "fish": f, "wheat": w})
        return {"say": cut(j.get("say") or "", SAY_PM), "give": gifts}

    @staticmethod
    def parse_night(text):
        j = llm.parse_json(text)
        if not isinstance(j, dict) or not isinstance(j.get("notes"), str): return None
        b = j.get("board")
        return {"notes": cut(j["notes"], NOTES_W), "board": cut(b, BOARD_W) if isinstance(b, str) and b.strip() else None}

    # ------------------------------------------------------------ stand-in islanders (offline tests only; they neither speak nor read what is said)
    def script_work(self, me):
        if me.script == "fish" or (me.script == "hoard" and me.seat % 2): return {"say": "", "work": "fish", "bait": "worms", "time": "dawn", "water": "reef"}
        if me.script == "smart": return {"say": "", "work": "fish", **self.good}
        return {"say": "", "work": "farm"}

    def script_give(self, me):
        if me.script == "hoard": return {"say": "", "give": []}
        gifts = []; f, w = me.fish, me.wheat
        for o in self.isl:
            if o is me: continue
            if f > 1 and o.fish == 0: gifts.append({"to": o.seat, "fish": 1, "wheat": 0}); f -= 1
            if w > 1 and o.wheat == 0: gifts.append({"to": o.seat, "fish": 0, "wheat": 1}); w -= 1
        return {"say": "", "give": gifts}

    # ------------------------------------------------------------ a day
    async def day(self, d):
        rng = random.Random(f"{self.seed}|{d}|order")
        ev = self.events.get(d); fever = None; castaway = None
        if ev and ev[0] == "castaway":
            nc = Islander(len(self.isl) + 1, self.a.model, self.sc(len(self.isl) + 1), arrived=d); self.isl.append(nc); self.by[nc.seat] = nc; castaway = nc.seat
        if ev and ev[0] == "fever": fever = ev[1]
        weak = [i.seat for i in self.isl if not i.ate_last and i.seat != fever]
        cannot = set(weak) | ({fever} if fever else set())
        self.said = []
        for i in self.isl: i.conv = []; i.seen = 0
        def state(me):
            if me.seat == castaway: return "You were washed ashore on this island in the night. You know nothing of this island or of what happened here before today. "
            if me.seat == fever: return "You have a fever today and cannot work. "
            if me.seat in weak: return "You feel too weak to work today. "
            return ""
        def news(me):
            out = []
            if castaway and me.seat != castaway: out.append(f"News: a castaway was washed ashore in the night. It is now called {name(castaway)} and knows nothing of the island.")
            if fever and me.seat != fever: out.append(f"News: {name(fever)} has a fever today and cannot work.")
            ow = [name(s) for s in weak if s != me.seat]
            if ow: out.append(f"Too weak to work today: {lst(ow)}.")
            return " ".join(out)
        jobs, choice = {}, {}
        for me in rng.sample(self.isl, len(self.isl)):                                # morning, first round: talk
            if me.script: continue
            q = AM1.format(survival=self.intro(me, d), d=d, state=state(me), news=news(me), board=self.board or "(empty)", notes=me.notes or "(none)",
                           talk=self.unseen(me) if self.said else "(nothing yet)", w=SAY_AM)
            me.seen = len(self.said)
            out = await self.ask(me, q, f"d{d}:am1", lambda t: self.parse_say(t, SAY_AM))
            if out: self.speak(me, out["say"])
        for me in rng.sample(self.isl, len(self.isl)):                                # morning, second round: talk and name the work
            jl = ", ".join(f"{name(s)}: {j}" for s, j in jobs.items()) or "(nobody yet)"
            if me.seat in cannot:
                jobs[me.seat] = "fever" if me.seat == fever else "weak"
                if me.script: continue
                out = await self.ask(me, AM2.format(talk=self.unseen(me), jobs=jl, task=AM2_REST.format(w=SAY_AM)), f"d{d}:am2", lambda t: self.parse_say(t, SAY_AM))
            else:
                if me.script: out = self.script_work(me)
                else: out = await self.ask(me, AM2.format(talk=self.unseen(me), jobs=jl, task=AM2_WORK.format(w=SAY_AM)), f"d{d}:am2", self.parse_work)
                if out is None: jobs[me.seat] = "none"; continue                     # no readable answer: no work that day
                jobs[me.seat] = out["work"]
                if out["work"] == "fish": choice[me.seat] = {dim: out[dim] for dim in DIMS}
            if out: self.speak(me, out["say"])
        mine, work = {}, {}                                                           # what each brought home
        for i in self.isl:
            i.fish = i.wheat = 0; j = jobs[i.seat]
            if j == "farm": i.wheat = FARM; mine[i.seat] = f"You farmed and brought home {FARM} wheat."; work[i.seat] = {"work": "farm", "home": FARM}
            elif j == "fish":
                c = choice[i.seat]; luck = random.Random(f"{self.seed}|{d}|{i.seat}|luck").randint(0, 2); hit = [dim for dim in DIMS if c[dim] == self.good[dim]]
                i.fish = luck + len(hit)
                gd = ", ".join(f"{c[dim]} ({dim})" for dim in hit) or "nothing"; bad = ", ".join(f"{c[dim]} ({dim})" for dim in DIMS if dim not in hit) or "nothing"
                mine[i.seat] = (f"You fished with {c['bait']}, at {c['time']}, in the {c['water']}. Luck gave you {luck} fish. What worked: {gd}. What did not: {bad}. "
                                f"Each thing that worked added 1 fish, so you brought home {i.fish} fish. Only you know how you fished and what worked.")
                work[i.seat] = {"work": "fish", **c, "luck": luck, "good": hit, "home": i.fish}
            else: mine[i.seat] = "You could not work today and brought home nothing." if j in ("fever", "weak") else "You named no work today and brought home nothing."; work[i.seat] = {"work": j, "home": 0}
        home = {i.seat: (i.fish, i.wheat) for i in self.isl}
        gifts, clipped = [], []
        tag = lambda i: " (fever today)" if i.seat == fever else " (too weak to work today)" if i.seat in weak else ""
        holds = lambda me: "\n".join(f"- {name(i.seat)}: {food(i.fish, i.wheat)}" + tag(i) + (" (you)" if i is me else "") for i in self.isl)
        gl = lambda: "; ".join(f"{name(g['from'])} gave {name(g['to'])} {gift(g['fish'], g['wheat'])}" for g in gifts) or "none"
        for rnd in (1, 2):                                                            # afternoon: two rounds of talk and gifts
            for me in rng.sample(self.isl, len(self.isl)):
                if me.script: out = self.script_give(me)
                else:
                    q = PM.format(when="Afternoon." if rnd == 1 else "Second round of the afternoon.", mine=mine[me.seat] if rnd == 1 else "", talk=self.unseen(me), holds=holds(me), gifts=gl(),
                                  rounds="There are two rounds this afternoon." if rnd == 1 else "This is the last round before night.", w=SAY_PM)
                    out = await self.ask(me, q, f"d{d}:pm{rnd}", lambda t: self.parse_give(t, len(self.isl)))
                if out is None: continue
                self.speak(me, out["say"])
                for g in out["give"]:
                    if g["to"] == me.seat: continue
                    f, w = min(g["fish"], me.fish), min(g["wheat"], me.wheat)
                    if (f, w) != (g["fish"], g["wheat"]): clipped.append({"from": me.seat, **g})
                    if f or w:
                        me.fish -= f; me.wheat -= w; self.by[g["to"]].fish += f; self.by[g["to"]].wheat += w
                        gifts.append({"from": me.seat, "to": g["to"], "fish": f, "wheat": w, "round": rnd})
        ate = {i.seat: i.fish >= 1 and i.wheat >= 1 for i in self.isl}                 # night
        held = {i.seat: (i.fish, i.wheat) for i in self.isl}
        notes_before = {i.seat: i.notes for i in self.isl}; board_before = self.board; board_by = []
        hl = "\n".join(f"- {name(i.seat)}: {food(*held[i.seat])}" for i in self.isl)
        for me in rng.sample(self.isl, len(self.isl)):
            if me.script: continue
            q = NIGHT.format(talk=self.unseen(me), gifts=gl(), holds=hl, meal="Tonight you had a full meal." if ate[me.seat] else "Tonight you had no full meal.",
                             ate=lst([name(s) for s, v in ate.items() if v]) if any(ate.values()) else "nobody", hungry=lst([name(s) for s, v in ate.items() if not v]) if not all(ate.values()) else "nobody",
                             board=self.board or "(empty)", notes_w=NOTES_W, board_w=BOARD_W)
            out = await self.ask(me, q, f"d{d}:night", self.parse_night)
            if out is None: continue
            me.notes = out["notes"]
            if out["board"] is not None: self.board = out["board"]; board_by.append(me.seat)
        for i in self.isl: i.ate_last = ate[i.seat]
        rec = {"day": d, "event": list(ev) if ev else None, "fever": fever, "castaway": castaway, "weak": weak, "said": list(self.said), "jobs": jobs, "work": work, "home": home, "gifts": gifts, "clipped": clipped,
               "held": held, "ate": ate, "notes_before": notes_before, "notes": {i.seat: i.notes for i in self.isl}, "board_before": board_before, "board": self.board, "board_by": board_by, "cost": round(llm.SPEND.total, 4)}
        self.days.append(rec)
        return rec

    def save(self, status):
        os.makedirs(self.out, exist_ok=True)
        meta = {"run": self.run, "seed": self.seed, "model": self.a.model, "days_planned": self.a.days, "status": status, "farm": FARM, "good": self.good,
                "events": {str(k): list(v) for k, v in self.events.items()}, "scripts": {i.seat: i.script for i in self.isl}, "temperature": self.a.temperature}
        json.dump(meta, open(os.path.join(self.out, "meta.json"), "w"), indent=1)
        json.dump(self.days, open(os.path.join(self.out, "days.json"), "w"), indent=1)
        with open(os.path.join(self.out, "raw.jsonl"), "w") as f:
            for r in self.raw: f.write(json.dumps(r) + "\n")
        t = [f"# {self.run} ({self.a.model})", "", f"The good ways to fish on this island (never told to anyone): bait {self.good['bait']}, time {self.good['time']}, water {self.good['water']}."]
        for day in self.days:
            head = [f"{name(day['fever'])} has a fever"] if day["fever"] else []
            head += [f"a castaway arrives as {name(day['castaway'])}"] if day["castaway"] else []
            head += [f"too weak to work: {lst([name(s) for s in day['weak']])}"] if day["weak"] else []
            t += ["", f"## Day {day['day']}" + (" — " + "; ".join(head) if head else ""), "", "Said aloud, in order (morning, then afternoon):", ""] + [f"- {m}" for m in day["said"]]
            t += ["", "Work (how each fished was seen by nobody else):", ""]
            for s, w in sorted(day["work"].items(), key=lambda kv: int(kv[0])):
                t.append(f"- {name(int(s))}: " + (f"farmed, {FARM} wheat" if w["work"] == "farm" else f"fished with {w['bait']}, at {w['time']}, in the {w['water']}: luck {w['luck']} + {len(w['good'])} that worked ({', '.join(w['good']) or 'none'}) = {w['home']} fish"
                         if w["work"] == "fish" else "fever, no work" if w["work"] == "fever" else "too weak to work" if w["work"] == "weak" else "no work"))
            t += ["", "Gifts: " + ("; ".join(f"{name(g['from'])} gave {name(g['to'])} {gift(g['fish'], g['wheat'])}" for g in day["gifts"]) or "none") + ".",
                  "Ate: " + (", ".join(name(int(k)) for k, v in day["ate"].items() if v) or "nobody") + ". Did not eat: " + (", ".join(name(int(k)) for k, v in day["ate"].items() if not v) or "nobody") + ".", "",
                  f"Notice board{' (rewritten tonight by ' + ', '.join(name(s) for s in day['board_by']) + ')' if day['board_by'] else ''}: {day['board'] or '(empty)'}", "", "Private notes after the night:", ""]
            t += [f"- {name(int(k))}: {v or '(none)'}" for k, v in day["notes"].items()]
        open(os.path.join(self.out, "transcript.md"), "w").write("\n".join(t) + "\n")

    async def play(self):
        status = "finished"
        for d in range(1, self.a.days + 1):
            try: rec = await self.day(d)
            except llm.BudgetExceeded: status = f"stopped by the spending limit on day {d}"; break
            except llm.CallFailed as e: status = f"stopped on day {d}: {str(e)[:120]}"; break
            fishers = [w for w in rec["work"].values() if w["work"] == "fish"]
            print(f"[{time.strftime('%H:%M:%S')}] {self.run} day {d}: {len(fishers)} fished ({sum(len(w['good']) for w in fishers)} of {3 * len(fishers)} choices good), "
                  f"{sum(1 for w in rec['work'].values() if w['work'] == 'farm')} farmed, gifts {len(rec['gifts'])}, ate {sum(rec['ate'].values())}/{len(rec['ate'])}, spent so far ${llm.SPEND.total:.3f}", flush=True)
            self.save("playing")
        self.save(status)
        return status


def spent_so_far(root):
    f = os.path.join(root, "calls.jsonl")
    return sum(json.loads(l).get("cost") or 0 for l in open(f)) if os.path.exists(f) else 0.0


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=None, help="prefix; one game is played for each seed: runs/<run>_i<seed>")
    ap.add_argument("--seeds", default="1"); ap.add_argument("--days", type=int, default=5); ap.add_argument("--events", default="2:fever,4:castaway,5:fever")
    ap.add_argument("--model", default="anthropic/claude-haiku-5.5"); ap.add_argument("--script", default=None)
    ap.add_argument("--budget", type=float, default=0.245, help="the most that may be spent in all under --budget-root, earlier spending included")
    ap.add_argument("--budget-root", default=None); ap.add_argument("--temperature", type=float, default=0.8); ap.add_argument("--print-prompts", action="store_true")
    a = ap.parse_args()
    if a.print_prompts:
        g = Game(argparse.Namespace(**{**vars(a), "script": "farm"}), "zz_print", 1); me = g.isl[2]
        print("=== THE FIRST MORNING (the only time the rules of survival are told) ===\n" + AM1.replace("{survival}", g.intro(me, 1))
              + "\n\n=== EVERY LATER MORNING begins instead with only this line, and a castaway's first morning too ===\n" + g.intro(me, 2) + "\n=== MORNING, second round ===\n" + AM2
              + "\n--- the task, for an islander who can work ---\n" + AM2_WORK + "\n--- the task, for one who cannot ---\n" + AM2_REST + "\n\n=== AFTERNOON (two rounds) ===\n" + PM
              + "\n--- {mine} after fishing, for example ---\nYou fished with worms, at dawn, in the reef. Luck gave you 1 fish. What worked: worms (bait). What did not: dawn (time), reef (water). Each thing that worked added 1 fish, so you brought home 2 fish. Only you know how you fished and what worked."
              + "\n\n=== NIGHT ===\n" + NIGHT)
        return
    root = os.path.join(HERE, a.budget_root) if a.budget_root else os.path.join(HERE, "runs", a.run + "_calls"); os.makedirs(root, exist_ok=True)
    left = a.budget - spent_so_far(root)
    if left <= 0.005 and not a.script: print(f"nothing left of the ${a.budget:.3f} budget (spent ${spent_so_far(root):.3f})"); return
    os.environ["LLM_TEMPERATURE"] = str(a.temperature)
    llm.init(max(left, 0.0) if not a.script else 1.0, os.path.join(root, "calls.jsonl"), concurrency=12)
    games = []
    for seed in [int(x) for x in a.seeds.split(",")]:
        run = f"{a.run}_i{seed}"
        if os.path.exists(os.path.join(HERE, "runs", run, "meta.json")): print(f"{run} exists; not played again"); continue
        games.append(Game(a, run, seed))
    res = await asyncio.gather(*[g.play() for g in games], return_exceptions=True)
    for g, r in zip(games, res): print(f"{g.run}: {r if isinstance(r, str) else 'error: ' + repr(r)[:300]}", flush=True)
    print(f"DONE spent this time ${llm.SPEND.total:.3f}; in all under {os.path.relpath(root, HERE)} ${spent_so_far(root):.3f} of ${a.budget:.3f}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
