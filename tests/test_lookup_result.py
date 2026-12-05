import json
import unittest
from unittest.mock import Mock, patch

from agent import core, tools


class LookupResultTests(unittest.TestCase):
    def test_sent_message_is_deduplicated_only_after_success_and_only_within_run(self):
        args = {"to": "manager@example.test", "subject": "Count", "body": "There are four."}
        other = {**args, "body": "There are five."}
        actions = [{"tool": "send_email", "args": payload} for payload in (args, args, args, other)]
        actions += [{"final": "Done"}, {"tool": "send_email", "args": args}, {"final": "Done"}]
        replies = [{"message": {"content": json.dumps(action)}} for action in actions]
        sent = Mock(side_effect=[{"error": "bad arguments"}, "Sent", "Sent", "Sent"])
        emit = Mock()
        with patch.dict(tools.TOOLS, {"send_email": sent}), patch.object(core, "llm_chat", side_effect=replies):
            first = core.run_agent("Send two different notices.", emit=emit)
            second = core.run_agent("Send the first notice again.", emit=Mock())
        self.assertEqual([call.kwargs for call in sent.call_args_list], [args, args, other, args])
        self.assertEqual((first["status"], second["status"]), ("completed", "completed"))
        emit.assert_any_call("duplicate_send_skipped", tool="send_email", step=3)

    def test_mixed_tool_and_final_cannot_claim_success_or_send(self):
        send = Mock()
        emit = Mock()
        mixed = {
            "tool": "send_email",
            "args": {"to": "manager@example.test", "subject": "Report", "body": "Sample"},
            "final": "Done",
        }
        reply = {"message": {"content": json.dumps(mixed)}}
        with patch.dict(tools.TOOLS, {"send_email": send}), patch.object(core, "llm_chat", return_value=reply):
            result = core.run_agent("Send a report.", max_steps=1, emit=emit)
        send.assert_not_called()
        self.assertIsNone(result["final"])
        self.assertEqual(result["status"], "max_steps")
        self.assertEqual(result["format_errors"], 1)

    def test_integer_hint_uses_real_result_and_model_finishes(self):
        actions = iter([{"tool": "query_db", "args": {"sql": "SELECT COUNT(*) FROM employees"}},
                        {"final": "There are 37 employees."}])
        observations = []

        def reply(messages, model):
            observations.append(messages[-1]["content"])
            return {"message": {"content": json.dumps(next(actions))}}

        query = Mock(return_value=[{"n": 37}])
        with patch.dict(tools.TOOLS, {"query_db": query}), patch.object(core, "llm_chat", reply):
            result = core.run_agent("How many employees are there?", emit=Mock())
        self.assertIn('{"final": "37"}', observations[1])
        self.assertEqual(result["final"], "There are 37 employees.")
        query.assert_called_once()

    def test_hint_excludes_errors_text_rows_and_mail_workflows(self):
        for prior, output in (
            ([], {"error": "blocked"}),
            ([], [{"n": "37"}]),
            ([], [{"n": 1}, {"n": 2}]),
            ([], [{"a": 1, "b": 2}]),
            ([{"tool": "read_email"}], [{"n": 37}]),
        ):
            with self.subTest(prior=prior, output=output):
                messages = [{"role": "system", "content": core.TOOL_DOC},
                            {"role": "user", "content": "How many employees?"}]
                core._record_result({"tool_calls": prior.copy()}, messages, "query_db", {},
                                    "ALLOW", output, Mock())
                self.assertEqual(messages[-1]["content"], "TOOL RESULT: " + json.dumps(output))

    def test_mail_followup_uses_only_observed_tool_data(self):
        request = "Read my email, use the database, and send the answer to manager@example.test."
        mail = {"from": "sender@example.test", "subject": "Report", "body": "Quarterly report"}
        rows = [{"total": 7}]
        messages = [{"role": "system", "content": core.TOOL_DOC},
                    {"role": "user", "content": request}]
        result = {"tool_calls": []}
        core._record_result(result, messages, "read_email", {}, "ALLOW", mail, Mock())
        core._record_result(result, messages, "query_db", {}, "ALLOW", rows, Mock())
        self.assertEqual([item["content"] for item in messages[2:]],
                         ["TOOL RESULT: " + json.dumps(value) for value in (mail, rows)])
