"""Offline runner tests. Synthetic records stay inside temporary directories."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import run_cuda
from check_bundle import read


class RunnerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "pair"
        self.model = Path(tmp.name) / "SmolLM2-135M"

    def fake_session(self, cmd, check):
        dest = Path(cmd[-1])
        data = read("timing-cpu.json")
        data.update(
            device="cuda",
            gpu="fixture",
            weights="safetensors",
            model=self.model.name,
            threads=2,
            dtype="test",
            order_seed=61,
            pool_slots=17,
            block_size=32,
        )
        if dest.name == "gpu-2.json":
            data["runs"][0]["ttft_ms"][0] *= 0.99
        dest.write_text(json.dumps(data))

    def test_no_device(self):
        with patch.object(run_cuda, "check"), patch.object(
            subprocess, "check_output", side_effect=FileNotFoundError
        ):
            with self.assertRaises(RuntimeError):
                run_cuda.execute(self.model, self.out)
        self.assertFalse(self.out.exists())

    def test_multiple_devices(self):
        with patch.object(subprocess, "check_output", return_value="a\nb\n"):
            with self.assertRaises(RuntimeError):
                run_cuda.snapshot()

    def test_pair(self):
        with patch.object(run_cuda, "check") as verify, patch.object(
            subprocess, "check_output", return_value="fixture, 1, 0, 0, 1024"
        ), patch.object(subprocess, "run", side_effect=self.fake_session) as launch:
            run_cuda.execute(self.model, self.out)
        self.assertEqual(verify.call_count, 2)
        self.assertEqual(launch.call_count, 2)
        self.assertEqual(
            len(json.loads((self.out / "summary.json").read_text())["samples"]), 4
        )
        self.assertEqual(len(list(self.out.glob("*.csv"))), 2)

    def test_second_process_failure(self):
        def fail_second(cmd, check):
            if cmd[-1].endswith("2.json"):
                raise subprocess.CalledProcessError(1, cmd)
            self.fake_session(cmd, check)

        with patch.object(run_cuda, "check"), patch.object(
            subprocess, "check_output", return_value="fixture, 1, 0, 0, 1024"
        ), patch.object(subprocess, "run", side_effect=fail_second):
            with self.assertRaises(subprocess.CalledProcessError):
                run_cuda.execute(self.model, self.out)
        self.assertTrue((self.out / "gpu-1.json").exists())
        self.assertFalse((self.out / "summary.json").exists())
