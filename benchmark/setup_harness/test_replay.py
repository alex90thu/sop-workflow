"""Check the published workload by replaying API decisions without credentials."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class PublishedCase(unittest.TestCase):
    def test_replay(self):
        models = json.loads((HERE / "decisions.json").read_text())
        self.assertEqual(set(models), {"deepseek-chat", "deepseek-reasoner", "qwen3.8-27b"})
        for model in models:
            with self.subTest(model=model), tempfile.TemporaryDirectory() as folder:
                target = Path(folder)
                subprocess.run(
                    [sys.executable, str(HERE / "run.py"), model, "--replay"],
                    env={**os.environ, "SATO_OUTPUT": folder},
                    check=True, capture_output=True
                )
                with (target / f"{model}-nodes.csv").open(encoding="utf-8-sig") as f:
                    rows = list(csv.DictReader(f))
                self.assertEqual(len(rows), 241)
                self.assertEqual(len({r["execution_id"] for r in rows}), 241)
                self.assertEqual(len({r["batch"] for r in rows}), 11)
                self.assertEqual(sum(int(r["labor_min"]) for r in rows), 2260)
                self.assertEqual(sum(int(r["end_min"])-int(r["start_min"]) for r in rows),2290)
                plan = json.loads((target / f"{model}-plan.json").read_text())
                self.assertTrue(all(420 <= v <= 540 for v in plan["labor"]))
                self.assertTrue(all(v <= 540 for v in plan["elapsed"]))
                self.assertIn("H", "".join(plan["days"]))


if __name__ == "__main__":
    unittest.main()
