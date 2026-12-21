"""Portable paths and content fingerprints. Model loading stays offline."""

import hashlib
import json
import os
from pathlib import Path

D = Path(os.getenv("KAIROS_DATA", "data"))
OUT = Path(os.getenv("KAIROS_OUT", "runs"))
MODELS = {
    name: Path(os.getenv("KAIROS_" + name.upper(), "models/" + name))
    for name in ("4b", "9b")
}
ARMS = ("control", "xyz", "ray")
SEED = 20261221
XYZ = 'Return only a JSON object with the key "center_camera_m" and an array of three numbers in metres.'
RAY = 'Return only a JSON object with keys "ray_xy" and "depth_m". "ray_xy" is [x/z,y/z] for the target bounding-box center (dimensionless); "depth_m" is positive camera-axis z in metres.'


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def rows(path):
    with open(path, "rb") as f:
        yield from map(json.loads, f)


def write_json(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def order(seq):
    return hashlib.sha256("".join(r["id"] + "\n" for r in seq).encode()).hexdigest()


def files(path):
    names = sorted(
        f
        for f in path.iterdir()
        if f.is_file() and f.suffix in (".safetensors", ".json", ".jinja", ".txt")
    )
    if not any(p.suffix == ".safetensors" for p in names):
        raise FileNotFoundError(f"No safetensors checkpoint in {path}")
    return {p.name: sha(p) for p in names}


def verify(root, hashes, rank=0, world=1):
    for i, (name, h) in enumerate(sorted(hashes.items())):
        if Path(name).name != name or (i % world == rank and sha(root / name) != h):
            raise ValueError(f"Invalid input fingerprint for {name}")


def require_contract(key, rank, world):
    contract = json.loads((D / "manifest.json").read_text())
    parent = contract["weights"][key]
    verify(MODELS[key], parent, rank, world)
    return contract
