import json
import tempfile
import unittest
from pathlib import Path

from kairos.vlm.config import RAY, XYZ
from kairos.vlm.panel import features


class InputTests(unittest.TestCase):
    def data(self):
        prompt = "<image>\nImage width and height in pixels: 100, 50. Target box in normalized units: [100,200,300,400]\n"
        camera = "\nCamera intrinsics K in original image pixels: [[50,0,40],[0,60,25],[0,0,1]]"

        def row(q, y):
            return dict(
                id="sample",
                task="location",
                component="a",
                images=["train.png"],
                messages=[
                    dict(role="user", content=prompt + q),
                    dict(role="assistant", content=json.dumps(y)),
                ],
            )

        label = dict(center_camera_m=[1, 2, 2])
        return dict(
            control=row(XYZ + camera, label),
            xyz=row(XYZ, label),
            ray=row(RAY, dict(ray_xy=[0.5, 1], depth_m=2)),
        )

    def test_camera_panel(self):
        z, known = features(**self.data())
        self.assertFalse(known)
        self.assertEqual(z[4:8], [0.5, 1.2, 0.4, 0.5])
        data = self.data()
        data["ray"]["messages"][1]["content"] = '{"ray_xy":[1,0],"depth_m":2}'
        with self.assertRaises(AssertionError):
            features(**data)

    def test_packing_and_split_integrity(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Install Pillow to exercise packing")
        from kairos.vlm.prepare import manifest, pack

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = self.data()
            for name in ("general", "common"):
                data[name] = dict(data["xyz"], id=name)
            for name, row in data.items():
                (root / (name + ".jsonl")).write_text(json.dumps(row) + "\n")
            Image.new("RGB", (8, 8)).save(root / "train.png")
            dst = root / "packed"
            pack(root, dst)
            check = manifest(dst, [], True)
            self.assertEqual(check["sizes"]["location"], 1)
            self.assertEqual(
                (dst / "media/images.pack").stat().st_size,
                (root / "train.png").stat().st_size,
            )
            record = json.loads((dst / "xyz.jsonl").read_text())
            record.update(id="held", component="held", messages=record["messages"][:1])
            (dst / "evaluation.jsonl").write_text(json.dumps(record) + "\n")
            with self.assertRaisesRegex(ValueError, "overlap"):
                manifest(dst, [], True)

    def test_pack_rejects_traversal(self):
        try:
            from kairos.vlm.prepare import pack
        except ModuleNotFoundError as exc:
            if exc.name == "PIL":
                self.skipTest("Install Pillow to exercise packing")
            raise
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = dict(self.data()["xyz"], images=["../outside.png"])
            (root / "general.jsonl").write_text(json.dumps(row) + "\n")
            with self.assertRaisesRegex(ValueError, "relative"):
                pack(root, root / "packed")
