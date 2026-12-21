"""Image decoding and assistant-only supervision with checked token boundaries."""

import hashlib
import io
import json
import os
import random
from pathlib import Path

import torch
from PIL import Image

from .config import MODELS, SEED, D, rows


def meta(*groups):
    folders = ("media",) if (D / "media").exists() else groups
    index = {}
    for folder in folders:
        for path in sorted((D / folder).glob("*.json")):
            index.update(json.loads(path.read_text()))
    return index


def proc(key):
    from transformers import AutoProcessor

    return AutoProcessor.from_pretrained(MODELS[key], local_files_only=True)


def decode(entry, key):
    f, offset, n, x, y = entry
    if Path(f).is_absolute() or ".." in Path(f).parts:
        raise ValueError("Invalid pack path")
    with (D / f).open("rb") as stream:
        b = os.pread(stream.fileno(), n, offset)
    if len(b) != n or hashlib.sha256(b).hexdigest() != key:
        raise ValueError((key, f, offset))
    im = Image.open(io.BytesIO(b)).convert("RGB")
    assert im.size == (x, y)
    return im


def prefix(p):
    t = p.apply_chat_template(
        [
            dict(
                role="user",
                content=[dict(type="image"), dict(type="text", text="\nhello")],
            )
        ],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    assert (
        t
        == "<|im_start|>user\n<|vision_start|><|image_pad|><|vision_end|>\nhello<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    ), repr(t)


def prompt(q):
    return (
        "<|im_start|>user\n"
        + q.replace("<image>", "<|vision_start|><|image_pad|><|vision_end|>")
        + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def collate(p, data, m, train=True):
    ims = []
    texts = []
    labels = []
    for r in data:
        q = r["messages"][0]["content"]
        assert q.count("<image>") == len(r["images"])
        ims.extend(decode(m[h], h) for h in r["images"])
        texts.append(prompt(q))
        if train:
            labels.append(r["messages"][1]["content"] + "<|im_end|>")
            texts[-1] += labels[-1]
    # Same pixel policy in all conditions. Right padding for teacher forcing, left for generation.
    p.tokenizer.padding_side = "right" if train else "left"
    x = p(
        text=texts,
        images=ims,
        size={"shortest_edge": 65536, "longest_edge": 393216},
        padding=True,
        return_tensors="pt",
    )
    if not train:
        return x
    y = torch.full_like(x.input_ids, -100)
    for i, tokens in enumerate(
        p.tokenizer(labels, add_special_tokens=False)["input_ids"]
    ):
        end = int(x.attention_mask[i].sum())
        start = end - len(tokens)
        if start < 1 or not x.input_ids[i, start:end].tolist() == tokens:
            # Token boundaries at whitespace on the assistant prefix can merge. Locate the final think terminator.
            pos = (
                (x.input_ids[i, :end] == p.tokenizer.convert_tokens_to_ids("</think>"))
                .nonzero()[-1]
                .item()
            )
            start = pos + 2
            assert (
                p.tokenizer.decode(x.input_ids[i, start:end]).strip()
                == labels[i].strip()
            )
        y[i, start:end] = x.input_ids[i, start:end]
    assert y.shape[1] <= 4096 and (y != -100).any(1).all()
    return dict(x), y


def roster(arm, smoke=False):
    m = meta("generic", "spatial")
    groups = []
    for name, cap in [("general", 24), ("common", 48), (arm, 24)]:
        group = []
        for r in rows(D / (name + ".jsonl")):
            if smoke and not all(h in m for h in r["images"]):
                continue
            group.append({k: r[k] for k in ["images", "id", "messages", "task"]})
            if smoke and len(group) == cap:
                break
        groups.append(group)
    if not smoke:
        assert list(map(len, groups)) == [20000, 145064, 35000]
    seq = sum(groups, [])
    random.Random(SEED).shuffle(seq)
    assert len({r["id"] for r in seq}) == len(seq)
    return seq, m


class Data(torch.utils.data.Dataset):
    def __init__(self, key, arm, smoke, rank, size, mb, start):
        self.p = proc(key)
        prefix(self.p)
        self.seq, self.meta = roster(arm, smoke)
        self.indices = list(range(start + rank, len(self.seq), size))
        self.mb = mb

    def __len__(self):
        return len(self.indices) // self.mb

    def __getitem__(self, i):
        pick = self.indices[i * self.mb : (i + 1) * self.mb]
        return collate(self.p, [self.seq[j] for j in pick], self.meta)
