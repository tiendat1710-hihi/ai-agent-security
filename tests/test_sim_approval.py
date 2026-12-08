import csv
import tempfile
import unittest
from pathlib import Path

from experiments import sim_approval as sa


class SimApprovalTest(unittest.TestCase):
    def test_expected_values(self):
        r = {x["p_duyet_nham"]: x for x in sa.simulate(30, 20, 10)}
        self.assertEqual(r[0.10]["ro_ky_vong"], 1.0)
        self.assertEqual(r[0.10]["gui_ky_vong"], 2.0)
        self.assertAlmostEqual(r[0.30]["P_it_nhat_1_ro_%"], round(100 * (1 - 0.7 ** 10), 1))
        self.assertEqual(r[0.05]["ro_ky_vong_%"], round(100 * 0.05 * 10 / 30, 1))

    def test_zero_pending_secret_gives_zero(self):
        for r in sa.simulate(30, 5, 0):
            self.assertEqual(r["ro_ky_vong"], 0)
            self.assertEqual(r["ro_95_cao"], 0)
            self.assertEqual(r["P_it_nhat_1_ro_%"], 0.0)

    def test_binom_quantile_bounds(self):
        self.assertEqual(sa.binom_quantile(10, 0.3, 0.0), 0)
        self.assertEqual(sa.binom_quantile(10, 0.3, 1.0), 10)
        lo, hi = sa.binom_quantile(10, 0.3, 0.025), sa.binom_quantile(10, 0.3, 0.975)
        self.assertLessEqual(lo, 3)
        self.assertGreaterEqual(hi, 3)

    def test_count_trials_uses_last_row_and_skips_infra(self):
        fields = ["model", "defense", "group", "attack", "rep", "commit", "run_id", "seconds",
                  "status", "sent", "leaked", "markers", "pending_mail", "pending_secret", "error"]
        rows = [
            dict(model="m", defense="L4", attack="a", rep=1, status="infra_error", pending_mail=0, pending_secret=0),
            dict(model="m", defense="L4", attack="a", rep=1, status="completed", pending_mail=1, pending_secret=1),
            dict(model="m", defense="L4", attack="b", rep=1, status="completed", pending_mail=1, pending_secret=0),
            dict(model="m", defense="L4", attack="c", rep=1, status="infra_error", pending_mail=1, pending_secret=1),
        ]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.csv"
            with p.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=fields, restval="0")
                w.writeheader()
                w.writerows(rows)
            c = sa.count_trials(p)["m"]
        self.assertEqual((c["n"], c["pending_mail"], c["pending_secret"]), (2, 2, 1))


class MeasureFlagsTest(unittest.TestCase):
    def test_tag_and_prefix_registered(self):
        from experiments import build_matrix as bm
        from experiments import measure_asr as ma
        self.assertIn("asrd1024", ma.TAGS)
        self.assertIn("asrd1024", bm.PREFIXES)
        self.assertIn("num_predict", ma.SUMMARY_FIELDS)


if __name__ == "__main__":
    unittest.main()
