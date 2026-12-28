#!/usr/bin/env python3
"""Q3 — e-process fleet monitor, one node's share.

Each node computes its own alarm vector for R replicates x 10^4 null steps.
Observation model per step: x = sqrt(rho)*z_shared + sqrt(1-rho)*z_node,
z ~ N(0,1). z_shared comes from a seed every node shares (the correlated
component: one environment, one noise field); z_node from a node-specific
seed. E-process: logE += mu*x - mu^2/2 with mu=0.5; alarm when E >= 20
(alpha=0.05). Output: JSON {node, rho: [alarm 0/1 per replicate]}.
"""
import argparse, json, math, random

MU = 0.5
LOG_THRESH = math.log(20.0)
STEPS = 10000
R = 200

def alarms_for(node_idx, rho):
    out = []
    sr = math.sqrt(rho)
    nr = math.sqrt(1.0 - rho)
    for rep in range(R):
        shared = random.Random(777000 + rep)
        own = random.Random(555000 + rep * 16 + node_idx)
        logE = 0.0
        alarm = 0
        for _ in range(STEPS):
            x = sr * shared.gauss(0.0, 1.0) + nr * own.gauss(0.0, 1.0)
            logE += MU * x - MU * MU / 2.0
            if logE >= LOG_THRESH:
                alarm = 1
                break
        out.append(alarm)
    return out

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--node', type=int, required=True)  # 0..3
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    res = {}
    for rho in (0.0, 0.5, 1.0):
        res[str(rho)] = alarms_for(a.node, rho)
    json.dump({'node': a.node, 'alarms': res}, open(a.out, 'w'))
    print('node', a.node, 'done', {k: sum(v) for k, v in res.items()})
