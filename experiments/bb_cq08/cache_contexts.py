"""Offline Qwen context embedding cache for CQ08. Requires local torch/transformers."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os

import numpy as np

def file_sha(path):
    h=sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()

def verify_inventory(root,manifest):
    root=Path(root);manifest=Path(manifest)
    entries=json.loads(manifest.read_text())["files"]
    expected={}
    for e in entries:
        rel=Path(e["path"])
        if rel.is_absolute() or ".." in rel.parts or not rel.parts:
            raise ValueError("unsafe inventory path")
        name=rel.as_posix()
        digest=e["sha256"].lower()
        if name in expected or len(digest)!=64:
            raise ValueError("bad or duplicate manifest entry")
        expected[name]=digest
    actual={x.relative_to(root).as_posix() for x in root.rglob("*")
            if x.is_file() and x.resolve()!=manifest.resolve()}
    if not expected or actual!=set(expected):
        raise ValueError("model inventory mismatch")
    for name,digest in expected.items():
        if file_sha(root/name)!=digest:
            raise ValueError("model hash mismatch: "+name)
    return file_sha(manifest)

def contexts(folder):
    folder=Path(folder)
    m=json.loads((folder/"manifest.json").read_text())
    path=folder/"contexts.jsonl"
    if file_sha(path)!=m["contexts_sha256"]:
        raise ValueError("context manifest mismatch")
    rows=[json.loads(x) for x in path.read_text().splitlines()]
    if not rows or any(set(r)!={"row_id","text"} for r in rows):
        raise ValueError("unexpected context fields")
    ids=[r["row_id"] for r in rows]
    if len(ids)!=len(set(ids)):
        raise ValueError("duplicate context IDs")
    import re
    for row in rows:
        match=re.fullmatch(r"CQ08 n=([0-9]+) j=([0-9]+) b=([0-9]+) T=([0-9]+) retained=([0-9a-f]+) q=([0-9]+)",row["text"])
        if not match:
            raise ValueError("illegal context text")
        n,j,b,t,mask,q=match.groups()
        n,j,b,t,mask,q=int(n),int(j),int(b),int(t),int(mask,16),int(q)
        if (n,j,b)!=(12,6,m["bits"]) or t>=1<<b or mask>=1<<n or mask.bit_count()!=n-j or q>j:
            raise ValueError("context outside frozen contract")
        key=sha256((m["codebook_sha256"]+":"+row["text"]).encode()).hexdigest()
        if key!=row["row_id"]:
            raise ValueError("row identity mismatch")
    return m,ids,[r["text"] for r in rows]

def run(a):
    os.environ["HF_HUB_OFFLINE"]="1";os.environ["TRANSFORMERS_OFFLINE"]="1"
    checkpoint_hash=verify_inventory(a.checkpoint,a.inventory)
    manifest,ids,text=contexts(a.dataset)
    import torch
    from transformers import AutoTokenizer,AutoModel
    if a.device!="cpu" and not os.environ.get("VRAMORAMA_LEASE"):
        raise RuntimeError("GPU cache generation requires an admitted local lease; CPU is the default")
    torch.set_num_threads(2)
    tok=AutoTokenizer.from_pretrained(str(a.checkpoint),local_files_only=True,
                                     trust_remote_code=False,padding_side="left")
    model=AutoModel.from_pretrained(str(a.checkpoint),local_files_only=True,
              trust_remote_code=False,dtype=torch.float32,attn_implementation="eager").eval().requires_grad_(False).to(a.device)
    embeddings=[]
    with torch.inference_mode():
        for start in range(0,len(text),a.batch):
            batch=tok(text[start:start+a.batch],padding=True,truncation=False,return_tensors="pt")
            batch={k:v.to(a.device) for k,v in batch.items()}
            v=model(**batch,use_cache=False).last_hidden_state[:,-1].float()
            if a.dim is not None:
                if not 0<a.dim<=v.shape[1]:
                    raise ValueError("embedding dimension outside model output")
                v=v[:,:a.dim]
            v=torch.nn.functional.normalize(v,dim=1)
            if not torch.isfinite(v).all():
                raise ValueError("nonfinite embedding")
            embeddings.append(v.cpu().numpy())
    emb=np.concatenate(embeddings)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.suffix!=".npz":
        raise ValueError("output must be .npz")
    np.savez_compressed(a.out,row_ids=np.array(ids),embeddings=emb,
                       contexts_sha256=np.array(manifest["contexts_sha256"]))
    provenance={"schema":"cq08-offline-context-cache-v1","model_id":a.model_id,
                "model_revision":a.model_revision,"checkpoint_inventory_sha256":checkpoint_hash,
                "contexts_sha256":manifest["contexts_sha256"],"cache_sha256":file_sha(a.out),
                "rows":len(ids),"dim":emb.shape[1],"dtype":str(emb.dtype),"device":a.device,
                "pooling":"left padding; last token; optional prefix slice; L2-normalized",
                "prompt":"canonical legal context only","torch":torch.__version__}
    a.out.with_suffix(".provenance.json").write_text(json.dumps(provenance,indent=2,sort_keys=True)+"\n")
    return provenance

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",type=Path,required=True);p.add_argument("--checkpoint",type=Path,required=True)
    p.add_argument("--inventory",type=Path,required=True);p.add_argument("--model-id",default="Qwen/Qwen3-Embedding-0.6B")
    p.add_argument("--model-revision",required=True);p.add_argument("--device",default="cpu",choices=("cpu","cuda"))
    p.add_argument("--batch",type=int,default=32);p.add_argument("--dim",type=int)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.batch<1:
        p.error("batch must be positive")
    print(json.dumps(run(a),indent=2,sort_keys=True))

if __name__=="__main__":
    main()
