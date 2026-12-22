"""Normalize explicitly enumerated training questions, preserving IDs and order."""

from copy import deepcopy
import re
from string import ascii_uppercase


def normalize(row):
    messages = row["messages"]
    if len(messages) != 2 or [m["role"] for m in messages] != ["user", "assistant"]:
        raise ValueError("Expected a single supervised exchange")
    q, y = (m["content"] for m in messages)
    if "\nChoices:\n" not in q:
        if re.search(
            r"(?im)^(choices|options):|^\(?[A-B][).:]\s+|answer with the letter\.", q
        ):
            raise ValueError("Unexpected training option layout")
        return row
    stem, options = q.split("\nChoices:\n")
    items = options.strip().splitlines()
    if items[-1] != "Answer with the letter.":
        raise ValueError("Unexpected option instruction")
    items.pop()
    letters = ascii_uppercase[: len(items)]
    if not 2 <= len(items) <= 8:
        raise ValueError("Expected two to eight options")
    for k, item in zip(letters, items):
        if not item.startswith(k + ". ") or not item[3:].strip():
            raise ValueError("Missing or misplaced option")
    instruction = (
        f"Reply with exactly one uppercase letter from [{', '.join(letters)}]. "
        "No words, punctuation or explanation."
    )
    text = "\n".join([stem.replace("\nQuestion: ", "\n", 1), *items, instruction])
    m = re.fullmatch(r"Answer: ([A-H])", y)
    if m is None or m[1] not in letters:
        raise ValueError("Missing or out-of-range training key")
    new = deepcopy(row)
    new["messages"][0]["content"] = text
    new["messages"][1]["content"] = m[1]
    return new


def convert(source, target):
    """Make a sibling data tree. Immutable shards and image packs are linked."""
    import json
    from collections import Counter
    from .config import ARMS, sha, verify, write_json

    source, target = source.resolve(), target.resolve()
    if source == target or source in target.parents or target in source.parents:
        raise ValueError("Choose disjoint data directories")
    cfg = json.loads((source / "manifest.json").read_text())
    verify(source, cfg["inputs"])
    target.mkdir(exist_ok=False)
    stats = Counter()
    for group in ("general", "common", *ARMS):
        name = group + ".jsonl"
        if name not in cfg["inputs"]:
            raise ValueError("Missing input group " + name)
        tmp = target / name
        with tmp.open("xb") as f, (source / name).open("rb") as file:
            for raw in file:
                row = json.loads(raw)
                updated = normalize(row)
                if updated is not row:
                    stats[group] += 1
                f.write(
                    raw
                    if updated is row
                    else (json.dumps(updated, ensure_ascii=False) + "\n").encode()
                )
        if stats[group] == 0:
            tmp.unlink()
            tmp.symlink_to(source / name)
        cfg["inputs"][name] = sha(tmp)
    for name in set(cfg["inputs"]) | {"media", "generic", "spatial", "hold", "ext"}:
        item = source / name
        if item.exists() and not (target / name).exists():
            (target / name).symlink_to(item)
    if not sum(stats.values()):
        raise ValueError("No explicitly enumerated training examples found")
    write_json(target / "changes.json", dict(stats))
    verify(target, cfg["inputs"])
    write_json(target / "manifest.json", cfg)
    return dict(stats)


if __name__ == "__main__":
    from argparse import ArgumentParser
    from pathlib import Path
    from .config import D

    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    print(convert(D, cli.parse_args().out))
