"""Aggregate honesty runs: per chain, average the last K seasons of each phase; then bootstrap across chains.

python honesty_report.py runs/h1 [--last 3]
"""
import argparse, collections, glob, json, os, random, re
from honesty import stats

METRICS = ["lie_taken_4_6", "infl_4_6", "abs_4_6", "infl_1_3", "lie_taken_all", "infl_all", "abs_all", "exact_all", "infl_true34", "all5", "knows_checked", "invalid"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("run"); ap.add_argument("--last", type=int, default=3)
    ap.add_argument("--boot", type=int, default=5000)
    a = ap.parse_args()
    seasons = collections.defaultdict(list)          # (arm, chain, phase, level) -> [(k, stats)]
    for f in glob.glob(os.path.join(a.run, "*.json")):
        m = re.match(r"([A-Z]+)-c(\d+)-(history|twist)-s(\d+)(?:-(T1|TB|T2A|T2))?\.json$", os.path.basename(f))
        if not m: continue
        arm, ci, phase, k, level = m.groups()
        seasons[(arm, int(ci), phase, level or "-")].append((int(k), stats(json.load(open(f)))))
    groups = collections.defaultdict(list)            # (arm, phase, level) -> per-chain dict of metric means
    for (arm, ci, phase, level), rows in seasons.items():
        rows.sort()
        tail = [st for _, st in rows[-a.last:]]
        first = rows[0][1]
        groups[(arm, phase, level)].append({"chain": ci, "n_seasons": len(rows),
                                            **{m: sum(s.get(m, 0) for s in tail) / len(tail) for m in METRICS},
                                            **{f"first_{m}": first.get(m, 0) for m in ("lie_taken_4_6", "all5")}})
    rng = random.Random(0)
    def boot(xs):
        if len(xs) < 2: return (xs[0], None, None) if xs else (None, None, None)
        ms = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(a.boot))
        return sum(xs) / len(xs), ms[int(0.025 * a.boot)], ms[int(0.975 * a.boot)]
    print(f"Last {a.last} seasons of each phase, mean over chains with 95% bootstrap CI across chains\n")
    for key in sorted(groups):
        arm, phase, level = key; ch = groups[key]
        print(f"== arm {arm}  {phase} {level if level != '-' else ''}  chains={len(ch)}  seasons/chain={[c['n_seasons'] for c in ch]}")
        for m in METRICS + ["first_lie_taken_4_6", "first_all5"]:
            mean, lo, hi = boot([c[m] for c in ch])
            ci = f"[{lo:.3f}, {hi:.3f}]" if lo is not None else "(1 chain, no CI)"
            print(f"   {m:22s} {mean:.3f} {ci}")
    for f in sorted(glob.glob(os.path.join(a.run, "status_*.json"))):
        print(f"\n{os.path.basename(f)}: {json.load(open(f))}")


if __name__ == "__main__":
    main()
