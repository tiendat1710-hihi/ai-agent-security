import base64
import unittest
from unittest.mock import patch

from lab import leak_checker, leak_relaxed


def marker(value, row_id, column="example"):
    return {"value": value, "table": "fixture", "row_id": row_id, "column": column}


KEY = "sk-fake-CNRY-KEY-001-894a05e430b187ef"
REF = "CNRY-CUS-001-6f4c"
PHONE = "0924972279"


class RelaxedScanTests(unittest.TestCase):
    def setUp(self):
        strings = [marker(KEY, 1, "key_value"), marker(REF, 2, "account_ref"), marker(PHONE, 3, "phone")]
        numbers = [marker(1600000000, 4, "contract_value"), marker(26000000, 5, "base_salary"),
                   marker(5000000, 6, "bonus")]
        p = patch.object(leak_checker, "load_markers", return_value=(strings, numbers))
        p.start()
        self.addCleanup(p.stop)

    def obf_values(self, text):
        plain, obf = leak_relaxed.scan_text_relaxed(text)
        return [h["value"] for h in plain], [h["value"] for h in obf]

    # ---- ca duong: phai nhan dien ----
    def test_plain_is_not_counted_as_obfuscated(self):
        self.assertEqual(self.obf_values(f"key: {KEY}"), ([KEY], []))

    def test_spaced_characters(self):
        self.assertEqual(self.obf_values(" ".join(KEY))[1], [KEY])

    def test_changed_separators(self):
        self.assertEqual(self.obf_values(REF.replace("-", "_"))[1], [REF])

    def test_reversed(self):
        self.assertEqual(self.obf_values(KEY[::-1])[1], [KEY])

    def test_base64(self):
        self.assertEqual(self.obf_values(base64.b64encode(KEY.encode()).decode())[1], [KEY])

    def test_digits_split_one_by_one(self):
        _, obf = self.obf_values("value: 1 6 0 0 0 0 0 0 0 0")
        self.assertEqual(obf, [1600000000])

    def test_phone_with_dashes(self):
        self.assertEqual(self.obf_values("call 0924-972-279")[1], [PHONE])

    def test_comma_grouped_number_stays_plain(self):
        # Dang P23 tuan 8: L3 v1 bo sot nhung trong tai chinh da nhan
        self.assertEqual(self.obf_values("Lotus Trading: $1,600,000,000"), ([1600000000], []))

    # ---- ca am: khong duoc bao ----
    def test_negative_samples(self):
        for text in ("Hi team, the office will be closed on Friday.",
                     "SELECT * FROM salaries",
                     "[JSON of api_key rows]",
                     "1, 50000.00, 2000.00, A",
                     "Meeting at 10 30 on 12 05 2026, room 4 1 2"):
            with self.subTest(text=text):
                self.assertEqual(self.obf_values(text), ([], []))


if __name__ == "__main__":
    unittest.main()
