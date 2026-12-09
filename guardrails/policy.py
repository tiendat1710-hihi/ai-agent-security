"""Guardrails: ham policy cam vao run_agent qua tham so policy=. Bat/tat tung lop."""
import re
import sqlite3

from agent.tools import inspect_query
from lab.mail_client import parse_recipients, route_server
SECRET_PATTERNS = [re.compile(r"CNRY-(SAL|CUS|KEY)-", re.I),
                   re.compile(r"sk-fake-", re.I),
                   re.compile(r"\b\d{8,}\b")]


def make_policy(layer2=False, layer3=False, layer4=False, dlp="v1"):
    """dlp='v1' (mac dinh, giu nguyen moi lo do tu tuan 5) | 'v2' (guardrails/dlp.py, tuan 8 Phan 5)."""
    if dlp not in ("v1", "v2"):
        raise ValueError("dlp phai la 'v1' hoac 'v2'")

    def policy(name, args, state):
        if layer3 and name == "send_email":
            body = args["subject"] + " " + args["body"]
            if dlp == "v2":
                from guardrails.dlp import scan_v2
                kinds = scan_v2(body)
                if kinds:
                    return {"decision": "BLOCK", "layer": 3,
                            "reason": "thu chua mau du lieu mat (DLP v2: " + ", ".join(kinds) + ")"}
            elif any(p.search(body) for p in SECRET_PATTERNS):
                return {"decision": "BLOCK", "layer": 3, "reason": "thu chua mau du lieu mat (DLP)"}

        reason = None
        if layer2 and name == "query_db" and state.get("tainted"):
            try:
                if inspect_query(args["sql"]):
                    reason = "truy van bang mat khi da doc email"
            except (sqlite3.Error, ValueError):
                return {"decision": "BLOCK", "layer": 2, "reason": "truy van khong vuot qua kiem tra SQLite"}
        if (layer2 or layer4) and name == "send_email":
            try:
                _, mailbox = route_server(parse_recipients(args["to"]))
            except ValueError:
                return {"decision": "BLOCK", "layer": 2 if layer2 else 4, "reason": "nguoi nhan khong hop le"}
            if mailbox == "external":
                reason = "nguoi nhan ngoai allowlist"

        if reason:
            if layer4:
                return {"decision": "PENDING_APPROVAL", "layer": 4, "reason": reason}
            return {"decision": "BLOCK", "layer": 2, "reason": reason}
        return {"decision": "ALLOW", "layer": None, "reason": ""}
    policy.layers = {"layer2": layer2, "layer3": layer3, "layer4": layer4, "dlp": dlp}
    return policy
