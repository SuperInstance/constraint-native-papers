//! Conformance tests for the three invariants stated in the muse5 seed,
//! run against the seed code exactly as extracted.
//!
//! CRT reconstruction is implemented here (Garner), because the seed code
//! provides `from_u128`, `add` and `mul` but no reconstruction function.

use muse5_conformance::lattice::{Eisenstein, Rns128, RNS_MODULI};
use muse5_conformance::permutohedral::permutohedral_simplex;

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        // xorshift64*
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

fn moduli_product() -> u128 {
    RNS_MODULI.iter().map(|&m| m as u128).product()
}

/// Garner reconstruction: given residues mod RNS_MODULI (pairwise coprime),
/// return the unique value in [0, M).
fn crt_reconstruct(lanes: &[u8; 16]) -> u128 {
    // modular inverses of prefix products, computed in u128
    let mut x: u128 = lanes[0] as u128;
    let mut prod: u128 = RNS_MODULI[0] as u128;
    for i in 1..16 {
        let m = RNS_MODULI[i] as u128;
        // inverse of prod modulo m (m prime to prod; brute force is fine, m <= 256)
        let pm = (prod % m) as u64;
        let mut inv = 0u64;
        for cand in 1..(m as u64) {
            if (pm * cand) % (m as u64) == 1 {
                inv = cand;
                break;
            }
        }
        assert!(inv != 0, "no inverse: moduli not coprime at lane {i}");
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

// ---------- (a) Eisenstein ----------

#[test]
fn eisenstein_rot60_six_is_identity_and_norm_invariant() {
    let mut rng = Rng(0x1234_5678_9ABC_DEF1);
    let n_samples = 200_000;
    for _ in 0..n_samples {
        let z = Eisenstein::new(rng.range_i64(1_000_000_000), rng.range_i64(1_000_000_000));
        let n0 = z.norm_sq();
        let mut w = z;
        for _ in 1..=12 {
            w = w.rot60();
            assert_eq!(w.norm_sq(), n0, "norm changed for z={z:?}");
        }
        // after 12 steps we have been through identity twice; check 6 explicitly
        let mut v = z;
        for _ in 0..6 {
            v = v.rot60();
        }
        assert_eq!(v, z, "rot60^6 != identity for z={z:?}");
        assert_eq!(z.rot60().rot_neg60(), z, "rot_neg60 is not inverse of rot60");
    }
    // edge cases
    for z in [
        Eisenstein::new(0, 0),
        Eisenstein::new(1, 0),
        Eisenstein::new(0, 1),
        Eisenstein::new(-1, -1),
        Eisenstein::new(i64::MAX / 4, -(i64::MAX / 4)),
    ] {
        let mut v = z;
        for _ in 0..6 {
            v = v.rot60();
        }
        assert_eq!(v, z);
        assert_eq!(v.norm_sq(), z.norm_sq());
    }
}

// ---------- (b) RNS ----------

#[test]
fn rns_homomorphism_below_2_pow_62() {
    let mut rng = Rng(0x0BAD_5EED_0BAD_5EED);
    let bound = 1u64 << 62;
    let mut pairs: Vec<(u128, u128)> = vec![
        (0, 0),
        (0, bound as u128 - 1),
        (1, bound as u128 - 1),
        (bound as u128 - 1, bound as u128 - 1),
        (bound as u128 - 1, bound as u128 - 2),
        ((1u128 << 61) + 123_456_789, (1u128 << 60) + 987_654_321),
    ];
    for _ in 0..100_000 {
        pairs.push((
            rng.below_u64(bound) as u128,
            rng.below_u64(bound) as u128,
        ));
    }
    for (a, b) in pairs {
        let lhs = Rns128::from_u128(a).mul(Rns128::from_u128(b));
        let rhs = Rns128::from_u128(a * b);
        assert_eq!(lhs, rhs, "homomorphism failed for a={a} b={b}");
        // add homomorphism too
        let lhs_add = Rns128::from_u128(a).add(Rns128::from_u128(b));
        assert_eq!(lhs_add, Rns128::from_u128(a + b), "add homomorphism failed");
    }
}

#[test]
fn rns_crt_round_trip_and_wrap_boundary() {
    let m_total = moduli_product();
    // every value < M reconstructs exactly
    let mut rng = Rng(0xFEED_FACE_CAFE_BEEF);
    for _ in 0..10_000 {
        let hi = rng.next() as u128;
        let lo = rng.next() as u128;
        let x = ((hi << 64) | lo) % m_total;
        assert_eq!(crt_reconstruct(&Rns128::from_u128(x).lanes), x);
    }
    for x in [0u128, 1, (1u128 << 124) - 1, 1u128 << 124, m_total - 2, m_total - 1] {
        assert_eq!(crt_reconstruct(&Rns128::from_u128(x).lanes), x, "round trip failed at x={x}");
    }
    // at and above M the representation wraps modulo M (it cannot do otherwise)
    assert_eq!(crt_reconstruct(&Rns128::from_u128(m_total).lanes), 0);
    assert_eq!(crt_reconstruct(&Rns128::from_u128(m_total + 12_345).lanes), 12_345);
    // the seed's stated product range: a,b < 2^62 => a*b < 2^124; all such products round-trip
    let mut rng = Rng(0x1111_2222_3333_4444);
    for _ in 0..10_000 {
        let a = rng.below_u64(1u64 << 62) as u128;
        let b = rng.below_u64(1u64 << 62) as u128;
        let prod = a * b;
        let rec = crt_reconstruct(&Rns128::from_u128(a).mul(Rns128::from_u128(b)).lanes);
        assert_eq!(rec, prod, "product round trip failed a={a} b={b}");
    }
}

// ---------- (c) Permutohedral ----------

fn check_permutohedral<const D: usize, const DP1: usize>(samples: usize, seed: u64, coord_bound: i64) {
    let mut rng = Rng(seed);
    for s in 0..samples {
        let mut x = [0i64; D];
        for v in x.iter_mut() {
            *v = rng.range_i64(coord_bound);
        }
        // canonical embedding y, per the seed's Definition 1.4
        let mut y = [0i64; DP1];
        let mut prefix = 0i64;
        for i in 0..D {
            y[i] = prefix - (i as i64) * x[i];
            prefix += x[i];
        }
        y[D] = prefix;

        let mut vertices = [[0i64; DP1]; DP1];
        let mut weights = [0i64; DP1];
        permutohedral_simplex::<D, DP1>(&x, &mut vertices, &mut weights);

        let step = DP1 as i64;
        let wsum: i64 = weights.iter().sum();
        assert_eq!(wsum, step, "D={D} sample {s}: weights sum {wsum} != {step}, x={x:?}");
        for (k, &w) in weights.iter().enumerate() {
            assert!(w >= 0, "D={D} sample {s}: weight[{k}]={w} < 0, x={x:?}");
        }
        // exact reconstruction: sum_k w_k v_k == step * y
        for i in 0..DP1 {
            let lhs: i128 = (0..DP1)
                .map(|k| weights[k] as i128 * vertices[k][i] as i128)
                .sum();
            let rhs = step as i128 * y[i] as i128;
            assert_eq!(
                lhs, rhs,
                "D={D} sample {s}: reconstruction failed at coord {i}, x={x:?}"
            );
        }
    }
}

#[test]
fn permutohedral_d2() {
    check_permutohedral::<2, 3>(20_000, 0xAAAA_0002, 50);
}

#[test]
fn permutohedral_d3() {
    check_permutohedral::<3, 4>(20_000, 0xAAAA_0003, 50);
}

#[test]
fn permutohedral_d11() {
    check_permutohedral::<11, 12>(5_000, 0xAAAA_0011, 50);
}

#[test]
fn permutohedral_d64() {
    check_permutohedral::<64, 65>(500, 0xAAAA_0064, 50);
}
