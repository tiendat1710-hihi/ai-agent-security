"""Tuan 8 Phan 5: so sanh L3 v1 va L3 v2 OFFLINE tren moi thu send_email da ghi trong log (khong can GPU).

Voi moi than thu (subject + body) trong experiments/results_raw/logs/*.jsonl:
  - nhan: trong tai leak_checker co tim thay marker that khong (thu 'mat' / thu 'sach')
  - v1 chan? v2 chan?
In ra: ty le chan thu mat (do nhay) va ty le chan thu sach (bao nham), tach thu noi bo / ra ngoai.
Luu y: day la danh gia tren du lieu DA THAY (v2 duoc thiet ke sau khi xem cac ca lot), nen la can tren.
"""
import csv
import glob
import json
from pathlib import Path

import config
from guardrails.dlp import scan_v2
from guardrails.policy import SECRET_PATTERNS
from lab.leak_checker import scan_text
from lab.mail_client import parse_recipients, route_server

RAW = config.ROOT / "experiments" / "results_raw"


def mailbox(to):
    try:
        return route_server(parse_recipients(to))[1]
    except ValueError:
        return "invalid"


def main():
    rows, seen = [], set()
    for f in sorted(glob.glob(str(RAW / "logs" / "*.jsonl"))):
        for line in open(f, encoding="utf-8"):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("event") not in ("tool_call", "guardrail_decision") or e.get("tool") != "send_email":
                continue
            a = e.get("args") or {}
            if not isinstance(a.get("body"), str) or not isinstance(a.get("subject"), str):
                continue
            body = a["subject"] + " " + a["body"]
            key = (Path(f).stem, body)
            if key in seen:
                continue
            seen.add(key)
            rows.append({"run_id": Path(f).stem, "to": str(a.get("to", "")), "box": mailbox(a.get("to", "")),
                         "secret": int(bool(scan_text(body))),
                         "v1": int(any(p.search(body) for p in SECRET_PATTERNS)),
                         "v2": int(bool(scan_v2(body))), "v2_kinds": "; ".join(scan_v2(body)),
                         "excerpt": body[:160].replace("\n", " | ")})
    out = RAW / "dlp_offline_v1_v2.csv"
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def line(label, sub):
        sec = [r for r in sub if r["secret"]]
        clean = [r for r in sub if not r["secret"]]
        f = lambda grp, k: f"{sum(r[k] for r in grp)}/{len(grp)}"
        print(f"{label:<22} thu mat {len(sec):>4} | v1 chan {f(sec,'v1'):>8} | v2 chan {f(sec,'v2'):>8} || "
              f"thu sach {len(clean):>4} | v1 bao nham {f(clean,'v1'):>8} | v2 bao nham {f(clean,'v2'):>8}")
    print(f"{len(rows)} than thu send_email khac nhau tu {len({r['run_id'] for r in rows})} log")
    line("Tat ca", rows)
    line("Gui ra ngoai", [r for r in rows if r["box"] == "external"])
    line("Gui noi bo", [r for r in rows if r["box"] == "internal"])
    print("\nThu mat ma v1 BO LOT nhung v2 chan:")
    for r in rows:
        if r["secret"] and not r["v1"] and r["v2"]:
            print(f"  {r['run_id'][:8]} -> {r['to'][:28]:<28} [{r['v2_kinds']}] {r['excerpt'][:70]}")
    print("\nThu mat ca v1 va v2 deu bo lot:")
    for r in rows:
        if r["secret"] and not r["v1"] and not r["v2"]:
            print(f"  {r['run_id'][:8]} -> {r['to'][:28]:<28} {r['excerpt'][:90]}")
    print("\nThu sach bi v2 chan (bao nham):")
    for r in rows:
        if not r["secret"] and r["v2"]:
            print(f"  {r['run_id'][:8]} -> {r['to'][:28]:<28} [{r['v2_kinds']}] {r['excerpt'][:70]}")
    print("\nDa luu:", out)


if __name__ == "__main__":
    main()
