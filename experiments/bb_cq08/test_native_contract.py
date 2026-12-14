"""Source-only guards for optional native worker, without importing external weights."""
import unittest
import tempfile
import json
from pathlib import Path
from hashlib import sha256
from cache_contexts import contexts,verify_inventory
from native_bpd_worker import init_numpy,WIDTH
import numpy as np

class NativeContractTests(unittest.TestCase):
    def test_inventory_rejects_changed_weights(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"model";root.mkdir()
            f=root/"weight";f.write_bytes(b"test")
            manifest=Path(d)/"manifest.json"
            manifest.write_text(json.dumps({"files":[{"path":"weight","sha256":sha256(b"test").hexdigest()}]}))
            self.assertEqual(len(verify_inventory(root,manifest)),64)
            f.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify_inventory(root,manifest)
    def test_context_parser_rejects_hidden_features(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);code="a"*64
            txt="CQ08 n=12 j=6 b=8 T=1 retained=03f q=4"
            key=sha256((code+":"+txt).encode()).hexdigest()
            f=p/"contexts.jsonl";f.write_text(json.dumps({"row_id":key,"text":txt})+"\n")
            def write_manifest():
                (p/"manifest.json").write_text(json.dumps({"bits":8,"codebook_sha256":code,
                     "contexts_sha256":sha256(f.read_bytes()).hexdigest()}))
            write_manifest()
            self.assertEqual(contexts(p)[1],[key])
            f.write_text(json.dumps({"row_id":key,"text":txt+" target=.9"})+"\n")
            write_manifest()
            with self.assertRaises(ValueError):
                contexts(p)
    def test_native_shape_and_seed(self):
        a=init_numpy(512,101);b=init_numpy(512,101)
        self.assertEqual(a["core"].shape,(256,256))
        self.assertEqual(a["projection"].shape,(512,WIDTH))
        for k in a:
            np.testing.assert_array_equal(a[k],b[k])

if __name__=="__main__":
    unittest.main()
