//! E4: mid-refinement reads of constraint-diffusion.
//! One command: `cargo run --release` writes results.json to stdout path arg (default results.json).
use constraint_diffusion::{project, Frame, Mode, Sampler};
use std::collections::BTreeSet;

const D: usize = 8;
const FLOOR: f64 = 0.02;
const STEPS: usize = 50;
const MUS: [[f64; D]; 2] = [
    [0.25, 0.19, 0.15, 0.12, 0.10, 0.08, 0.06, 0.05],
    [0.05, 0.06, 0.08, 0.10, 0.13, 0.16, 0.19, 0.23],
];
const W: [f64; 2] = [0.55, 0.45];
const SIG: f64 = 0.03;

// SplitMix64 + Box-Muller, harness-local deterministic RNG.
struct Rng(u64);
impl Rng {
    fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    fn unit(&mut self) -> f64 { ((self.next_u64() >> 11) as f64) / (1u64 << 53) as f64 }
    fn gauss(&mut self) -> f64 {
        let u1 = self.unit().max(1e-12);
        let u2 = self.unit();
        (-2.0 * u1.ln()).sqrt() * (2.0 * std::f64::consts::PI * u2).cos()
    }
}

fn exact_x0(x: &[f64], alpha: f64) -> Vec<f64> {
    let var = alpha * alpha * SIG * SIG + (1.0 - alpha * alpha);
    let mut logp = [0.0; 2];
    for k in 0..2 {
        let d2: f64 = x.iter().zip(&MUS[k]).map(|(xi, m)| (xi - alpha * m).powi(2)).sum();
        logp[k] = -0.5 * d2 / var + W[k].ln();
    }
    let mx = logp[0].max(logp[1]);
    let r: Vec<f64> = logp.iter().map(|l| (l - mx).exp()).collect();
    let rsum: f64 = r.iter().sum();
    (0..D).map(|i| (0..2).map(|k| (r[k] / rsum) * (MUS[k][i] + alpha * SIG * SIG / var * (x[i] - alpha * MUS[k][i]))).sum()).collect()
}

fn alphas() -> Vec<f64> {
    (0..=STEPS).map(|i| {
        let t = 1.0 - i as f64 / STEPS as f64;
        (t * std::f64::consts::FRAC_PI_2).cos().clamp(0.02, 1.0)
    }).collect()
}

/// Pre-registered core: ("floor",i) x_i<=0.03; ("support",i) x_i>=0.10; ("top",i) top-3.
fn core(x: &[f64]) -> BTreeSet<String> {
    let mut s = BTreeSet::new();
    for (i, &v) in x.iter().enumerate() {
        if v <= FLOOR + 0.01 { s.insert(format!("floor:{i}")); }
        if v >= 0.10 { s.insert(format!("support:{i}")); }
    }
    let mut idx: Vec<usize> = (0..x.len()).collect();
    idx.sort_by(|&a, &b| x[b].partial_cmp(&x[a]).unwrap().then(a.cmp(&b)));
    for &i in idx.iter().take(3) { s.insert(format!("top:{i}")); }
    s
}

fn jaccard(a: &BTreeSet<String>, b: &BTreeSet<String>) -> f64 {
    let (i, u) = (a.intersection(b).count(), a.union(b).count());
    if u == 0 { 1.0 } else { i as f64 / u as f64 }
}

fn run_seed(seed: u64, frame: &Frame) -> (Vec<f64>, Vec<(usize, Vec<f64>)>) {
    let mut rng = Rng(seed);
    let x_init: Vec<f64> = (0..D).map(|_| rng.gauss()).collect();
    let sampler = Sampler::new(frame.clone(), Mode::Tangent).unwrap();
    let snap_at = [13usize, 25, 38];
    let mut snaps: Vec<(usize, Vec<f64>)> = Vec::new();
    let mut call = 0usize;
    let f2 = frame.clone();
    let predict = |x: &[f64], alpha: f64| -> Vec<f64> {
        call += 1;
        let x0 = exact_x0(x, alpha);
        if snap_at.contains(&call) {
            snaps.push((call, project(&x0, &f2).unwrap()));
        }
        x0
    };
    let s = sampler.run(&x_init, &alphas(), predict, None).unwrap();
    (s.x, snaps)
}

fn main() {
    let out_path = std::env::args().nth(1).unwrap_or_else(|| "results.json".into());
    let frame = Frame::uniform(D, 1.0, FLOOR, 1e-9).unwrap();

    // Determinism check: two full runs, seed 1000, bitwise identity.
    let (a, _) = run_seed(1000, &frame);
    let (b, _) = run_seed(1000, &frame);
    let deterministic = a.iter().zip(&b).all(|(u, v)| u.to_bits() == v.to_bits());

    let fracs = [13.0 / 50.0, 25.0 / 50.0, 38.0 / 50.0];
    let mut per_seed = Vec::new();
    let mut agg_j = [0.0; 3];
    let mut agg_m = [0.0; 3];
    for seed in 1000u64..1016 {
        let (fin, snaps) = run_seed(seed, &frame);
        let fc = core(&fin);
        let mut js = Vec::new();
        let mut ms = Vec::new();
        for (k, (_, sx)) in snaps.iter().enumerate() {
            let sc = core(sx);
            let j = jaccard(&sc, &fc);
            let m = sc.intersection(&fc).count() as f64 / fc.len() as f64;
            js.push(j); ms.push(m);
            agg_j[k] += j; agg_m[k] += m;
        }
        per_seed.push((seed, js, ms, snaps, fin));
    }
    let n = per_seed.len() as f64;
    let mean_j: Vec<f64> = agg_j.iter().map(|v| v / n).collect();
    let mean_m: Vec<f64> = agg_m.iter().map(|v| v / n).collect();
    let verdict = if mean_j[1] >= 0.80 { "CLAIM SUPPORTED" } else if mean_j[1] < 0.50 { "CLAIM KILLED" } else { "CLAIM NOT SUPPORTED AS STATED (between kill and claim thresholds)" };

    let mut json = String::from("{\n");
    json.push_str(&format!("  \"determinism_bitwise_identical\": {deterministic},\n  \"seeds\": 16, \"steps\": 50, \"mode\": \"Tangent\",\n"));
    json.push_str(&format!("  \"mean_jaccard\": {{\"p25\": {:.4}, \"p50\": {:.4}, \"p75\": {:.4}}},\n", mean_j[0], mean_j[1], mean_j[2]));
    json.push_str(&format!("  \"mean_final_core_recall\": {{\"p25\": {:.4}, \"p50\": {:.4}, \"p75\": {:.4}}},\n", mean_m[0], mean_m[1], mean_m[2]));
    json.push_str(&format!("  \"verdict\": \"{verdict}\",\n  \"per_seed\": [\n"));
    for (idx, (seed, js, ms, snaps, fin)) in per_seed.iter().enumerate() {
        let snap_str: Vec<String> = snaps.iter().map(|(c, x)| format!("{{\"after_calls\": {c}, \"x\": [{}]}}", x.iter().map(|v| format!("{v:.6}")).collect::<Vec<_>>().join(","))).collect();
        json.push_str(&format!("    {{\"seed\": {seed}, \"jaccard\": [{:.4},{:.4},{:.4}], \"final_core_recall\": [{:.4},{:.4},{:.4}], \"snapshots\": [{}], \"final\": [{}]}}{}\n",
            js[0], js[1], js[2], ms[0], ms[1], ms[2], snap_str.join(","), fin.iter().map(|v| format!("{v:.6}")).collect::<Vec<_>>().join(","), if idx + 1 < per_seed.len() { "," } else { "" }));
    }
    json.push_str("  ]\n}\n");
    std::fs::write(&out_path, &json).unwrap();
    println!("deterministic={deterministic}");
    for (k, label) in ["25%", "50%", "75%"].iter().enumerate() {
        println!("{label}: mean Jaccard={:.4} mean final-core recall={:.4} (frac of steps {:.2})", mean_j[k], mean_m[k], fracs[k]);
    }
    println!("VERDICT: {verdict}");
}
