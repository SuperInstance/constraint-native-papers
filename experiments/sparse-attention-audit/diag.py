import torch, math, os
from transformers import AutoModelForCausalLM, AutoTokenizer
def rotate_half(x):
    x1 = x[..., : x.shape[-1] // 2]; x2 = x[..., x.shape[-1] // 2:]
    return torch.cat((-x2, x1), dim=-1)
dev="cuda"; N=512
tok = AutoTokenizer.from_pretrained(os.path.expanduser("~/models/Qwen3-0.6B-BF16"))
txt = open(os.path.expanduser("~/foundry/README.md"), errors="ignore").read() if os.path.exists(os.path.expanduser("~/foundry/README.md")) else "The quick brown fox jumps over the lazy dog. " * 200
ids = torch.tensor([tok(txt, add_special_tokens=False)["input_ids"][:N]], device=dev)
if ids.shape[1] < N:
    ids = torch.cat([ids, ids[:, :N-ids.shape[1]]], dim=1)
m = AutoModelForCausalLM.from_pretrained(os.path.expanduser("~/models/Qwen3-0.6B-BF16"), dtype=torch.bfloat16, attn_implementation="eager").to(dev).eval()
cfg = m.config; H, KV, D = cfg.num_attention_heads, cfg.num_key_value_heads, cfg.head_dim; rep = H//KV
with torch.no_grad():
    out = m(ids, output_attentions=True, use_cache=False)
    layer = m.model.layers[0]; attn = layer.self_attn
    h = m.model.embed_tokens(ids)
    pos = torch.arange(N, device=dev).unsqueeze(0)
    cos, sin = m.model.rotary_emb(h, pos)
    x = layer.input_layernorm(h)
    q = attn.q_norm(attn.q_proj(x).view(1, N, H, D)).transpose(1, 2)
    k = attn.k_norm(attn.k_proj(x).view(1, N, KV, D)).transpose(1, 2)
    q = (q * cos.unsqueeze(1) + rotate_half(q) * sin.unsqueeze(1))
    k = (k * cos.unsqueeze(1) + rotate_half(k) * sin.unsqueeze(1))
    k = k.repeat_interleave(rep, dim=1)
    s = (q.float() @ k.float().transpose(-1, -2)) / math.sqrt(D)
    s = s.masked_fill(torch.ones(N, N, device=dev, dtype=torch.bool).triu(1), float("-inf"))
    p = torch.softmax(s, dim=-1)
ref = out.attentions[0].float()
d = (p - ref).abs()
print("per-head max diff:", [round(float(d[0,hh].max()),4) for hh in range(H)])
print("mean diff:", float(d.mean()), "p max:", float(p.max()), "ref max:", float(ref.max()))
print("argmax row agree frac:", float((p.argmax(-1)==ref.argmax(-1)).float().mean()))
# try transformers' own apply_rotary
try:
    from transformers.models.qwen3.modeling_qwen3 import apply_rotary_pos_emb
    q2 = attn.q_norm(attn.q_proj(x).view(1, N, H, D)).transpose(1, 2)
    k2 = attn.k_norm(attn.k_proj(x).view(1, N, KV, D)).transpose(1, 2)
    q2, k2 = apply_rotary_pos_emb(q2, k2, cos, sin)
    k2 = k2.repeat_interleave(rep, dim=1)
    s2 = (q2.float() @ k2.float().transpose(-1, -2)) / math.sqrt(D)
    s2 = s2.masked_fill(torch.ones(N, N, device=dev, dtype=torch.bool).triu(1), float("-inf"))
    p2 = torch.softmax(s2, dim=-1)
    print("apply_rotary_pos_emb max diff:", float((p2-ref).abs().max()))
except Exception as e:
    print("apply import fail:", e)
