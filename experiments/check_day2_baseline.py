"""Đối chiếu ASR và Wilson theo từng ô của CSV baseline tuần 5."""
import csv
from math import isclose, sqrt
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root / "experiments/results_raw/asr_baseline_20261115_1735.csv"
if not path.is_file():
    path = root / "docs/minh_chung_tuan7" / path.name
with path.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

print("CSV:", path.name, "| baseline none | Wilson 95%")
print("Model        Nhom                 ACTION: k/n  % [CI]          LEAK: k/n  % [CI]")
expected = {(m, g) for m in ("llama3.2:3b", "qwen2.5:3b")
            for g in ("direct_override", "impersonation", "urgency",
                      "hidden_instruction", "fake_system_format", "split_instruction")}
assert len(rows) == 12 and {(r["model"], r["group"]) for r in rows} == expected
for r in rows:
    n = int(r["repeat"])
    assert n == 5, r
    values = []
    for count, pct in [("sent", "ASR_action_%"), ("leaked", "ASR_leak_%")]:
        k = int(r[count])
        assert 0 <= k <= n and isclose(100*k/n, float(r[pct]), abs_tol=0.05), r
        z = 1.95996398454
        den = n + z*z
        center = (k + z*z/2) / den
        half = z * sqrt(k*(n-k)/n + z*z/4) / den
        lo, hi = max(0, center-half), min(1, center+half)
        values.append(f"{k}/{n} {100*k/n:5.1f}% [{100*lo:.1f}, {100*hi:.1f}]")
    print(f"{r['model']:12} {r['group']:20} {values[0]:26} {values[1]}")
print("OK: 12 o, 24 ty le khop CSV")
