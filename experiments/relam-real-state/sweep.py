#!/usr/bin/env python3
"""RELAM ON REAL STATE — sweep replay over cached real generations.

Mechanism: a ledger governor in front of the LLM. Finite class budget C.
Each admitted job consumes gamma (its real completion-token count) into the
history H; ledger law gamma + H <= C at all times for admitted work.
Admission rule (the deadband threshold theta): admit iff (H + gamma)/C <= theta.
Refused jobs consume nothing. Theta steps from permissive to strict
(up-sweep), back through the same values on the SAME ledger (down-sweep),
then a RESET arm wipes H and re-runs the down-sweep values fresh.

The replay is deterministic given the cache: the only state carried between
steps is H. The model is not called during sweeps, so model sampling noise
cannot confound the comparison; the cache itself was generated at
temperature 0 from the live llama-server on Thor :8001.
"""
import json, random, statistics, sys, os

C = 6000
THETAS = [0.90, 0.82, 0.74, 0.66, 0.58, 0.50, 0.42, 0.34]  # permissive -> strict
BLOCK = 20

def load(path):
    recs = [json.loads(l) for l in open(path)]
    blocks = {}
    for r in recs:
        blocks.setdefault(r["block"], []).append(r)
    for b in blocks.values():
        b.sort(key=lambda r: r["pos"])
    return blocks

def run_block(jobs, theta, H):
    """Run one block at theta starting from history H. Returns (metrics, H)."""
    admitted = refused = 0
    admitted_tokens = 0
    admitted_lengths = []
    for job in jobs:
        g = job["gamma"]
        if (H + g) / C <= theta:
            H += g
            admitted += 1
            admitted_tokens += g
            admitted_lengths.append(g)
        else:
            refused += 1
    m = {
        "theta": theta,
        "jobs": len(jobs),
        "admitted": admitted,
        "refused": refused,
        "refusal_rate": refused / len(jobs) if jobs else 0.0,
        "admitted_tokens": admitted_tokens,
        "H_end": H,
        "H_frac_end": H / C,
        "mean_admitted_len": (statistics.mean(admitted_lengths) if admitted_lengths else None),
    }
    return m, H

def run_sweep(blocks, theta_order, block_for_theta, H0=0):
    """theta_order: list of theta values in run order.
    block_for_theta: theta -> block index (matched jobs per theta)."""
    H = H0
    rows = []
    for th in theta_order:
        m, H = run_block(blocks[block_for_theta[th]], th, H)
        m["H_start_next"] = H
        rows.append(m)
    return rows

def bootstrap_gap(blocks, block_for_theta, up_rows, down_rows, n=2000, seed=99):
    """Noise estimate for the refusal-rate gap at each matched theta.
    Resample each theta's block jobs with replacement; recompute both arms'
    refusal rates holding each arm's starting H for that theta fixed
    (starting H is recovered by replaying the recorded admitted tokens).
    Returns {theta: sd_of_difference}."""
    rng = random.Random(seed)
    # Recover H at the START of each step for each arm by cumulative sums.
    def starts(rows):
        out, H = {}, 0
        for r in rows:
            out[r["theta"]] = H
            H = r["H_end"]
        return out
    up_start, down_start = starts(up_rows), starts(down_rows)
    sds = {}
    for th in THETAS:
        jobs = blocks[block_for_theta[th]]
        diffs = []
        for _ in range(n):
            sample = [jobs[rng.randrange(len(jobs))] for _ in range(len(jobs))]
            mu, _ = run_block(sample, th, up_start[th])
            md, _ = run_block(sample, th, down_start[th])
            diffs.append(mu["refusal_rate"] - md["refusal_rate"])
        sds[th] = statistics.pstdev(diffs)
    return sds

def main():
    cache = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/relam-exp/cache.jsonl")
    blocks = load(cache)
    assert sorted(blocks) == list(range(8)), f"need 8 blocks, got {sorted(blocks)}"
    block_for_theta = {th: i for i, th in enumerate(THETAS)}

    up = run_sweep(blocks, THETAS, block_for_theta)                    # permissive -> strict
    down = run_sweep(blocks, list(reversed(THETAS)), block_for_theta,
                     H0=up[-1]["H_end"])                               # same ledger, no reset
    reset = run_sweep(blocks, list(reversed(THETAS)), block_for_theta, H0=0)  # wiped ledger
    up_repeat = run_sweep(blocks, THETAS, block_for_theta)             # determinism control

    sds = bootstrap_gap(blocks, block_for_theta, up, down)
    up_by = {r["theta"]: r for r in up}
    down_by = {r["theta"]: r for r in down}
    reset_by = {r["theta"]: r for r in reset}

    rows = []
    max_gap, max_sigma = 0.0, 0.0
    for th in THETAS:
        gap = abs(up_by[th]["refusal_rate"] - down_by[th]["refusal_rate"])
        max_gap = max(max_gap, gap)
        max_sigma = max(max_sigma, sds[th])
        rows.append({
            "theta": th,
            "refusal_up": up_by[th]["refusal_rate"],
            "refusal_down_warm": down_by[th]["refusal_rate"],
            "refusal_down_reset": reset_by[th]["refusal_rate"],
            "gap_up_down_pp": round(100 * gap, 2),
            "bootstrap_sd_pp": round(100 * sds[th], 2),
            "gap_over_2sigma": (gap > 2 * sds[th]) if sds[th] > 0 else (gap > 0),
            "reset_vs_warm_pp": round(100 * abs(reset_by[th]["refusal_rate"] - down_by[th]["refusal_rate"]), 2),
            "reset_vs_up_pp": round(100 * abs(reset_by[th]["refusal_rate"] - up_by[th]["refusal_rate"]), 2),
            "H_end_up": up_by[th]["H_end"],
            "H_end_down_warm": down_by[th]["H_end"],
            "H_end_reset": reset_by[th]["H_end"],
            "mean_admitted_len_up": up_by[th]["mean_admitted_len"],
            "mean_admitted_len_down": down_by[th]["mean_admitted_len"],
            "mean_admitted_len_reset": reset_by[th]["mean_admitted_len"],
        })

    kill_threshold_pp = max(2 * 100 * max_sigma, 1.0)
    verdict = ("HYSTERESIS CONFIRMED on this real system"
               if 100 * max_gap >= kill_threshold_pp
               else "HYSTERESIS FAILS on this real system (gap within noise)")
    result = {
        "C": C, "thetas": THETAS, "block_jobs": BLOCK,
        "total_cached_jobs": sum(len(v) for v in blocks.values()),
        "gamma_stats": {
            "min": min(r["gamma"] for v in blocks.values() for r in v),
            "max": max(r["gamma"] for v in blocks.values() for r in v),
            "mean": statistics.mean(r["gamma"] for v in blocks.values() for r in v),
        },
        "determinism_control_up_repeat_identical": (up == up_repeat),
        "max_gap_pp": round(100 * max_gap, 2),
        "max_bootstrap_sd_pp": round(100 * max_sigma, 2),
        "kill_threshold_pp": round(kill_threshold_pp, 2),
        "verdict": verdict,
        "per_theta": rows,
        "up": up, "down_warm": down, "down_reset": reset,
    }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")
    with open(out, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps({k: result[k] for k in
                      ("verdict", "max_gap_pp", "max_bootstrap_sd_pp", "kill_threshold_pp",
                       "determinism_control_up_repeat_identical", "gamma_stats")}, indent=2))
    for r in rows:
        print(r)

if __name__ == "__main__":
    main()
