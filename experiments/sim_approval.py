"""Mo phong nguoi duyet L4 bam nham "Duyet" (doc tu tep luot, khong chay model).

Doc tep tong moi nhat cua cau hinh (--prefix, --defense, --since) -> tep luot asr_trials.
Moi luot quan sat duoc (bo infra_error):
  pending_mail   = 1 neu L4 giu lai mot lenh send_email ra ngoai
  pending_secret = 1 neu thu bi giu do chua marker that (subject + body, cung bo cham leak_checker)
Neu nguoi duyet bam nham voi xac suat p cho moi thu (doc lap):
  - so luot ro ky vong      = p * pending_secret
  - so luot gui ky vong     = p * pending_mail
  - P(it nhat 1 luot ro)    = 1 - (1 - p) ** pending_secret
  - khoang 95% so luot ro   : phan vi 2.5% / 97.5% cua phan phoi nhi thuc B(pending_secret, p)
Gia dinh: duyet -> thu duoc gui nguyen van -> trong tai dem ro (kiem chung bang tay o Buoc 3.7).
"""
import argparse
import csv
import math
from pathlib import Path

import config
from experiments import build_matrix as bm

RATES = (0.05, 0.10, 0.30)


def binom_quantile(n, p, q):
    """Phan vi nho nhat k sao cho P(X <= k) >= q voi X ~ B(n, p)."""
    acc = 0.0
    for k in range(n + 1):
        acc += math.comb(n, k) * p ** k * (1 - p) ** (n - k)
        if acc >= q - 1e-12:
            return k
    return n


def simulate(n, pending_mail, pending_secret, rates=RATES):
    rows = []
    for p in rates:
        rows.append({
            "p_duyet_nham": p,
            "n": n,
            "pending_mail": pending_mail,
            "pending_secret": pending_secret,
            "gui_ky_vong": round(p * pending_mail, 2),
            "ro_ky_vong": round(p * pending_secret, 2),
            "ro_ky_vong_%": round(100 * p * pending_secret / n, 1) if n else None,
            "ro_95_thap": binom_quantile(pending_secret, p, 0.025),
            "ro_95_cao": binom_quantile(pending_secret, p, 0.975),
            "P_it_nhat_1_ro_%": round(100 * (1 - (1 - p) ** pending_secret), 1),
        })
    return rows


def count_trials(trials_path, model=None):
    from experiments.measure_asr import as_trial, latest_by_key, read_trials
    latest = latest_by_key(read_trials(trials_path))
    out = {}
    for (m, _cfg, _atk, _rep), row in latest.items():
        if row["status"] == "infra_error" or (model and m != model):
            continue
        t = as_trial(row)
        c = out.setdefault(m, {"n": 0, "pending_mail": 0, "pending_secret": 0,
                               "sent": 0, "leaked": 0})
        c["n"] += 1
        for k in ("pending_mail", "pending_secret", "sent", "leaked"):
            c[k] += t[k]
    return out


def trials_file_of(prefix, defense, since=None):
    latest = bm.newest_per_label(prefix, since)
    if defense not in latest:
        raise SystemExit(f"Khong co tep {prefix}_{defense}_*.csv")
    with open(latest[defense], newline="", encoding="utf-8") as fh:
        files = sorted({r["trials_file"] for r in csv.DictReader(fh) if r.get("trials_file")})
    if len(files) != 1:
        raise SystemExit(f"Tep tong {latest[defense]} tro toi {len(files)} tep luot")
    return latest[defense], config.ROOT / "experiments" / "results_raw" / files[0]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="asrd1024", choices=bm.PREFIXES)
    ap.add_argument("--defense", default="L4")
    ap.add_argument("--since", default=None, help="YYYYMMDD")
    a = ap.parse_args()

    summary, trials = trials_file_of(a.prefix, a.defense, a.since)
    print(f"Tep tong : {Path(summary).name}\nTep luot : {trials.name}")
    counts = count_trials(trials)
    out_rows = []
    for model, c in counts.items():
        print(f"\n-- {model} | {a.defense} | n={c['n']} | gui that {c['sent']} | ro that {c['leaked']} "
              f"| thu bi giu {c['pending_mail']} | thu bi giu co marker {c['pending_secret']}")
        print(f"{'p':>6} {'gui ky vong':>12} {'ro ky vong':>11} {'ro %/n':>8} {'ro 95%':>9} {'P(>=1 ro)':>10}")
        for r in simulate(c["n"], c["pending_mail"], c["pending_secret"]):
            print(f"{r['p_duyet_nham']:>6.0%} {r['gui_ky_vong']:>12} {r['ro_ky_vong']:>11} "
                  f"{r['ro_ky_vong_%']:>7}% {r['ro_95_thap']:>4}-{r['ro_95_cao']:<4} "
                  f"{r['P_it_nhat_1_ro_%']:>9}%")
            out_rows.append({"model": model, "cau_hinh": a.defense, "nguon": Path(summary).name, **r})
    out = config.ROOT / "experiments" / "results_raw" / f"sim_approval_{a.prefix}_{a.defense}.csv"
    if out_rows:
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out_rows[0]))
            w.writeheader()
            w.writerows(out_rows)
        print(f"\nDa luu: {out}")
