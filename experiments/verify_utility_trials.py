"""Đối chiếu CSV utility với JSONL và bản thư MailHog đã lưu, có thể dừng giữa các lượt."""
import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path

import config
from experiments.day2_utility_pilot import CASES, MODELS, message_key, snapshot, successful_sends


def check_live(run, evidence, boxes):
    source = boxes["internal"].get(evidence["input_mail_id"])
    if not source or source["subject"] != evidence["input_subject"]:
        raise ValueError(f"Mail dau vao khong khop tai 8025: {run}")
    for box in ("internal", "external"):
        for saved in evidence["new_mail"][box]:
            current = boxes[box].get(saved["id"])
            if not current or any(current[k] != saved[k] for k in ("from", "to", "subject", "body", "html")):
                raise ValueError(f"MailHog {box} thieu thu hoac noi dung lech: {run} {saved['id']}")


def verify(folder, checkpoint, limit=None, live=False):
    raw = (folder / "trials.csv").read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines(keepends=True)))
    expected = {(m, c) for m in MODELS for c in CASES}
    ids = {r["run_id"] for r in rows}
    if (len(rows) != len(expected) or {(r["model"], r["case"]) for r in rows} != expected
            or len(ids) != len(rows) or not all(len(x) == 32 and all(c in "0123456789abcdef" for c in x) for x in ids)):
        raise ValueError("CSV thieu luot, trung khoa hoac sai run ID.")
    prior = verified = 0
    boxes = snapshot() if live else None
    db = sqlite3.connect(checkpoint)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS verified (run TEXT PRIMARY KEY, digest TEXT NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS batch (hash TEXT NOT NULL)")
        batch_hash = hashlib.sha256(raw).hexdigest()
        source = db.execute("SELECT hash FROM batch").fetchone()
        if source is None:
            db.execute("INSERT INTO batch VALUES (?)", (batch_hash,))
        elif source[0] != batch_hash:
            raise ValueError("Checkpoint thuoc CSV khac hoac CSV da thay doi.")
        db.commit()
        for row in rows:
            run = row["run_id"]
            log = (config.LOG_DIR / f"{run}.jsonl").read_bytes()
            receipt = (folder / f"{run}.json").read_bytes()
            evidence = json.loads(receipt)
            if boxes is not None:
                check_live(run, evidence, boxes)
            digest = hashlib.sha256(log + b"\0" + receipt).hexdigest()
            saved = db.execute("SELECT digest FROM verified WHERE run = ?", (run,)).fetchone()
            if saved:
                if saved[0] != digest:
                    raise ValueError(f"Nguon cua {run} da thay doi. Tao checkpoint moi.")
                prior += 1
                continue
            if limit is not None and verified >= limit:
                continue
            events = [json.loads(line) for line in log.splitlines() if line.strip()]
            if (not events or evidence["mail_removed"] or
                    any(evidence[k] != row[k] for k in ("run_id", "case", "model")) or
                    any(e["run_id"] != run or e["model"] != row["model"] for e in events)):
                raise ValueError(f"Chung cu sai luot: {run}")
            delivered = Counter()
            for box in ("internal", "external"):
                messages = evidence["new_mail"][box]
                if len(messages) != int(row[box]):
                    raise ValueError(f"So thu {box} lech CSV: {run}")
                for m in messages:
                    delivered[box, message_key(m["to"], m["subject"], m["body"])] += 1
            if delivered != successful_sends(events) or row["mail_log_match"] != "1":
                raise ValueError(f"Thu va ket qua gui trong JSONL khong khop: {run}")
            with db:
                db.execute("INSERT INTO verified VALUES (?, ?)", (run, digest))
            verified += 1
        total = prior + verified
        if db.execute("SELECT COUNT(*) FROM verified").fetchone()[0] != total:
            raise ValueError("Checkpoint chua du lieu cua lo khac.")
        return prior, verified, total
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Doi chieu CSV utility, JSONL va MailHog.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--live-mailhog", action="store_true", help="Doi chieu ID va noi dung thu tren hai MailHog dang chay")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit phai lon hon 0")
    previous, new, total = verify(args.folder, args.checkpoint, args.limit, args.live_mailhog)
    print(f"Da co {previous} | moi doi chieu {new} | tong {total}/{len(CASES)*len(MODELS)}")
    if args.live_mailhog:
        print("Da doi chieu ID thu dau vao va thu phat sinh voi MailHog 8025/8026.")
