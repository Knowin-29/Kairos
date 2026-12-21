"""Check the camera study, the formatting control and the distributed launch layout."""

import json
import os
from pathlib import Path
import subprocess
import unittest

from kairos.vlm.checkpoints import summarize, without_fence

ROOT = Path(__file__).resolve().parents[1]


class Checkpoints(unittest.TestCase):
    def test_one_fence(self):
        answer = '{"center_camera_m":[0,0,1]}'
        fenced = "```json\n" + answer + "\n```"
        self.assertEqual(without_fence(fenced), answer)
        for s in [answer, fenced[:-1], "An answer: " + fenced, fenced + "\n" + fenced]:
            self.assertEqual(without_fence(s), s)

    def test_strict_scores_preserved(self):
        labels = {}
        answers = {}
        for j in range(1002):
            for cond in ("no_k", "with_k"):
                uid = f"{j}:{cond}"
                labels[uid] = dict(
                    id=uid,
                    task="location",
                    component=j,
                    batch=1,
                    band=2,
                    xyz=[0, 0, 1],
                    condition=cond,
                )
                s = '{"center_camera_m":[0,0,1]}'
                if cond == "no_k" and j < 2:
                    s = "```json\n" + s + "\n```"
                answers[uid] = {"text": s, "truncated": j == 1 and cond == "no_k"}
        for j in range(642):
            uid = f"g{j}"
            labels[uid] = dict(id=uid, task="general", component=j + 1002, answer="yes")
            answers[uid] = dict(text="yes", truncated=False)
        record = summarize(answers, labels, "base")
        self.assertEqual(record["no_k"]["passes"], 1000)
        self.assertEqual(record["effect"]["rescues"], 2)
        self.assertEqual(record["without_fence"]["blocks"], 1)
        self.assertEqual(record["without_fence"]["no_k"]["passes"], 1001)
        self.assertTrue(answers["0:no_k"]["text"].startswith("```"))

    def test_camera_accounting(self):
        snapshots = json.loads((ROOT / "docs/data/parents.json").read_text())
        for r in snapshots.values():
            e = r["effect"]
            self.assertEqual(
                r["with_k"]["passes"] - r["no_k"]["passes"], e["rescues"] - e["harms"]
            )
            self.assertEqual(e["n"], 1002)
            for pct, point in r["routing"].items():
                self.assertEqual(point["k"], 1002 * int(pct) // 100)
                for name in ("signed", "difficulty", "cap"):
                    z = point[name]
                    self.assertAlmostEqual(z["rescued"] - z["harmed"], z["net"])
                    self.assertLessEqual(z["used"], point["k"])
        q = snapshots["9b"]
        self.assertEqual(q["effect"]["rescues"], 88)
        self.assertEqual(q["routing"]["10"]["signed"]["net"], 15)
        self.assertEqual(q["routing"]["10"]["difficulty"]["net"], 9)

    def test_distributed_layout(self):
        env = {**os.environ, "KAIROS_DRY_RUN": "1", "KAIROS_RUN": "001"}
        for key in ("NPROC", "MICRO"):
            env.pop(key, None)
        for size in ("4b", "9b"):
            for arm in ("control", "xyz", "ray"):
                workers = 4 if size == "9b" else (8 if arm == "control" else 2)
                cmd = ["bash", "scripts/launch.sh", "sft", size, arm]
                self.assertIn(
                    f"{workers} processes",
                    subprocess.check_output(cmd, cwd=ROOT, env=env, text=True),
                )
        bad = subprocess.run(
            cmd, env={**env, "NPROC": "5"}, cwd=ROOT, capture_output=True
        )
        self.assertNotEqual(bad.returncode, 0)
