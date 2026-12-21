"""Pack user-provided image paths, then freeze model and example fingerprints."""

import argparse
import hashlib
import io
import json
import random
from pathlib import Path

from PIL import Image

from .config import ARMS, MODELS, RAY, SEED, XYZ, D, files, order, rows, sha, write_json

GROUPS = ("general", "common", *ARMS, "evaluation", "external")


def pack(source, root):
    """Write images once. Each JSONL then addresses packed bytes by SHA-256."""
    source = source.resolve()
    folder = root / "media"
    folder.mkdir(parents=True, exist_ok=False)
    index = {}
    cache = {}
    with (folder / "images.pack").open("xb") as out:

        def add_image(name):
            path = (source / name).resolve()
            if Path(name).is_absolute() or not path.is_relative_to(source):
                raise ValueError("Images must be relative to the source directory")
            if path in cache:
                return cache[path]
            blob = path.read_bytes()
            key = hashlib.sha256(blob).hexdigest()
            if key not in index:
                with Image.open(io.BytesIO(blob)) as image:
                    image.load()
                    index[key] = [
                        "media/images.pack",
                        out.tell(),
                        len(blob),
                        *image.size,
                    ]
                out.write(blob)
            cache[path] = key
            return key

        for group in GROUPS:
            raw = source / (group + ".jsonl")
            if not raw.exists():
                continue
            train = group not in ("evaluation", "external")
            with (root / raw.name).open("x") as stream:
                for row in rows(raw):
                    r = {k: row[k] for k in ("id", "task", "messages")}
                    for field in ("condition", "box", "component"):
                        if field in row:
                            r[field] = row[field]
                    r["images"] = [add_image(name) for name in row["images"]]
                    if not r["images"] or len(r["images"]) != r["messages"][0][
                        "content"
                    ].count("<image>"):
                        raise ValueError("Each image needs one placeholder")
                    roles = [q["role"] for q in r["messages"]]
                    if roles != (["user", "assistant"] if train else ["user"]):
                        raise ValueError(f"Unexpected roles in {group}")
                    print(
                        json.dumps(r, ensure_ascii=False, allow_nan=False), file=stream
                    )
    write_json(folder / "index.json", index)
    for name in ("gold.json", "external-gold.json"):
        if (source / name).exists():
            with (root / name).open("xb") as f:
                f.write((source / name).read_bytes())


def manifest(root, keys, small=False):
    """Check the paired order, visual overlap and split sizes before training."""
    check = {"weights": {}, "inputs": {}, "sizes": {}, "small": small}
    ids = []
    seen = set()
    train_images = set()
    train_components = set()

    def record(r):
        uid = r["id"]
        if not isinstance(uid, str) or not uid or "\n" in uid or uid in seen:
            raise ValueError("Expected distinct non-empty training IDs")
        ids.append({"id": uid})
        seen.add(uid)
        train_images.update(r["images"])
        if "component" in r:
            train_components.add(r["component"])

    for group in ("general", "common"):
        start = len(ids)
        for r in rows(root / (group + ".jsonl")):
            record(r)
        check["sizes"][group] = len(ids) - start
    count = known = 0
    for control, xyz, ray in zip(
        *(rows(root / (a + ".jsonl")) for a in ARMS), strict=True
    ):
        group = (control, xyz, ray)
        if any(
            r["id"] != xyz["id"]
            or r["images"] != xyz["images"]
            or r["task"] != "location"
            for r in group
        ):
            raise ValueError(
                "Location arms need identical IDs and images in the same order"
            )
        c, x, y = [r["messages"][0]["content"] for r in group]
        if (
            "Camera intrinsics K" not in c
            or x.count(XYZ) != 1
            or x.replace(XYZ, RAY) != y
        ):
            raise ValueError("Inconsistent calibration or target representation")
        if control["messages"][1] != xyz["messages"][1]:
            raise ValueError("XYZ labels differ across arms")
        known += int("Camera intrinsics K" in x)
        count += 1
        record(xyz)
    check["sizes"]["location"] = count
    check["sizes"]["with_k"] = known
    if not small and check["sizes"] != dict(
        general=20000, common=145064, location=35000, with_k=17500
    ):
        raise ValueError("Formal training requires the complete paired mixture")
    random.Random(SEED).shuffle(ids)
    check["order"] = order(ids)
    for name in ("evaluation", "external"):
        p = root / (name + ".jsonl")
        if not p.exists():
            continue
        test_ids = set()
        for r in rows(p):
            if len(r["messages"]) != 1 or r["messages"][0]["role"] != "user":
                raise ValueError("Evaluation inputs must contain only a user prompt")
            if (
                r["id"] in seen
                or r["id"] in test_ids
                or not train_images.isdisjoint(r["images"])
                or r.get("component") in train_components
            ):
                raise ValueError("Duplicate ID or train/evaluation overlap")
            test_ids.add(r["id"])
        check["sizes"][name] = len(test_ids)
        if name == "evaluation" and not small and len(test_ids) != 2646:
            raise ValueError("Formal evaluation requires 2,646 prompts")
        gold = root / ("gold.json" if name == "evaluation" else "external-gold.json")
        if gold.exists():
            labels = json.loads(gold.read_text())
            if {r["id"] for r in labels} != test_ids or len(labels) != len(test_ids):
                raise ValueError("Gold IDs must exactly match their prompt set")
            check["inputs"][gold.name] = sha(gold)
    for group in GROUPS:
        p = root / (group + ".jsonl")
        if p.exists():
            check["inputs"][p.name] = sha(p)
    for key in keys:
        check["weights"][key] = files(MODELS[key])
    write_json(root / "manifest.json", check)
    print(check["sizes"])
    return check


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--source",
        type=Path,
        help="Pack raw JSONL and images into a fresh KAIROS_DATA directory",
    )
    ap.add_argument("--models", choices=MODELS, nargs="+", default=[])
    ap.add_argument(
        "--small",
        action="store_true",
        help="Permit smaller fixtures for smoke tests only",
    )
    args = ap.parse_args()
    if args.source:
        pack(args.source, D)
    manifest(D, args.models, args.small)


if __name__ == "__main__":
    main()
