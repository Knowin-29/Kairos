"""Rebuild the non-visual geometry panel from the matched location arms."""

import hashlib
import json
import re

import numpy as np

from .config import ARMS, D, rows
from .score import parse


def features(control, xyz, ray):
    assert len({row["id"] for row in (control, xyz, ray)}) == 1
    assert (
        control["images"] == xyz["images"] == ray["images"] and len(xyz["images"]) == 1
    )
    assert control["component"] == xyz["component"] == ray["component"]
    assert control["messages"][1] == xyz["messages"][1]
    c, x, r = [row["messages"][0]["content"] for row in (control, xyz, ray)]
    camera = "Camera intrinsics K in original image pixels: "
    assert camera in c and (camera in x) == (camera in r)
    w, h = map(int, re.search(r"pixels: (\d+), (\d+)\.", c).groups())

    def box(prompt):
        return json.loads(re.search(r"units: (\[[^\]]+\])", prompt)[1])

    b = box(c)
    assert b == box(x) == box(r)
    left, up, right, bottom = np.asarray(b) / 1000
    K = json.loads(c.split(camera)[-1])
    X, Y, Z = parse(xyz["messages"][1]["content"], "xyz")
    target = json.loads(ray["messages"][1]["content"])
    a, d = target["ray_xy"]
    assert Z == target["depth_m"] and max(abs(X / Z - a), abs(Y / Z - d)) <= 5.001e-7
    return [
        (left + right) / 2,
        (up + bottom) / 2,
        right - left,
        bottom - up,
        K[0][0] / w,
        K[1][1] / h,
        K[0][2] / w,
        K[1][2] / h,
        X,
        Y,
        Z,
        a,
        d,
    ], camera in x


def build(root):
    values, condition, groups = [], [], []
    seen = set()
    for record in zip(*(rows(root / (a + ".jsonl")) for a in ARMS), strict=True):
        z, known = features(*record)
        row = record[0]
        key = row["images"][0]
        if key in seen:
            raise ValueError("A geometry image occurs more than once")
        seen.add(key)
        values.append(z)
        condition.append(known)
        groups.append(row["component"])
    arr = np.array(values)
    assert np.isfinite(arr).all() and (arr[:, 2:6] > 0).all()
    folds = np.array(
        [int(hashlib.sha256(g.encode()).hexdigest()[:12], 16) % 5 for g in groups]
    )
    folder = root / "geometry"
    folder.mkdir(exist_ok=True)
    with (folder / "panel.npz").open("xb") as f:
        np.savez_compressed(
            f, data=arr, folds=folds, conditioned=condition, components=np.array(groups)
        )
    print(
        dict(
            n=len(arr), groups=len(set(groups)), fold_counts=np.bincount(folds).tolist()
        )
    )


if __name__ == "__main__":
    build(D)
