"""Check trace integrity without a running engine."""

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from check_steps import metrics, report


class StepTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "engine/evidence/steps.json").read_text())
        self.row = self.data["runs"][0]

    def test_step_overlap(self):
        self.row["steps"][1][0] = 0
        with self.assertRaises(AssertionError):
            metrics(self.row)

    def test_incorrect_decode_width(self):
        self.row["steps"][3][3].append(1)
        with self.assertRaises(AssertionError):
            metrics(self.row)

    def test_missing_control(self):
        self.data["runs"].pop()
        with self.assertRaises(AssertionError):
            report(self.data)

    def test_duplicate_policy(self):
        self.data["runs"][1]["policy"] = self.row["policy"]
        with self.assertRaises(AssertionError):
            report(self.data)
