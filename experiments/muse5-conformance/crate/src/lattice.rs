
/// Exact Eisenstein integer $z = a + b\omega \in \mathbb{Z}[\omega]$, $\omega = e^{2\pi i/3}$.
#[repr(C)]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct Eisenstein {
    pub a: i64,
    pub b: i64,
}

impl Eisenstein {
    #[inline(always)]
    pub const fn new(a: i64, b: i64) -> Self {
        Self { a, b }
    }

    /// Exact quadratic norm $N(a + b\omega) = a^2 - ab + b^2$.
    #[inline(always)]
    pub const fn norm_sq(self) -> i128 {
        let a = self.a as i128;
        let b = self.b as i128;
        a * a - a * b + b * b
    }

    /// Exact rotation by $+\pi/3$: $z \mapsto z(1 + \omega) = (a - b) + a\omega$.
    /// Executes with zero multiplications and exact norm invariance.
    #[inline(always)]
    pub const fn rot60(self) -> Self {
        Self {
            a: self.a - self.b,
            b: self.a,
        }
    }

    /// Exact rotation by $-\pi/3$: $z \mapsto z(-\omega^2) = b + (b - a)\omega$.
    #[inline(always)]
    pub const fn rot_neg60(self) -> Self {
        Self {
            a: self.b,
            b: self.b - self.a,
        }
    }
}

/// 16 pairwise-coprime 8-bit moduli ($M = \prod m_i > 2^{124}$).
pub const RNS_MODULI: [u16; 16] = [
    256, 255, 253, 251, 247, 241, 239, 233,
    229, 227, 223, 217, 211, 199, 197, 193,
];

/// Carry-free 16-lane Residue Number System element packed into 16 bytes.
#[repr(C, align(16))]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct Rns128 {
    pub lanes: [u8; 16],
}

impl Rns128 {
    /// Embeds a 124-bit unsigned integer into 16 independent residue lanes.
    #[inline]
    pub fn from_u128(val: u128) -> Self {
        let mut lanes = [0u8; 16];
        let mut i = 0;
        while i < 16 {
            lanes[i] = (val % (RNS_MODULI[i] as u128)) as u8;
            i += 1;
        }
        Self { lanes }
    }

    /// Carry-free lane-wise addition in $\prod \mathbb{Z}/m_i\mathbb{Z}$.
    #[inline]
    pub fn add(self, rhs: Self) -> Self {
        let mut out = [0u8; 16];
        let mut i = 0;
        while i < 16 {
            let m = RNS_MODULI[i];
            let sum = (self.lanes[i] as u16) + (rhs.lanes[i] as u16);
            out[i] = (sum % m) as u8;
            i += 1;
        }
        Self { lanes: out }
    }

    /// Carry-free lane-wise multiplication in $\prod \mathbb{Z}/m_i\mathbb{Z}$.
    #[inline]
    pub fn mul(self, rhs: Self) -> Self {
        let mut out = [0u8; 16];
        let mut i = 0;
        while i < 16 {
            let m = RNS_MODULI[i];
            let prod = (self.lanes[i] as u16) * (rhs.lanes[i] as u16);
            out[i] = (prod % m) as u8;
            i += 1;
        }
        Self { lanes: out }
    }
}

/// Tropical $(\max, +)$ matrix-vector step followed by projective gauge normalization
/// $\pi(v)_i = v_i - \min_j v_j$, bounding state on $\mathbb{TP}^{N-1}$ with zero multiplications.
pub fn tropical_projective_step<const N: usize, const D: usize>(
    weights: &[[i64; D]; N],
    x: &[i64; D],
    out: &mut [i64; N],
) {
    let mut min_val = i64::MAX;
    let mut i = 0;
    while i < N {
        let mut acc = i64::MIN;
        let mut j = 0;
        while j < D {
            let cand = weights[i][j].saturating_add(x[j]);
            if cand > acc {
                acc = cand;
            }
            j += 1;
        }
        out[i] = acc;
        if acc < min_val {
            min_val = acc;
        }
        i += 1;
    }

    let mut i = 0;
    while i < N {
        out[i] -= min_val;
        i += 1;
    }
}
