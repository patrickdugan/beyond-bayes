"""Source-only contract tests for CQ08-THETA-01 (no external checkpoints required)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
CQ08_DIR = THIS_DIR.parent / "bb_cq08"
for d in (str(THIS_DIR), str(CQ08_DIR)):
    if d not in sys.path:
        sys.path.insert(0, d)

from gym import Law, Population, adaptive_code, digest  # noqa: E402
from phase_a_eval import build_typed_numeric_cache, parse_legal_context  # noqa: E402
from theta_bridge import export, load_cache  # noqa: E402


class Theta01ContractTests(unittest.TestCase):
    def test_legal_context_parser_strictness(self):
        t, mask, q = parse_legal_context("CQ08 n=12 j=6 b=8 T=17 retained=03f q=3", 8)
        self.assertEqual((t, mask, q), (17, 0x03F, 3))
        # Reject hidden fields / bad bit counts / out-of-range T or q
        for bad in (
            "CQ08 n=12 j=6 b=8 T=17 retained=03f q=3 X=0101",
            "CQ08 n=12 j=6 b=8 T=256 retained=03f q=3",
            "CQ08 n=12 j=6 b=8 T=17 retained=01f q=3",
            "CQ08 n=12 j=6 b=8 T=17 retained=03f q=7",
            "CQ08 n=12 j=6 b=4 T=17 retained=03f q=3",
        ):
            with self.assertRaises(ValueError):
                parse_legal_context(bad, 8)

    def test_typed_numeric_cache_matches_population_features(self):
        law = Law(12, 6)
        mapping = adaptive_code(law, 4, [0] * 13)
        pop = Population(law, mapping, 4)
        receipt = {
            "cases": [
                {
                    "bits": 4,
                    "encoders": {
                        "adaptive_prefix": {
                            "mapping_u8_hex": mapping.astype(np.uint8).tobytes().hex(),
                            "codebook_sha256": digest(mapping, "<u2"),
                        }
                    },
                }
            ]
        }
        with tempfile.TemporaryDirectory() as d:
            ds = Path(d) / "ds"
            export(receipt, 4, "adaptive_prefix", ds, counts=(12, 6, 6))
            cache_npz = Path(d) / "num.npz"
            prov = build_typed_numeric_cache(ds, receipt, cache_npz)
            self.assertEqual(prov["dim"], pop.features(pop.ids["train"][:1]).shape[1])
            x, y, split, _ = load_cache(ds, cache_npz)
            self.assertEqual(x.shape[0], 24)
            self.assertEqual(y.shape, (24, 3))
            self.assertEqual(set(split.tolist()), {"train", "dev", "test"})
            # Verify each unique row matches Population.features exactly before L2 normalization
            with np.load(cache_npz, allow_pickle=False) as arr:
                embs = arr["embeddings"].copy()
            rows = [json.loads(s) for s in (ds / "contexts.jsonl").read_text(encoding="utf-8").splitlines()]
            sched_map = {int(v): i for i, v in enumerate(law.s.tolist())}
            unit = pop.k * (law.j + 1)
            for row, emb in zip(rows, embs):
                t, mask, q = parse_legal_context(row["text"], 4)
                flat_idx = sched_map[mask] * unit + t * (law.j + 1) + q
                expected = pop.features(np.array([flat_idx]))[0].astype(np.float32)
                np.testing.assert_array_equal(emb, expected)


if __name__ == "__main__":
    unittest.main()
