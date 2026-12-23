"""Fault injection for benchmark evidence. No vLLM or model needed."""

import unittest
from copy import deepcopy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from check_bundle import validate, read
from check_pair import compare


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.data = read("timing-cpu.json")
        self.rows = self.data["runs"]

    def rejects(self):
        with self.assertRaises(AssertionError):
            validate(self.data)

    def test_missing_batch(self):
        self.rows.pop()
        self.rejects()

    def test_duplicate_batch(self):
        self.rows[1] = self.rows[0]
        self.rejects()

    def test_invalid_latency(self):
        self.rows[0]["ttft_ms"][0] = float("nan")
        self.rejects()

    def test_incorrect_rate(self):
        self.rows[0]["output_tps"] *= 2
        self.rejects()

    def test_mislabeled_device(self):
        self.data["device"] = "cuda"
        self.rejects()

    def test_order_imbalance(self):
        self.rows[0], self.rows[1] = self.rows[1], self.rows[0]
        self.rejects()

    def test_wrong_shape(self):
        self.rows[0]["lengths"][0] += 1
        self.rejects()

    def test_wrong_start(self):
        self.rows[0]["starts"][2] += 1
        self.rejects()


class PairTests(unittest.TestCase):
    def setUp(self):
        # Synthetic metadata exercises validation only. Never persist fixtures.
        self.a = read("timing-cpu.json")
        self.a.update(
            device="cuda",
            model="SmolLM2-135M",
            gpu="fixture",
            weights="safetensors",
            dtype="test",
            pool_slots=17,
            block_size=32,
            threads=2,
            order_seed=61,
        )
        self.b = deepcopy(self.a)
        self.b["runs"][0]["ttft_ms"][0] *= 0.99

    def test_valid_pair(self):
        self.assertEqual(list(compare(self.a, self.b)), [])

    def test_duplicate_session(self):
        with self.assertRaisesRegex(AssertionError, "duplicate session"):
            list(compare(self.a, self.a))

    def test_different_device(self):
        self.b["gpu"] = "other"
        with self.assertRaisesRegex(AssertionError, "gpu"):
            list(compare(self.a, self.b))

    def test_direction_change(self):
        for row in self.b["runs"]:
            if row["variant"] == "quarter" and row["case"] == "fits":
                row["wall_ms"] *= 0.9
                row["output_tps"] /= 0.9
        self.assertIn(
            ("fits", "quarter", "tps_delta_pct"), list(compare(self.a, self.b))
        )


if __name__ == "__main__":
    unittest.main()
