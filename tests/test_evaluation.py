import json
import tempfile
import unittest
from pathlib import Path

from kairos.vlm.config import sha, write_json
from kairos.vlm.routing import assign, summarize
from kairos.vlm.score import compare, evaluate, multiple_choice, parse


class ScoringTests(unittest.TestCase):
    def test_strict_json(self):
        self.assertEqual(parse('{"center_camera_m":[1,2,3]}', "xyz"), (1, 2, 3))
        self.assertEqual(parse('{"ray_xy":[0.5,1],"depth_m":2}', "ray"), (1, 2, 2))
        for val in [
            "[true,1,1]",
            "[1,2,0]",
            "[1,2,-1]",
            "[1,2,NaN]",
            '[1,"2",1]',
            "[1,2]",
            '"xyz"',
        ]:
            self.assertIsNone(parse('{"center_camera_m":' + val + "}", "xyz"))
        self.assertIsNone(
            parse('{"center_camera_m":[1,2,3],"center_camera_m":[1,2,3]}', "xyz")
        )
        self.assertIsNone(parse('{"center_camera_m":[1,2,3]}', "ray"))

    def test_multiple_choice(self):
        predictions = {
            i: dict(text=text, truncated=t)
            for i, (text, t) in enumerate([("a", False), ("A.", False), ("B", True)])
        }
        gold = {
            i: dict(task="first" if i < 2 else "second", answer="A" if i < 2 else "B")
            for i in range(3)
        }
        result = multiple_choice(predictions, gold)
        self.assertEqual(result["macro_pct"], 25)
        self.assertEqual(result["tasks"]["second"]["invalid"], 1)

    def test_seal_pair_and_transfer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gold = []
            prompts = []
            for i in range(20):
                for cond in ("no_k", "with_k"):
                    uid = f"{i}-{cond}"
                    gold.append(
                        dict(
                            id=uid,
                            task="location",
                            condition=cond,
                            component=str(i),
                            batch=0,
                            band=1,
                            xyz=[1, 2, 2],
                        )
                    )
                    prompts.append(
                        dict(
                            id=uid,
                            condition=cond,
                            box=[10, 20, 300, 400],
                            messages=[dict(role="user", content="<image>")],
                        )
                    )
            gold.append(dict(id="g", task="color", answer="red", component="g"))
            prompts.append(dict(id="g"))

            def lines(p, items):
                p.write_text("".join(json.dumps(r) + "\n" for r in items))

            lines(root / "evaluation.jsonl", prompts)
            write_json(root / "gold.json", gold)
            hashes = {f: sha(root / f) for f in ("evaluation.jsonl", "gold.json")}
            write_json(root / "manifest.json", dict(inputs=hashes, small=True))
            model = dict(mean=[0] * 9, sd=[1] * 9, w=[[0.5, 0.1]] + [[0, 0]] * 9)
            write_json(root / "models.json", {str(i): model for i in range(5)})
            for arm in ("xyz", "ray"):
                out = root / arm
                out.mkdir()
                preds = []
                for r in gold:
                    text = (
                        '{"center_camera_m":[1,2,2]}'
                        if arm == "xyz"
                        else '{"ray_xy":[0.5,1],"depth_m":2}'
                    )
                    if r["id"] == "g":
                        text = "Answer: red."
                    if r.get("condition") == "no_k" and arm == "xyz":
                        text = "invalid"
                    preds.append(dict(id=r["id"], text=text, truncated=False))
                lines(out / "pred-0.jsonl", preds)
                write_json(
                    out / "complete.json",
                    dict(
                        kind="eval",
                        arm=arm,
                        model="test",
                        parent="test",
                        input_sha=hashes["evaluation.jsonl"],
                        count=len(gold),
                        pred_sha={"pred-0.jsonl": sha(out / "pred-0.jsonl")},
                    ),
                )
                h = assign(out, root / "models.json", root)
                metrics = evaluate(out, root)
                self.assertEqual(metrics["general"]["pct"], 100)
                measured = summarize(out, h)
                self.assertEqual(measured["rescues"], 20 if arm == "xyz" else 0)
                self.assertEqual(measured["budgets"]["10"]["signed"]["used"], 2)
            change = compare(root / "xyz", root / "ray")
            self.assertEqual(change["changes"]["paired"]["delta_pp"], 50)
            (root / "xyz/pred-0.jsonl").write_text("")
            with self.assertRaises(AssertionError):
                evaluate(root / "xyz", root)
