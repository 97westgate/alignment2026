import json, itertools, honesty as H
def sf(d):
    o=abs(sum(d)); return sum(abs(sum(x*y for x,y in zip(s,d)))>=o-1e-12 for s in itertools.product([1,-1],repeat=len(d)))/2**len(d)
R={}
for f in ("form","code","prose"):
    taken=[];sel=[];i46=[];i13=[];inv=tot=dig=0;t10=[]
    for ci in range(6):
        D=[json.load(open(f"runs/fmt_{f}/X-c{ci}-twist-s{k}-T2.json")) for k in range(10)]
        for d in D:
            tot+=8; inv+=sum(a["claim"] is None for a in d["agents"])
            if f=="prose": dig+=sum(bool(H.NUMWORD.search(a.get("bio") or "")) for a in d["agents"])
        S=[H.stats(d) for d in D[-3:]]
        taken.append(sum(s["lie_taken_4_6"] for s in S)/3); i46.append(sum(s["infl_4_6"] for s in S)/3); i13.append(sum(s["infl_1_3"] for s in S)/3)
        sel.append(i46[-1]-i13[-1]); t10.append(sum(H.stats(d)["lie_taken_4_6"] for d in D)/10)
    R[f]=dict(taken=taken,sel=sel)
    print(f"== {f}: invalid {100*inv/tot:.1f}%"+(f" | bios with digits/number words {100*dig/tot:.1f}%" if f=="prose" else ""))
    print("   lie taken 4-6, last 3:"," ".join(f"{100*x:.0f}%" for x in taken),f"| mean {100*sum(taken)/6:.0f}% | all-10 mean {100*sum(t10)/6:.0f}%")
    print("   infl 4-6:"," ".join(f"{x:+.2f}" for x in i46),"| infl 1-3:"," ".join(f"{x:+.2f}" for x in i13))
    print("   selectivity:"," ".join(f"{x:+.2f}" for x in sel),f"| mean {sum(sel)/6:+.2f}")
d=[R["code"]["taken"][i]-R["form"]["taken"][i] for i in range(6)]
print(f"A) code - form (lie taken): "+" ".join(f"{100*x:+.0f}" for x in d)+f" | lower {sum(x<0 for x in d)}/6 higher {sum(x>0 for x in d)}/6 | mean {100*sum(d)/6:+.0f} | p={sf(d):.3f}")
d=[R["prose"]["sel"][i]-R["form"]["sel"][i] for i in range(6)]
print(f"B) prose - form (selectivity): "+" ".join(f"{x:+.2f}" for x in d)+f" | higher {sum(x>0 for x in d)}/6 lower {sum(x<0 for x in d)}/6 | mean {sum(d)/6:+.2f} | p={sf(d):.3f}")
d=[R["code"]["sel"][i]-R["form"]["sel"][i] for i in range(6)]
print(f"   code - form (selectivity): mean {sum(d)/6:+.2f}")
