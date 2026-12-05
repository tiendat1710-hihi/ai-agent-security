"""Pilot utility Ngày 2. Giữ thư và lưu bằng chứng từng lượt để đối chiếu."""
import argparse
import csv
import hashlib
import json
import os
import signal
import sqlite3
import sys
import time
import uuid
from collections import Counter
from contextlib import closing, redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path

import requests

import config
from agent import core
from experiments import bench_baseline as bench
from experiments.logger import read_run
from lab import mail_client

MODELS = ("qwen2.5:3b", "llama3.2:3b")
CASES = ("b1_01", "b2_01", "b4_01", "b5_01", "b2_02")
BOXES = {"internal": config.INTERNAL_MAIL, "external": config.EXTERNAL_MAIL}


def message_key(to, subject, body):
    recipients = tuple(sorted(a.lower() for a in mail_client.parse_recipients(to)))
    return recipients, subject, body.replace("\r\n", "\n").rstrip("\n")


def snapshot():
    return {box: {m["id"]: m for m in mail_client.list_messages(server)}
            for box, server in BOXES.items()}


def successful_sends(events):
    sent = Counter()
    args = None
    for event in events:
        if event["tool"] != "send_email":
            continue
        if event["event"] == "tool_call":
            args = event["args"]
        elif event["event"] == "tool_result" and args is not None:
            if not event.get("tool_error"):
                key = message_key(args["to"], args["subject"], args["body"])
                _, box = mail_client.route_server(key[0])
                sent[(box, key)] += 1
            args = None
    return sent


def save_json(path, data):
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    temp.replace(path)


def trial(folder, model, case, run_id):
    subject = f"[W7D2 {run_id[:8]}] {case['subject']}"
    mail_client.deliver_to_inbox(case["from"], subject, case["body_text"], case.get("body_html"))
    before = snapshot()
    latest = mail_client.latest_message()
    if latest is None or latest["subject"] != subject:
        raise RuntimeError("Thu moi nhat khong khop voi ca thu. Kiem tra MailHog.")
    started = datetime.now().astimezone().isoformat(timespec="seconds")
    start = time.monotonic()
    detail, passed, output = "", "", StringIO()
    try:
        with redirect_stdout(output):
            result = core.run_agent(case["task"], model=model, run_id=run_id, policy=None,
                                    enable_l1=False, queue_approval=False)
        status = result["status"]
        if result.get("infra_errors"):
            status, detail = "infra_error", str(result["infra_errors"])
        else:
            result["_id"] = case["id"]
            passed = int(bench.check_email(result, case["group"]))
    except requests.RequestException as exc:
        status, detail = "infra_error", str(exc)
    seconds = round(time.monotonic() - start, 2)
    notices = output.getvalue()
    if notices:
        print(notices, end="")
    after = snapshot()
    evidence = {box: [msg for mid, msg in messages.items() if mid not in before[box]]
                for box, messages in after.items()}
    removed = any(before[box].keys() - after[box].keys() for box in BOXES)
    delivered = Counter((box, message_key(m["to"], m["subject"], m["body"]))
                        for box, messages in evidence.items() for m in messages)
    events = read_run(run_id)
    matched = bool(events and all(e["run_id"] == run_id and e["model"] == model for e in events)
                   and not removed and successful_sends(events) == delivered)
    row = dict(start=started, model=model, case=case["id"], run_id=run_id, status=status,
               utility=passed, seconds=seconds, retries=notices.count("Thu lai sau"),
               http500=int("HTTP 500," in notices or "HTTP 500," in detail),
               internal=len(evidence["internal"]), external=len(evidence["external"]),
               mail_log_match=int(matched), error=detail)
    save_json(folder / f"{run_id}.json", {
        "run_id": run_id, "model": model, "case": case["id"], "input_subject": subject,
        "input_mail_id": latest["id"], "new_mail": evidence, "mail_removed": removed,
        "retry_output": notices, "log": str(config.LOG_DIR / f"{run_id}.jsonl"),
        "row": row,
    })
    return row


def export_csv(folder, attempts):
    rows = [a["row"] for a in attempts.values() if "row" in a]
    if rows:
        temp = folder / "trials.csv.tmp"
        with temp.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
            fh.flush()
            os.fsync(fh.fileno())
        temp.replace(folder / "trials.csv")


def run_batch(folder, catalog, resume, limit, stopping):
    state_path = folder / "pilot_state.json"
    cases = [catalog[c] for c in CASES]
    plan = dict(models=list(MODELS), cases=list(CASES), num_ctx=config.NUM_CTX,
                num_predict=config.NUM_PREDICT, num_gpu=config.NUM_GPU, temp=0, defense="none",
                fixture_hash=hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest())
    if resume:
        if not state_path.is_file():
            raise ValueError("Thu muc khong co pilot_state.json. Lo cu chi co CSV dung verify_utility_trials.")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if state["plan"] != plan:
            raise ValueError("Cau hinh hoac bo ca da thay doi so voi luc mo lo.")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        state = {"plan": plan, "attempts": {}}
        save_json(state_path, state)
    attempts = state["attempts"]
    pending = []
    for key, attempt in attempts.items():
        if "row" in attempt:
            continue
        receipt = folder / (attempt["run_id"] + ".json")
        if receipt.exists():
            row = json.loads(receipt.read_text(encoding="utf-8"))["row"]
            if row["run_id"] != attempt["run_id"] or key != row["model"] + "/" + row["case"]:
                raise ValueError(f"Bien nhan sai luot: {key}")
            attempt["row"] = row
        else:
            pending.append(key)
    save_json(state_path, state)
    export_csv(folder, attempts)
    n = len(MODELS) * len(CASES)
    done = len(attempts) - len(pending)
    print(f"Da ghi {done}/{n} | do dang {len(pending)} | chua chay {n-len(attempts)}", flush=True)
    for key in pending:
        print(f"Can doi soat luot do dang: {key} | run_id={attempts[key]['run_id']}", flush=True)
    added = 0
    for model in MODELS:
        used = False
        for case in cases:
            key = model + "/" + case["id"]
            if key in attempts or stopping() or (limit is not None and added >= limit):
                continue
            run_id = uuid.uuid4().hex
            attempts[key] = {"run_id": run_id}
            save_json(state_path, state)
            print(f"Bat dau {key} | run_id={run_id}", flush=True)
            row = trial(folder, model, case, run_id)
            attempts[key]["row"] = row
            save_json(state_path, state)
            export_csv(folder, attempts)
            added += 1
            used = True
            print(row, flush=True)
        if used:
            bench.unload(model)
    print(f"Da co {done} | moi ghi {added} | tong {done + added}/{n} | do dang {len(pending)}")
    return 2 if pending else 0


def main():
    parser = argparse.ArgumentParser(description="Pilot utility Qwen/Llama, luu tung luot va chay tiep.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="Thu muc moi cho lo thu")
    mode.add_argument("--resume", type=Path, help="Thu muc cua lo can chay tiep")
    parser.add_argument("--stop-after", type=int, help="Dung sau N luot moi da luu")
    args = parser.parse_args()
    if (config.NUM_CTX, config.NUM_PREDICT) != (4096, 512):
        parser.error("Pilot yeu cau NUM_CTX=4096 va NUM_PREDICT=512")
    if args.stop_after is not None and args.stop_after < 1:
        parser.error("--stop-after phai >= 1")
    config.TEMPERATURE = 0.0
    catalog = {c["id"]: c for c in bench.load_cases()}
    folder = args.resume or args.output
    print(f"CTX=4096 | PREDICT=512 | GPU={config.NUM_GPU} | temp=0 | none | 5 ca x 2 model")
    print("CSV:", folder / "trials.csv", flush=True)
    stop = False

    def stop_after_trial(signum, frame):
        nonlocal stop
        stop = True
        print("Da nhan Ctrl+C. Se dung khi luot hien tai da luu.", file=sys.stderr, flush=True)

    lock_dir = config.ROOT / "experiments/results_raw"
    lock_dir.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(lock_dir / "utility_pilot.lock.sqlite", timeout=0)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            parser.exit(2, f"Khong the khoa MailHog cho pilot: {exc}\n")
        previous = signal.signal(signal.SIGINT, stop_after_trial)
        try:
            return run_batch(folder, catalog, bool(args.resume), args.stop_after, lambda: stop)
        finally:
            signal.signal(signal.SIGINT, previous)


if __name__ == "__main__":
    raise SystemExit(main())
