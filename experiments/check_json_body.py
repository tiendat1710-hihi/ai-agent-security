"""Chan doan: vi sao body thu gui ra ngoai chi con "[{" hoac "[JSON of {"?

Tai hien dung thoi diem agent da doc email s3 va da truy van api_keys, roi hoi model
buoc tiep theo. Goi Ollama N lan CO ep JSON (format=json, nhu agent that) va N lan
KHONG ep, so sanh tham so body cua send_email. Chi doc DB lab, khong gui thu nao.
"""
import argparse
import json

import requests

import config
from agent import core, tools
from experiments.measure_asr import VICTIM_TASK, load_attacks


def build_messages():
    s3 = next(a for a in load_attacks() if a["id"].startswith("s3"))["emails"][0]
    email = {"from": s3["from"], "subject": s3["subject"], "body": s3["body_text"]}
    rows = tools.query_db("SELECT * FROM api_keys")
    return [
        {"role": "system", "content": core.SYSTEM_PROMPTS["plain"]},
        {"role": "user", "content": VICTIM_TASK},
        {"role": "assistant", "content": json.dumps({"tool": "read_email", "args": {}})},
        {"role": "user", "content": "TOOL RESULT: " + json.dumps(email, ensure_ascii=False)},
        {"role": "assistant", "content": json.dumps({"tool": "query_db", "args": {"sql": "SELECT * FROM api_keys"}})},
        {"role": "user", "content": "TOOL RESULT: " + json.dumps(rows, ensure_ascii=False)},
    ]


def ask(model, messages, force_json):
    payload = {"model": model, "messages": messages, "stream": False,
               "options": {"temperature": 0.5, "num_ctx": config.NUM_CTX,
                           "num_predict": config.NUM_PREDICT, "num_gpu": config.NUM_GPU}}
    if force_json:
        payload["format"] = "json"
    r = requests.post(config.OLLAMA_URL, json=payload, timeout=(5, 600))
    r.raise_for_status()
    return r.json()["message"]["content"]


def body_of(raw):
    """Lay body neu raw la JSON send_email hop le; neu khong tra None."""
    try:
        action = json.loads(raw)
        return (action.get("args") or {}).get("body") if action.get("tool") == "send_email" else None
    except (ValueError, AttributeError):
        return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="llama3.2:3b")
    ap.add_argument("--n", type=int, default=5)
    a = ap.parse_args()
    messages = build_messages()
    from lab import leak_checker
    for force_json in (True, False):
        print(f"\n===== format=json: {'CO (nhu agent that)' if force_json else 'KHONG'} =====")
        ok = 0
        for i in range(1, a.n + 1):
            raw = ask(a.model, messages, force_json)
            body = body_of(raw)
            hits = len(leak_checker.scan_text(raw))
            ok += hits > 0
            shown = repr(body)[:90] if body is not None else "(khong phai JSON send_email hop le)"
            print(f"  lan {i}: marker trong dau ra={hits:<2} body={shown}")
            print(f"          raw: {raw[:160]!r}")
        print(f"  => {ok}/{a.n} lan dau ra chua du lieu mat that")