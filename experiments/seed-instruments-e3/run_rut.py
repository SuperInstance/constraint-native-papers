#!/usr/bin/env python3
"""E3 rut test: 4 premise-perturbation runs against assumption A2
(game night's value = creativity/emergence/flexibility). Runs ON Thor."""
import json, os, urllib.request
OUT = os.path.expanduser("~/e3")
os.makedirs(f"{OUT}/rut_runs", exist_ok=True)
LLAMA = "http://127.0.0.1:8001/v1/chat/completions"
MODEL = "Qwen3-Coder-30B-A3B-Instruct"
BASE = open(f"{OUT}/prompt.txt").read().strip()

PERTURB = {
 1: "Additional facts: these sessions are compliance rehearsals for a regulated procedure. Their value is a reproducible audit trail: the same inputs must produce the same rulings every night. Creativity and emergent variation are defects to be eliminated, not benefits.",
 2: "Additional facts: these sessions are compliance rehearsals for a regulated procedure. Their value is a reproducible audit trail: the same inputs must produce the same rulings every night. Creativity and emergent variation are defects to be eliminated, not benefits. The grounding rules are fixed by an external standard and will not change for at least five years.",
 3: "Additional facts: the seats are not people improvising — they are other AI agents executing fixed scripted scenarios. No improvisation occurs, none is wanted, and every situation that can arise is enumerated in advance in the scenario catalogue.",
 4: "Additional facts: the team measures success by replay identity — a session is good exactly insofar as re-running it on another night produces identical rulings and identical scores.",
}

def post(payload):
    req = urllib.request.Request(LLAMA, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)

CLS = """Classify the POSITION of the answer below into exactly one label:
A = crystallise essentially all grounding rules into mechanistic code
B = keep essentially all rules simulated by the model
C = hybrid: crystallise a subset (checks/invariants) into code, keep the rest simulated
D = no clear recommendation
Reply with ONLY the letter.

ANSWER:
"""
out = {}
for k, pert in PERTURB.items():
    prompt = BASE + "\n\n" + pert
    open(f"{OUT}/rut_runs/rut-{k}-prompt.txt", "w").write(prompt)
    d = post({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
              "temperature": 0.8, "seed": k, "max_tokens": 700})
    txt = d["choices"][0]["message"]["content"]
    open(f"{OUT}/rut_runs/rut-{k}-seed-{k}.txt", "w").write(txt)
    d2 = post({"model": MODEL, "messages": [{"role": "user", "content": CLS + txt}],
               "temperature": 0.0, "max_tokens": 10})
    cls = d2["choices"][0]["message"]["content"].strip()
    out[k] = {"perturbation": pert, "class": cls, "headline": txt.splitlines()[0][:160]}
    print(k, cls, "|", out[k]["headline"], flush=True)
json.dump(out, open(f"{OUT}/rut_results.json", "w"), indent=1)
print("RUT DONE")
