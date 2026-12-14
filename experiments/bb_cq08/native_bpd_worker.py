"""Optional native BPD/Theta worker for CQ08. External local checkpoint required.

One arm per process. Only the sampled decoder approximation A is optimized.
No native model is downloaded or claimed to have run in Beyond Bayes CI.
"""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import subprocess
import sys
import time
import numpy as np
from theta_bridge import load_cache
from cache_contexts import file_sha

BPD_COMMIT="d5e4f666eda5a9f0ed7466fda692009ba0cf6f50"
WIDTH=256

def init_numpy(dim,seed):
    rng=np.random.default_rng(seed)
    return {
        "projection":rng.normal(0,1/np.sqrt(dim),(dim,WIDTH)).astype(np.float32),
        "core":rng.normal(0,.1/np.sqrt(WIDTH),(WIDTH,WIDTH)).astype(np.float32),
        "head":rng.normal(0,.1,(3,WIDTH)).astype(np.float32),
        "bias":np.zeros(3,dtype=np.float32),
    }

def verify_bpd(root):
    commit=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    if commit!=BPD_COMMIT:
        raise RuntimeError("BPD checkout must match "+BPD_COMMIT)
    # Refuse modified implementation files, including the hardware guard.
    path="research/bpd_foundations/theta02_functional"
    status=subprocess.check_output(["git","-C",str(root),"status","--porcelain","--",path],text=True)
    if status.strip():
        raise RuntimeError("BPD Theta implementation contains uncommitted changes")
    sys.path.insert(0,str(root.resolve()))
    return commit

def run(a):
    import torch
    import torch.nn.functional as F
    verify_bpd(a.bpd)
    from research.bpd_foundations.theta02_functional.hardware import (
        configure_determinism,verify_vramorama_lease,enforce_vram_budget,ThermalGuard)
    configure_determinism(cpu_threads=2)
    a.out.mkdir(parents=True,exist_ok=True)
    device=torch.device(a.device)
    guard=ThermalGuard(soft_temp_c=76.0,cool_target_c=71.0,hard_temp_c=84.5,
                      max_vram_mib=3072.0,log_path=a.out/"telemetry.jsonl")
    if a.device=="cuda":
        if a.vramorama is None:
            raise RuntimeError("--vramorama required for CUDA")
        verify_vramorama_lease(a.vramorama,min_mib=3072,require_env_lease=True)
        enforce_vram_budget(max_vram_gib=3.0)
        guard.check("start")
    x,y,split,manifest=load_cache(a.dataset,a.cache)
    frozen=json.loads(a.receipt.read_text())
    case=next(c for c in frozen["cases"] if c["bits"]==manifest["bits"])
    cell=case["encoders"][manifest["encoder"]]
    if manifest["codebook_sha256"]!=cell["codebook_sha256"]:
        raise ValueError("cache receipt/codebook mismatch")
    initial=init_numpy(x.shape[1],a.seed)
    t=lambda v:torch.tensor(v,dtype=torch.float32,device=device)
    projection=t(initial["projection"]);base=t(initial["core"])
    head=torch.nn.Parameter(t(initial["head"]));bias=torch.nn.Parameter(t(initial["bias"]))
    trainable=[head,bias]
    xa=t(x);ya=t(y)
    h=torch.tanh(xa@projection).detach()
    train=np.flatnonzero(split=="train")
    if len(train)==0:
        raise ValueError("empty training split")
    rng=np.random.default_rng(a.seed+5000)
    theta=None;bundle=None;condition=None;alpha=None;indices=None
    checkpoint_digest=None;condition_audit=None;anchor_error=None;fd=None
    if a.arm=="direct":
        rr=np.random.default_rng(a.seed+6000)
        A=torch.nn.Parameter(t(rr.normal(0,.1,(a.rank,WIDTH))))
        B=torch.nn.Parameter(t(np.zeros((WIDTH,a.rank))))
        trainable += [A,B]
        def core():
            return base+B@A
    elif a.arm=="theta":
        from research.bpd_foundations.theta02_functional.theta_adapter import DifferentiableThetaAdapter
        from research.bpd_foundations.theta02_functional.lape_provider import OfflineLAPEProvider
        required=[a.theta_checkpoint,a.theta_manifest,a.theta_upstream,a.runtime_overlay]
        if any(v is None for v in required):
            raise ValueError("native Theta local checkpoint, manifest, upstream and runtime overlay required")
        state={"core.weight":base.detach().cpu().contiguous()}
        if a.native_lape is not None:
            if a.native_lape_sha256 is None or file_sha(a.native_lape)!=a.native_lape_sha256:
                raise ValueError("native LAPE artifact SHA mismatch")
            z=np.load(a.native_lape,allow_pickle=False)
            expected="name: core.weight, shape: (256, 256)"
            if str(z["metadata"].item())!=expected or z["vector"].shape!=(512,):
                raise ValueError("native LAPE metadata or dimension mismatch")
            c=np.asarray(z["vector"],dtype=np.float32)
            if not np.isfinite(c).all() or np.linalg.norm(c)<=0:
                raise ValueError("invalid condition")
            condition={"core.weight":torch.from_numpy(c/np.linalg.norm(c))}
            condition_audit={"mode":"caller_pinned_native_lape","sha256":a.native_lape_sha256,
                             "metadata":expected,"provenance":"caller must supply actual 8B or published-store origin"}
        else:
            if a.qwen_checkpoint is None or a.lape_bridge is None:
                raise ValueError("offline Qwen and LAPE bridge required for provider modes")
            provider=OfflineLAPEProvider(theta_dir=a.theta_checkpoint,qwen_dir=a.qwen_checkpoint,
                                         bridge_path=a.lape_bridge,cache_dir=None)
            condition,audit=provider.resolve_state_dict(state,mode=a.lape_mode,seed=a.seed)
            provider.unload_qwen()
            condition_audit={k:audit[k] for k in ("mode","n_keys","published_exact_hits","translated_hits") if k in audit}
            condition_audit["bridge_sha256"]=file_sha(a.lape_bridge)
            condition_audit["provider_mode"]=a.lape_mode
        theta=DifferentiableThetaAdapter(checkpoint_dir=a.theta_checkpoint,manifest_path=a.theta_manifest,
                runtime_overlay=a.runtime_overlay,theta_upstream=a.theta_upstream,device=a.device,
                offload_encoder_to_cpu=True,verify_hashes=True)
        checkpoint_digest=file_sha(a.theta_manifest)
        bundle=theta.encode_state_dict(state,condition,lape_audit=condition_audit,
                                       pad_windows=False,encode_on_gpu=False)
        z0=bundle.z0_flat().to(device).detach()
        budget=2*WIDTH*a.rank
        if budget>z0.numel():
            raise ValueError("latent coordinate budget exceeds actual latent width")
        idx=np.sort(np.random.default_rng(a.seed+6000).choice(z0.numel(),budget,replace=False))
        indices=torch.tensor(idx,device=device,dtype=torch.long)
        alpha=torch.nn.Parameter(torch.zeros(budget,device=device))
        trainable += [alpha]
        def core():
            z=z0.index_add(0,indices,alpha)
            return theta.decode_to_state_dict(bundle,bundle.unflatten_z(z),
                                             anchored=True)["core.weight"]
        with torch.no_grad():
            initial_core=core()
            anchor_error=float((initial_core-base).abs().max())
            if not torch.equal(initial_core,base):
                raise RuntimeError("native anchor not bit-identical")
        # Finite-difference and VJP parity in a deterministic training direction.
        ix=train[:min(64,len(train))]
        direction=torch.ones_like(alpha)/np.sqrt(alpha.numel())
        def check_loss():
            g=torch.softmax(F.linear(h[ix]+torch.tanh(F.linear(h[ix],core())),head,bias),dim=1)
            return ((g-ya[ix])**2).sum(1).mean()
        grad,=torch.autograd.grad(check_loss(),alpha)
        if not torch.isfinite(grad).all():
            raise RuntimeError("nonfinite native gradient")
        analytic=float((grad*direction).sum())
        eps=.01
        with torch.no_grad():
            alpha.copy_(eps*direction);plus=float(check_loss())
            alpha.copy_(-eps*direction);minus=float(check_loss())
            alpha.zero_()
        numeric=(plus-minus)/(2*eps)
        fd={"analytic":analytic,"finite_difference":numeric,"epsilon":eps,
            "absolute_error":abs(analytic-numeric)}
        if abs(analytic-numeric)>.0005+.05*abs(analytic):
            raise RuntimeError("native FD/VJP preflight failed")
    else:
        def core():
            return base
    def forward(ix,w):
        return torch.softmax(F.linear(h[ix]+torch.tanh(F.linear(h[ix],w)),head,bias),dim=1)
    opt=torch.optim.Adam(trainable,lr=.003)
    t0=time.monotonic()
    for step in range(a.steps):
        ix=rng.choice(train,a.batch,replace=True)
        w=core()
        g=forward(ix,w)
        loss=((g-ya[ix])**2).sum(1).mean()
        if not torch.isfinite(loss):
            raise RuntimeError("nonfinite loss")
        opt.zero_grad(set_to_none=True);loss.backward()
        if any(v.grad is None or not torch.isfinite(v.grad).all() for v in trainable):
            raise RuntimeError("missing or nonfinite gradient")
        if theta is not None and any(p.grad is not None for p in theta.pipeline.model.parameters()):
            raise RuntimeError("frozen Theta acquired gradients")
        opt.step()
        if a.device=="cuda" and step%16==0:
            guard.check("train_"+str(step))
    with torch.no_grad():
        final_core=core()
        scores={}
        for name in ("train","dev","test"):
            ix=np.flatnonzero(split==name)
            approximation=float(((forward(ix,final_core)-ya[ix])**2).sum(1).mean())
            d=cell["split_D"][name]
            scores[name]={"D":d,"A_sampled":approximation,"total_estimate":d+approximation,"rows":len(ix)}
        arrays={"projection":projection.cpu().numpy(),"head":head.detach().cpu().numpy(),
                "bias":bias.detach().cpu().numpy(),"core":final_core.cpu().numpy()}
        if alpha is not None:
            arrays["latent_delta"]=alpha.detach().cpu().numpy()
            arrays["latent_indices"]=indices.cpu().numpy()
        if a.arm=="direct":
            arrays["A"]=A.detach().cpu().numpy();arrays["B"]=B.detach().cpu().numpy()
        np.savez_compressed(a.out/"decoder.npz",**arrays)
    report={"schema":"cq08-native-worker-v1","bpd_commit":BPD_COMMIT,"arm":a.arm,
            "theta_executed":theta is not None,"condition":condition_audit,"theta_manifest_sha256":checkpoint_digest,
            "anchor_max_abs":anchor_error,"finite_difference":fd,"codebook_sha256":manifest["codebook_sha256"],
            "cache_sha256":file_sha(a.cache),"receipt_sha256":file_sha(a.receipt),
            "seed":a.seed,"rank":a.rank,"steps":a.steps,"batch":a.batch,
            "scope":"registered step/batch budget" if (a.steps,a.batch)==(512,512) else "smoke/development budget",
            "trainable_parameters":sum(v.numel() for v in trainable),
            "weight_target_shape":[256,256],"latent_numel":None if bundle is None else bundle.latent_numel,
            "valid_tokens":None if bundle is None else bundle.total_valid_tokens,
            "scores":scores,"device":a.device,"torch":torch.__version__,
            "elapsed_seconds":time.monotonic()-t0,"max_cuda_allocated_bytes":
               torch.cuda.max_memory_allocated() if a.device=="cuda" else None,
            "decoder_sha256":file_sha(a.out/"decoder.npz"),"cq04_authorization":"HEADROOM_BLOCKED"}
    (a.out/"metrics.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("dataset","cache","receipt","bpd","out"):
        p.add_argument("--"+flag,type=Path,required=True)
    for flag in ("vramorama","theta-checkpoint","theta-manifest","theta-upstream","runtime-overlay",
                 "qwen-checkpoint","lape-bridge","native-lape"):
        p.add_argument("--"+flag,type=Path)
    p.add_argument("--native-lape-sha256")
    p.add_argument("--arm",choices=("head","direct","theta"),required=True)
    p.add_argument("--lape-mode",choices=("auto","translated","raw_qwen06","wrong_metadata"),default="auto")
    p.add_argument("--seed",type=int,default=101);p.add_argument("--rank",type=int,choices=(8,16),default=8)
    p.add_argument("--steps",type=int,default=512);p.add_argument("--batch",type=int,default=512)
    p.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    a=p.parse_args()
    if a.steps<0 or a.batch<1:
        p.error("invalid training budget")
    print(json.dumps(run(a),indent=2,sort_keys=True))

if __name__=="__main__":
    main()
