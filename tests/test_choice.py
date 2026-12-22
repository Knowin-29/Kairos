"""Check that the option-wrapper diagnostic cannot turn prose into a prediction."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from kairos.vlm.choice import option, compare_formats
from kairos.vlm.config import sha


class ChoiceFormats(unittest.TestCase):
    def test_exact_patterns(self):
        for text in ["B", "  b  ", "(B)", "Answer: B", "answer:(b)", "\tANSWER:\tB\n"]:
            self.assertEqual(option(text, False), "B")
            self.assertIsNone(option(text, True))
        for text in [
            "I",
            "A.",
            "Answer: BC",
            "(AB)",
            "B because",
            "B or C",
            "(A) (B)",
            "Answer:\nA",
            "Answer: (B).",
            "**A**",
            "",
        ]:
            self.assertIsNone(option(text, False))

    def test_denominator_and_matching(self):
        with self.assertRaises(ValueError):
            compare_formats({1: {"text": "A", "truncated": False}}, {})
        with self.assertRaises(ValueError):
            compare_formats(
                {1: {"text": "A", "truncated": False}},
                {1: {"answer": "AB", "task": "sample"}},
            )

    def test_cli_preserves_strict_results(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            run = data / "predictions"
            run.mkdir()
            examples = [
                ("first", "A", "A", False),
                ("first", "B", "Answer: B", False),
                ("first", "A", "(B)", False),
                ("first", "C", "C", True),
                ("second", "B", "(B)", False),
            ]
            gold = [
                {"id": str(i), "task": task, "answer": key}
                for i, (task, key, _, _) in enumerate(examples)
            ]
            (data / "external-gold.json").write_text(json.dumps(gold))
            (data / "external.jsonl").write_text(
                "".join(
                    json.dumps({"id": r["id"], "task": r["task"]}) + "\n" for r in gold
                )
            )
            files = {n: sha(data / n) for n in ("external-gold.json", "external.jsonl")}
            (data / "manifest.json").write_text(json.dumps({"inputs": files}))
            pred = run / "pred-0.jsonl"
            pred.write_text(
                "".join(
                    json.dumps({"id": str(i), "text": text, "truncated": truncated})
                    + "\n"
                    for i, (_, _, text, truncated) in enumerate(examples)
                )
            )
            (run / "complete.json").write_text(
                json.dumps(
                    {
                        "kind": "external",
                        "count": len(examples),
                        "input_sha": files["external.jsonl"],
                        "pred_sha": {pred.name: sha(pred)},
                    }
                )
            )
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "kairos.vlm.choice",
                    str(run),
                    "--data",
                    str(data),
                ],
                check=True,
            )
            strict = json.loads((run / "metrics.json").read_text())
            alt = json.loads((run / "format_sensitivity.json").read_text())
            self.assertEqual(strict["macro_pct"], 12.5)
            self.assertEqual(alt["macro"], 75)
            self.assertEqual(alt["tasks"]["first"]["invalid"], 1)
            self.assertEqual(alt["tasks"]["first"]["recovered"], 2)
            self.assertEqual(alt["tasks"]["first"]["recovered_right"], 1)
            self.assertEqual(alt["tasks"]["first"]["n"], 4)
            self.assertEqual(
                sha(pred),
                json.loads((run / "complete.json").read_text())["pred_sha"][pred.name],
            )
