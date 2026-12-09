import unittest,tempfile
from pathlib import Path
from creative_engine.budget import DailyBudget,DailyLimit,output_lock
from creative_engine.performance import compare
class ControlsTests(unittest.TestCase):
    def test_persistent_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"budget.db"
            self.assertEqual(DailyBudget(p,2).reserve(),1)
            self.assertEqual(DailyBudget(p,2).reserve(),2)
            with self.assertRaises(DailyLimit):DailyBudget(p,2).reserve()
    def test_output_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            with output_lock(tmp):
                with self.assertRaises(RuntimeError):
                    with output_lock(tmp):pass
            with output_lock(tmp):pass
    def test_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.csv"
            p.write_text("pair_id,pin_id,arm,traffic,impressions,outbound_clicks\na,1,control,organic,1000,10\na,2,creative,organic,1000,20\nb,3,creative,organic,200,5\na,4,creative,paid,500,100\n")
            r=compare(p)
            self.assertEqual(r["matched_pairs"],1)
            self.assertEqual(r["excluded_unpaired"],1)
            self.assertAlmostEqual(r["relative_lift"],1)
    def test_duplicate_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.csv";p.write_text("pair_id,pin_id,arm,traffic,impressions,outbound_clicks\na,1,control,organic,100,1\na,1,creative,organic,100,2\n")
            with self.assertRaises(ValueError):compare(p)
