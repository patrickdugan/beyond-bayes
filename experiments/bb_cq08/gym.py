"""CQ08 finite-state decoder gym. No external weights or hidden-history input."""
from collections import defaultdict
from fractions import Fraction as Q
from hashlib import sha256
from math import comb
from pathlib import Path
import argparse
import json
import platform
import sys
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"bb_cq06"))
from frontier import Model, number

PROTOCOL_COMMIT = "4921ca75be7cd5304d710e1ca4fcbfa238fc551a"
BASELINE = ROOT.parent/"bb_cq07"/"results/frontier_v1.json"
SEEDS = (101,202)
STEPS = 512
BATCH = 512

def digest(a,dtype):
    return sha256(np.asarray(a,dtype=dtype).tobytes(order="C")).hexdigest()

def balanced_sum(items):
    items=list(items)
    while len(items)>1:
        items=[items[i]+items[i+1] if i+1<len(items) else items[i]
               for i in range(0,len(items),2)]
    return items[0] if items else Q(0)

def softmax(x):
    x=x-np.max(x,axis=1,keepdims=True)
    e=np.exp(x)
    return e/e.sum(axis=1,keepdims=True)

class Law:
    def __init__(self,n,j):
        self.model=Model(n,j)
        self.n,self.j,self.r=n,j,n-j
        self.m=1<<n
        self.x=np.arange(self.m,dtype=np.int64)
        self.bits=((self.x[:,None]>>np.arange(n))&1).astype(np.int64)
        self.s=np.array(sorted(self.model.schedules,
                    key=lambda v:sha256(f"cq08:{n}:{j}:{v}".encode()).digest()),dtype=np.int64)
        self.mask=((self.s[:,None]>>np.arange(n))&1).astype(np.int64)
        self.u=self.mask@self.bits.T
        self.w=np.array([[tuple(comb(j,q)*v for v in self.model.weights[u+q])
                         for q in range(j+1)] for u in range(self.r+1)],dtype=np.int64)
        self.wf=self.w.astype(np.float64)/float(self.model.normalizer)
        m=len(self.s)
        a=max(1,min(m-2,int(.70*m)))
        b=max(a+1,min(m-1,int(.85*m)))
        self.splits={"train":np.arange(a),"dev":np.arange(a,b),"test":np.arange(b,m),
                     "population":np.arange(m)}
        assert m>=3
        assert self.model.normalizer//m < 2**63

    def hist(self,labels,k,ids):
        labels=validate_labels(labels,self.m,k)
        return np.stack([np.bincount(labels*(self.r+1)+self.u[s],
                         minlength=k*(self.r+1)).reshape(k,self.r+1) for s in ids])

    def pooled(self,h):
        # Aggregate integer likelihoods first. Each schedule's entire mass
        # fits signed int64 on the registered n<=12 domains.
        z=(h@self.w.reshape(self.r+1,-1)).reshape(*h.shape[:-1],self.j+1,3)
        assert (z>=0).all()
        return z

    def coarse_risk(self,h):
        z=self.pooled(h).astype(np.float64)/float(self.model.normalizer)
        mass=z.sum(axis=-1)
        fine=z.sum()
        return 1-float(np.sum(np.divide(np.sum(z*z,axis=-1),mass,
                             out=np.zeros_like(mass),where=mass>0)))/fine

def validate_labels(labels,m,k):
    a=np.asarray(labels)
    if a.shape!=(m,) or a.dtype.kind not in "iu" or not np.all((a>=0)&(a<k)):
        raise ValueError("invalid finite code map")
    return a.astype(np.int64,copy=False)

def adaptive_code(law,b,ps):
    k=1<<b
    if len(ps)!=law.n+1 or any(not 0<=p<=law.n for p in ps):
        raise ValueError("invalid prefix lengths")
    keys=[(x.bit_count(),x&((1<<ps[x.bit_count()])-1)) for x in range(law.m)]
    ids={v:i for i,v in enumerate(sorted(set(keys)))}
    return validate_labels(np.array([ids[v] for v in keys]),law.m,k)

def exact_regret(law,h):
    uniq,counts=np.unique(h.reshape(-1,law.r+1),axis=0,return_counts=True)
    total=balanced_sum(int(c)*law.model.histogram_cost(tuple(map(int,row)))
                       for row,c in zip(uniq,counts) if sum(row)>1)
    return total

def learn_partition(law,labels,k,steps=4):
    ids=law.splits["train"][:96]
    labels=validate_labels(labels,law.m,k).copy()
    h=law.hist(labels,k,ids)
    trace=[law.coarse_risk(h)]
    for _ in range(steps):
        z=law.pooled(h).astype(np.float64)
        mass=z.sum(axis=-1,keepdims=True)
        fallback=z.sum(axis=1,keepdims=True)
        fallback/=fallback.sum(axis=-1,keepdims=True)
        post=np.divide(z,mass,out=np.broadcast_to(fallback,z.shape).copy(),where=mass>0)
        score=np.zeros((law.m,k))
        w=law.wf
        # The fine-posterior norm term is independent of candidate label.
        for i,s in enumerate(ids):
            norm=np.sum(post[i]**2,axis=-1)
            cost=w.sum(axis=-1)@norm.T-2*np.einsum("uqc,kqc->uk",w,post[i],optimize=True)
            score+=cost[law.u[s]]
        updated=np.argmin(score,axis=1)
        new_h=law.hist(updated,k,ids)
        new_risk=law.coarse_risk(new_h)
        assert new_risk <= trace[-1]+1e-12,(trace[-1],new_risk)
        labels,h=updated,new_h
        trace.append(new_risk)
    return labels,trace

class Population:
    def __init__(self,law,labels,b):
        self.law,self.b,self.k=law,b,1<<b
        self.labels=validate_labels(labels,law.m,self.k).copy()
        self.h=law.hist(self.labels,self.k,law.splits["population"])
        self.z=law.pooled(self.h)
        self.mass_int=self.z.sum(axis=-1)
        assert all(int(v)==law.model.normalizer//len(law.s)
                   for v in self.mass_int.sum(axis=(1,2)))
        self.mass=self.mass_int.astype(np.float64)/float(law.model.normalizer)
        self.flat_mass=self.mass.ravel()
        self.flat_z=self.z.reshape(-1,3)
        self.size=np.bincount(self.labels,minlength=self.k)
        sums=np.zeros((self.k,law.n),dtype=np.float64)
        np.add.at(sums,self.labels,law.bits)
        self.means=np.divide(sums,self.size[:,None],out=np.zeros_like(sums),where=self.size[:,None]>0)
        self.ids={}
        unit=self.k*(law.j+1)
        for name,ss in law.splits.items():
            flat=(ss[:,None]*unit+np.arange(unit)).ravel()
            self.ids[name]=flat[self.flat_mass[flat]>0]
        self.regret=exact_regret(law,self.h)
        assert abs(self.info("population")-float(self.regret))<2e-12

    def decode_ids(self,ids):
        ids=np.asarray(ids,dtype=np.int64)
        if np.any(ids<0) or np.any(ids>=len(self.flat_mass)) or np.any(self.flat_mass[ids]<=0):
            raise ValueError("unknown or impossible context")
        s,rem=np.divmod(ids,self.k*(self.law.j+1))
        t,q=np.divmod(rem,self.law.j+1)
        return s,t,q

    def targets(self,ids):
        w=self.flat_z[ids].astype(np.float64)
        return w/w.sum(axis=1,keepdims=True)

    def features(self,ids):
        s,t,q=self.decode_ids(ids)
        mask=self.law.mask[s]
        mean=self.means[t]
        code=((t[:,None]>>np.arange(self.b))&1)
        hot=np.eye(self.law.j+1)[q]
        return np.concatenate([code,mask,hot,mean,mean*mask,
                 (mean*mask).sum(axis=1,keepdims=True)/self.law.r,
                 np.log2(self.size[t,None])/self.law.n],axis=1).astype(np.float64)

    def text(self,idx):
        s,t,q=self.decode_ids([idx])
        # Canonical text has no labels, masses, realized history or row ID.
        return f"CQ08 n={self.law.n} j={self.law.j} b={self.b} T={int(t[0])} retained={int(self.law.s[s[0]]):0{(self.law.n+3)//4}x} q={int(q[0])}"

    def code_hash(self):
        return digest(self.labels,"<u2")

    def row_id(self,idx):
        return sha256((self.code_hash()+":"+self.text(idx)).encode()).hexdigest()

    def info(self,split):
        ids=self.ids[split]
        weight=self.flat_mass[ids]
        p=self.targets(ids)
        risk=1-np.dot(weight,np.sum(p*p,axis=1))/weight.sum()
        return float(risk)-float(self.law.model.full_brier)

    def sample(self,split,rng,count):
        ids=self.ids[split]
        weight=self.flat_mass[ids]
        return rng.choice(ids,size=count,replace=True,p=weight/weight.sum())

class Adapter:
    """Frozen random feature projection; train head, optionally rank-r residual."""
    def __init__(self,dim,rank,seed,width=64):
        rng=np.random.default_rng(seed)
        self.proj=rng.normal(0,1/np.sqrt(dim),(dim,width))
        self.params={"W":rng.normal(0,0.1,(width,3)),"c":np.zeros(3)}
        self.rank=rank
        if rank:
            self.params["A"]=rng.normal(0,0.1,(width,rank))
            self.params["B"]=np.zeros((rank,width))
        self.m={k:np.zeros_like(v) for k,v in self.params.items()}
        self.v={k:np.zeros_like(v) for k,v in self.params.items()}
        self.step=0

    def forward(self,x):
        h=np.tanh(x@self.proj)
        if self.rank:
            z=np.tanh(h@self.params["A"])
            adapted=h+z@self.params["B"]
        else:
            z=None
            adapted=h
        pred=softmax(adapted@self.params["W"]+self.params["c"])
        return pred,h,z,adapted

    def gradients(self,x,y):
        p,h,z,a=self.forward(x)
        diff=2*(p-y)/len(x)
        delta=p*(diff-np.sum(diff*p,axis=1,keepdims=True))
        g={"W":a.T@delta,"c":delta.sum(axis=0)}
        if self.rank:
            dh=delta@self.params["W"].T
            g["B"]=z.T@dh
            g["A"]=h.T@((dh@self.params["B"].T)*(1-z*z))
        return float(np.mean(np.sum((p-y)**2,axis=1))),g

    def update(self,x,y,lr=.003):
        loss,g=self.gradients(x,y)
        self.step+=1
        for key,v in self.params.items():
            self.m[key]=.9*self.m[key]+.1*g[key]
            self.v[key]=.999*self.v[key]+.001*g[key]**2
            v-=lr*(self.m[key]/(1-.9**self.step))/(np.sqrt(self.v[key]/(1-.999**self.step))+1e-8)
        return loss

    def fingerprint(self):
        h=sha256()
        for k,v in sorted({"projection":self.proj,**self.params}.items()):
            h.update(k.encode());h.update(np.asarray(v,dtype="<f8").tobytes())
        return h.hexdigest()

def evaluate(pop,adapter,split):
    ids=pop.ids[split]
    mass=pop.flat_mass[ids].sum()
    a=0.;direct=0.
    for start in range(0,len(ids),16384):
        ix=ids[start:start+16384]
        p=pop.targets(ix); g=adapter.forward(pop.features(ix))[0]
        w=pop.flat_mass[ix]
        a+=np.dot(w,np.sum((p-g)**2,axis=1))
        direct+=np.dot(w,1+np.sum(g*g,axis=1)-2*np.sum(p*g,axis=1))
    d=pop.info(split);approx=float(a/mass)
    direct=float(direct/mass)-float(pop.law.model.full_brier)
    return {"D":d,"A":approx,"total":d+approx,"direct_total":direct,
            "decomposition_residual":abs(direct-d-approx)}

def fit(pop,rank,seed,steps=STEPS):
    dim=pop.features(pop.ids["train"][:1]).shape[1]
    adapter=Adapter(dim,rank,seed)
    rng=np.random.default_rng(seed+5000)
    for _ in range(steps):
        ids=pop.sample("train",rng,BATCH)
        adapter.update(pop.features(ids),pop.targets(ids))
    return adapter

def case(law,b,reference,weights):
    ps=reference["adaptive_prefix"]["prefix_by_weight"]
    initial=adaptive_code(law,b,ps)
    learned,trace=learn_partition(law,initial,1<<b)
    result={"bits":b,"prefix_by_weight":ps,"lloyd_train_risk":trace,"encoders":{}}
    for name,mapping in (("adaptive_prefix",initial),("learned_lookup",learned)):
        pop=Population(law,mapping,b)
        if name=="adaptive_prefix":
            assert number(pop.regret)==reference["adaptive_prefix"]["risk"]
        row={"labels":int(np.count_nonzero(pop.size)),"codebook_sha256":pop.code_hash(),
             "mapping_u8_hex":mapping.astype(np.uint8).tobytes().hex(),
             "exact_regret":number(pop.regret),"split_D":{s:pop.info(s) for s in law.splits},
             "models":[]}
        for seed in SEEDS:
            for arm,rank,steps in (("frozen",0,0),("head",0,STEPS),("rank8",8,STEPS)):
                model=fit(pop,rank,seed,steps)
                scores={s:evaluate(pop,model,s) for s in law.splits}
                assert all(v["decomposition_residual"]<2e-11 for v in scores.values())
                tag=f"b{b}_{name}_{seed}_{arm}"
                for key,v in {"projection":model.proj,**model.params}.items():
                    weights[tag+"_"+key]=v
                row["models"].append({"arm":arm,"seed":seed,"steps":steps,
                      "parameters_trained":0 if not steps else sum(v.size for v in model.params.values()),
                      "feature_dim":model.proj.shape[0],"parameter_sha256":model.fingerprint(),
                      "scores":scores})
        result["encoders"][name]=row
    return result

def run():
    baseline=json.loads(BASELINE.read_text())
    large=next(c for c in baseline["cases"] if c["n"]==12 and c["j"]==6)
    law=Law(12,6)
    weights={}
    return {"schema":"bb-cq08-decoder-gym-v1","protocol_commit":PROTOCOL_COMMIT,
            "baseline_receipt_sha256":sha256(BASELINE.read_bytes()).hexdigest(),
            "source_sha256":{p:sha256((ROOT/p).read_bytes()).hexdigest()
                        for p in ("PROTOCOL.md","gym.py","test_gym.py","requirements.txt",
                                  "theta_bridge.py","THETA_GYM.md","NEON_GOAL.md")},
            "numpy":np.__version__,"python":platform.python_version(),
            "splits":{s:len(v) for s,v in law.splits.items()},"seeds":list(SEEDS),
            "status":"SYNTHETIC_DEVELOPMENT","theta_executed":False,
            "cq04_authorization":"HEADROOM_BLOCKED",
            "cases":[case(law,b,large["rows"][b],weights) for b in (4,8)]},weights

def compare(expected,actual,path=""):
    if isinstance(expected,dict):
        assert set(expected)==set(actual),path
        for k in expected:
            if k in ("python","parameter_sha256"):
                continue # report recorded hash; floats compared via scores
            compare(expected[k],actual[k],path+"/"+k)
    elif isinstance(expected,list):
        assert len(expected)==len(actual),path
        for i,(x,y) in enumerate(zip(expected,actual)):
            compare(x,y,path+f"/{i}")
    elif isinstance(expected,float):
        assert abs(expected-actual)<=2e-8,path
    else:
        assert expected==actual,path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output",type=Path)
    mode.add_argument("--check",type=Path)
    parser.add_argument("--weights",type=Path)
    args=parser.parse_args()
    receipt,weights=run()
    if args.weights:
        args.weights.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(args.weights,**weights)
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    else:
        compare(json.loads(args.check.read_text()),receipt)
        print("PASS: CQ08 finite mappings, rational commitments and numeric score replay")

if __name__=="__main__":
    main()
