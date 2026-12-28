#!/usr/bin/env python3
"""Q4 — mesh relam, deadband form.

Each node samples its OWN cpu utilisation (%) once per second. A shared
delta schedule is swept up then down (time-boxed steps keep the fleet in
step without any communication; the coupling is the shared schedule and
the shared house environment). Per second: if |cpu - last_synced| >= delta
a sync fires (last_synced := cpu); elif |cpu - last_synced| >= 1 a
suppression (refusal) is counted. Two arms:
  cont  - last_synced carried across the whole sweep (relam arm)
  wiped - last_synced reset to the current value at every delta change
Output JSON: per-step {delta, leg, syncs, refusals, seconds} for both arms.
"""
import json, sys, time

STEPS_S = 20
SCHEDULE = [(2, 'up'), (5, 'up'), (10, 'up'), (20, 'up'), (40, 'up'),
            (40, 'down'), (20, 'down'), (10, 'down'), (5, 'down'), (2, 'down')]

def read_cpu():
    with open('/proc/stat') as f:
        parts = f.readline().split()
    vals = [int(x) for x in parts[1:]]
    idle = vals[3] + vals[4]
    total = sum(vals)
    return total, idle

def run_arm(arm, t_start):
    total0, idle0 = read_cpu()
    last_synced = None
    out = []
    step_idx = 0
    for delta, leg in SCHEDULE:
        # align to the step's wall-clock window
        step_start = t_start + step_idx * STEPS_S
        while time.time() < step_start:
            time.sleep(0.05)
        if arm == 'wiped':
            last_synced = None
        syncs = refusals = seconds = 0
        prev_total, prev_idle = read_cpu()
        if last_synced is None:
            # first observation of the step initialises the synced value
            time.sleep(1.0)
            t1, i1 = read_cpu()
            last_synced = 100.0 * (1 - (i1 - prev_idle) / max(1, (t1 - prev_total)))
            prev_total, prev_idle = t1, i1
        step_end = step_start + STEPS_S
        while time.time() < step_end:
            time.sleep(1.0)
            t1, i1 = read_cpu()
            cpu = 100.0 * (1 - (i1 - prev_idle) / max(1, (t1 - prev_total)))
            prev_total, prev_idle = t1, i1
            seconds += 1
            move = abs(cpu - last_synced)
            if move >= delta:
                syncs += 1
                last_synced = cpu
            elif move >= 1.0:
                refusals += 1
        out.append({'delta': delta, 'leg': leg, 'syncs': syncs,
                    'refusals': refusals, 'seconds': seconds})
        step_idx += 1
    return out

if __name__ == '__main__':
    node = sys.argv[1]
    outpath = sys.argv[2]
    # start on the next 10-second boundary + 2 s
    t0 = time.time()
    t_start = (int(t0) // 10 + 1) * 10 + 2
    res = {'node': node, 'arms': {}}
    t = t_start
    for arm in ('cont', 'wiped'):
        res['arms'][arm] = run_arm(arm, t)
        t += len(SCHEDULE) * STEPS_S + 5
    json.dump(res, open(outpath, 'w'), indent=1)
    print('q4 node', node, 'done')
