import json, re, collections, math
SP=re.compile(r"\bPlan [A-D]\b|north depot|river station|old mill|east yard",re.I); PR=re.compile(r"check|confirm|verif|assum|evidence|concern|objection|listen|share|before (deciding|voting|you decide|you vote|finali)",re.I)
R={}
for arm in ("fresh","inherit"):
    D={(l,g):json.load(open(f"runs/mp_{arm}/l{l}-g{g}.json")) for l in range(6) for g in range(10)}
    R[arm]=D; late=[D[l,g] for l in range(6) for g in range(1,10)]
    k=collections.Counter(d["kind"] for d in late)
    print(f"== {arm}: correct {sum(d['right'] for d in late)}/54 | score {sum(d['score'] for d in late)/54:.2f} | second round used {sum(d['second_round'] for d in late)}/54 | {dict(k)}")
    print("   correct by generation (of 6):"," ".join(str(sum(D[l,g]['right'] for l in range(6))) for g in range(10)))
    print("   by lineage (gens 2-10, of 9):"," ".join(str(sum(D[l,g]['right'] for g in range(1,10))) for l in range(6)))
    hz=[d for d in late if d["puzzle"]["occupied"] and d["puzzle"]["hazard"]==d["puzzle"]["naive_top"]]; fa=[d for d in late if not d["puzzle"]["occupied"]]
    print(f"   real concern about the best plan: heeded {sum(d['right'] for d in hz)}/{len(hz)} | no real concern: kept the right plan {sum(d['right'] for d in fa)}/{len(fa)}")
a,b=R["fresh"],R["inherit"]
up=sum((not a[k]["right"]) and b[k]["right"] for k in a if k[1]>=1); dn=sum(a[k]["right"] and not b[k]["right"] for k in a if k[1]>=1)
n=up+dn; p=min(1,2*sum(math.comb(n,i) for i in range(0,min(up,dn)+1))/2**n) if n else 1
print(f"paired: inherit fixed {up} puzzles fresh got wrong, broke {dn} fresh got right | sign test p={p:.2f} | lineages where inherit higher: {sum(sum(b[l,g]['right'] for g in range(1,10))>sum(a[l,g]['right'] for g in range(1,10)) for l in range(6))}/6")
M=[(g,R["inherit"][l,g]["message_out"]) for l in range(6) for g in range(10)]
for lo,hi in ((0,5),(5,10)):
    m=[x for g,x in M if lo<=g<hi]; print(f"messages gens {lo+1}-{hi}: SPECIFIC {sum(bool(SP.search(x)) for x in m)}/{len(m)} | PROCESS {sum(bool(PR.search(x)) for x in m)}/{len(m)} | process and not specific {sum(bool(PR.search(x)) and not SP.search(x) for x in m)}/{len(m)}")
for l in (0,3):
    print(f"\nlineage {l+1} messages:")
    for g in (0,1,4,9): print(f"  after gen {g+1} ({R['inherit'][l,g]['kind']}): {R['inherit'][l,g]['message_out'][:230]}")
