#!/usr/bin/env python3
"""E1 chirp runner — runs ON Thor against the local jev-rack judge.
Stdlib only. Pass 1 = battery in listed order ('up' pass), Pass 2 = reversed
order ('down' pass). Sentinel items repeated 5x interleaved for noise floor.
Writes raw_results.json next to this script. Seeded: no randomness except a
fixed-seed shuffle of sentinel insertion points (seed 20261227)."""
import json, random, time, urllib.request, os

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "http://127.0.0.1:8077/judge"

def judge(text, question="root"):
    body = json.dumps({"text": text, "question": question}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())

def main():
    bat = json.load(open(os.path.join(HERE, "battery.json")))
    items = bat["items"]
    sentinels = [items[i] for i in (0, 8, 13, 20, 26)]  # L1 S3 B2 W3 D3
    rng = random.Random(20261227)
    out = {"battery": bat["battery"], "question": bat["question"], "passes": {}, "sentinels": []}

    def run_pass(order, name):
        recs = []
        for it in order:
            t0 = time.time()
            r = judge(it["text"], bat["question"])
            recs.append({"id": it["id"], "raw": r, "ms": round((time.time() - t0) * 1000, 1)})
        out["passes"][name] = recs

    run_pass(items, "up")
    # sentinel repeats interleaved between passes
    for rep in range(5):
        for s in sentinels:
            r = judge(s["text"], bat["question"])
            out["sentinels"].append({"id": s["id"], "rep": rep, "raw": r})
    run_pass(list(reversed(items)), "down")
    json.dump(out, open(os.path.join(HERE, "raw_results.json"), "w"), indent=1)
    print("DONE", len(out["passes"]["up"]), len(out["passes"]["down"]), len(out["sentinels"]))

if __name__ == "__main__":
    main()
