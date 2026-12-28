/* lattice.c — bit-exact C port of the Q2 lattice arm (q2_lattice.py).
 *
 * Pure int64 fixed-point carry-Adam transformer training, identical
 * arithmetic to the Python reference: same pinned init (int64 Q16 fixture
 * generated from q2_common.make_init), same LCG data, same batch order,
 * micro-batched per-sample gradient accumulation (integer addition is
 * exact, so accumulation order cannot change the result).
 *
 * Build host:  gcc -O2 -fwrapv -DHOST_BUILD lattice.c -lm -o lattice
 * Build MCU:   compiled inside the Arduino sketch (MCU_BUILD), init from
 *              the embedded fixture header, results in g_q1_results[].
 *
 * Compile with -fwrapv: the reference (numpy int64) wraps on overflow;
 * C must do the same. Right shifts of negative int64 are arithmetic on
 * gcc/clang for both aarch64/x86-64 and arm-none-eabi (documented
 * implementation-defined behaviour), matching numpy's >>.
 */
#include <stdint.h>
#include <string.h>
#include <math.h>

#ifndef V
#define V 32
#endif
#ifndef D
#define D 32
#endif
#ifndef H
#define H 4
#endif
#ifndef HD
#define HD 8
#endif
#ifndef TT
#define TT 16
#endif
#ifndef HID
#define HID 64
#endif
#define BATCH 8
#define NSEQ 512
#define QW 16
#define QG 24
#define B1Q 15099494
#define OM1Q 1677722
#define B2Q 16760439
#define OM2Q 16777
#define FINE (1 << (30 - QW))          /* 16384 */
#define MASKV (-30 << QW)
#ifndef SCQ
#define SCQ 23170
#endif
#ifndef NPARAM_ALLOC
#define NPARAM_ALLOC 10816
#endif

/* tensor offsets in the flat state arrays, sorted-key order:
   E, P, W1, W2, Wh, Wk, Wo, Wq, Wv, g1, g2  (== Python sorted(P)).
   Offsets/sizes are computed from the dims by init_offsets(). */
enum { TI_E, TI_P, TI_W1, TI_W2, TI_WH, TI_WK, TI_WO, TI_WQ, TI_WV, TI_G1, TI_G2 };
static int TOFF_[11], TSZ_[11], NPARAM_;
#define K_E TOFF_[TI_E]
#define K_P TOFF_[TI_P]
#define K_W1 TOFF_[TI_W1]
#define K_W2 TOFF_[TI_W2]
#define K_WH TOFF_[TI_WH]
#define K_WK TOFF_[TI_WK]
#define K_WO TOFF_[TI_WO]
#define K_WQ TOFF_[TI_WQ]
#define K_WV TOFF_[TI_WV]
#define K_G1 TOFF_[TI_G1]
#define K_G2 TOFF_[TI_G2]
static void init_offsets(void) {
    TSZ_[TI_E] = V * D;  TSZ_[TI_P] = TT * D;
    TSZ_[TI_W1] = D * HID; TSZ_[TI_W2] = HID * D; TSZ_[TI_WH] = D * V;
    TSZ_[TI_WK] = D * D; TSZ_[TI_WO] = D * D; TSZ_[TI_WQ] = D * D; TSZ_[TI_WV] = D * D;
    TSZ_[TI_G1] = D; TSZ_[TI_G2] = D;
    int acc = 0;
    for (int i = 0; i < 11; i++) { TOFF_[i] = acc; acc += TSZ_[i]; }
    NPARAM_ = acc;
}

static int64_t P_[NPARAM_ALLOC], M_[NPARAM_ALLOC], V_[NPARAM_ALLOC], R_[NPARAM_ALLOC], G_[NPARAM_ALLOC];

static int64_t tdiv64(int64_t a, int64_t b) { return a / b; }  /* C99: trunc toward zero == numpy tdiv */
static int64_t fdiv64(int64_t a, int64_t b) {                  /* floor division == numpy // */
    int64_t q = a / b, r = a % b;
    if (r != 0 && ((r < 0) != (b < 0))) q--;
    return q;
}

/* ---------- SHA-256 (standard implementation) ---------- */
typedef struct { uint32_t h[8]; uint64_t len; uint8_t buf[64]; int n; } sha256_ctx;
static const uint32_t SHAK[64] = {
 0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
 0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
 0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
 0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
 0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
 0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
 0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
 0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
#define RR(x,n) (((x)>>(n))|((x)<<(32-(n))))
static void sha_block(sha256_ctx *c, const uint8_t *p) {
    uint32_t w[64];
    for (int i = 0; i < 16; i++) w[i] = (uint32_t)p[4*i]<<24 | (uint32_t)p[4*i+1]<<16 | (uint32_t)p[4*i+2]<<8 | p[4*i+3];
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = RR(w[i-15],7)^RR(w[i-15],18)^(w[i-15]>>3);
        uint32_t s1 = RR(w[i-2],17)^RR(w[i-2],19)^(w[i-2]>>10);
        w[i] = w[i-16]+s0+w[i-7]+s1;
    }
    uint32_t a=c->h[0],b=c->h[1],d=c->h[3],e=c->h[4],f=c->h[5],g=c->h[6],h=c->h[7],cc=c->h[2];
    for (int i = 0; i < 64; i++) {
        uint32_t S1 = RR(e,6)^RR(e,11)^RR(e,25), ch = (e&f)^(~e&g);
        uint32_t t1 = h+S1+ch+SHAK[i]+w[i];
        uint32_t S0 = RR(a,2)^RR(a,13)^RR(a,22), mj = (a&b)^(a&cc)^(b&cc);
        uint32_t t2 = S0+mj;
        h=g; g=f; f=e; e=d+t1; d=cc; cc=b; b=a; a=t1+t2;
    }
    c->h[0]+=a;c->h[1]+=b;c->h[2]+=cc;c->h[3]+=d;c->h[4]+=e;c->h[5]+=f;c->h[6]+=g;c->h[7]+=h;
}
static void sha_init(sha256_ctx *c) {
    static const uint32_t H0[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    memcpy(c->h, H0, sizeof H0); c->len = 0; c->n = 0;
}
static void sha_update(sha256_ctx *c, const void *data, unsigned long n) {
    const uint8_t *p = (const uint8_t *)data;
    c->len += n;
    while (n) {
        unsigned long take = 64 - c->n; if (take > n) take = n;
        memcpy(c->buf + c->n, p, take); c->n += (int)take; p += take; n -= take;
        if (c->n == 64) { sha_block(c, c->buf); c->n = 0; }
    }
}
static void sha_final(sha256_ctx *c, uint8_t out[32]) {
    uint64_t bits = c->len * 8;
    uint8_t pad = 0x80; sha_update(c, &pad, 1);
    uint8_t z = 0; while (c->n != 56) sha_update(c, &z, 1);
    uint8_t lb[8]; for (int i = 0; i < 8; i++) lb[i] = (uint8_t)(bits >> (56 - 8*i));
    sha_update(c, lb, 8);
    for (int i = 0; i < 8; i++) { out[4*i] = c->h[i]>>24; out[4*i+1] = c->h[i]>>16; out[4*i+2] = c->h[i]>>8; out[4*i+3] = c->h[i]; }
}
static void state_checksum(char out17[17]) {
    sha256_ctx c; sha_init(&c);
    sha_update(&c, P_, (unsigned long)NPARAM_ * 8);   /* sorted-key order, row-major LE */
    uint8_t dig[32]; sha_final(&c, dig);
    static const char hx[] = "0123456789abcdef";
    for (int i = 0; i < 8; i++) { out17[2*i] = hx[dig[i]>>4]; out17[2*i+1] = hx[dig[i]&15]; }
    out17[16] = 0;
}

/* ---------- data: identical LCG to q2_common.make_data ----------
 * Sequences are regenerated on demand (one sequence = 2 LCG draws from a
 * continuous stream) instead of stored: saves 17 KB of MCU SRAM, values
 * are identical by construction. */
static void gen_seq(int idx, int16_t *out) {
    uint32_t s = 20261227u;
    for (int i = 0; i <= idx; i++) {
        s = (uint32_t)((1103515245ull * s + 12345ull) & 0x7fffffffull);
        int a = (int)(s % 32u);
        s = (uint32_t)((1103515245ull * s + 12345ull) & 0x7fffffffull);
        int b = (int)(s % 32u);
        if (i == idx) {
            out[0] = (int16_t)a; out[1] = (int16_t)b;
            for (int t = 2; t <= TT; t++)
                out[t] = (int16_t)((3 * out[t-1] + 5 * out[t-2] + 7) % V);
        }
    }
}

/* ---------- integer pieces, mirroring q2_lattice.py exactly ---------- */
static int64_t exp_int(int64_t x) {          /* e^x in Q16 for x Q16 <= 0 */
    int64_t u = (x * 94548) >> 16;
    int64_t n = u >> 16;
    int64_t f = u - (n << 16);
    int64_t z = (f * 45426) >> 16;
    int64_t ez = 13;
    static const int64_t C[7] = { 91, 546, 2731, 10923, 32768, 65536, 65536 };
    for (int i = 0; i < 7; i++) ez = ((ez * z) >> 16) + C[i];
    if (n < 0) { int64_t sh = -n; if (sh > 62) sh = 62; return ez >> sh; }
    { int64_t sh = n; if (sh > 62) sh = 62; return ez << sh; }
}
static void softmax_int(const int64_t *s, int64_t *out, int len) {
    int64_t m = s[0]; for (int i = 1; i < len; i++) if (s[i] > m) m = s[i];
    int64_t e[TT > V ? TT : V]; int64_t den = 0;
    for (int i = 0; i < len; i++) {
        int64_t sh = s[i] - m; if (sh < (-40 << QW)) sh = -40 << QW; if (sh > 0) sh = 0;
        e[i] = exp_int(sh); den += e[i];
    }
    for (int i = 0; i < len; i++) out[i] = (e[i] << QW) / den;   /* non-negative: // == / */
}
static int64_t rint_he(double x) {   /* round-half-to-even; newlib-nano lacks rint().
                                        Exact: the 2^52 add forces integer rounding in
                                        the default nearest-even mode (fdlibm trick). */
    static const double TWO52 = 4503599627370496.0;
    if (x >= 0.0) return (int64_t)((x + TWO52) - TWO52);
    return (int64_t)((x - TWO52) + TWO52);
}
/* LayerNorm forward for one row of D: returns out[D], cache xh[D], *rstd */
static void ln_fwd(const int64_t *x, const int64_t *g, int64_t *out, int32_t *xh, int64_t *rstd) {
    int64_t sum = 0; for (int i = 0; i < D; i++) sum += x[i];
    int64_t mu = fdiv64(sum, D);
    int64_t diff[D]; int64_t vs64 = 0;
    for (int i = 0; i < D; i++) { diff[i] = x[i] - mu; vs64 += diff[i] * diff[i]; }  /* int64 wrap == numpy */
    int64_t var = fdiv64(vs64, D);
    double r = 65536.0 / sqrt((double)var / 4294967296.0 + 1e-5);
    int64_t rs = rint_he(r);                              /* np.rint: half-to-even */
    *rstd = rs;
    for (int i = 0; i < D; i++) { xh[i] = (int32_t)((diff[i] * rs) >> 16); out[i] = ((int64_t)xh[i] * g[i]) >> 16; }
}
/* LayerNorm backward for one row: dy[D], cache xh[D], rstd, g[D] -> dx[D], dg_acc[D] */
static void ln_bwd(const int64_t *dy, const int32_t *xh, int64_t rstd, const int64_t *g,
                   int64_t *dx, int64_t *dg_acc) {
    int64_t dxh[D]; int64_t s1 = 0, s2 = 0;
    for (int i = 0; i < D; i++) { dg_acc[i] += (dy[i] * (int64_t)xh[i]) >> 16; dxh[i] = (dy[i] * g[i]) >> 16; }
    for (int i = 0; i < D; i++) { s1 += dxh[i]; s2 += (dxh[i] * (int64_t)xh[i]) >> 16; }
    for (int i = 0; i < D; i++) {
        int64_t inner = D * dxh[i] - s1 - ((xh[i] * s2) >> 16);
        dx[i] = fdiv64((inner * rstd) >> 16, D);
    }
}
/* C = (A[r x n] @ B[n x c]) >> shift, row-major */
static void mm(const int64_t *A, const int64_t *B, int64_t *C, int r, int n, int c) {
    for (int i = 0; i < r; i++)
        for (int j = 0; j < c; j++) {
            int64_t acc = 0;
            for (int k = 0; k < n; k++) acc += A[i*n+k] * B[k*c+j];
            C[i*c+j] = acc >> 16;
        }
}
/* C = (A[r x n]^T @ B[r x c]) >> 16 : used for weight gradients */
static void mm_at(const int64_t *A, const int64_t *B, int64_t *C, int r, int n, int c) {
    for (int i = 0; i < n; i++)
        for (int j = 0; j < c; j++) {
            int64_t acc = 0;
            for (int k = 0; k < r; k++) acc += A[k*n+i] * B[k*c+j];
            C[i*c+j] = acc >> 16;
        }
}
/* raw accumulate: C += A^T @ B with NO shift (shift applied once per step) */
static void mm_at_raw_acc(const int64_t *A, const int64_t *B, int64_t *C, int r, int n, int c) {
    for (int i = 0; i < n; i++)
        for (int j = 0; j < c; j++) {
            int64_t acc = 0;
            for (int k = 0; k < r; k++) acc += A[k*n+i] * B[k*c+j];
            C[i*c+j] += acc;
        }
}
/* accumulate version: C += (A^T @ B) >> 16 */
static void mm_at_acc(const int64_t *A, const int64_t *B, int64_t *C, int r, int n, int c) {
    for (int i = 0; i < n; i++)
        for (int j = 0; j < c; j++) {
            int64_t acc = 0;
            for (int k = 0; k < r; k++) acc += A[k*n+i] * B[k*c+j];
            C[i*c+j] += acc >> 16;
        }
}
/* C += (A[r x n] @ B[n x c]^T) >> 16 */
static void mm_bt_acc(const int64_t *A, const int64_t *B, int64_t *C, int r, int n, int c) {
    /* B is [c x n]; C[i][j] = sum_k A[i][k]*B[j][k] */
    for (int i = 0; i < r; i++)
        for (int j = 0; j < c; j++) {
            int64_t acc = 0;
            for (int k = 0; k < n; k++) acc += A[i*n+k] * B[j*n+k];
            C[i*c+j] += acc >> 16;
        }
}

/* ---------- per-sample forward + backward, accumulating into G_ ----------
 * Memory discipline (STM32U5 has 512 KB usable in the Arduino/Zephyr build):
 * buffers whose live ranges do not overlap share storage (da_ over a_,
 * dof_ over logits_, dh1_ over qf_, dpr_/dsc_ over sc_); several backward
 * tensors are produced row-wise instead of stored whole; pr_ is int32
 * (softmax outputs are in [0, 2^16] by construction) and the LayerNorm
 * caches xh are int32 (unit-variance rows, |xh| < 2^19). Every sharing is
 * across a dead range and every narrowing is range-proven, so the values
 * are bit-identical to the naive layout — the host checkpoint suite is
 * the check. */
static int64_t a_[TT][D], h1_[TT][D], h2_[TT][D];
static int32_t xh1_[TT][D], xh2_[TT][D];
static int64_t rstd1_[TT], rstd2_[TT];
static int64_t qf_[TT][D], kf_[TT][D], vf_[TT][D], of_[TT][D], a3_[TT][D];
static int64_t sc_[H][TT][TT];
static int32_t pr_[H][TT][TT];
static int64_t hid_[TT][HID], logits_[TT][V];
static int64_t da2row_[D], dhidrow_[HID], dh2row_[D], da1row_[D];
static int64_t dof_[TT][D], dqf_[TT][D], dkf_[TT][D], dvf_[TT][D];
static int64_t pvrow_[V], dlrow_[V];
#define da_  a_                                   /* dead after a3_ is formed */
#define dh1_ qf_                                  /* dead after the head loop */
#define dof_p ((int64_t(*)[D])logits_)            /* dead after the dl row loop */
#define dpr_p ((int64_t(*)[TT])((int64_t*)sc_))           /* sc_ dead after fwd softmax */
#define dsc_p ((int64_t(*)[TT])((int64_t*)sc_ + TT * TT))

static void sample_grad(const int16_t *x, const int16_t *y) {
    const int64_t *E = P_ + K_E, *PP = P_ + K_P;
    const int64_t *Wq = P_ + K_WQ, *Wk = P_ + K_WK, *Wv = P_ + K_WV, *Wo = P_ + K_WO;
    const int64_t *W1 = P_ + K_W1, *W2 = P_ + K_W2, *Wh = P_ + K_WH;
    const int64_t *g1 = P_ + K_G1, *g2 = P_ + K_G2;
    for (int t = 0; t < TT; t++)
        for (int d = 0; d < D; d++) a_[t][d] = E[x[t]*D+d] + PP[t*D+d];
    for (int t = 0; t < TT; t++) ln_fwd(a_[t], g1, h1_[t], xh1_[t], &rstd1_[t]);
    mm(&h1_[0][0], Wq, &qf_[0][0], TT, D, D);
    mm(&h1_[0][0], Wk, &kf_[0][0], TT, D, D);
    mm(&h1_[0][0], Wv, &vf_[0][0], TT, D, D);
    for (int h = 0; h < H; h++)
        for (int i = 0; i < TT; i++) {
            for (int j = 0; j < TT; j++) {
                int64_t acc = 0;
                for (int u = 0; u < HD; u++) acc += qf_[i][h*HD+u] * kf_[j][h*HD+u];
                int64_t sc = (acc >> 16);
                sc = (sc * SCQ) >> 16;
                sc_[h][i][j] = (j > i) ? MASKV : sc;
            }
            {   int64_t prow[TT];
                softmax_int(sc_[h][i], prow, TT);
                for (int j = 0; j < TT; j++) pr_[h][i][j] = (int32_t)prow[j];
            }
        }
    for (int t = 0; t < TT; t++)
        for (int h = 0; h < H; h++)
            for (int u = 0; u < HD; u++) {
                int64_t acc = 0;
                for (int j = 0; j < TT; j++) acc += (int64_t)pr_[h][t][j] * vf_[j][h*HD+u];
                of_[t][h*HD+u] = acc >> 16;
            }
    {   static int64_t tmp[TT][D];
        mm(&of_[0][0], Wo, &tmp[0][0], TT, D, D);
        for (int t = 0; t < TT; t++) for (int d = 0; d < D; d++) a_[t][d] += tmp[t][d];
    }
    for (int t = 0; t < TT; t++) ln_fwd(a_[t], g2, h2_[t], xh2_[t], &rstd2_[t]);
    mm(&h2_[0][0], W1, &hid_[0][0], TT, D, HID);
    for (int t = 0; t < TT; t++) for (int u = 0; u < HID; u++) if (hid_[t][u] < 0) hid_[t][u] = 0;
    {   static int64_t tmp[TT][D];
        mm(&hid_[0][0], W2, &tmp[0][0], TT, HID, D);
        for (int t = 0; t < TT; t++) for (int d = 0; d < D; d++) a3_[t][d] = a_[t][d] + tmp[t][d];
    }
    mm(&a3_[0][0], Wh, &logits_[0][0], TT, D, V);
    /* backward, row-wise where the Python op is row-separable */
    for (int t = 0; t < TT; t++) {
        softmax_int(logits_[t], pvrow_, V);
        for (int v = 0; v < V; v++) {
            int64_t oh = (v == y[t]) ? (1 << QW) : 0;
            dlrow_[v] = tdiv64((pvrow_[v] - oh) * 256, BATCH * TT);
        }
        for (int d = 0; d < D; d++) {
            int64_t acc = 0;
            for (int v = 0; v < V; v++) { G_[K_WH + d*V + v] += a3_[t][d] * dlrow_[v]; acc += dlrow_[v] * Wh[d*V + v]; }
            da_[t][d] = acc >> 16;
        }
    }
    mm_at_raw_acc(&hid_[0][0], &da_[0][0], G_ + K_W2, TT, HID, D);
    for (int t = 0; t < TT; t++) {
        for (int u = 0; u < HID; u++) {
            int64_t acc = 0;
            for (int d = 0; d < D; d++) acc += da_[t][d] * W2[u*D + d];
            dhidrow_[u] = (hid_[t][u] > 0) ? (acc >> 16) : 0;
        }
        for (int d = 0; d < D; d++)
            for (int u = 0; u < HID; u++) G_[K_W1 + d*HID + u] += h2_[t][d] * dhidrow_[u];
        for (int d = 0; d < D; d++) {
            int64_t acc = 0;
            for (int u = 0; u < HID; u++) acc += dhidrow_[u] * W1[d*HID + u];
            dh2row_[d] = acc >> 16;
        }
        ln_bwd(dh2row_, xh2_[t], rstd2_[t], g2, da2row_, G_ + K_G2);
        for (int d = 0; d < D; d++) da_[t][d] += da2row_[d];
    }
    mm_at_raw_acc(&of_[0][0], &da_[0][0], G_ + K_WO, TT, D, D);
    memset(dof_p, 0, TT * D * sizeof(int64_t));
    mm_bt_acc(&da_[0][0], Wo, &dof_p[0][0], TT, D, D);
    memset(dqf_, 0, sizeof dqf_); memset(dkf_, 0, sizeof dkf_); memset(dvf_, 0, sizeof dvf_);
    for (int h = 0; h < H; h++) {
        for (int i = 0; i < TT; i++)
            for (int j = 0; j < TT; j++) {
                int64_t acc = 0;
                for (int u = 0; u < HD; u++) acc += dof_p[i][h*HD+u] * vf_[j][h*HD+u];
                dpr_p[i][j] = acc >> 16;
            }
        for (int j = 0; j < TT; j++)
            for (int u = 0; u < HD; u++) {
                int64_t acc = 0;
                for (int i = 0; i < TT; i++) acc += (int64_t)pr_[h][i][j] * dof_p[i][h*HD+u];
                dvf_[j][h*HD+u] += acc >> 16;
            }
        for (int i = 0; i < TT; i++) {
            int64_t rowsum = 0;
            for (int j = 0; j < TT; j++) rowsum += (dpr_p[i][j] * (int64_t)pr_[h][i][j]) >> 16;
            for (int j = 0; j < TT; j++) {
                int64_t dsc = ((int64_t)pr_[h][i][j] * (dpr_p[i][j] - rowsum)) >> 16;
                dsc = tdiv64(dsc * SCQ, 65536);
                dsc_p[i][j] = (j > i) ? 0 : dsc;
            }
        }
        for (int i = 0; i < TT; i++)
            for (int u = 0; u < HD; u++) {
                int64_t acc = 0, acc2 = 0;
                for (int j = 0; j < TT; j++) {
                    acc += dsc_p[i][j] * kf_[j][h*HD+u];
                    acc2 += dsc_p[j][i] * qf_[j][h*HD+u];
                }
                dqf_[i][h*HD+u] += acc >> 16;
                dkf_[i][h*HD+u] += acc2 >> 16;
            }
    }
    mm_at_raw_acc(&h1_[0][0], &dqf_[0][0], G_ + K_WQ, TT, D, D);
    mm_at_raw_acc(&h1_[0][0], &dkf_[0][0], G_ + K_WK, TT, D, D);
    mm_at_raw_acc(&h1_[0][0], &dvf_[0][0], G_ + K_WV, TT, D, D);
    memset(dh1_, 0, sizeof dh1_);
    mm_bt_acc(&dqf_[0][0], Wq, &dh1_[0][0], TT, D, D);
    mm_bt_acc(&dkf_[0][0], Wk, &dh1_[0][0], TT, D, D);
    mm_bt_acc(&dvf_[0][0], Wv, &dh1_[0][0], TT, D, D);
    for (int t = 0; t < TT; t++) {
        ln_bwd(dh1_[t], xh1_[t], rstd1_[t], g1, da1row_, G_ + K_G1);
        for (int d = 0; d < D; d++) {
            int64_t tot = da_[t][d] + da1row_[d];
            G_[K_P + t*D + d] += tot;
            G_[K_E + x[t]*D + d] += tot;
        }
    }
}

static uint64_t isqrt64(uint64_t x) {
    if (x == 0) return 0;
    int bl = 64 - __builtin_clzll(x);
    uint64_t r = 1ull << ((bl + 1) / 2);
    uint64_t y = (r + x / r) / 2;
    while (y < r) { r = y; y = (r + x / r) / 2; }
    return r;
}

/* results ring: filled at each checkpoint */
struct q1_result { uint32_t step; char checksum[17]; uint64_t refused, applied; };
#ifdef MCU_BUILD
volatile uint32_t g_q1_progress = 0;
volatile uint32_t g_q1_done = 0;
struct q1_result g_q1_results[16];
int g_q1_nresults = 0;
#else
#include <stdio.h>
#include <stdlib.h>
#endif

static void train(int steps, int ckpt_every) {
    int64_t pow1 = (int64_t)1 << QG, pow2 = (int64_t)1 << QG;
    uint64_t refused = 0, applied = 0;
    for (int step = 1; step <= steps; step++) {
        memset(G_, 0, sizeof G_);
        {   static int16_t bx[BATCH][TT + 1];
            for (int j = 0; j < BATCH; j++) gen_seq(((step - 1) * BATCH + j) % NSEQ, bx[j]);
            for (int j = 0; j < BATCH; j++) sample_grad(bx[j], bx[j] + 1);
        }
        {   static const int WKEYS[7] = { TI_W1, TI_W2, TI_WH, TI_WK, TI_WO, TI_WQ, TI_WV };
            for (int w = 0; w < 7; w++) {
                int ti = WKEYS[w], off = TOFF_[ti], sz = TSZ_[ti];
                for (int i = 0; i < sz; i++) G_[off + i] = G_[off + i] >> 16;   /* raw products were accumulated in-place; shift once, after the full-batch sum, exactly like numpy's mm */
            }
        }
        pow1 = (pow1 * B1Q) >> QG; pow2 = (pow2 * B2Q) >> QG;
        int64_t bc1 = ((int64_t)1 << QG) - pow1, bc2 = ((int64_t)1 << QG) - pow2;
        for (int i = 0; i < NPARAM_; i++) {
            int64_t g = G_[i];
            M_[i] = (B1Q * M_[i] + OM1Q * g) >> QG;
            int64_t gs = g * g;
            int64_t v_old = (V_[i] * (B2Q >> 12)) >> 12;
            int64_t v_new = ((gs >> 8) * (OM2Q >> 12)) >> 12;
            V_[i] = v_old + v_new;
            int64_t a30 = tdiv64(M_[i] * ((int64_t)1 << 30), bc1);
            int64_t w = tdiv64(V_[i] << 16, bc2);
            int64_t s = (int64_t)isqrt64((uint64_t)w);
            int64_t upd = tdiv64(a30 * 3 * 65536, (s + 1) * 1000);
            int64_t tot = R_[i] + upd;
            int64_t step_q = tdiv64(tot, FINE);
            R_[i] = tot - step_q * FINE;
            if (step_q == 0 && upd != 0) refused++;
            if (step_q != 0) applied++;
            P_[i] -= step_q;
        }
#ifdef MCU_BUILD
        g_q1_progress = (uint32_t)step;
#endif
        if (ckpt_every && step % ckpt_every == 0) {
            char ck[17]; state_checksum(ck);
#ifdef MCU_BUILD
            if (g_q1_nresults < 16) {
                struct q1_result *r = &g_q1_results[g_q1_nresults++];
                r->step = (uint32_t)step; memcpy(r->checksum, ck, 17);
                r->refused = refused; r->applied = applied;
            }
#else
            printf("step %d checksum %s refused %llu applied %llu\n", step, ck,
                   (unsigned long long)refused, (unsigned long long)applied);
            fflush(stdout);
#endif
        }
    }
#ifdef MCU_BUILD
    g_q1_done = 1;
#endif
}

#ifdef HOST_BUILD
static void dump_debug(void) {
    FILE *f = fopen("init_q16.bin", "rb");
    if (!f || fread(P_, 8, NPARAM_, f) != (size_t)NPARAM_) { fprintf(stderr, "init fail\n"); exit(1); }
    fclose(f);
    memset(G_, 0, sizeof G_);
    {   static int16_t bx[BATCH][TT + 1];
        for (int j = 0; j < BATCH; j++) gen_seq(j, bx[j]);
        for (int j = 0; j < BATCH; j++) sample_grad(bx[j], bx[j] + 1);
    }
    {   static const int WKEYS[7] = { TI_W1, TI_W2, TI_WH, TI_WK, TI_WO, TI_WQ, TI_WV };
        for (int w = 0; w < 7; w++) {
            int ti = WKEYS[w], off = TOFF_[ti], sz = TSZ_[ti];
            for (int i = 0; i < sz; i++) G_[off + i] = G_[off + i] >> 16;
        }
    }
    FILE *o = fopen("c_G_step1.bin", "wb"); fwrite(G_, 8, NPARAM_, o); fclose(o);
    /* logits for sample 0: rerun forward pieces via a fresh single-sample grad is overkill;
       instead recompute forward by calling sample_grad on zeroed G and reading logits_ */
    memset(G_, 0, sizeof G_);
    {   static int16_t b0[TT + 1]; gen_seq(0, b0); sample_grad(b0, b0 + 1); }
    o = fopen("c_logits_s0.bin", "wb"); fwrite(logits_, 8, TT * V, o); fclose(o);
    printf("debug dumped\n");
}
int main(int argc, char **argv) {
    init_offsets();
    if (argc > 1 && strcmp(argv[1], "debug") == 0) { dump_debug(); return 0; }
    int steps = argc > 1 ? atoi(argv[1]) : 1000;
    const char *initfn = argc > 2 ? argv[2] : "init_q16.bin";
    const char *datafn = argc > 3 ? argv[3] : "data_seqs.bin";
    FILE *f = fopen(initfn, "rb");
    if (!f) { fprintf(stderr, "init file missing\n"); return 1; }
    if (fread(P_, 8, NPARAM_, f) != (size_t)NPARAM_) { fprintf(stderr, "init short\n"); return 1; }
    fclose(f);
    {   FILE *df = fopen(datafn, "rb");
        if (df) {
            static int64_t ref[NSEQ][TT + 1];
            if (fread(ref, 8, NSEQ * (TT + 1), df) == (size_t)(NSEQ * (TT + 1))) {
                int16_t one[TT + 1];
                for (int i = 0; i < NSEQ; i++) {
                    gen_seq(i, one);
                    for (int t = 0; t <= TT; t++)
                        if (ref[i][t] != one[t]) { fprintf(stderr, "DATA MISMATCH %d %d\n", i, t); return 1; }
                }
                printf("data generation verified vs q2_common.make_data\n");
            }
            fclose(df);
        }
    }
    train(steps, 100);
    return 0;
}
#endif

#ifdef MCU_BUILD
#include "init_q16.h"
void q1_setup_state(void) {
    init_offsets();
    memcpy(P_, INIT_Q16, (unsigned long)NPARAM_ * 8);
    memset(M_, 0, sizeof M_); memset(V_, 0, sizeof V_); memset(R_, 0, sizeof R_);
}
void q1_run(int steps) { train(steps, 100); }
#endif
