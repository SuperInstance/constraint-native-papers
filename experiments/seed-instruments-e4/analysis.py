#!/usr/bin/env python3
"""Secondary breakdown of results.json: per-feature-kind Jaccard + churn at 50%.
Recomputes cores from the snapshot/final vectors stored in results.json,
using the pre-registered core definition."""
import json, sys
from collections import defaultdict

def core(x):
    s = set()
    for i, v in enumerate(x):
        if v <= 0.03: s.add(f"floor:{i}")
        if v >= 0.10: s.add(f"support:{i}")
    for i in sorted(range(len(x)), key=lambda i: (-x[i], i))[:3]:
        s.add(f"top:{i}")
    return s

d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "results.json"))
agg = defaultdict(list); fp = []; fn = []
for row in d["per_seed"]:
    fc = core(row["final"])
    for k, snap in enumerate(row["snapshots"]):
        sc = core(snap["x"])
        for kind in ("floor", "support", "top"):
            a = {f for f in sc if f.startswith(kind)}; b = {f for f in fc if f.startswith(kind)}
            agg[(k, kind)].append(len(a & b) / len(a | b) if a | b else 1.0)
        if k == 1:
            fp.append(len(sc - fc)); fn.append(len(fc - sc))
for k, label in enumerate(["25%", "50%", "75%"]):
    print(label, {kind: round(sum(v) / len(v), 3) for (kk, kind), v in sorted(agg.items()) if kk == k})
print(f"50%: mean snapshot-only features {sum(fp)/len(fp):.2f}, mean final-only features {sum(fn)/len(fn):.2f}")
