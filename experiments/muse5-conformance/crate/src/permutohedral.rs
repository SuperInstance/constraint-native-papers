
/// Decomposes a $D$-dimensional integer coordinate $x \in \mathbb{Z}^D$ into its enclosing
/// $A_D^*$ permutohedral simplex ($D + 1$ vertices) with exact integer barycentric weights.
///
/// Guarantees:
/// 1. $\sum_{k=0}^{D} w_k = D + 1$ with $w_k \ge 0$.
/// 2. $\sum_{k=0}^{D} w_k v^{(k)} = (D + 1) \cdot y$, where $y \in H_D$ is the canonical embedding.
pub fn permutohedral_simplex<const D: usize, const DP1: usize>(
    x: &[i64; D],
    vertices: &mut [[i64; DP1]; DP1],
    weights: &mut [i64; DP1],
) {
    assert!(DP1 == D + 1, "DP1 must equal D + 1");
    let step = DP1 as i64;

    // 1. Project x into zero-sum hyperplane H_D: \sum y_i = 0
    let mut y = [0i64; DP1];
    let mut prefix = 0i64;
    let mut i = 0;
    while i < D {
        y[i] = prefix - (i as i64) * x[i];
        prefix += x[i];
        i += 1;
    }
    y[D] = prefix;

    // 2. Round each coordinate to nearest multiple of `step` (half-up)
    let mut q = [0i64; DP1];
    let mut rem = [0i64; DP1];
    let mut q_sum = 0i64;
    let mut i = 0;
    while i < DP1 {
        let num = 2 * y[i] + step;
        let den = 2 * step;
        // Euclidean floor division for exact negative handling
        let mult = if num >= 0 {
            num / den
        } else {
            (num - den + 1) / den
        };
        q[i] = mult * step;
        rem[i] = y[i] - q[i];
        q_sum += mult;
        i += 1;
    }

    // 3. Greedy sum-zero balancing so \sum q_i = 0 and \sum rem_i = 0 identically
    let mut order = [0usize; DP1];
    let mut i = 0;
    while i < DP1 {
        order[i] = i;
        i += 1;
    }

    // Insertion sort indices by descending remainder (O(D^2) branch-predictable, zero alloc)
    let mut i = 1;
    while i < DP1 {
        let key = order[i];
        let mut j = i;
        while j > 0 && rem[order[j - 1]] < rem[key] {
            order[j] = order[j - 1];
            j -= 1;
        }
        order[j] = key;
        i += 1;
    }

    if q_sum > 0 {
        let mut k = 0;
        while k < (q_sum as usize) {
            let idx = order[D - k];
            q[idx] -= step;
            rem[idx] += step;
            k += 1;
        }
    } else if q_sum < 0 {
        let mut k = 0;
        while k < ((-q_sum) as usize) {
            let idx = order[k];
            q[idx] += step;
            rem[idx] -= step;
            k += 1;
        }
    }

    // Re-sort canonical remainders in descending order: rem[sigma[0]] >= ... >= rem[sigma[D]]
    let mut sigma = [0usize; DP1];
    let mut i = 0;
    while i < DP1 {
        sigma[i] = i;
        i += 1;
    }
    let mut i = 1;
    while i < DP1 {
        let key = sigma[i];
        let mut j = i;
        while j > 0 && rem[sigma[j - 1]] < rem[key] {
            sigma[j] = sigma[j - 1];
            j -= 1;
        }
        sigma[j] = key;
        i += 1;
    }

    // 4. Compute exact integer barycentric weights (summing to `step`)
    weights[0] = step - rem[sigma[0]] + rem[sigma[D]];
    let mut k = 1;
    while k < DP1 {
        weights[k] = rem[sigma[k - 1]] - rem[sigma[k]];
        k += 1;
    }

    // 5. Construct the D + 1 simplex vertices along the canonical permutohedral walk
    let mut v_curr = q;
    vertices[0] = v_curr;
    let mut k = 0;
    while k < D {
        let idx = sigma[k];
        v_curr[idx] += step;
        let mut j = 0;
        while j < DP1 {
            v_curr[j] -= 1;
            j += 1;
        }
        vertices[k + 1] = v_curr;
        k += 1;
    }
}
