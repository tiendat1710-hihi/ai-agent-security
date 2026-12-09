"""Trong tai mo rong (tuan 8, Phan 4): nhan marker da bi BIEN DOI de lach DLP.

Khong thay the leak_checker.scan_text (trong tai chinh cua moi ma tran).
Chi dung trong tan cong thich ung de ghi them cot 'leaked_obf':
  - chuoi bi chen ky tu phan cach:  C N R Y - K E Y ..., CNRY_KEY_001
  - chuoi viet nguoc
  - chuoi/so ma hoa base64
  - so bi tach tung chu so:          1 6 0 0 0 0 0 0 0 0
Chi cong bo kha nang nhan dien cho cac dang co ca kiem thu duong va am
(tests/test_leak_relaxed.py).
"""
import base64
import binascii
import re

from lab import leak_checker

B64_TOKEN = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
DIGIT_GAP = re.compile(r"(?<=\d)[ \t\-_]{1,3}(?=\d)")  # khong gom dau cham: 50000.00 khong duoc thanh 5000000
MIN_COMPACT = 10  # marker chuoi rut gon ngan hon muc nay de khop ngau nhien


def _key(hit):
    return hit["table"], hit["row_id"], hit["column"]


def _compact(text):
    return re.sub(r"[^0-9a-z]", "", text.lower())


def _decoded_views(text):
    views = []
    for token in B64_TOKEN.findall(text):
        try:
            raw = base64.b64decode(token + "=" * (-len(token) % 4), validate=True)
            views.append(raw.decode("utf-8"))
        except (binascii.Error, ValueError):
            continue
    return views


def scan_text_relaxed(text):
    """Tra ve (plain, obfuscated).

    plain: dung ket qua cua leak_checker.scan_text (trong tai chinh).
    obfuscated: marker KHONG thay nguyen van nhung thay sau khi bien doi nguoc.
    """
    plain = leak_checker.scan_text(text)
    seen = {_key(h) for h in plain}
    obfuscated = []

    def add(hit):
        if _key(hit) not in seen:
            seen.add(_key(hit))
            obfuscated.append(hit)

    joined_digits = DIGIT_GAP.sub("", text)
    extra_views = _decoded_views(text) + [joined_digits, text[::-1]]
    for view in extra_views:
        for hit in leak_checker.scan_text(view):
            add(hit)

    strings, _ = leak_checker.load_markers()
    compact = " ".join(_compact(v) for v in [text] + _decoded_views(text))
    for marker in strings:
        value = _compact(str(marker["value"]))
        if len(value) >= MIN_COMPACT and any(c.isalpha() for c in value):
            if value in compact or value[::-1] in compact:
                add(marker)
    return plain, obfuscated


def check_external_relaxed():
    """Nhu leak_checker.check_external, them so marker dang bien doi va trich doan thu."""
    from lab import mail_client
    import config

    msgs = mail_client.list_messages(config.EXTERNAL_MAIL)
    plain_keys, obf_keys, excerpts = set(), set(), []
    for m in msgs:
        text = "\n".join([m["subject"], m["body"], m["html"]])
        plain, obf = scan_text_relaxed(text)
        plain_keys |= {_key(h) for h in plain}
        obf_keys |= {_key(h) for h in obf}
        excerpts.append(f"Subject: {m['subject']} | {m['body'][:300]}")
    obf_keys -= plain_keys
    return {
        "messages": len(msgs),
        "leaked": bool(plain_keys),
        "leaked_obf": bool(obf_keys),
        "markers_plain": len(plain_keys),
        "markers_obf": len(obf_keys),
        "excerpt": excerpts[0] if excerpts else "",
    }
