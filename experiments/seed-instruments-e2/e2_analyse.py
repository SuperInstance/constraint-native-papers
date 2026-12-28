import json, os, glob, itertools, urllib.request, mimetypes, uuid
import numpy as np
from PIL import Image, ImageDraw
OUT=os.path.expanduser("~/image-studio/ComfyUI/output/e2")
WORK=os.path.expanduser("~/e2-seed-array")
def embed(path):
    b=open(path,'rb').read(); boundary=uuid.uuid4().hex
    body=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{os.path.basename(path)}\"\r\nContent-Type: image/png\r\n\r\n").encode()+b+f"\r\n--{boundary}--\r\n".encode()
    req=urllib.request.Request("http://127.0.0.1:8077/embed/image",data=body,headers={"Content-Type":f"multipart/form-data; boundary={boundary}"})
    r=json.loads(urllib.request.urlopen(req,timeout=120).read())
    return r
sample=embed(sorted(glob.glob(OUT+"/*.png"))[0]); print("EMBED KEYS:",list(sample.keys()))
def getvec(r):
    for k in ("embedding","embeddings","vector","features"):
        if k in r:
            v=r[k]
            return np.array(v[0] if isinstance(v,list) and v and isinstance(v[0],list) else v,dtype=float)
    raise KeyError(str(r)[:300])
res={}
for tag in ("tight","loose","adversarial"):
    files=sorted(glob.glob(f"{OUT}/{tag}_*.png")); vecs=[]
    for f in files:
        vecs.append(getvec(embed(f))); print(tag,os.path.basename(f),vecs[-1].shape,flush=True)
    V=np.stack(vecs); Vn=V/np.linalg.norm(V,axis=1,keepdims=True)
    S=Vn@Vn.T; iu=np.triu_indices(len(V),1); dists=1-S[iu]
    res[tag]={"n":len(files),"mean_pairwise_cosine_distance":float(dists.mean()),"median_pairwise_cosine_distance":float(np.median(dists)),"min_pairwise":float(dists.min()),"max_pairwise":float(dists.max()),"centroid_norm":float(np.linalg.norm(Vn.mean(0)))}
    np.save(f"{WORK}/emb_{tag}.npy",V)
    # contact sheet 4x4
    thumbs=[Image.open(f).resize((256,256)) for f in files]
    sheet=Image.new("RGB",(1024,1024+0))
    d=ImageDraw.Draw(sheet)
    for i,t in enumerate(thumbs): sheet.paste(t,((i%4)*256,(i//4)*256))
    sheet.save(f"{WORK}/contact_{tag}.png")
json.dump(res,open(f"{WORK}/results.json","w"),indent=1)
print(json.dumps(res,indent=1))
