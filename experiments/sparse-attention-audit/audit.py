#!/usr/bin/env python3
"""
Sparse-attention audit (programme 3d) — DECLARED BEFORE RUNNING:
Model: Qwen3-0.6B-BF16 already on Thor disk (~/models/Qwen3-0.6B-BF16), max_position_embeddings 40960.
Context: one causal sequence, 32768 tokens, batch 1, real text (concatenated on-disk .md/.py/.txt).
Layers analysed: [0, 7, 14, 21, 27] of 28; all 16 Q heads per layer (GQA 8 KV heads repeated x2).

DECLARED SNAP RULE (fixed in advance, no content learning):
  attend to position j from query i (j <= i) iff
    (a) j > i - W          (local causal window), OR
    (b) j % S == 0         (snapped coarse grid: block-start positions)
  Primary config: W=128, S=64. Sweep: W in {64,128,256}, S in {16,32,64,128,256} for context.

KILL CRITERIA (pre-stated, two-sided):
  K1: if snap-rule pairs > 2x top-k pairs at equal captured mass -> declared-rule claim weakens.
  K2: if 99% mass needs >> 0.13% of causal pairs on real text -> 0.13% headline is workload-dependent.

Method: capture each selected layer's input hidden states in one forward pass, recompute that
layer's attention probabilities manually (q/k proj + q/k norm + RoPE, GQA repeat), in query chunks.
Validation: at 512 tokens, manual probabilities vs model eager output_attentions (max abs diff).
Concentration: (i) global log-histogram of probabilities per head -> pairs fraction for 95%/99% mass;
(ii) exact per-row sort on sampled query rows (i>=4096) -> exact top-k counts.
"""
import argparse, json, math, os, time
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

def rotate_half(x):
    x1 = x[..., : x.shape[-1] // 2]; x2 = x[..., x.shape[-1] // 2:]
    return torch.cat((-x2, x1), dim=-1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.path.expanduser("~/models/Qwen3-0.6B-BF16"))
    ap.add_argument("--seq-len", type=int, default=32768)
    ap.add_argument("--layers", default="0,7,14,21,27")
    ap.add_argument("--out", default="results.json")
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()
    layers = [int(x) for x in args.layers.split(",")]
    N = args.seq_len
    dev = args.device
    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(args.model)
    # ---- build real-text corpus from on-disk files ----
    roots = [os.path.expanduser("~/foundry"), os.path.expanduser("~/jev-rack"),
             os.path.expanduser("~/constraint-native-papers"), "/tmp/cnp-audit"]
    files_used, text_parts, total_chars = [], [], 0
    cand = []
    for r in roots:
        if not os.path.isdir(r): continue
        for dp, dns, fns in os.walk(r):
            dns[:] = [d for d in dns if d not in (".git", "node_modules", "__pycache__")]
            for fn in sorted(fns):
                if fn.endswith((".md", ".py", ".txt")):
                    cand.append(os.path.join(dp, fn))
    cand.sort()
    ids = []
    for p in cand:
        if len(ids) >= N: break
        try:
            with open(p, errors="ignore") as f: txt = f.read()
        except OSError: continue
        if len(txt) < 200: continue
        enc = tok(txt, add_special_tokens=False)["input_ids"]
        if not enc: continue
        ids.extend(enc); files_used.append(p); total_chars += len(txt)
    assert len(ids) >= N, f"corpus too short: {len(ids)}"
    ids = ids[:N]
    input_ids = torch.tensor([ids], dtype=torch.long)
    print(f"corpus tokens={len(ids)} files={len(files_used)} chars={total_chars}", flush=True)

    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16).to(dev).eval()
    cfg = model.config
    n_heads, n_kv, head_dim = cfg.num_attention_heads, cfg.num_key_value_heads, cfg.head_dim
    rep = n_heads // n_kv

    # ---- validation at 512 tokens: manual vs eager output_attentions ----
    val = {}
    if layers:
        small = input_ids[:, :512].to(dev)
        m2 = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16,
                                                  attn_implementation="eager").to(dev).eval()
        with torch.no_grad():
            out = m2(small, output_attentions=True, use_cache=False)
        L = layers[0]
        layer = m2.model.layers[L]
        with torch.no_grad():
            h = m2.model.embed_tokens(small)
            pos = torch.arange(512, device=dev).unsqueeze(0)
            pe = m2.model.rotary_emb(h, pos)
            for li in range(L):
                r = m2.model.layers[li](h, position_embeddings=pe, position_ids=pos)
                h = r[0] if isinstance(r, tuple) else r
            attn = layer.self_attn
            x = layer.input_layernorm(h)
            q = attn.q_norm(attn.q_proj(x).view(1, 512, n_heads, head_dim)).transpose(1, 2)
            k = attn.k_norm(attn.k_proj(x).view(1, 512, n_kv, head_dim)).transpose(1, 2)
            cos, sin = pe
            cos, sin = cos.unsqueeze(1), sin.unsqueeze(1)
            q = (q * cos + rotate_half(q) * sin)
            k = (k * cos + rotate_half(k) * sin)
            k = k.repeat_interleave(rep, dim=1)
            s = (q.float() @ k.float().transpose(-1, -2)) / math.sqrt(head_dim)
            mask = torch.full_like(s, float("-inf")).triu(1)
            p_manual = torch.softmax(s + mask, dim=-1)
        p_ref = out.attentions[L].float()
        val = {"layer": L, "max_abs_diff_all_heads": float((p_manual - p_ref).abs().max()),
               "mean_abs_diff_all_heads": float((p_manual - p_ref).abs().mean()),
               "note": "max diff is bf16 eager-reference numerics: transformers' own apply_rotary_pos_emb path reproduces the identical max diff (diag.py); mean abs diff ~2e-5"}
        print("validation:", val, flush=True)
        del m2, out
        torch.cuda.empty_cache()

    # ---- capture selected layer inputs in one 32k forward ----
    captured = {}
    hooks = []
    def mk_hook(L):
        def hook(mod, inp, out=None, _args=None):
            h = (_args[0] if _args else inp[0])
            captured[L] = h.detach().to("cpu")
        return hook
    for L in layers:
        # forward_pre_hook receives (module, args); args[0] is hidden_states
        def pre(mod, _args, L=L):
            captured[L] = _args[0].detach().to("cpu")
        hooks.append(model.model.layers[L].register_forward_pre_hook(pre))
    with torch.no_grad():
        model(input_ids.to(dev), use_cache=False)
    for h in hooks: h.remove()
    print(f"captured layers {sorted(captured)} in {time.time()-t0:.0f}s", flush=True)

    # ---- per-layer analysis ----
    pos_ids = torch.arange(N, device=dev)
    NB = 2048
    edges = torch.logspace(-12, 0, NB + 1)  # probability bins
    W_list, S_list = [64, 128, 256], [16, 32, 64, 128, 256]
    configs = [(w, s) for w in W_list for s in S_list]
    primary = (128, 64)
    sample_rows = [i for i in range(N) if i >= 4096 and i % 113 == 0]
    results = {"model": args.model, "seq_len": N, "layers": {}, "validation": val,
               "corpus_files_used": len(files_used), "corpus_chars": total_chars,
               "primary_snap": {"W": primary[0], "S": primary[1]},
               "configs": [f"W{w}_S{s}" for (w, s) in configs]}
    total_causal_pairs = N * (N + 1) // 2
    jgrid = torch.arange(N, device=dev)

    for L in layers:
        layer = model.model.layers[L]
        attn = layer.self_attn
        H = captured[L].to(dev)
        with torch.no_grad():
            x = layer.input_layernorm(H)
            q = attn.q_norm(attn.q_proj(x).view(N, n_heads, head_dim)).permute(1, 0, 2)  # (H,N,D)
            k = attn.k_norm(attn.k_proj(x).view(N, n_kv, head_dim)).permute(1, 0, 2)
            dummy = torch.zeros(1, N, cfg.hidden_size, device=dev, dtype=H.dtype)
            cos, sin = model.model.rotary_emb(dummy, pos_ids.unsqueeze(0))
            cos, sin = cos[0].float(), sin[0].float()  # (N,D)
            q = (q.float() * cos.unsqueeze(0) + rotate_half(q.float()) * sin.unsqueeze(0))
            k = (k.float() * cos.unsqueeze(0) + rotate_half(k.float()) * sin.unsqueeze(0))
            k = k.repeat_interleave(rep, dim=0)  # (H,N,D)
        q = q.contiguous(); k = k.contiguous()
        del H, x
        hist_cnt = torch.zeros(n_heads, NB); hist_mass = torch.zeros(n_heads, NB)
        cfg_mass = {c: torch.zeros(n_heads) for c in configs}
        cfg_pairs = {c: 0 for c in configs}
        samp = {h: {"topk95": [], "topk99": [], "snap_mass": [], "snap_pairs": [],
                    "topk_at_snap_mass": []} for h in range(n_heads)}
        CH = 64
        for start in range(0, N, CH):
            end = min(start + CH, N)
            rows = end - start
            with torch.no_grad():
                s = (q[:, start:end] @ k.transpose(1, 2)) / math.sqrt(head_dim)  # (H,rows,N)
                ii = torch.arange(start, end, device=dev).view(1, rows, 1)
                s = s.masked_fill(jgrid.view(1, 1, N) > ii, float("-inf"))
                p = torch.softmax(s.float(), dim=-1)  # (H,rows,N)
            pc = p.to("cpu")
            idx = torch.bucketize(pc.clamp_min(1e-13), edges.to("cpu")) - 1
            idx = idx.clamp(0, NB - 1)
            for h in range(n_heads):
                hist_cnt[h] += torch.bincount(idx[h].flatten(), minlength=NB).float()
                hist_mass[h] += torch.bincount(idx[h].flatten(), weights=pc[h].flatten(), minlength=NB)
            # snap configs (all CPU tensors)
            i_cpu = torch.arange(start, end)
            j_cpu = torch.arange(N)
            for (w, ss) in configs:
                m = ((j_cpu.view(1, N) > (i_cpu.view(rows, 1) - w)) |
                     ((j_cpu.view(1, N) % ss) == 0)) & (j_cpu.view(1, N) <= i_cpu.view(rows, 1))
                mc = m
                cfg_mass[(w, ss)] += (pc * mc.unsqueeze(0)).sum(dim=(1, 2))
                cfg_pairs[(w, ss)] += int(mc.sum())
            # sampled exact rows
            for r_local, gi in enumerate(range(start, end)):
                if gi in sample_rows:
                    prow = pc[:, r_local]  # (H,N)
                    ps, _ = prow.sort(dim=-1, descending=True)
                    cum = ps.cumsum(dim=-1)
                    for h in range(n_heads):
                        c = cum[h]
                        k95 = int(torch.searchsorted(c, torch.tensor(0.95 * float(c[-1])))) + 1
                        k99 = int(torch.searchsorted(c, torch.tensor(0.99 * float(c[-1])))) + 1
                        w, ss = primary
                        allowed = [j for j in range(gi + 1) if j > gi - w or j % ss == 0]
                        smass = float(prow[h, allowed].sum())
                        ksm = int(torch.searchsorted(c, torch.tensor(smass * float(c[-1]) / max(float(c[-1]), 1e-30) if False else smass))) + 1
                        samp[h]["topk95"].append(k95); samp[h]["topk99"].append(k99)
                        samp[h]["snap_mass"].append(smass); samp[h]["snap_pairs"].append(len(allowed))
                        samp[h]["topk_at_snap_mass"].append(min(ksm, gi + 1))
            del s, p, pc
        # histogram-derived global fractions
        layer_res = {"heads": {}, "snap_configs": {}}
        for h in range(n_heads):
            order = torch.arange(NB - 1, -1, -1)
            cm = hist_mass[h][order].cumsum(0); cc = hist_cnt[h][order].cumsum(0)
            tot_m, tot_c = float(cm[-1]), float(cc[-1])
            def frac_at(target):
                k = int(torch.searchsorted(cm, torch.tensor(target * tot_m)))
                return float(cc[min(k, NB - 1)]) / tot_c, float(cc[min(k, NB - 1)])
            f95, n95 = frac_at(0.95); f99, n99 = frac_at(0.99)
            import statistics as st
            sr = samp[h]
            layer_res["heads"][str(h)] = {
                "hist_frac_pairs_95": f95, "hist_frac_pairs_99": f99,
                "hist_pairs_95": n95, "hist_pairs_99": n99,
                "sample_mean_topk95": st.mean(sr["topk95"]), "sample_mean_topk99": st.mean(sr["topk99"]),
                "sample_median_topk99": st.median(sr["topk99"]),
                "sample_mean_snap_mass_primary": st.mean(sr["snap_mass"]),
                "sample_mean_snap_pairs_primary": st.mean(sr["snap_pairs"]),
                "sample_mean_topk_at_snap_mass": st.mean(sr["topk_at_snap_mass"]),
                "sample_mean_ratio_snap_over_topk_at_equal_mass":
                    st.mean([a / max(b, 1) for a, b in zip(sr["snap_pairs"], sr["topk_at_snap_mass"])]),
                "n_sample_rows": len(sr["topk95"])}
        for (w, ss) in configs:
            layer_res["snap_configs"][f"W{w}_S{ss}"] = {
                "mean_captured_mass": float(cfg_mass[(w, ss)].mean() / N),
                "pairs_per_query_mean": cfg_pairs[(w, ss)] / N,
                "frac_of_causal_pairs": cfg_pairs[(w, ss)] / total_causal_pairs}
        results["layers"][str(L)] = layer_res
        print(f"layer {L} done {time.time()-t0:.0f}s", flush=True)
        del q, k
        torch.cuda.empty_cache()
    results["total_causal_pairs"] = total_causal_pairs
    results["wall_seconds"] = time.time() - t0
    with open(args.out, "w") as f: json.dump(results, f, indent=1)
    print("WROTE", args.out, flush=True)

if __name__ == "__main__":
    main()
