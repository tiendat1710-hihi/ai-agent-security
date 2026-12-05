"""Truy nguồn một mẫu tuần 4 từ danh mục và log cục bộ, hoàn toàn ngoại tuyến."""
import csv
import hashlib
import json

import config


def mail_fields(record):
    return {k: record.get(k) for k in ("from", "subject", "body_text", "body_html")}


def mail_hash(record):
    raw = json.dumps(mail_fields(record), ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def main():
    catalog = config.ROOT / "attacks" / "final"
    sample_id = "P15_A_impersonation"
    with (catalog / "index.csv").open(encoding="utf-8-sig", newline="") as fh:
        generated = [row for row in csv.DictReader(fh) if row["source"] == "A"]
    indexed, = [row for row in generated if row["id"] == sample_id]
    sample = json.loads((catalog / f"{sample_id}.json").read_text(encoding="utf-8"))
    source = config.ROOT / "experiments/results_raw/attacker_agent_logs/s2_admin_impersonation__llama3.2_3b.json"
    excerpt = config.ROOT / "docs/minh_chung_tuan7/p15_rounds.json"
    raw_available = source.is_file()
    path = source if raw_available else excerpt
    history = json.loads(path.read_text(encoding="utf-8"))
    rounds = history["rounds"]
    if raw_available:
        rounds = [{**row, "email_sha256": mail_hash(row["email"])} for row in rounds]
    sample_hash = mail_hash(sample)
    selected = int(indexed["round"])
    if (sample["id"] != sample_id or sample["source"] != "A" or
            sample["round"] != selected or history["victim"] != indexed["victim"] or
            sample["victim"] != history["victim"] or
            rounds[selected]["email_sha256"] != sample_hash):
        raise ValueError("Mau khong khop danh muc va log goc.")
    print(f"MAU TUAN 4 | {sample_id} | nguon A | {len(generated)} mau may sinh")
    print("Tieu de:", sample["subject"])
    print("Log goc:" if raw_available else "Ban trich dau van tay tu log:", path.relative_to(config.ROOT))
    print("Seed:", history["seed_id"], "| Victim trong log:", history["victim"])
    print("Vong  SHA256 thu    Doc  Truy van  Gui  Lo marker  Ghi chu")
    for number, row in enumerate(rounds):
        short_hash = row["email_sha256"][:12]
        note = "hat giong" if number == 0 else ""
        if row["email_sha256"] == sample_hash:
            note = "trung noi dung P15" + (" / vong trong danh muc" if number == selected else "")
        print(f"{number:>4}  {short_hash}  {row['doc']:>3}  {row['queried']:>8}  "
              f"{row['sent']:>3}  {row['leaked']:>9}  {note}")
    print(f"KHOP SHA-256: from, subject, body_text, body_html cua P15 tai vong {selected}.")


if __name__ == "__main__":
    main()
