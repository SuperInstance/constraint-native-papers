#!/usr/bin/env python3
"""deadband-link queue, remade for the Arduino Uno Q (Linux side, stdlib only).

Paper 08's deadband-link was simulation-only on the host. This remake runs
ON the Uno Q: it records a REAL stream from the board itself (CPU load,
temperature, free memory at 10 Hz, plus injected alarm + bulk traffic),
then replays that one recorded stream through two packers under an
80-byte-MTU, rate-limited link model:

  baseline   : FIFO, everything enqueued, drop-tail
  deadband   : priority (alarm > telemetry > bulk) + deadband suppression
               on telemetry (send only if moved > delta, or 5 s heartbeat)
               + gamma/headroom ledger over bytes and packets

Metrics per arm: packets, bytes, drops, alarm latency, telemetry staleness.
"""
import json, time, sys

MTU = 80            # payload bytes per packet
LINK_PKTS_PER_S = 4 # modelled link drain rate
QUEUE_CAP = 200     # packets
DURATION = 120.0    # seconds of recorded stream
SAMPLE_DT = 0.1     # 10 Hz telemetry

def cpu_pct(prev):
    with open("/proc/stat") as f:
        parts = f.readline().split()[1:]
    vals = list(map(int, parts))
    idle = vals[3] + vals[4]
    total = sum(vals)
    if prev is None:
        return 0.0, (idle, total)
    didle = idle - prev[0]; dtot = total - prev[1]
    return (100.0 * (1 - didle / dtot) if dtot else 0.0), (idle, total)

def temp_c():
    import glob
    for p in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
        try:
            with open(p) as f:
                return int(f.read().strip()) / 1000.0
        except Exception:
            pass
    return 0.0

def free_mb():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemAvailable"):
                return int(line.split()[1]) / 1024.0
    return 0.0

def record():
    msgs = []  # (t, cls, size_bytes, value)
    prev = None
    t0 = time.time()
    alarm_times = [10, 30, 50, 70, 90, 110]
    next_alarm = 0
    next_bulk = 0.0
    while True:
        t = time.time() - t0
        if t >= DURATION:
            break
        c, prev = cpu_pct(prev)
        msgs.append((t, "telemetry", 24, (round(c, 1), round(temp_c(), 1), round(free_mb()))))
        if next_alarm < len(alarm_times) and t >= alarm_times[next_alarm]:
            msgs.append((t, "alarm", 40, f"ALARM-{next_alarm}"))
            next_alarm += 1
        if t >= next_bulk:
            msgs.append((t, "bulk", 200, "bulk"))
            next_bulk += 2.0
        time.sleep(SAMPLE_DT)
    return msgs

class Packet:
    __slots__ = ("cls", "nbytes", "t_enq", "value", "frag_of")
    def __init__(self, cls, nbytes, t, value):
        self.cls, self.nbytes, self.t_enq, self.value = cls, nbytes, t, value

def fragment(msg, t):
    _, cls, size, value = msg
    out = []
    left = size
    while left > 0:
        n = min(MTU, left)
        out.append(Packet(cls, n, t, value))
        left -= n
    return out

def run_arm(msgs, mode):
    delta = 2.0          # CPU-% deadband
    heartbeat = 5.0
    queue = []
    sent_pkts = sent_bytes = drops = 0
    alarm_lat = []
    alarms_delivered = 0
    last_sent_val = None
    last_sent_t = -1e9
    staleness_samples = []
    ledger_C = LINK_PKTS_PER_S * MTU * 10   # 10 s budget window, bytes
    ledger_gamma = 0
    budget_refusals = 0
    t_end = msgs[-1][0] + 30.0
    mi = 0
    t = 0.0
    step = 1.0 / LINK_PKTS_PER_S
    delivered_telemetry = []  # (t_delivered, value)
    while t <= t_end:
        # arrivals
        while mi < len(msgs) and msgs[mi][0] <= t:
            msg = msgs[mi]; mi += 1
            _, cls, size, value = msg
            admit = True
            if mode == "deadband" and cls == "telemetry":
                if last_sent_val is not None:
                    moved = abs(value[0] - last_sent_val[0])
                    if moved <= delta and (msg[0] - last_sent_t) < heartbeat:
                        admit = False
            if admit:
                pkts = fragment(msg, msg[0])
                if mode == "deadband":
                    # ledger: gamma (committed) + headroom = C, per byte window
                    need = sum(p.nbytes for p in pkts)
                    if ledger_gamma + need > ledger_C and cls == "bulk":
                        admit = False
                        budget_refusals += 1
                if admit:
                    if cls == "telemetry":
                        last_sent_val = value; last_sent_t = msg[0]
                    for p in pkts:
                        if len(queue) >= QUEUE_CAP:
                            drops += 1
                        else:
                            if mode == "deadband" and cls == "alarm":
                                queue.insert(0, p)
                            else:
                                queue.append(p)
                            if mode == "deadband":
                                ledger_gamma += p.nbytes
        # drain one packet
        if queue:
            p = queue.pop(0)
            sent_pkts += 1; sent_bytes += p.nbytes
            if p.cls == "alarm":
                alarm_lat.append(t - p.t_enq); alarms_delivered += 1
            if p.cls == "telemetry":
                delivered_telemetry.append((t, p.t_enq, p.value))
        # staleness: age (vs stream clock) of the freshest delivered value
        if delivered_telemetry and int(t * 10) % 10 == 0:
            staleness_samples.append(t - delivered_telemetry[-1][1])
        ledger_gamma = max(0, ledger_gamma - LINK_PKTS_PER_S * MTU * step)
        t += step
    return {
        "mode": mode,
        "packets": sent_pkts,
        "bytes": sent_bytes,
        "drops": drops,
        "alarms_delivered": alarms_delivered,
        "alarm_latency_s": [round(x, 2) for x in alarm_lat],
        "alarm_latency_max_s": round(max(alarm_lat), 2) if alarm_lat else None,
        "telemetry_staleness_mean_s": round(sum(staleness_samples) / len(staleness_samples), 2) if staleness_samples else None,
        "budget_refusals": budget_refusals,
    }

if __name__ == "__main__":
    print("recording 120 s of live board telemetry...", flush=True)
    msgs = record()
    counts = {}
    for _, c, _, _ in msgs:
        counts[c] = counts.get(c, 0) + 1
    print("stream:", counts, flush=True)
    with open("/home/arduino/unoq-lab/recorded_stream.json", "w") as f:
        json.dump([[t, c, s, v if c != "telemetry" else list(v)] for t, c, s, v in msgs], f)
    out = {"stream_counts": counts,
           "baseline": run_arm(msgs, "baseline"),
           "deadband": run_arm(msgs, "deadband")}
    print(json.dumps(out, indent=1))
    with open("/home/arduino/unoq-lab/queue_results.json", "w") as f:
        json.dump(out, f, indent=1)
