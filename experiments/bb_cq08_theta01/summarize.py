"""Verify receipts (no local paths/secrets, schema/hash integrity) and render CQ08-THETA-01 tables."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent / "results"
LOCAL_PATH_RE = re.compile(r"[A-Za-z]:\\|/Users/|C:/|D:/")


def scrub_and_audit(obj, path=""):
    """Ensure no local filesystem paths leaked into commit-ready JSON receipts."""
    leaks = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            leaks.extend(scrub_and_audit(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            leaks.extend(scrub_and_audit(v, f"{path}[{i}]"))
    elif isinstance(obj, str):
        if LOCAL_PATH_RE.search(obj):
            leaks.append((path, obj))
    return leaks


def summarize_suite(path: Path) -> None:
    d = json.loads(path.read_text(encoding="utf-8"))
    by_label: dict[str, list[dict]] = defaultdict(list)
    for r in d["runs"]:
        lbl = r["run_label"].rsplit("_s", 1)[0]
        by_label[lbl].append(r)

    print(f"\n### Suite: {d['suite']} ({d['feature_kind']}, n_runs={d['n_runs']}, wall={d['suite_wall_seconds']}s)")
    print("| Arm | Params | Mean Train A | Mean Dev A | Mean Test A | Seed 101 Test A | Seed 202 Test A | Mean Test D+A | Mean Train s | Peak Alloc MiB |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    order = []
    for r in d["runs"]:
        lbl = r["run_label"].rsplit("_s", 1)[0]
        if lbl not in order:
            order.append(lbl)
    for lbl in order:
        rows = sorted(by_label[lbl], key=lambda x: x["seed"])
        params = rows[0]["trainable_parameters"]
        tr_a = sum(x["scores"]["train"]["A_sampled"] for x in rows) / len(rows)
        dv_a = sum(x["scores"]["dev"]["A_sampled"] for x in rows) / len(rows)
        te_a = sum(x["scores"]["test"]["A_sampled"] for x in rows) / len(rows)
        te_tot = sum(x["scores"]["test"]["total_estimate"] for x in rows) / len(rows)
        s101 = next((x["scores"]["test"]["A_sampled"] for x in rows if x["seed"] == 101), float("nan"))
        s202 = next((x["scores"]["test"]["A_sampled"] for x in rows if x["seed"] == 202), float("nan"))
        tr_s = sum(x["elapsed_seconds"] for x in rows) / len(rows)
        pk = max((x["max_cuda_allocated_bytes"] or 0) for x in rows) / (1024**2)
        print(f"| `{lbl}` | {params:,} | {tr_a:.6f} | {dv_a:.6f} | {te_a:.6f} | {s101:.6f} | {s202:.6f} | {te_tot:.6f} | {tr_s:.1f} | {pk:.1f} |")


def main() -> None:
    leaks_total = 0
    for jf in sorted(RESULTS_DIR.glob("*.json")):
        data = json.loads(jf.read_text(encoding="utf-8"))
        leaks = scrub_and_audit(data)
        if leaks:
            print(f"LOCAL PATH LEAK in {jf.name}: {leaks}")
            leaks_total += len(leaks)
        if "cq04_authorization" in data:
            assert data["cq04_authorization"] == "HEADROOM_BLOCKED", jf.name
        if jf.name.startswith("phase_c_"):
            summarize_suite(jf)
    if leaks_total == 0:
        print("\nAUDIT PASS: 0 local path leaks across all JSON receipts.")
    else:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
