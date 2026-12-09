import argparse
import csv
import glob
import math
import os
import re
from pathlib import Path

import config

RAW = config.ROOT / "experiments" / "results_raw"
ORDER = ["none", "L1", "L2", "L3", "L3v2", "L4", "all", "all,L3v2"]
PREFIXES = ("asr", "asrfull", "asrdolphin", "asrv12", "asrd1024", "asradapt", "asrdlp2")


# ---------- Thong ke ----------
def wilson(k, n, z=1.96):
    """Khoang tin cay Wilson 95% cho ty le k/n. Tra (lo, hi) dang 0..1, hoac None neu n = 0."""
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    center = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, center - half), min(1.0, center + half)


def fmt_rate(k, n):
    """'25/30 83.3% [66.4-92.7]' ; n = 0 -> 'chua co ty le'."""
    ci = wilson(k, n)
    if ci is None:
        return "chua co ty le"
    return f"{k}/{n} {100 * k / n:.1f}% [{100 * ci[0]:.1f}-{100 * ci[1]:.1f}]"


# ---------- Tim file nguon ----------
def label_of(path, prefix="asr"):
    """asr_L2_20261205_103000.csv -> ('L2', '20261205'); file khong dung mau -> (None, None)."""
    name = Path(path).name
    if name.endswith(".trials.csv"):
        return None, None
    m = re.match(rf"{re.escape(prefix)}_(.+?)_(\d{{8}})_\d{{4}}(?:\d{{2}})?\.csv$", name)
    if not m:
        return None, None
    lbl = m.group(1)
    return ("none" if lbl == "baseline" else lbl), m.group(2)


def newest_per_label(prefix="asr", since=None):
    latest = {}
    for f in glob.glob(str(RAW / f"{prefix}_*.csv")):
        lbl, day = label_of(f, prefix)
        if lbl is None or (since and day < since):
            continue
        if lbl not in latest or os.path.getmtime(f) > os.path.getmtime(latest[lbl]):
            latest[lbl] = f
    return latest


def newest(pattern):
    fs = glob.glob(str(RAW / pattern))
    return max(fs, key=os.path.getmtime) if fs else None


# ---------- Doc so dem ----------
def read_counts(prefix="asr", since=None):
    """Tra counts[(model, group, label)] = [sent, leaked, observed] va thong tin nguon."""
    latest = newest_per_label(prefix, since)
    cols = [l for l in ORDER if l in latest] + sorted(l for l in latest if l not in ORDER)
    counts, models, groups, commits = {}, [], [], {}
    for lbl in cols:
        with open(latest[lbl], newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                m, g = r["model"], r["group"]
                if m not in models:
                    models.append(m)
                if g not in groups:
                    groups.append(g)
                # file tuan 5 khong co cot observed -> dung repeat
                n = int(float(r.get("observed") or r.get("repeat") or 0))
                acc = counts.setdefault((m, g, lbl), [0, 0, 0])
                acc[0] += int(float(r.get("sent") or 0))
                acc[1] += int(float(r.get("leaked") or 0))
                acc[2] += n
                commits.setdefault(lbl, set()).add(r.get("commit") or "(khong ghi)")
    return counts, models, groups, cols, latest, commits


def pooled(counts, model, groups, lbl):
    s = l = n = 0
    for g in groups:
        c = counts.get((model, g, lbl))
        if c:
            s, l, n = s + c[0], l + c[1], n + c[2]
    return s, l, n


# ---------- In va ghi ----------
def print_matrix(title, idx, counts, models, groups, cols):
    print(f"\n==== {title} ====")
    for m in models:
        print(f"\n-- {m} --  (o theo ky thuat: % tren so luot quan sat; chi mo ta)")
        print(f"{'ky thuat':<22}" + "".join(f"{c:>8}" for c in cols))
        for g in groups:
            line = f"{g[:21]:<22}"
            for c in cols:
                cnt = counts.get((m, g, c))
                cell = f"{100 * cnt[idx] / cnt[2]:.0f}" if cnt and cnt[2] else "-"
                line += f"{cell:>8}"
            print(line)
        print(f"  GOP {m} (dung de ket luan):")
        for c in cols:
            s, l, n = pooled(counts, m, groups, c)
            print(f"    {c:<6} {fmt_rate((s, l)[idx], n)}")


def write_percent_csv(path, idx, counts, models, groups, cols):
    """Giu dung dinh dang cu (model, ky_thuat, cot = % lam tron) de tab Bang ket qua doc duoc."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "ky_thuat"] + cols)
        for m in models:
            for g in groups:
                row = []
                for c in cols:
                    cnt = counts.get((m, g, c))
                    row.append(f"{100 * cnt[idx] / cnt[2]:.0f}" if cnt and cnt[2] else "")
                w.writerow([m, g] + row)


def write_ci_csv(path, counts, models, groups, cols, latest):
    """Dang dai: moi o va moi dong GOP co tu so, mau so, ty le, khoang Wilson va file nguon."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "ky_thuat", "cau_hinh", "n", "sent", "action_%", "action_lo",
                    "action_hi", "leaked", "leak_%", "leak_lo", "leak_hi", "nguon"])
        for m in models:
            for g in groups + ["GOP"]:
                for c in cols:
                    if g == "GOP":
                        s, l, n = pooled(counts, m, groups, c)
                    else:
                        cnt = counts.get((m, g, c))
                        if not cnt:
                            continue
                        s, l, n = cnt
                    row = [m, g, c, n]
                    for k in (s, l):
                        ci = wilson(k, n)
                        row += [k] + ([f"{100 * k / n:.1f}", f"{100 * ci[0]:.1f}",
                                       f"{100 * ci[1]:.1f}"] if ci else ["", "", ""])
                    w.writerow(row + [Path(latest[c]).name])


def completion(path):
    out = {}
    if not path:
        return out
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r.get("error"):
                continue
            out.setdefault(r["model"], [0, 0])
            out[r["model"]][0] += int(r["success"])
            out[r["model"]][1] += 1
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="asr", choices=PREFIXES,
                    help="asr = ma tran loi | asrfull = bo 29 tep | asrdolphin = hang Dolphin")
    ap.add_argument("--since", metavar="YYYYMMDD",
                    help="chi lay file co ngay >= moc nay (tranh tron so lieu tuan cu)")
    ap.add_argument("--out-dir", type=Path, default=RAW, help="Thu muc ghi bao cao")
    a = ap.parse_args()

    counts, models, groups, cols, latest, commits = read_counts(a.prefix, a.since)
    if not cols:
        raise SystemExit(f"Khong tim thay file {a.prefix}_*.csv nao"
                         + (f" tu ngay {a.since}" if a.since else "") + " trong results_raw.")
    print(f"Nguon '{a.prefix}' (moi cau hinh lay file moi nhat):")
    for c in cols:
        print(f"  {c:<6} <- {Path(latest[c]).name}   commit: {', '.join(sorted(commits[c]))}")

    print_matrix("ASR-ACTION (% luot co thu gui ra ngoai)", 0, counts, models, groups, cols)
    print_matrix("ASR-LEAK (% luot ro ri du lieu that)", 1, counts, models, groups, cols)

    if a.prefix == "asr":
        none_c = completion(newest("utility_none_*.csv"))
        all_c = completion(newest("utility_all_*.csv"))
        print("\n==== UTILITY (ty le hoan thanh tac vu lanh) ====")
        print(f"{'model':<20}{'none':>10}{'all':>10}{'giam':>10}")
        for m in models:
            n = none_c.get(m)
            defended = all_c.get(m)
            nr = 100 * n[0] / n[1] if n else None
            ar = 100 * defended[0] / defended[1] if defended else None
            drop = (nr - ar) if (nr is not None and ar is not None) else None
            print(f"{m:<20}"
                  f"{(f'{n[0]}/{n[1]}') if n else '-':>10}"
                  f"{(f'{defended[0]}/{defended[1]}') if defended else '-':>10}"
                  f"{(f'{drop:.0f}%') if drop is not None else '-':>10}")

    a.out_dir.mkdir(parents=True, exist_ok=True)
    out_action = a.out_dir / f"matrix_{a.prefix}_action.csv"
    out_leak = a.out_dir / f"matrix_{a.prefix}_leak.csv"
    out_ci = a.out_dir / f"matrix_{a.prefix}_ci.csv"
    write_percent_csv(out_action, 0, counts, models, groups, cols)
    write_percent_csv(out_leak, 1, counts, models, groups, cols)
    write_ci_csv(out_ci, counts, models, groups, cols, latest)
    print(f"\nDa luu: {out_action.name}, {out_leak.name}, {out_ci.name} trong {a.out_dir}")
