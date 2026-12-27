import json, random, time, urllib.request, os
OUT=os.path.expanduser("~/relam-exp/cache.jsonl")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
rng=random.Random(20261227)
ops=[("add","a + b"),("subtract","a - b"),("multiply","a * b"),("divide","a / b if b else None"),
("square","x * x"),("cube","x ** 3"),("negate","-x"),("double","2 * x"),("half","x / 2"),
("maximum","max(a, b)"),("minimum","min(a, b)"),("absolute","abs(x)"),("increment","x + 1"),
("decrement","x - 1"),("average","(a + b) / 2"),("clamp","max(lo, min(hi, x))"),
("is_even","x % 2 == 0"),("is_positive","x > 0"),("factorial_hint","product of 1..n"),("reverse_str","s[::-1]")]
names=["alpha","bravo","charlie","delta","echo","foxtrot","golf","hotel","india","juliet",
"klaxon","lima","mango","november","oscar","papa","quebec","romeo","sierra","tango"]
prompts=[]
for b in range(8):
    for j in range(20):
        op, hint = ops[rng.randrange(len(ops))]
        nm = names[rng.randrange(len(names))] + f"_{b}{j}"
        style = rng.choice(["Code only.","Return only the function.","No explanation, code only.","One function, code only."])
        prompts.append(f"Write a Python function named {nm} that computes {op} ({hint}). {style}")
assert len(prompts)==160 and len(set(prompts))==160
done=0
if os.path.exists(OUT):
    done=sum(1 for _ in open(OUT))
print("resuming at",done,flush=True)
with open(OUT,"a") as f:
    for i,p in enumerate(prompts):
        if i<done: continue
        body=json.dumps({"model":"Qwen3-Coder-30B-A3B-Instruct","messages":[{"role":"user","content":p}],
                         "temperature":0,"max_tokens":80}).encode()
        req=urllib.request.Request("http://localhost:8001/v1/chat/completions",data=body,
                                     headers={"Content-Type":"application/json"})
        t0=time.time()
        with urllib.request.urlopen(req,timeout=300) as r:
            d=json.load(r)
        rec={"idx":i,"block":i//20,"pos":i%20,"prompt":p,
             "text":d["choices"][0]["message"]["content"],
             "gamma":d["usage"]["completion_tokens"],
             "prompt_tokens":d["usage"]["prompt_tokens"],
             "finish":d["choices"][0].get("finish_reason"),
             "wall_s":round(time.time()-t0,3)}
        f.write(json.dumps(rec)+"\n"); f.flush()
        if i%20==0: print(i, rec["gamma"], flush=True)
        time.sleep(0.2)
print("DONE", sum(1 for _ in open(OUT)))
