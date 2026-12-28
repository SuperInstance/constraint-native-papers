# E3 PRE-STATE (written before any run)
SIZE: M · Predicted ~55 min; actual elapsed ~2h50m (24 runs x ~40-60s on shared Thor llama-server + embed/classify passes + excavation + push). Actual: TBD.
CLAIM (pre-stated, from task): >=3 excavated assumptions present semantically in >=20/24 runs, NOT stated in the question, that no single run stated AS assumptions; at least one genuinely load-bearing under scrutiny.
KILL: invariant core contains only restatements of the question's own premises.
MODEL: llama-server :8001 Qwen3-Coder-30B-A3B-Instruct (Thor), temp 0.8 fixed, max_tokens 700.
SEEDS DECLARED IN ADVANCE: 1..24 (run i uses seed i).
EMBEDDINGS: jev-rack has NO text embedder (cards checked: I-JEPA image, V-JEPA2 video, intuition judge only) -> ollama /api/embed qwen3.5:9b; fallback llama3.2:3b; fallback token-overlap. Weaker instrument stated in RESULTS if fallback used.
QUESTION (verbatim, fixed): see prompt.txt
