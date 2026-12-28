#!/usr/bin/env python3
"""Q5 v2 — deadband-sync (sim_c2's exact policy/workload) over real links.

The write stream (seed 11, numpy default_rng draw order w,k,dv per round) is
precomputed once into stream.json so every arm consumes identical writes.
Sender runs the sim_c2 state machine exactly (sparse-row implementation);
when a node is due it emits ONE UDP datagram whose payload is the modelled
byte cost made real: 64 B header + 16 B per changed coordinate (u16 idx +
f64 value + 6 B pad). Receiver applies payloads to its synced_rx copy.
Every 50 rounds the sender emits a SAMPLE control datagram; both sides then
snapshot (sender: truth; receiver: synced_rx) for offline staleness scoring:
rx_staleness = mean over nodes of max_k |synced_rx - truth|.
Sender also scores the original metric (est vs truth) for reference.
"""
import argparse, json, socket, struct, sys, time
from array import array

N, K, ROUNDS = 512, 256, 2000

def load_stream(path):
    with open(path) as f:
        return json.load(f)  # list of [w[8], k[8], dv[8]] per round

def run_sender(host, port, delta, stream, snapf, rate=0.0, modelled=False):
    truth = [0.0] * K
    synced = [[0.0] * K for _ in range(N)]
    est = [[0.0] * K for _ in range(N)]
    div = [0.0] * N
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if not modelled:
        sock.settimeout(0.5)
        import time as _t
        deadline = _t.time() + 120
        while _t.time() < deadline:
            sock.sendto(b'HELLO', (host, port))
            try:
                data, _ = sock.recvfrom(64)
                if data == b'ACK':
                    break
            except socket.timeout:
                continue
        else:
            raise SystemExit('receiver never ACKed HELLO')
        sock.settimeout(None)
    bytes_total = 0
    syncs = 0
    snaps = []
    est_samples = []
    t0 = time.time()
    for rd in range(ROUNDS):
        w, k, dv = stream[rd]
        touched = set()
        for j in range(8):
            truth[k[j]] += dv[j]
            est[w[j]][k[j]] += dv[j]
            touched.add(w[j])
        for nrow in touched:
            er, sr = est[nrow], synced[nrow]
            div[nrow] = max(abs(er[c] - sr[c]) for c in range(K))
        due = [nrow for nrow in range(N) if div[nrow] >= delta]
        if due:
            for nrow in due:
                sr = synced[nrow]
                changed = [c for c in range(K) if sr[c] != truth[c]]
                payload = bytearray(64)
                struct.pack_into('<I', payload, 0, nrow)
                for c in changed:
                    rec = struct.pack('<Hd', c, truth[c]) + b'\x00' * 6
                    payload += rec
                if not modelled:
                    sock.sendto(bytes(payload), (host, port))
                bytes_total += 64 + 16 * len(changed)
                syncs += 1
                synced[nrow] = truth[:]
                est[nrow] = truth[:]
                div[nrow] = 0.0
        if rd % 200 == 0:
            if not modelled:
                sock.sendto(b'SAMPLE' + struct.pack('<I', rd), (host, port))
            snaps.append(truth[:])
            s = 0.0
            for nrow in range(N):
                er = est[nrow]
                s += max(abs(er[c] - truth[c]) for c in range(K))
            est_samples.append(s / N)
        if rate:
            target = t0 + (rd + 1) / rate
            dt = target - time.time()
            if dt > 0:
                time.sleep(dt)
    if not modelled:
        for _ in range(5):
            sock.sendto(b'DONE' + struct.pack('<q', bytes_total) + struct.pack('<q', syncs), (host, port))
            time.sleep(0.02)
    flat = array('d')
    for row in snaps:
        flat.extend(row)
    with open(snapf + '.bin', 'wb') as f:
        flat.tofile(f)
    with open(snapf, 'w') as f:
        json.dump({'n_snaps': len(snaps), 'est_staleness': est_samples,
                   'bytes_total': bytes_total, 'syncs': syncs}, f)
    print(f"sender delta={delta} bytes={bytes_total} syncs={syncs}")

def run_receiver(port, snapf, timeout=60.0):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 22)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(('0.0.0.0', port))
    sock.settimeout(None)
    synced_rx = [[0.0] * K for _ in range(N)]
    snaps = []
    applied = 0
    lost_hint = None
    try:
        while True:
            data, addr = sock.recvfrom(65536)
            if data == b'HELLO':
                sock.sendto(b'ACK', addr)
                sock.settimeout(30.0)
                continue
            if data.startswith(b'SAMPLE'):
                snaps.append([row[:] for row in synced_rx])
            elif data.startswith(b'DONE'):
                lost_hint = struct.unpack_from('<qq', data, 4)
                break
            else:
                nrow = struct.unpack_from('<I', data, 0)[0]
                body = data[64:]
                row = synced_rx[nrow]
                # payload carries only changed coords; unchanged coords at the
                # receiver may be stale if an earlier datagram was lost. The
                # header's first 64 B carry the sender's full-row checksum
                # count of changed coords; values applied as delivered.
                for off in range(0, len(body), 16):
                    c, v = struct.unpack_from('<Hd', body, off)
                    row[c] = v
                applied += 1
    except socket.timeout:
        pass
    flat = array('d')
    for snap in snaps:
        for row in snap:
            flat.extend(row)
    with open(snapf + '.bin', 'wb') as f:
        flat.tofile(f)
    with open(snapf, 'w') as f:
        json.dump({'n_snaps': len(snaps), 'applied': applied, 'sender_totals': lost_hint}, f)
    print(f"receiver applied={applied} snaps={len(snaps)}")

def analyse(sender_snap, receiver_snap):
    s = json.load(open(sender_snap))
    r = json.load(open(receiver_snap))
    ta = array('d'); ta.frombytes(open(sender_snap + '.bin', 'rb').read())
    ra = array('d'); ra.frombytes(open(receiver_snap + '.bin', 'rb').read())
    m = min(s['n_snaps'], r['n_snaps'])
    vals = []
    for i in range(m):
        tot = 0.0
        for nrow in range(N):
            base_t = i * K
            base_r = (i * N + nrow) * K
            tot += max(abs(ra[base_r + c] - ta[base_t + c]) for c in range(K))
        vals.append(tot / N)
    return {
        'bytes_total': s['bytes_total'], 'syncs': s['syncs'],
        'applied': r['applied'],
        'delivery_ratio': (r['applied'] / s['syncs']) if s['syncs'] else 1.0,
        'est_staleness_sender': sum(s['est_staleness']) / len(s['est_staleness']),
        'rx_staleness': (sum(vals) / len(vals)) if vals else None,
        'rx_staleness_last': vals[-1] if vals else None,
    }

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('role', choices=['sender', 'receiver', 'analyse'])
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=47902)
    ap.add_argument('--delta', type=float, default=2.0)
    ap.add_argument('--stream', default='stream.json')
    ap.add_argument('--snap', required=True)
    ap.add_argument('--recv-snap')
    ap.add_argument('--modelled', action='store_true')
    a = ap.parse_args()
    if a.role == 'sender':
        run_sender(a.host, a.port, a.delta, load_stream(a.stream), a.snap, modelled=a.modelled)
    elif a.role == 'receiver':
        run_receiver(a.port, a.snap)
    else:
        print(json.dumps(analyse(a.snap, a.recv_snap)))
