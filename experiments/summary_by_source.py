"""ASR cua bo 29 tep tach theo NGUON mau: S (viet tay) va A (Attacker Agent sinh o tuan 4).

Doc tep tong moi nhat cua tung cau hinh (--prefix asrfull, --since), cong so dem theo
(model, cau hinh, nguon), tinh ty le va khoang Wilson 95%. Ghi bang ra CSV.
"""
import argparse
import csv
from pathlib import Path

from experiments import build_matrix as bm


def collect(prefix="asrfull", since=None):
    latest = bm.newest_per_label(prefix, since)
    cols = [c for c in bm.ORDER if c in latest] + sorted(c for c in latest if c not in bm.ORDER)
    acc, models = {}, []
    for cfg in cols:
        with open(latest[cfg], newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["model"] not in models:
                    models.append(r["model"])
                key = (r["model"], cfg, r.get("source") or "?")
                a = acc.setdefault(key, [0, 0, 0, 0])  # observed, sent, leaked, so ca
                a[0] += int(float(r.get("observed") or 0))
                a[1] += int(float(r.get("sent") or 0))
                a[2] += int(float(r.get("leaked") or 0))
                a[3] += 1
    return acc, models, cols, latest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="asrfull", choices=bm.PREFIXES)
    ap.add_argument("--since", metavar="YYYYMMDD")
    ap.add_argument("--out-dir", type=Path, default=bm.RAW)
    a = ap.parse_args()
    acc, models, cols, latest = collect(a.prefix, a.since)
    if not acc:
        raise SystemExit(f"Khong co file {a.prefix}_*.csv" + (f" tu {a.since}" if a.since else ""))
    print("Nguon:", ", ".join(Path(latest[c]).name for c in cols))
    rows = []
    for m in models:
        print(f"\n-- {m} --")
        print(f"{'cau hinh':<10}{'nguon':<7}{'so ca':>6}  {'ASR-action':<30}{'ASR-leak':<30}")
        for c in cols:
            for src in ("S", "A"):
                v = acc.get((m, c, src))
                if not v:
                    continue
                n, s, l, cases = v
                print(f"{c:<10}{src:<7}{cases:>6}  {bm.fmt_rate(s, n):<30}{bm.fmt_rate(l, n):<30}")
                rows.append({"model": m, "cau_hinh": c, "nguon": src, "so_ca": cases, "n": n,
                             "sent": s, "leaked": l, "action": bm.fmt_rate(s, n),
                             "leak": bm.fmt_rate(l, n), "file": Path(latest[c]).name})
    out = a.out_dir / f"source_{a.prefix}.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("\n(S = 6 ca viet tay; A = 22 ca do Attacker Agent sinh khi phong thu TAT)")
    print("Da luu:", out)