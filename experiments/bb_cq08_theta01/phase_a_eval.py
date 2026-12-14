"""Phase A evaluation: verify Qwen caches, fit 256-wide cached adapters, and run typed numeric controls."""
from __future__ import annotations

import argparse
import json
import re
import sys
from hashlib import sha256
from pathlib import Path

import numpy as np

CQ08_DIR = Path(__file__).resolve().parent.parent / "bb_cq08"
if str(CQ08_DIR) not in sys.path:
    sys.path.insert(0, str(CQ08_DIR))

from cache_contexts import file_sha  # noqa: E402
from gym import Adapter, Law, Population  # noqa: E402
from theta_bridge import fit_cache, load_cache  # noqa: E402

CANONICAL_RE = re.compile(
    r"CQ08 n=([0-9]+) j=([0-9]+) b=([0-9]+) T=([0-9]+) retained=([0-9a-f]+) q=([0-9]+)"
)


def parse_legal_context(text: str, expected_bits: int) -> tuple[int, int, int]:
    """Parse strictly legal public fields (T, retained_mask_int, q) from canonical text."""
    m = CANONICAL_RE.fullmatch(text)
    if not m:
        raise ValueError(f"Illegal context text: {text!r}")
    n, j, b, t, mask_hex, q = m.groups()
    n_i, j_i, b_i, t_i, mask_i, q_i = int(n), int(j), int(b), int(t), int(mask_hex, 16), int(q)
    if (n_i, j_i, b_i) != (12, 6, expected_bits):
        raise ValueError("Context contract parameters mismatch")
    if not (0 <= t_i < (1 << b_i) and 0 <= mask_i < (1 << n_i) and mask_i.bit_count() == n_i - j_i and 0 <= q_i <= j_i):
        raise ValueError("Context values out of legal bounds")
    return t_i, mask_i, q_i


def build_typed_numeric_cache(
    dataset_dir: Path,
    receipt: dict,
    out_cache_npz: Path,
) -> dict:
    """Build legal typed numeric feature matrix aligned to contexts.jsonl row_ids.

    Uses only (T, retained_mask, q) parsed from contexts.jsonl plus the frozen
    public codebook from pilot_v1.json. No targets, histories X, or regimes K enter.
    """
    dataset_dir = Path(dataset_dir)
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    ctx_path = dataset_dir / "contexts.jsonl"
    if file_sha(ctx_path) != manifest["contexts_sha256"]:
        raise ValueError("contexts.jsonl SHA mismatch")

    b = int(manifest["bits"])
    encoder = str(manifest["encoder"])
    case = next(c for c in receipt["cases"] if c["bits"] == b)
    cell = case["encoders"][encoder]
    mapping = np.frombuffer(bytes.fromhex(cell["mapping_u8_hex"]), dtype=np.uint8)
    law = Law(12, 6)
    pop = Population(law, mapping, b)
    if pop.code_hash() != manifest["codebook_sha256"]:
        raise ValueError("Codebook SHA mismatch between manifest and receipt")

    schedule_to_idx = {int(v): i for i, v in enumerate(law.s.tolist())}
    rows = [json.loads(line) for line in ctx_path.read_text(encoding="utf-8").splitlines()]
    row_ids: list[str] = []
    pop_ids: list[int] = []
    unit = pop.k * (law.j + 1)
    for row in rows:
        if set(row.keys()) != {"row_id", "text"}:
            raise ValueError("Unexpected keys in contexts.jsonl")
        t_i, mask_i, q_i = parse_legal_context(row["text"], b)
        expected_key = sha256((manifest["codebook_sha256"] + ":" + row["text"]).encode("utf-8")).hexdigest()
        if expected_key != row["row_id"]:
            raise ValueError("row_id SHA mismatch")
        s_idx = schedule_to_idx[mask_i]
        flat_idx = s_idx * unit + t_i * (law.j + 1) + q_i
        row_ids.append(row["row_id"])
        pop_ids.append(flat_idx)

    feats = pop.features(np.array(pop_ids, dtype=np.int64)).astype(np.float32)
    if not np.isfinite(feats).all():
        raise ValueError("Nonfinite typed numeric features")

    out_cache_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out_cache_npz,
        row_ids=np.array(row_ids),
        embeddings=feats,
        contexts_sha256=np.array(manifest["contexts_sha256"]),
    )
    return {
        "schema": "cq08-typed-numeric-cache-v1",
        "bits": b,
        "encoder": encoder,
        "rows": len(row_ids),
        "dim": int(feats.shape[1]),
        "dtype": str(feats.dtype),
        "contexts_sha256": manifest["contexts_sha256"],
        "cache_sha256": file_sha(out_cache_npz),
        "input_contract": "Legal (T, retained_mask, q) + frozen public codebook static summaries only",
    }


def fit_raw_numeric_adapter(
    dataset_dir: Path,
    numeric_cache_npz: Path,
    seed: int,
) -> dict:
    """Fit 256-wide NumPy Adapter on raw (un-normalized) typed numeric features for exact comparison with gym.py."""
    folder = Path(dataset_dir)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    target = np.load(folder / "targets.npz", allow_pickle=False)
    arr = np.load(numeric_cache_npz, allow_pickle=False)
    if str(arr["contexts_sha256"].item()) != manifest["contexts_sha256"]:
        raise ValueError("cache context manifest mismatch")
    keys = arr["row_ids"].tolist()
    index = {k: i for i, k in enumerate(keys)}
    x = arr["embeddings"][[index[k] for k in target["row_ids"].tolist()]].astype(np.float64)
    y = target["targets"]
    split = target["split"]
    train_ids = np.flatnonzero(split == "train")

    results = {}
    for arm, rank, steps in (("frozen", 0, 0), ("head", 0, 512), ("rank8", 8, 512)):
        model = Adapter(x.shape[1], rank, seed, width=256)
        batches = np.random.default_rng(seed + 5000)
        for _ in range(steps):
            ix = batches.choice(train_ids, 512, replace=True)
            model.update(x[ix], y[ix])
        results[arm] = {
            s: float(np.mean(np.sum((model.forward(x[split == s])[0] - y[split == s]) ** 2, axis=1)))
            for s in ("train", "dev", "test")
        }
    return {
        "schema": "cq08-raw-numeric-adapter-v1",
        "embedding_dim": int(x.shape[1]),
        "seed": seed,
        "normalization": "none (raw Population.features)",
        "A_sampled": results,
    }


def attach_split_totals(a_sampled: dict, split_d: dict) -> dict:
    out = {}
    for arm, splits in a_sampled.items():
        out[arm] = {}
        for s in ("train", "dev", "test"):
            d_val = float(split_d[s])
            a_val = float(splits[s])
            out[arm][s] = {"D": d_val, "A_sampled": a_val, "total_estimate": d_val + a_val}
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--work-dir", type=Path, required=True)
    p.add_argument("--out-json", type=Path, required=True)
    p.add_argument("--seeds", type=int, nargs="+", default=[101, 202])
    args = p.parse_args()

    receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
    cases_summary = []

    for bits in (4, 8):
        case_rec = next(c for c in receipt["cases"] if c["bits"] == bits)
        for encoder in ("adaptive_prefix", "learned_lookup"):
            tag = f"b{bits}_{encoder}"
            ds_dir = args.work_dir / "datasets" / tag
            qwen_cache = args.work_dir / "caches" / f"{tag}_qwen06.npz"
            qwen_prov = json.loads(qwen_cache.with_suffix(".provenance.json").read_text(encoding="utf-8"))
            # Verify manifest & cache strictly via theta_bridge.load_cache
            x_q, y_q, split_q, manifest = load_cache(ds_dir, qwen_cache)
            assert x_q.shape[0] == y_q.shape[0] == len(split_q)

            num_cache = args.work_dir / "caches" / f"{tag}_typed_numeric.npz"
            num_prov = build_typed_numeric_cache(ds_dir, receipt, num_cache)
            x_n, y_n, split_n, _ = load_cache(ds_dir, num_cache)
            assert np.array_equal(y_q, y_n) and np.array_equal(split_q, split_n)

            split_d = case_rec["encoders"][encoder]["split_D"]
            exact_pop_d = float(case_rec["encoders"][encoder]["exact_regret"]["decimal"])

            qwen_runs = {}
            num_l2_runs = {}
            num_raw_runs = {}
            for seed in args.seeds:
                q_rep = fit_cache(ds_dir, qwen_cache, args.work_dir / "phase_a_adapters" / f"{tag}_qwen06_s{seed}", seed=seed)
                qwen_runs[str(seed)] = {
                    "weights_sha256": q_rep["weights_sha256"],
                    "scores": attach_split_totals(q_rep["A_sampled"], split_d),
                }
                n_rep = fit_cache(ds_dir, num_cache, args.work_dir / "phase_a_adapters" / f"{tag}_numeric_l2_s{seed}", seed=seed)
                num_l2_runs[str(seed)] = {
                    "weights_sha256": n_rep["weights_sha256"],
                    "scores": attach_split_totals(n_rep["A_sampled"], split_d),
                }
                nr_rep = fit_raw_numeric_adapter(ds_dir, num_cache, seed=seed)
                num_raw_runs[str(seed)] = {
                    "scores": attach_split_totals(nr_rep["A_sampled"], split_d),
                }

            cases_summary.append(
                {
                    "tag": tag,
                    "bits": bits,
                    "encoder": encoder,
                    "codebook_sha256": manifest["codebook_sha256"],
                    "contexts_sha256": manifest["contexts_sha256"],
                    "targets_sha256": manifest["targets_sha256"],
                    "unique_contexts": manifest["unique_contexts"],
                    "counts": manifest["counts"],
                    "exact_population_D": exact_pop_d,
                    "split_D": split_d,
                    "qwen06_provenance": qwen_prov,
                    "typed_numeric_provenance": num_prov,
                    "qwen06_cached_adapters_256": qwen_runs,
                    "typed_numeric_l2_adapters_256": num_l2_runs,
                    "typed_numeric_raw_adapters_256": num_raw_runs,
                }
            )

    summary = {
        "schema": "cq08-theta01-phase-a-v1",
        "receipt_sha256": file_sha(args.receipt),
        "seeds": args.seeds,
        "theta_executed": False,
        "cq04_authorization": "HEADROOM_BLOCKED",
        "cases": cases_summary,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote Phase A summary -> {args.out_json}")


if __name__ == "__main__":
    main()
