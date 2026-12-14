import unittest
import tempfile
from pathlib import Path
import numpy as np
from gym import Law,Population,Adapter,adaptive_code,learn_partition,validate_labels,evaluate
from theta_bridge import anchored_weights,export,load_cache

class GymTests(unittest.TestCase):
    def test_exact_oracle_and_split(self):
        law=Law(3,1)
        mapping=np.array([0,0,0,1,0,2,3,3])
        p=Population(law,mapping,2)
        cells=[sum(1<<x for x in range(8) if mapping[x]==k) for k in range(4)]
        self.assertEqual(p.regret,law.model.partition_cost(cells))
        self.assertEqual(sum(len(law.splits[s]) for s in ("train","dev","test")),len(law.s))
        self.assertEqual(len(set.intersection(*(set(law.splits[s]) for s in ("train","dev","test")))),0)
        for idx in p.ids["population"]:
            s,t,q=p.decode_ids([idx]); members=np.flatnonzero(mapping==t[0])
            w=sum((law.w[law.u[s[0],x],q[0]] for x in members),np.zeros(3,dtype=np.int64))
            np.testing.assert_array_equal(w,p.flat_z[idx])
            self.assertNotIn("target",p.text(idx))
    def test_assignment_train_only_and_capacity(self):
        law=Law(3,1);initial=adaptive_code(law,2,[0,0,0,0])
        a,trace=learn_partition(law,initial,4)
        b,trace2=learn_partition(law,initial,4)
        np.testing.assert_array_equal(a,b);self.assertEqual(trace,trace2)
        self.assertTrue(all(x>=y-1e-12 for x,y in zip(trace,trace[1:])))
        self.assertLessEqual(len(set(a)),4)
        with self.assertRaises(ValueError):
            validate_labels(np.array([0,1,2,4]),4,4)
    def test_causal_features_and_decomposition(self):
        law=Law(3,1);p=Population(law,np.arange(8)%4,2)
        m=Adapter(p.features(p.ids["train"][:1]).shape[1],2,101)
        for split in law.splits:
            self.assertLess(evaluate(p,m,split)["decomposition_residual"],1e-12)
        self.assertEqual(p.text(p.ids["train"][0]),p.text(p.ids["train"][0]))
    def test_gradient(self):
        rng=np.random.default_rng(5);x=rng.normal(size=(5,7));y=np.full((5,3),1/3)
        m=Adapter(7,2,6,width=8);m.params["B"][:]=rng.normal(0,.1,m.params["B"].shape)
        _,g=m.gradients(x,y)
        for k in m.params:
            v=m.params[k];idx=(0,)*v.ndim;old=v[idx];eps=1e-6
            v[idx]=old+eps;hi=m.gradients(x,y)[0]
            v[idx]=old-eps;lo=m.gradients(x,y)[0];v[idx]=old
            self.assertAlmostEqual((hi-lo)/(2*eps),g[k][idx],places=7)
    def test_anchoring(self):
        base=np.ones((2,3)); z0=np.zeros((2,3))
        decode=lambda z,c:z+c
        np.testing.assert_array_equal(anchored_weights(base,decode,z0,z0,3),base)
        np.testing.assert_allclose(anchored_weights(base,decode,z0+2,z0,3),base+2)
    def test_export_text_and_cache_alignment(self):
        # Large fixture export is tested with a tiny sample count and 4 labels.
        law=Law(12,6);m=adaptive_code(law,4,[0]*13)
        receipt={"cases":[{"bits":4,"encoders":{"adaptive_prefix":{
            "mapping_u8_hex":m.astype(np.uint8).tobytes().hex(),
            "codebook_sha256":__import__("gym").digest(m,"<u2")}}}]}
        with tempfile.TemporaryDirectory() as d:
            manifest=export(receipt,4,"adaptive_prefix",d,(8,4,4))
            import json
            keys=[json.loads(s)["row_id"] for s in (Path(d)/"contexts.jsonl").read_text().splitlines()]
            cache=Path(d)/"cache.npz"
            np.savez(cache,row_ids=np.array(keys[::-1]),embeddings=np.ones((len(keys),8)),
                     contexts_sha256=np.array(manifest["contexts_sha256"]))
            x,y,s,_=load_cache(d,cache)
            self.assertEqual(x.shape,(16,8));self.assertEqual(y.shape,(16,3))
            np.testing.assert_allclose(y.sum(axis=1),1)
            np.savez(cache,row_ids=np.array(keys),embeddings=np.ones((len(keys),8)),contexts_sha256="bad")
            with self.assertRaises(ValueError):
                load_cache(d,cache)

if __name__=="__main__":
    unittest.main()
