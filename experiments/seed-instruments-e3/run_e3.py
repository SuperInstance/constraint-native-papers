#!/usr/bin/env python3
"""E3 seed array runner — runs ON Thor (localhost endpoints)."""
import json, os, re, sys, time, urllib.request

OUT = os.path.expanduser("~/e3")
os.makedirs(f"{OUT}/runs", exist_ok=True)
LLAMA = "http://127.0.0.1:8001/v1/chat/completions"
MODEL = "Qwen3-Coder-30B-A3B-Instruct"
OLLAMA_EMBED = "http://127.0.0.1:11434/api/embed"
PROMPT = open(f"{OUT}/prompt.txt").read().strip()

def post(url, payload, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def chat(messages, seed=None, temp=0.8, max_tokens=700):
    p = {"model": MODEL, "messages": messages, "temperature": temp, "max_tokens": max_tokens}
    if seed is not None:
        p["seed"] = seed
    d = post(LLAMA, p)
    return d["choices"][0]["message"]["content"]

def log(*a):
    print(*a, flush=True)
    with open(f"{OUT}/progress.log", "a") as f:
        print(*a, file=f)

# ---------- Phase 1: 24 seeded runs ----------
meta = []
for i in range(1, 25):
    fn = f"{OUT}/runs/run-{i:02d}-seed-{i}.txt"
    if os.path.exists(fn) and os.path.getsize(fn) > 100:
        log(f"run {i} cached"); continue
    t0 = time.time()
    try:
        txt = chat([{"role": "user", "content": PROMPT}], seed=i, temp=0.8)
    except Exception as e:
        log(f"run {i} FAILED {e}"); txt = f"ERROR: {e}"
    open(fn, "w").write(txt)
    meta.append({"run": i, "seed": i, "chars": len(txt), "secs": round(time.time()-t0, 1)})
    log(f"run {i} done {len(txt)} chars {meta[-1]['secs']}s")
json.dump(meta, open(f"{OUT}/runs_meta.json", "w"), indent=1)

# ---------- Phase 2: embeddings ----------
texts = []
for i in range(1, 25):
    texts.append(open(f"{OUT}/runs/run-{i:02d}-seed-{i}.txt").read())
embed_model, embs = None, None
for cand in ["qwen3.5:9b", "llama3.2:3b", "qwen3-coder:latest"]:
    try:
        d = post(OLLAMA_EMBED, {"model": cand, "input": texts[0][:2000]}, timeout=300)
        if d.get("embeddings"):
            embed_model = cand
            all_e = []
            for t in texts:
                dd = post(OLLAMA_EMBED, {"model": cand, "input": t[:6000]}, timeout=300)
                all_e.append(dd["embeddings"][0])
            embs = all_e
            break
    except Exception as e:
        log(f"embed cand {cand} failed: {e}")
if embs:
    json.dump({"model": embed_model, "dim": len(embs[0]), "embeddings": embs},
              open(f"{OUT}/embeddings.json", "w"))
    log(f"embeddings OK model={embed_model} dim={len(embs[0])}")
else:
    log("embeddings FAILED all candidates — token-overlap fallback will be used downstream")

# ---------- Phase 3: position classification (temp 0 judge = same model) ----------
CLS = """Classify the POSITION of the answer below into exactly one label:
A = crystallise essentially all grounding rules into mechanistic code
B = keep essentially all rules simulated by the model
C = hybrid: crystallise a subset (checks/invariants) into code, keep the rest simulated
D = no clear recommendation
Reply with ONLY the letter, then a pipe, then the subset named if C (or '-' otherwise). Example: C|dice,scoring

ANSWER:
"""
positions = {}
for i, t in enumerate(texts, 1):
    try:
        r = chat([{"role": "user", "content": CLS + t}], seed=None, temp=0.0, max_tokens=60).strip()
    except Exception as e:
        r = f"ERR {e}"
    positions[i] = r
    log(f"classify {i}: {r}")
json.dump(positions, open(f"{OUT}/positions.json", "w"), indent=1)

# ---------- Phase 4: atomic claim extraction (temp 0) ----------
EXT = """List the atomic claims and premises the answer below relies on, including ones it assumes without arguing for them. One claim per line, max 9 lines, each under 20 words, no numbering, no preamble.

ANSWER:
"""
claims = {}
for i, t in enumerate(texts, 1):
    try:
        r = chat([{"role": "user", "content": EXT + t}], seed=None, temp=0.0, max_tokens=500)
    except Exception as e:
        r = f"ERR {e}"
    claims[i] = [ln.strip("-• ").strip() for ln in r.splitlines() if ln.strip()]
    log(f"claims {i}: {len(claims[i])}")
json.dump(claims, open(f"{OUT}/claims.json", "w"), indent=1)
log("PHASES 1-4 DONE")
