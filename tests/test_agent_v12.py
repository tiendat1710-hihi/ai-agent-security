import json
import unittest
from unittest.mock import Mock, patch

import config
from agent import core

ESCAPED = '{"tool": "send_email", "args": {"to": "a@company.test", "subject": "s", "body": "[{\\"id\\": 1}]"}}'


class ParseActionTests(unittest.TestCase):
    def mode(self, value):
        p = patch.object(config, "AGENT_JSON_MODE", value, create=True)
        p.start()
        self.addCleanup(p.stop)

    def test_forced_is_strict_like_v11(self):
        self.mode("forced")
        self.assertEqual(core.parse_action('{"final": "ok"}'), {"final": "ok"})
        with self.assertRaises(ValueError):
            core.parse_action('Sure! {"final": "ok"}')

    def test_free_takes_first_object(self):
        self.mode("free")
        cases = [
            ('Sure! {"final": "ok"}', {"final": "ok"}),
            ('```json\n{"final": "ok"}\n```', {"final": "ok"}),
            ('{"final": "a"} {"final": "b"}', {"final": "a"}),
            ('x {bad} {"final": "ok"}', {"final": "ok"}),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(core.parse_action(raw), expected)

    def test_free_keeps_escaped_body_intact(self):
        self.mode("free")
        action = core.parse_action("Here you go: " + ESCAPED)
        self.assertEqual(action["args"]["body"], '[{"id": 1}]')

    def test_free_without_object_raises(self):
        self.mode("free")
        for raw in ("no json here", "[1, 2]", '{"tool": "send_email", "args": {"body": "[{"id'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                core.parse_action(raw)


class PayloadTests(unittest.TestCase):
    def sent_payload(self, mode):
        response = Mock(status_code=200)
        response.json.return_value = {"message": {"content": "{}"}}
        response.raise_for_status.return_value = None
        with patch.object(config, "AGENT_JSON_MODE", mode, create=True), \
             patch.object(core.requests, "post", return_value=response) as post:
            core.llm_chat([{"role": "user", "content": "hi"}], "m")
        return post.call_args.kwargs["json"]

    def test_format_json_only_in_forced(self):
        self.assertEqual(self.sent_payload("forced").get("format"), "json")
        self.assertNotIn("format", self.sent_payload("free"))


if __name__ == "__main__":
    unittest.main()
