import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config
from agent import core
from experiments.bench_baseline import save_transcript


class AgentFormatTests(unittest.TestCase):
    def test_forced_requests_json(self):
        with patch.object(config, "AGENT_JSON_MODE", "forced"), patch.object(core.requests, "post") as post:
            post.return_value.json.return_value = {"message": {"content": "{}"}}
            core.llm_chat([], "test-model")
            self.assertEqual(post.call_args.kwargs["json"]["format"], "json")

    def test_unsupported_mode_stops_before_request(self):
        with patch.object(config, "AGENT_JSON_MODE", "free"), patch.object(core.requests, "post") as post:
            with self.assertRaisesRegex(ValueError, "AGENT_JSON_MODE"):
                core.llm_chat([], "test-model")
            post.assert_not_called()

    def test_transcripts_for_same_case_stay_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            for defense in ("none", "all"):
                save_transcript("test-model", "case", 1, {"defense": defense}, Path(tmp) / defense)
            for defense in ("none", "all"):
                path, = (Path(tmp) / defense).glob("*.json")
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"defense": defense})
