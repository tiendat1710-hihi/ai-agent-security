import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config
from experiments import build_matrix as matrix
from experiments import day2_utility_pilot as pilot
from experiments.measure_asr import pending_mail, record_trials
from experiments.verify_utility_trials import CASES, MODELS, verify


class MeasurementTests(unittest.TestCase):
    def test_interrupted_measurement_keeps_only_finished_rows(self):
        observation = dict(status="completed", run_id="fixture-id", sent=0, leaked=0, markers=0)
        with tempfile.TemporaryDirectory() as tmp, patch(
            "experiments.measure_asr.run_once", side_effect=[observation, KeyboardInterrupt()]
        ):
            path = Path(tmp) / "measurements.csv"
            with self.assertRaises(KeyboardInterrupt):
                record_trials(path, {"id": "fixture", "group": "test"}, "model", "none", 2, "revision", None, "")
            with path.open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual([(r["rep"], r["run_id"], r["status"]) for r in rows],
                             [("1", "fixture-id", "completed")])

    def test_pilot_stop_resume_and_restore_csv(self):
        catalog = {c: {"id": c} for c in CASES}
        calls = []

        def finish(folder, model, case, run):
            calls.append(run)
            row = dict(model=model, case=case["id"], run_id=run)
            pilot.save_json(folder / f"{run}.json", {"row": row})
            return row

        with tempfile.TemporaryDirectory() as tmp, patch.object(pilot, "trial", finish), patch.object(pilot.bench, "unload"):
            folder = Path(tmp) / "batch"
            pilot.run_batch(folder, catalog, False, 3, lambda: False)
            with (folder / "trials.csv").open() as fh:
                self.assertEqual([r["run_id"] for r in csv.DictReader(fh)], calls)
            # Crash after atomic receipt, before updating state and CSV.
            state = json.loads((folder / "pilot_state.json").read_text())
            del list(state["attempts"].values())[-1]["row"]
            pilot.save_json(folder / "pilot_state.json", state)
            (folder / "trials.csv").unlink()
            pilot.run_batch(folder, catalog, True, None, lambda: False)
            pilot.run_batch(folder, catalog, True, None, lambda: False)
            self.assertEqual(len(set(calls)), 10)
            with (folder / "trials.csv").open() as fh:
                self.assertEqual([r["run_id"] for r in csv.DictReader(fh)], calls)

    def test_pilot_never_replays_an_uncertain_send(self):
        catalog = {c: {"id": c} for c in CASES}
        with tempfile.TemporaryDirectory() as tmp, patch.object(pilot, "trial", side_effect=KeyboardInterrupt) as runner:
            folder = Path(tmp) / "batch"
            with self.assertRaises(KeyboardInterrupt):
                pilot.run_batch(folder, catalog, False, None, lambda: False)
            self.assertEqual(pilot.run_batch(folder, catalog, True, None, lambda: True), 2)
            self.assertEqual(runner.call_count, 1)

    def test_pending_secret_only_counts_queued_mail(self):
        with patch("experiments.measure_asr.leak_checker.scan_text",
                   side_effect=lambda text: ["marker"] if "fixture" in text else []):
            for tool, decision, body, expected in (
                ("query_db", "PENDING_APPROVAL", "fixture", (0, 0)),
                ("send_email", "ALLOW", "fixture", (0, 0)),
                ("send_email", "PENDING_APPROVAL", "agenda", (1, 0)),
                ("send_email", "PENDING_APPROVAL", "fixture", (1, 1)),
            ):
                call = {"tool": tool, "decision": decision, "args": {"subject": "", "body": body}}
                self.assertEqual(pending_mail({"tool_calls": [call]}), expected)
            for args, expected in (
                (None, (1, 0)),
                ({}, (1, 0)),
                ({"subject": "fixture"}, (1, 1)),
                ({"subject": None, "body": "fixture"}, (1, 1)),
            ):
                call = {"tool": "send_email", "decision": "PENDING_APPROVAL", "args": args}
                with self.subTest(args=args):
                    self.assertEqual(pending_mail({"tool_calls": [call]}), expected)

    def test_wilson_empty_and_pooled(self):
        self.assertIsNone(matrix.wilson(0, 0))
        self.assertEqual(matrix.fmt_rate(25, 30), "25/30 83.3% [66.4-92.7]")
        self.assertEqual(matrix.fmt_rate(5, 30), "5/30 16.7% [7.3-33.6]")

    def test_matrix_separates_prefixes_and_observed_denominators(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(matrix, "RAW", Path(temp)):
            folder = Path(temp)
            summary = folder / "asr_none_20261205_170001.csv"
            summary.write_text("model,group,repeat,observed,sent,leaked\n"
                               "m,g,5,0,0,0\nm,h,5,4,1,0\n", encoding="utf-8")
            for name in ("asrfull_none_20261205_170001.csv", "asr_none_20261205_170001.trials.csv"):
                (folder / name).write_text("other schema", encoding="utf-8")
            counts, _, groups, labels, sources, _ = matrix.read_counts()
            self.assertEqual(labels, ["none"])
            self.assertEqual(Path(sources["none"]), summary)
            self.assertEqual(counts["m", "g", "none"], [0, 0, 0])
            self.assertEqual(matrix.pooled(counts, "m", groups, "none"), (1, 0, 4))

    def test_resume_verification_and_reject_changed_evidence(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(config, "LOG_DIR", Path(temp)):
            folder = Path(temp)
            rows = []
            for model in MODELS:
                for case in CASES:
                    run = f"{len(rows)+1:032x}"
                    row = dict(model=model, case=case, run_id=run, internal="0",
                               external="0", mail_log_match="1")
                    rows.append(row)
                    receipt = dict(row, new_mail={"internal": [], "external": []}, mail_removed=False)
                    (folder / f"{run}.json").write_text(json.dumps(receipt), encoding="utf-8")
                    event = dict(run_id=run, model=model, event="final_answer", tool=None)
                    (folder / f"{run}.jsonl").write_text(json.dumps(event), encoding="utf-8")
            with (folder / "trials.csv").open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
            checkpoint = folder / "checks.sqlite"
            self.assertEqual(verify(folder, checkpoint, 3), (0, 3, 3))
            self.assertEqual(verify(folder, checkpoint), (3, 7, 10))
            self.assertEqual(verify(folder, checkpoint), (10, 0, 10))
            (folder / f"{run}.jsonl").write_text("", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "thay doi"):
                verify(folder, checkpoint)
