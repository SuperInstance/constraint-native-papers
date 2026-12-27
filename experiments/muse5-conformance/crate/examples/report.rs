//! Measurement report: counts violations instead of asserting, and prints the
//! numbers quoted in the experiment README. Run: cargo run --release --example report

use muse5_conformance::lattice::{Eisenstein, Rns128, RNS_MODULI};
use muse5_conformance::permutohedral::permutohedral_simplex;

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }
    fn range_i64(&mut self, bound: i64) -> i64 {
        ((self.next() % (2 * bound as u64)) as i64) - bound
    }
    fn below_u64(&mut self, bound: u64) -> u64 {
        self.next() % bound
    }
}

fn crt_reconstruct(lanes: &[u8; 16]) -> u128 {
    let mut x: u128 = lanes[0] as u128;
    let mut prod: u128 = RNS_MODULI[0] as u128;
    for i in 1..16 {
        let m = RNS_MODULI[i] as u128;
        let pm = (prod % m) as u64;
        let mut inv = 0u64;
        for cand in 1..(m as u64) {
            if (pm * cand) % (m as u64) == 1 {
                inv = cand;
                break;
            }
        }
        let xi = (x % m) as i64;
        let mut t = (lanes[i] as i64 - xi) % (m as i64);
        if t < 0 {
            t += m as i64;
        }
        let t = ((t as u64 * inv) % (m as u64)) as u128;
        x += prod * t;
        prod *= m;
    }
    x
}

fn perm_count<const D: usize, const DP1: usize>(samples: usize, seed: u64) -> (usize, usize, usize, usize, Option<String>) {
    let mut rng = Rng(seed);
    let (mut bad_sum, mut bad_nonneg, mut bad_recon, mut panics) = (0usize, 0usize, 0usize, 0usize);
    let mut first: Option<String> = None;
    for s in 0..samples {
        let mut x = [0i64; D];
        for v in x.iter_mut() {
            *v = rng.range_i64(50);
        }
        let mut y = [0i64; DP1];
        let mut prefix = 0i64;
        for i in 0..D {
            y[i] = prefix - (i as i64) * x[i];
            prefix += x[i];
        }
        y[D] = prefix;
        let mut vertices = [[0i64; DP1]; DP1];
        let mut weights = [0i64; DP1];
        let x_copy = x;
        let call = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            permutohedral_simplex::<D, DP1>(&x_copy, &mut vertices, &mut weights);
        }));
        if call.is_err() {
            panics += 1;
            if first.is_none() {
                first = Some(format!("sample {s}: PANIC in permutohedral_simplex, x={x:?}"));
            }
            continue;
        }
        let step = DP1 as i64;
        if weights.iter().sum::<i64>() != step {
            bad_sum += 1;
            if first.is_none() {
                first = Some(format!("sample {s}: weight-sum x={x:?} weights={weights:?}"));
            }
        }
        if weights.iter().any(|&w| w < 0) {
            bad_nonneg += 1;
            if first.is_none() {
                first = Some(format!("sample {s}: negative weight x={x:?} weights={weights:?}"));
            }
        }
        let mut ok = true;
        for i in 0..DP1 {
            let lhs: i128 = (0..DP1).map(|k| weights[k] as i128 * vertices[k][i] as i128).sum();
            if lhs != step as i128 * y[i] as i128 {
                ok = false;
            }
        }
        if !ok {
            bad_recon += 1;
            if first.is_none() {
                first = Some(format!("sample {s}: reconstruction x={x:?} weights={weights:?}"));
            }
        }
    }
    (bad_sum, bad_nonneg, bad_recon, panics, first)
}

fn main() {
    // (a) Eisenstein
    let mut rng = Rng(0x1234_5678_9ABC_DEF1);
    let n = 200_000usize;
    let (mut bad_id, mut bad_norm) = (0usize, 0usize);
    for _ in 0..n {
        let z = Eisenstein::new(rng.range_i64(1_000_000_000), rng.range_i64(1_000_000_000));
        let n0 = z.norm_sq();
        let mut w = z;
        for _ in 0..6 {
            w = w.rot60();
            if w.norm_sq() != n0 {
                bad_norm += 1;
            }
        }
        if w != z {
            bad_id += 1;
        }
    }
    println!("EISENSTEIN samples={n} rot60^6_identity_failures={bad_id} norm_failures={bad_norm}");

    // (b) RNS
    let m_total: u128 = RNS_MODULI.iter().map(|&m| m as u128).product();
    println!("RNS M={m_total} log2M={:.6}", (m_total as f64).log2());
    println!("RNS M>2^124: {}", m_total > (1u128 << 124));
    let mut rng = Rng(0x0BAD_5EED_0BAD_5EED);
    let bound = 1u64 << 62;
    let (mut pairs, mut bad_hom, mut bad_rt) = (0usize, 0usize, 0usize);
    for _ in 0..100_000 {
        let a = rng.below_u64(bound) as u128;
        let b = rng.below_u64(bound) as u128;
        pairs += 1;
        if Rns128::from_u128(a).mul(Rns128::from_u128(b)) != Rns128::from_u128(a * b) {
            bad_hom += 1;
        }
        if crt_reconstruct(&Rns128::from_u128(a).mul(Rns128::from_u128(b)).lanes) != a * b {
            bad_rt += 1;
        }
    }
    println!("RNS pairs_below_2^62={pairs} homomorphism_failures={bad_hom} crt_product_roundtrip_failures={bad_rt}");
    // boundary probes: largest round-tripping value, and wrap behaviour
    for x in [m_total - 1, m_total, m_total + 1] {
        let rec = crt_reconstruct(&Rns128::from_u128(x).lanes);
        println!("RNS probe x-M={} reconstructs_to-M={}", x as i128 - m_total as i128, rec as i128 - m_total as i128);
    }
    // product boundary: find a,b with a*b just below / just above M
    let a = (m_total as f64).sqrt() as u128;
    for (aa, bb) in [(a, a), (a + 1, a + 1), (m_total - 1, 1), (m_total - 1, 2)] {
        let p = aa * bb;
        let rec = crt_reconstruct(&Rns128::from_u128(aa).mul(Rns128::from_u128(bb)).lanes);
        println!("RNS product_probe a={aa} b={bb} product={p} product_lt_M={} roundtrip_exact={}", p < m_total, rec == p);
    }

    // (c) Permutohedral
    for (d, samples, seed) in [(2usize, 20_000usize, 0xAAAA_0002u64), (3, 20_000, 0xAAAA_0003), (11, 5_000, 0xAAAA_0011), (64, 500, 0xAAAA_0064)] {
        let (bs, bn, br, bp, first) = match d {
            2 => perm_count::<2, 3>(samples, seed),
            3 => perm_count::<3, 4>(samples, seed),
            11 => perm_count::<11, 12>(samples, seed),
            _ => perm_count::<64, 65>(samples, seed),
        };
        println!("PERM D={d} samples={samples} weight_sum_failures={bs} negative_weight_failures={bn} reconstruction_failures={br} panics={bp}");
        if let Some(f) = first {
            println!("PERM D={d} first_failure: {f}");
        }
    }
}
