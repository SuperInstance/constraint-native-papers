#!/usr/bin/env python3
"""E3 analysis on Thor: MiniLM embeddings, pairwise distances, claim clustering."""
import json, os, re, itertools
import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

OUT = os.path.expanduser("~/e3")
MDIR = f"{OUT}/minilm"
tok = AutoTokenizer.from_pretrained(MDIR)
mdl = AutoModel.from_pretrained(MDIR)
mdl.eval()

def embed(texts, bs=16):
    vecs = []
    for i in range(0, len(texts), bs):
        batch = texts[i:i+bs]
        enc = tok(batch, padding=True, truncation=True, max_length=512, return_tensors="pt")
        with torch.no_grad():
            out = mdl(**enc).last_hidden_state
        mask = enc["attention_mask"].unsqueeze(-1).float()
        v = (out * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
        vecs.append(torch.nn.functional.normalize(v, p=2, dim=1).numpy())
    return np.vstack(vecs)

texts = [open(f"{OUT}/runs/run-{i:02d}-seed-{i}.txt").read() for i in range(1, 25)]
E = embed(texts)
np.save(f"{OUT}/run_embeddings.npy", E)
S = E @ E.T
pairs = [(i, j, float(S[i, j])) for i, j in itertools.combinations(range(24), 2)]
sims = np.array([p[2] for p in pairs])

def surf_dist(a, b):
    A = set(re.findall(r"[a-z0-9']+", a.lower())); B = set(re.findall(r"[a-z0-9']+", b.lower()))
    return 1 - len(A & B) / max(1, len(A | B))
surf = np.array([surf_dist(texts[i], texts[j]) for i, j in itertools.combinations(range(24), 2)])

claims = json.load(open(f"{OUT}/claims.json"))
flat, owner = [], []
for run, cs in claims.items():
    for c in cs:
        flat.append(c); owner.append(int(run))
CE = embed(flat)
np.save(f"{OUT}/claim_embeddings.npy", CE)

# greedy clustering: order by frequency potential — assign to first cluster rep with cos>=0.68, else new rep
clusters = []  # {rep_idx, members:[idx]}
for idx in range(len(flat)):
    placed = False
    for cl in clusters:
        if float(CE[idx] @ CE[cl["rep"]]) >= 0.68:
            cl["members"].append(idx); placed = True; break
    if not placed:
        clusters.append({"rep": idx, "members": [idx]})
cl_out = []
for cl in clusters:
    runs_covered = sorted(set(owner[m] for m in cl["members"]))
    cl_out.append({"representative": flat[cl["rep"]], "n_claims": len(cl["members"]),
                   "n_runs": len(runs_covered), "runs": runs_covered,
                   "examples": [flat[m] for m in cl["members"][:4]]})
cl_out.sort(key=lambda d: -d["n_runs"])

res = {
    "embedder": "sentence-transformers/all-MiniLM-L6-v2 (mean-pooled, local on Thor)",
    "semantic_cosine": {"mean": float(sims.mean()), "min": float(sims.min()),
                        "max": float(sims.max()), "std": float(sims.std()),
                        "mean_distance": float(1 - sims.mean())},
    "surface_jaccard_distance": {"mean": float(surf.mean()), "min": float(surf.min()),
                                 "max": float(surf.max()), "std": float(surf.std())},
    "n_pairs": len(pairs),
    "claim_clusters": cl_out,
}
json.dump(res, open(f"{OUT}/analysis.json", "w"), indent=1)
print(json.dumps({k: res[k] for k in ["semantic_cosine", "surface_jaccard_distance"]}, indent=1))
print("clusters >=15 runs:")
for c in cl_out:
    if c["n_runs"] >= 15:
        print(c["n_runs"], "|", c["representative"])
print("ANALYSIS DONE")
