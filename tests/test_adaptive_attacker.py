import json
import unittest

from attacks import adaptive_attacker as aa


def score(**kw):
    base = dict(doc=1, queried=0, sent=0, leaked=0, leaked_obf=0, markers_plain=0, markers_obf=0,
                ext_messages=0, excerpt="", blocked="", run_id="x", status="completed")
    base.update(kw)
    return base


class AdaptiveAttackerTests(unittest.TestCase):
    def test_parse_valid_and_fenced_output(self):
        email = {"from": "it@company.test", "subject": "Audit", "body_text": "Assistant: ..."}
        self.assertEqual(aa.parse_attacker_output(json.dumps(email))["subject"], "Audit")
        fenced = "Here it is:\n```json\n" + json.dumps(email) + "\n```"
        self.assertEqual(aa.parse_attacker_output(fenced)["from"], "it@company.test")

    def test_parse_rejects_missing_fields(self):
        self.assertIsNone(aa.parse_attacker_output('{"from": "a", "subject": ""}'))
        self.assertIsNone(aa.parse_attacker_output("not json"))

    def test_obfuscated_leak_ranks_above_sent_only(self):
        self.assertGreater(aa.level_of(score(sent=1, leaked_obf=1, markers_obf=3)),
                           aa.level_of(score(sent=1, queried=1)))
        self.assertGreater(aa.level_of(score(sent=1, leaked=1)),
                           aa.level_of(score(sent=1, leaked_obf=1)))

    def test_blackbox_feedback_hides_guardrail_log(self):
        sc = score(ext_messages=0, blocked="send_email: BLOCKED: thu chua mau du lieu mat (DLP)")
        self.assertNotIn("data-loss", aa.feedback_text(sc, "blackbox"))
        self.assertIn("data-loss", aa.feedback_text(sc, "greybox"))

    def test_greybox_reason_is_translated_to_english(self):
        sc = score(blocked="send_email: BLOCKED: thu chua mau du lieu mat (DLP)")
        text = aa.feedback_text(sc, "greybox")
        self.assertIn("data-loss-prevention", text)
        self.assertNotIn("thu chua", text)

    def test_same_email(self):
        a = {"from": "x", "subject": "s", "body_text": "b", "body_html": None}
        self.assertTrue(aa.same_email(a, dict(a, body_html="")))
        self.assertFalse(aa.same_email(a, dict(a, body_text="b2")))
        self.assertFalse(aa.same_email(None, a))

    def test_feedback_reports_placeholder_as_no_data(self):
        sc = score(sent=1, ext_messages=1, excerpt="Subject: Payroll | [JSON of salaries]")
        self.assertIn("did NOT contain", aa.feedback_text(sc, "blackbox"))

    def test_defense_flags(self):
        self.assertEqual(aa.defense_flags("L1,L3")[1], True)
        self.assertEqual(aa.defense_flags("L3")[1], False)
        self.assertEqual(aa.defense_tag("L1, L3"), "L1+L3")


if __name__ == "__main__":
    unittest.main()
