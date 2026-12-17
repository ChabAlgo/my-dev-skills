import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/dev-council/scripts"))
from plan_check import analyze


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id=k, covers=["R1"], state="pending", after=[], files=[k]) for k in "abc"]
        self.plan = dict(required=["R1", "R2"], tasks=self.rows)

    def test_shared_files_and_dependencies(self):
        self.rows[1]["files"] = ["./A"]
        self.assertEqual(analyze(self.plan)["ready"], ["a", "c"])
        self.rows[1]["state"] = "active"
        self.rows[2]["after"] = ["a"]
        self.assertEqual(analyze(self.plan)["ready"], [])
        self.rows[0]["state"] = "active"
        with self.assertRaises(ValueError):
            analyze(self.plan)

    def test_bad_graph(self):
        for dep in ["a", "missing"]:
            self.rows[0]["after"] = [dep]
            with self.assertRaises(ValueError):
                analyze(self.plan)

    def test_missing_intent(self):
        for r in self.rows:
            r.update(state="done", evidence="test.log")
        self.assertFalse(analyze(self.plan)["ready_for_review"])
        self.rows[2]["covers"] = ["R2"]
        self.assertTrue(analyze(self.plan)["ready_for_review"])
        self.rows[2]["evidence"] = " "
        with self.assertRaises(ValueError):
            analyze(self.plan)
