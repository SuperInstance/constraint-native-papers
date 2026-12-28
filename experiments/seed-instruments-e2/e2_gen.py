import json, time, urllib.request, os
BASE="http://127.0.0.1:8188"
PROMPTS={
 "tight":"A red wooden fishing boat with white trim moored at a weathered wooden dock in Sitka harbor at dawn, calm water with mirror reflections, a bald eagle perched on the dock piling in the foreground, soft golden morning light, snow-capped mountains in the background, photorealistic, shot on a 35mm lens, centered composition",
 "loose":"harbor at dawn",
 "adversarial":"The captain receiving the award on the deck after the big catch",
}
SEEDS=list(range(1000,1016))
def wf(prompt,seed,tag):
    return {"3":{"class_type":"KSampler","inputs":{"seed":seed,"steps":20,"cfg":7.0,"sampler_name":"euler","scheduler":"normal","denoise":1.0,"model":["4",0],"positive":["6",0],"negative":["7",0],"latent_image":["5",0]}},
    "4":{"class_type":"CheckpointLoaderSimple","inputs":{"ckpt_name":"sd_xl_base_1.0.safetensors"}},
    "5":{"class_type":"EmptyLatentImage","inputs":{"width":768,"height":768,"batch_size":1}},
    "6":{"class_type":"CLIPTextEncode","inputs":{"text":prompt,"clip":["4",1]}},
    "7":{"class_type":"CLIPTextEncode","inputs":{"text":"","clip":["4",1]}},
    "8":{"class_type":"VAEDecode","inputs":{"samples":["3",0],"vae":["4",2]}},
    "9":{"class_type":"SaveImage","inputs":{"filename_prefix":f"e2/{tag}","images":["8",0]}}}
def post(path,data):
    req=urllib.request.Request(BASE+path,data=json.dumps(data).encode(),headers={"Content-Type":"application/json"})
    return json.loads(urllib.request.urlopen(req).read())
done={}
t0=time.time()
for tag,prompt in PROMPTS.items():
    for seed in SEEDS:
        r=post("/prompt",{"prompt":wf(prompt,seed,f"{tag}_{seed}")})
        pid=r["prompt_id"]
        while True:
            time.sleep(3)
            h=json.loads(urllib.request.urlopen(f"{BASE}/history/{pid}").read())
            if pid in h:
                fn=h[pid]["outputs"]["9"]["images"][0]["filename"]
                done[f"{tag}_{seed}"]=fn; print(tag,seed,fn,round(time.time()-t0),flush=True); break
json.dump(done,open(os.path.expanduser("~/e2-seed-array/manifest.json"),"w"),indent=1)
print("ALL DONE",round(time.time()-t0))
