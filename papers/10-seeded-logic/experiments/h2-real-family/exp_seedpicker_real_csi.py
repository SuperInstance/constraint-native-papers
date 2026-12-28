#!/usr/bin/env python3
"""Paper 10, H2 on a REAL family: csi-snap / deadband crew configurations
(paper 08 family), evaluated on the paper-08 host harness streams.

Protocol ported EXACTLY from ../exp_seedpicker.py (synthetic pilot):
  - seed = point in balanced-ternary lattice Z^6 (digits -1,0,1; 729 seeds)
  - budget B = 12 evaluations per task for every picker arm
  - 6 seasons x 20 tasks; tasks pre-drawn once, identical across arms
  - arms: random, grid (corner subgrid + neighbours of best),
          learned (kernel regression over accumulated (task, seed, score)
          experience, never reset; cold start = random until 200 evals;
          half budget on predicted-best, half on neighbours of best
          actually evaluated, remainder random fill)
  - worlds: real geometry world + hash-scrambled control (unchanged in
    spirit: in the pilot the control's behaviour was a sha256 hash of the
    seed coordinates; here the control is a fixed sha256-derived
    PERMUTATION of the 729 seeds applied to the real behaviour map, so
    the control has exactly the same behaviour multiset per task and no
    geometry -- a stronger control, difference disclosed in RESULTS.md)

REAL FAMILY (option (b) of the lane brief):
  A seed is a csi-snap crew configuration: six real parameters of the
  csi-snap Rust crate (~/csi-snap on Thor, CONTRACT.md v0.1.0), each at
  three levels centred on the crate's shipped defaults:
    d0 deadband abs        : 0.10 / 0.20* / 0.40
    d1 deadband rel        : 0.005 / 0.01* / 0.02
    d2 snap step           : 0.25 / 0.50* / 1.00
    d3 snap hysteresis     : 0.05 / 0.10* / 0.20
    d4 heartbeat ticks     : 50 / 100* / 200
    d5 confirm ticks       : 0 / 1* / 2   (crate: confirm bool; 1 = shipped
                             `true`; 0 = `false`; 2 = two-extra-tick
                             extension implemented in the harness class)
  (* = shipped default; the default config is the centre seed (0,...,0).)
  Nearby lattice points change one parameter by one level -> nearby
  behaviour is the geometric claim under test, not an assumption.

TASKS (real artefacts of the family, not random target vectors):
  Each task is one stream produced by the paper-08 harness's own synth()
  (~/csi-snap/experiments/sim.py, copied verbatim below except that its
  fixed SEED becomes a per-task stream seed): 120 s at 100 Hz, baseline
  10.0, 0.25 Hz breathing in presence windows (20-70 s, 85-115 s),
  motion bursts (30-33 s, 90-92 s, sigma 0.9 vs 0.15), 0.2% single-tick
  outliers. 120 tasks pre-drawn: stream seed = 20261227 + season*1000 +
  task_index. All arms see identical streams.

BEHAVIOUR of a config on a task (all from the harness's own metrics):
  bytes (8 B/event record), zero-order-hold reconstruction RMSE vs the
  native stream decimated to the 10 Hz receiver grid, presence-edge
  latencies from the harness's rolling-variance detector, breathing
  peak from the harness's DFT (25-65 s window).
  behaviour vector (normalised) =
    [bytes/134400, rmse/0.5, mean_edge_latency_filled/5.0, breath_err/0.10]
  where a missing edge fills 15.0 s (the harness detector's search
  window) and 134400 B is the fixed-rate uplink's byte count.
  score = -||behaviour vector|| (distance to the ideal origin).

CERTIFIED SUCCESS -- tau PRE-STATED before any picker run (2026-12-27,
calibrated only from the shipped default config's published harness
result, sim-results.json: 23584 B, latencies 0.7/0.3 s, peak 0.25 Hz):
  a config is certified on a task iff ALL of:
    bytes <= 30000 AND rmse <= 0.35 AND both presence edges detected
    with latency <= 2.0 s each AND |breathing peak - 0.25| <= 0.03 Hz.
  A picker is certified-successful on a task iff its best evaluated
  config within budget B=12 is certified.
  Primary endpoint: certified-success rate pooled over seasons 3-6,
  learned vs best baseline (max of random, grid).
  KILL CRITERIA (fixed before running):
    ratio learned / best-baseline < 1.5  -> H2 dies on real families
    OR scrambled-control learned ratio >= 1.5 as well
       -> geometry was not the cause, H2 dies.

Deterministic: fixed master seeds; stdlib only; single-threaded.
Prints/writes JSON summary including per-season certified rates.
"""
import json, math, random, hashlib, os, sys, time

D = 6
LEVELS = (-1, 0, 1)
B = 12
SEASONS = int(os.environ.get("H2_SEASONS", "6"))
TASKS_PER_SEASON = int(os.environ.get("H2_TASKS", "20"))
BASE_STREAM_SEED = 20261227

# ---- real parameter levels, index by digit+1; centre = shipped default ----
PARAM_LEVELS = [
    (0.10, 0.20, 0.40),      # deadband abs
    (0.005, 0.01, 0.02),     # deadband rel
    (0.25, 0.50, 1.00),      # snap step
    (0.05, 0.10, 0.20),      # snap hysteresis
    (50, 100, 200),          # heartbeat ticks
    (0, 1, 2),               # confirm ticks
]
PARAM_NAMES = ["db_abs", "db_rel", "step", "hyst", "heartbeat_ticks", "confirm_ticks"]

def config_of(seed):
    return tuple(PARAM_LEVELS[i][seed[i] + 1] for i in range(D))

def all_seeds():
    out = []
    def rec(i, cur):
        if i == D:
            out.append(tuple(cur)); return
        for v in LEVELS:
            cur.append(v); rec(i + 1, cur); cur.pop()
    rec(0, [])
    return out

SEEDS = all_seeds()

def neighbours(coords):
    out = []
    for i in range(D):
        for dv in (-1, 1):
            c = list(coords); c[i] += dv
            if all(v in LEVELS for v in c):
                out.append(tuple(c))
    return out

def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))

# ================= paper-08 harness, copied from ~/csi-snap/experiments/sim.py
FS = 100.0
DUR = 120.0
N = int(FS * DUR)
PRESENCE = [(20.0, 70.0), (85.0, 115.0)]
BREATH_HZ = 0.25
RECORD_BYTES = 8
FIXED_BYTES = 134400  # 1200 frames x 112 B, per sim-results.json

def synth(stream_seed):
    rng = random.Random(stream_seed)
    x = []
    for i in range(N):
        t = i / FS
        v = 10.0
        if any(a <= t < b for a, b in PRESENCE):
            v += 0.6 * math.sin(2.0 * math.pi * BREATH_HZ * t)
        sigma = 0.15
        if (30.0 <= t < 33.0) or (90.0 <= t < 92.0):
            sigma = 0.9
        v += rng.gauss(0.0, sigma)
        if rng.random() < 0.002:
            v += rng.choice([-1.0, 1.0]) * rng.uniform(2.0, 4.0)
        x.append(v)
    return x

class Deadband:
    def __init__(self, abs_, rel):
        self.abs, self.rel, self.last = abs_, rel, None
    def prime(self, v):
        self.last = v
    def offer(self, v):
        if self.last is None:
            self.last = v
            return True
        thr = max(self.abs, self.rel * abs(self.last))
        if abs(v - self.last) >= thr:
            self.last = v
            return True
        return False

class Snap:
    """Harness Snap with confirm generalised bool -> confirm_ticks.
    confirm_ticks=1 reproduces the shipped confirm=True exactly:
    first candidate tick is held, a second consecutive same-direction
    candidate confirms. 0 = confirm=False. 2 = third consecutive tick."""
    def __init__(self, step, hyst, confirm_ticks):
        self.step, self.hyst, self.confirm = step, hyst, confirm_ticks
        self.level, self.pending, self.pending_n = None, None, 0
    def prime(self, v):
        self.level = math.floor(v / self.step)
        self.pending, self.pending_n = None, 0
    def observe(self, v):
        if self.level is None:
            self.prime(v)
            return None
        lvl = self.level
        up = (lvl + 1) * self.step + self.hyst
        down = lvl * self.step - self.hyst
        cand = None
        if v >= up:
            tgt = math.floor((v - self.hyst) / self.step)
            if tgt > lvl:
                cand = ("up", tgt)
        elif v <= down:
            tgt = math.floor(v / self.step)
            if tgt < lvl:
                cand = ("down", tgt)
        if cand is None:
            self.pending, self.pending_n = None, 0
            return None
        if self.confirm > 0:
            if self.pending != cand[0]:
                self.pending, self.pending_n = cand[0], 1
                return None
            self.pending_n += 1
            if self.pending_n <= self.confirm:
                return None
        self.pending, self.pending_n = None, 0
        self.level = cand[1]
        return cand

def run_snap(x, cfg):
    db_abs, db_rel, step, hyst, hb_ticks, confirm_ticks = cfg
    db, snap = Deadband(db_abs, db_rel), Snap(step, hyst, confirm_ticks)
    db.prime(x[0]); snap.prime(x[0])
    last_event = 0
    records = []
    for i, v in enumerate(x):
        if i == 0:
            continue
        c = snap.observe(v)
        if c is not None:
            records.append((i, v)); last_event = i; continue
        if snap.pending is not None:
            continue
        if db.offer(v):
            records.append((i, v)); last_event = i; continue
        if i - last_event >= hb_ticks:
            records.append((i, v)); last_event = i
    return records, len(records) * RECORD_BYTES

def zoh_on_grid(records, native_first, grid_hz=10.0):
    step = int(FS / grid_hz)
    out = []
    cur = native_first
    ri = 0
    rec = sorted(records)
    for g in range(0, N, step):
        while ri < len(rec) and rec[ri][0] <= g:
            cur = rec[ri][1]; ri += 1
        out.append(cur)
    return out

def rolling_variance_edges(sig, grid_hz, win_s=3.0, thr=0.06):
    w = int(win_s * grid_hz)
    edges = []
    above = False
    buf = []
    for i, v in enumerate(sig):
        buf.append(v)
        if len(buf) > w:
            buf.pop(0)
        if len(buf) == w:
            m = sum(buf) / w
            var = sum((b - m) ** 2 for b in buf) / w
            now = var > thr
            if now and not above:
                edges.append(i / grid_hz)
            above = now
    return edges

def edge_latencies(edges):
    lats = []
    for start, _end in PRESENCE:
        after = [e for e in edges if start <= e <= start + 15.0]
        lats.append(round(after[0] - start, 3) if after else None)
    return lats

def dft_peak(sig, grid_hz, t0, t1, f_lo=0.10, f_hi=0.50):
    seg = sig[int(t0 * grid_hz):int(t1 * grid_hz)]
    n = len(seg)
    mean = sum(seg) / n
    seg = [s - mean for s in seg]
    best_f, best_p = None, -1.0
    k = 1
    while True:
        f = k * grid_hz / n
        if f > f_hi:
            break
        if f >= f_lo:
            re = sum(seg[i] * math.cos(2 * math.pi * f * i / grid_hz) for i in range(n))
            im = sum(seg[i] * math.sin(2 * math.pi * f * i / grid_hz) for i in range(n))
            p = re * re + im * im
            if p > best_p:
                best_p, best_f = p, f
        k += 1
    return round(best_f, 4)

# ================= behaviour evaluation (cached; cache is compute only,
# picker budget accounting counts every requested evaluation) ============
class Task:
    __slots__ = ("season", "idx", "stream_seed", "x", "fixed_sig")
    def __init__(self, season, idx):
        self.season, self.idx = season, idx
        self.stream_seed = BASE_STREAM_SEED + season * 1000 + idx
        self.x = synth(self.stream_seed)
        self.fixed_sig = self.x[:: int(FS / 10.0)]

_cache = {}
def evaluate(seed, task):
    """Returns (behaviour_vector, metrics dict) for the REAL config."""
    key = (seed, task.season, task.idx)
    hit = _cache.get(key)
    if hit is not None:
        return hit
    cfg = config_of(seed)
    records, n_bytes = run_snap(task.x, cfg)
    sig = zoh_on_grid(records, task.x[0])
    rmse = math.sqrt(sum((a - b) ** 2 for a, b in zip(sig, task.fixed_sig)) / len(sig))
    edges = rolling_variance_edges(sig, 10.0)
    lats = edge_latencies(edges)
    peak = dft_peak(sig, 10.0, 25.0, 65.0)
    breath_err = abs(peak - BREATH_HZ)
    lat_filled = [l if l is not None else 15.0 for l in lats]
    mean_lat = sum(lat_filled) / len(lat_filled)
    beh = (n_bytes / FIXED_BYTES, rmse / 0.5, mean_lat / 5.0, breath_err / 0.10)
    met = {"bytes": n_bytes, "rmse": round(rmse, 4), "latencies": lats,
           "breathing_peak_hz": peak, "breath_err": round(breath_err, 4)}
    out = (beh, met)
    _cache[key] = out
    return out

# tau, pre-stated above
TAU = {"bytes": 30000, "rmse": 0.35, "lat_s": 2.0, "breath_err": 0.03}
def certified(met):
    return (met["bytes"] <= TAU["bytes"] and met["rmse"] <= TAU["rmse"]
            and all(l is not None and l <= TAU["lat_s"] for l in met["latencies"])
            and met["breath_err"] <= TAU["breath_err"])

def score_of(beh):
    return -math.sqrt(sum(v * v for v in beh))

# hash-scrambled control: fixed permutation of SEEDS from sha256 ordering
_perm_order = sorted(range(len(SEEDS)),
                     key=lambda i: hashlib.sha256(("h2-scramble-v1:" + repr(SEEDS[i])).encode()).digest())
PERM = [SEEDS[j] for j in _perm_order]  # PERM[i] = real seed whose behaviour scrambled seed i wears
SEED_INDEX = {s: i for i, s in enumerate(SEEDS)}
def evaluate_world(world, seed, task):
    if world == "real":
        return evaluate(seed, task)
    return evaluate(PERM[SEED_INDEX[seed]], task)

def task_key(task):
    # kernel-regression task identity: the stream itself, summarised by a
    # fixed 6-vector of stream statistics (mean, sd, and mean/sd of the
    # two presence windows) -- the picker's only task representation.
    x = task.x
    def ms(seg):
        m = sum(seg) / len(seg)
        return m, math.sqrt(sum((v - m) ** 2 for v in seg) / len(seg))
    m0, s0 = ms(x)
    m1, s1 = ms(x[2000:7000])
    m2, s2 = ms(x[8500:11500])
    return (m0, s0, m1, s1, m2, s2)

# ================= pickers (ported from exp_seedpicker.py) ===============
def pick_random(rng, world, target_task):
    best, bs, bc = None, -1e9, False
    for s in rng.sample(SEEDS, B):
        beh, met = evaluate_world(world, s, target_task)
        sc = score_of(beh)
        if sc > bs: best, bs, bc = s, sc, certified(met)
    return bs, bc

def pick_grid(rng, world, target_task):
    grid = [s for s in SEEDS if all(v in (-1, 1) for v in s)]
    evals, best, bs, bc = 0, None, -1e9, False
    cand = rng.sample(grid, B // 2)
    for s in cand:
        beh, met = evaluate_world(world, s, target_task)
        sc = score_of(beh); evals += 1
        if sc > bs: best, bs, bc = s, sc, certified(met)
    pool = neighbours(best)
    rng.shuffle(pool)
    for s in pool[: B - evals]:
        beh, met = evaluate_world(world, s, target_task)
        sc = score_of(beh)
        if sc > bs: best, bs, bc = s, sc, certified(met)
    return bs, bc

class LearnedPicker:
    """Exact port: kernel regression over (task, seed, score) experience;
    task distance uses task_key vectors, seed distance lattice distance."""
    def __init__(self, world):
        self.exp = []
        self.world = world
    def _predict(self, tkey, seed):
        num = den = 0.0
        for (t, s, sc) in self.exp:
            w = math.exp(-dist(t, tkey) ** 2 / 0.5) * math.exp(-dist(s, seed) ** 2 / 2.0)
            num += w * sc; den += w
        return num / den if den > 1e-12 else 0.0
    def pick(self, rng, target_task):
        tkey = task_key(target_task)
        evals, best, bs, bc = 0, None, -1e9, False
        def ev(s):
            nonlocal evals, best, bs, bc
            beh, met = evaluate_world(self.world, s, target_task)
            sc = score_of(beh); evals += 1
            self.exp.append((tkey, s, sc))
            if sc > bs: best, bs, bc = s, sc, certified(met)
        if len(self.exp) < 200:
            for s in rng.sample(SEEDS, B): ev(s)
            return bs, bc
        ranked = sorted(SEEDS, key=lambda s: -self._predict(tkey, s))
        for s in ranked[: B // 2]: ev(s)
        pool = neighbours(best); rng.shuffle(pool)
        for s in pool[: B - evals]: ev(s)
        while evals < B: ev(rng.choice(SEEDS))
        return bs, bc

def continuity(world, rng, tasks, pairs_per_task=300):
    xs, ys = [], []
    for task in tasks:
        for _ in range(pairs_per_task):
            a, b = rng.choice(SEEDS), rng.choice(SEEDS)
            ba, _ = evaluate_world(world, a, task)
            bb, _ = evaluate_world(world, b, task)
            xs.append(dist(a, b)); ys.append(dist(ba, bb))
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs); vy = sum((y - my) ** 2 for y in ys)
    return cov / math.sqrt(vx * vy)

def run_world(world, all_tasks):
    rng = random.Random(777)
    cont = continuity(world, rng, all_tasks[0][:5])
    learned = LearnedPicker(world)
    seasons = {"random": [], "grid": [], "learned": []}
    cert = {"random": [], "grid": [], "learned": []}
    for season in range(SEASONS):
        tasks = all_tasks[season]
        sums = {"random": 0.0, "grid": 0.0, "learned": 0.0}
        hits = {"random": 0, "grid": 0, "learned": 0}
        for t in tasks:
            sc, c = pick_random(rng, world, t); sums["random"] += sc; hits["random"] += c
            sc, c = pick_grid(rng, world, t); sums["grid"] += sc; hits["grid"] += c
            sc, c = learned.pick(rng, t); sums["learned"] += sc; hits["learned"] += c
        for k in sums:
            seasons[k].append(round(sums[k] / len(tasks), 4))
            cert[k].append(hits[k])
    return {"world": world, "continuity_pearson": round(cont, 3),
            "season_mean_score": seasons,
            "season_certified_count_of_20": cert,
            "learned_experience_evals": len(learned.exp)}

def main():
    t0 = time.time()
    all_tasks = [[Task(s, i) for i in range(TASKS_PER_SEASON)] for s in range(SEASONS)]
    # default-config sanity (centre seed on task 0,0) -- reported, not tuned on
    beh, met = evaluate((0, 0, 0, 0, 0, 0), all_tasks[0][0])
    res = [run_world("real", all_tasks), run_world("scrambled-control", all_tasks)]
    def pooled(r, arm, seasons_idx):
        tot = sum(r["season_certified_count_of_20"][arm][i] for i in seasons_idx)
        n = len(seasons_idx) * TASKS_PER_SEASON
        return tot / n
    summary = {}
    for r in res:
        late = list(range(2, SEASONS)) or [SEASONS - 1]  # seasons 3..6 (1-indexed) in the full run
        lr = pooled(r, "learned", late)
        best_base = max(pooled(r, "random", late), pooled(r, "grid", late))
        summary[r["world"]] = {
            "certified_rate_seasons3_6": {a: round(pooled(r, a, late), 4) for a in ("random", "grid", "learned")},
            "certified_rate_all_seasons": {a: round(pooled(r, a, range(SEASONS)), 4) for a in ("random", "grid", "learned")},
            "learned_over_best_baseline_seasons3_6": (round(lr / best_base, 3) if best_base > 0 else None),
        }
    out = {"experiment": "h2-real-family-csi-snap", "budget_B": B,
           "seasons": SEASONS, "tasks_per_season": TASKS_PER_SEASON,
           "tau": TAU, "param_names": PARAM_NAMES,
           "param_levels": [list(map(str, lv)) for lv in PARAM_LEVELS],
           "default_config_task0_metrics": met,
           "worlds": res, "summary": summary,
           "wall_s": round(time.time() - t0, 1),
           "unique_real_evaluations_cached": len(_cache)}
    print(json.dumps(out, indent=1))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w") as f:
        json.dump(out, f, indent=1)

if __name__ == "__main__":
    main()
