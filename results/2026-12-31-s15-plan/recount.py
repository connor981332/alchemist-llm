"""Recompute finding 39's twelve fixed-length coding turns from both orders."""
import gzip
import json
from pathlib import Path
from statistics import mean

raw = Path(__file__).resolve().parents[1] / "2026-12-31-s14" / "raw"
cases = [f"{prefix}{n}" for prefix in ("s", "f") for n in range(6)]
for file, control, split in (("f7a", "control", "splitA"), ("f7b", "controlB", "split")):
    runs = {}
    with gzip.open(raw / f"{file}.jsonl.gz", "rt") as f:
        for row in map(json.loads, f):
            if row["case"] not in cases:
                continue
            key = row["arm"], row["order"], row["case"]
            assert key not in runs and row["predicted_n"] == 128
            runs[key] = row
    assert len(runs) == 48
    times = []
    for arm in (control, split):
        totals = [sum(runs[arm, order, c]["wall"] for c in cases) for order in (0, 1)]
        spread = max(abs(runs[arm, 0, c]["wall"] - runs[arm, 1, c]["wall"]) for c in cases)
        times.append(mean(totals))
        print(f"{arm} {totals[0]:.3f} {totals[1]:.3f} mean {times[-1]:.3f} max per-case difference {spread:.4f}")
    pairs = [(runs[control, o, c], runs[split, o, c]) for o in (0, 1) for c in cases]
    assert all(a["prompt_n"] == b["prompt_n"] for a, b in pairs)
    print(f'{file} {times[0]/times[1]:.4f}x, split faster {sum(b["wall"] < a["wall"] for a,b in pairs)}/24, matching hashes {sum(a["sha"] == b["sha"] for a,b in pairs)}/24')
