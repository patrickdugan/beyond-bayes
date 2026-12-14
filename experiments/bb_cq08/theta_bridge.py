"""Typed export/cache bridge. Optional native Theta stays in the caller's runtime."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import numpy as np
from gym import Law, Population, Adapter, digest

def anchored_weights(base,decode,z,z0,conditioning):
    """Backend-agnostic: tensors retain dtype/device/autograd in the caller."""
    delta=decode(z,conditioning)-decode(z0,conditioning)
    if delta.shape!=base.shape:
        raise ValueError("decoded tensor shape differs from base")
    return base+delta

def canonical_json(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"))

def export(receipt,b,encoder,out,counts=(8192,2048,2048)):
    case=next(c for c in receipt["cases"] if c["bits"]==b)
    row=case["encoders"][encoder]
    mapping=np.frombuffer(bytes.fromhex(row["mapping_u8_hex"]),dtype=np.uint8)
    pop=Population(Law(12,6),mapping,b)
    assert pop.code_hash()==row["codebook_sha256"]
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(808)
    inputs=[];targets=[];splits=[];ids=[]
    # Sampling with replacement gives population-weighted examples within each
    # schedule split. Store duplicates as repeated indices, embed unique IDs.
    seen={}
    for split,count in zip(("train","dev","test"),counts):
        for idx in pop.sample(split,rng,count):
            key=pop.row_id(idx)
            txt=pop.text(idx)
            if key not in seen:
                seen[key]=txt
            inputs.append(txt);ids.append(key);splits.append(split)
            targets.append(pop.targets([idx])[0])
    assert all(not(set(x for x,s in zip(ids,splits) if s==a)&
                       set(x for x,s in zip(ids,splits) if s==b))
               for a,b in (("train","dev"),("train","test"),("dev","test")))
    context_path=out/"contexts.jsonl"
    context_path.write_text("".join(canonical_json({"row_id":k,"text":v})+"\n"
                           for k,v in sorted(seen.items())))
    np.savez_compressed(out/"targets.npz",row_ids=np.array(ids),split=np.array(splits),
                        targets=np.array(targets,dtype=np.float64))
    manifest={"schema":"cq08-embedding-export-v1","bits":b,"encoder":encoder,
              "codebook_sha256":pop.code_hash(),"contexts_sha256":sha256(context_path.read_bytes()).hexdigest(),
              "targets_sha256":sha256((out/"targets.npz").read_bytes()).hexdigest(),
              "counts":dict(zip(("train","dev","test"),counts)),
              "unique_contexts":len(seen),"sample_seed":808,
              "sampling":"with replacement, population mass conditional on schedule split",
              "input_contract":"T, retained mask, q and public n,j,b only"}
    (out/"manifest.json").write_text(canonical_json(manifest)+"\n")
    return manifest

def load_cache(folder,cache):
    folder=Path(folder)
    m=json.loads((folder/"manifest.json").read_text())
    for name,key in (("contexts.jsonl","contexts_sha256"),("targets.npz","targets_sha256")):
        if sha256((folder/name).read_bytes()).hexdigest()!=m[key]:
            raise ValueError("manifest mismatch")
    target=np.load(folder/"targets.npz",allow_pickle=False)
    arr=np.load(cache,allow_pickle=False)
    if str(arr["contexts_sha256"].item())!=m["contexts_sha256"]:
        raise ValueError("cache context manifest mismatch")
    keys=arr["row_ids"].tolist();emb=arr["embeddings"]
    if len(keys)!=len(set(keys)) or emb.ndim!=2 or len(emb)!=len(keys) or not np.isfinite(emb).all():
        raise ValueError("invalid embedding cache")
    expected={json.loads(line)["row_id"] for line in (folder/"contexts.jsonl").read_text().splitlines()}
    if set(keys)!=expected:
        raise ValueError("cache rows differ from exported contexts")
    index={key:i for i,key in enumerate(keys)}
    x=emb[[index[key] for key in target["row_ids"].tolist()]].astype(np.float64)
    x/=np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-12)
    return x,target["targets"],target["split"],m

def fit_cache(folder,cache,out,seed=101):
    x,y,split,manifest=load_cache(folder,cache)
    ids=np.flatnonzero(split=="train")
    rng=np.random.default_rng(seed)
    results={}
    params={}
    for arm,rank,steps in (("frozen",0,0),("head",0,512),("rank8",8,512)):
        model=Adapter(x.shape[1],rank,seed,width=256)
        batches=np.random.default_rng(seed+5000)
        for _ in range(steps):
            ix=batches.choice(ids,512,replace=True)
            model.update(x[ix],y[ix])
        results[arm]={s:float(np.mean(np.sum((model.forward(x[split==s])[0]-y[split==s])**2,axis=1)))
                      for s in ("train","dev","test")}
        for key,v in {"projection":model.proj,**model.params}.items():
            params[arm+"_"+key]=v
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/"adapter_weights.npz",**params)
    report={"schema":"cq08-cached-embedding-adapter-v1","manifest":manifest,
            "cache_sha256":sha256(Path(cache).read_bytes()).hexdigest(),
            "embedding_dim":x.shape[1],"seed":seed,"A_sampled":results,
            "theta_executed":False,"weights_sha256":sha256((out/"adapter_weights.npz").read_bytes()).hexdigest()}
    (out/"metrics.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="cmd",required=True)
    e=sub.add_parser("export");e.add_argument("--receipt",type=Path,required=True)
    e.add_argument("--bits",type=int,choices=(4,8),default=8)
    e.add_argument("--encoder",choices=("adaptive_prefix","learned_lookup"),default="adaptive_prefix")
    e.add_argument("--out",type=Path,required=True)
    f=sub.add_parser("fit-cache");f.add_argument("--dataset",type=Path,required=True)
    f.add_argument("--cache",type=Path,required=True);f.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.cmd=="export":
        r=export(json.loads(a.receipt.read_text()),a.bits,a.encoder,a.out)
    else:
        r=fit_cache(a.dataset,a.cache,a.out)
    print(json.dumps(r,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
