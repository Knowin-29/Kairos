"""Generate on the frozen prompt list. The scoring process is separate and reads gold only after sealing predictions."""

import datetime
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

import torch
import torch.distributed as dist

from .config import (
    ARMS,
    MODELS,
    RAY,
    SEED,
    XYZ,
    D,
    digest,
    require_contract,
    rows,
    sha,
    verify,
)
from .config import (
    write_json as dump,
)
from .dataset import collate, meta, prefix, proc
from .protocol import FREE, append_stem, panel, scores, select


def batches(part, kind, mb):
    if kind != "external":
        for i in range(0, len(part), mb):
            yield part[i : i + mb]
        return
    bucket, size = [], 0
    for r in part:
        count = len(r["images"])
        if bucket and (size + count > 8 or r["task"] != bucket[0]["task"]):
            yield bucket
            bucket, size = [], 0
        bucket.append(r)
        size += count
    if bucket:
        yield bucket


def inputs(arm, kind, layout="current"):
    if layout not in ("current", "original"):
        raise ValueError("Unknown external prompt layout")
    path = D / ("external.jsonl" if kind == "external" else "evaluation.jsonl")
    data = list(rows(path))
    assert len(data) == len({r["id"] for r in data}) and data
    for r in data:
        assert len(r["messages"]) == 1 and r["messages"][0]["role"] == "user"
        if kind == "external":
            p = r["messages"][0]
            normalized, r["codes"], r["flags"] = panel(r["task"], p["content"])
            if layout == "current":
                p["content"] = normalized
        elif r["task"] == "location":
            p = r["messages"][0]
            assert p["content"].count(XYZ) == 1
            if arm == "ray":
                p["content"] = p["content"].replace(XYZ, RAY)
    return data


def go():
    rank = int(os.environ["LOCAL_RANK"])
    world = int(os.environ["WORLD_SIZE"])
    key, arm, kind, folder = sys.argv[1:5]
    assert kind in ("eval", "external") and key in MODELS
    assert arm in ("base", *ARMS)
    out = Path(folder)
    start = time.time()
    mb = int(os.getenv("MICRO", "4"))
    torch.cuda.set_device(rank)
    dev = torch.device("cuda", rank)
    dist.init_process_group(
        "nccl", timeout=datetime.timedelta(minutes=35), device_id=dev
    )
    import transformers.models.qwen3_5.modeling_qwen3_5 as mm
    from fla.ops.gated_delta_rule import chunk_gated_delta_rule
    from transformers import GenerationConfig, Qwen3_5ForConditionalGeneration

    mm.torch_chunk_gated_delta_rule = chunk_gated_delta_rule
    torch.manual_seed(SEED)
    random.seed(SEED)
    if rank == 0:
        out.mkdir(parents=True, exist_ok=False)
    contract = require_contract(key, rank, world)
    name = "external.jsonl" if kind == "external" else "evaluation.jsonl"
    verify(D, {name: contract["inputs"][name]}, rank, world)
    parent = digest(contract["weights"][key])

    if arm == "base":
        path = MODELS[key]
        wh = parent
    else:
        run = Path(sys.argv[5])
        complete = json.loads((run / "complete.json").read_text())
        assert (
            complete["model"],
            complete["arm"],
            complete["kind"],
            complete["parent"],
        ) == (key, arm, "sft", parent)
        path = run / "final"
        wh = json.loads((run / "weights.json").read_text())["sha256"]
        if rank == 0:
            assert sha(path / "model.safetensors") == wh
    dist.barrier()
    model, info = Qwen3_5ForConditionalGeneration.from_pretrained(
        path,
        local_files_only=True,
        attn_implementation="sdpa",
        dtype=torch.bfloat16,
        output_loading_info=True,
    )
    model = model.eval().to(dev)
    for k in ("unexpected_keys", "missing_keys", "mismatched_keys", "error_msgs"):
        assert not info.get(k), (k, str(info.get(k))[:420])
    p = proc(key)
    prefix(p)
    gen = GenerationConfig(
        max_new_tokens=128 if kind == "eval" else FREE,
        do_sample=False,
        num_beams=1,
        use_cache=True,
        pad_token_id=p.tokenizer.pad_token_id,
        eos_token_id=p.tokenizer.convert_tokens_to_ids("<|im_end|>"),
    )
    m = meta("hold", "generic", "ext")
    layout = os.getenv("KAIROS_LAYOUT", "current") if kind == "external" else "current"
    data = inputs(arm, kind, layout)
    ids = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    part = data[rank::world]
    file = out / f"pred-{rank}.jsonl"
    with torch.inference_mode(), open(file, "x") as f:
        seen = 0
        for i, batch in enumerate(batches(part, kind, mb)):
            seen += len(batch)
            x = collate(p, batch, m, False).to(dev)
            pos = x["input_ids"].shape[1]
            if kind == "external":
                logits = scores(
                    model,
                    append_stem(x, p.tokenizer),
                    p.tokenizer,
                    [r["codes"] for r in batch],
                )
            seq = model.generate(**x, generation_config=gen)[:, pos:]
            ans = p.tokenizer.batch_decode(
                seq, skip_special_tokens=True, clean_up_tokenization_spaces=False
            )
            for h, (r, t, tk) in enumerate(zip(batch, ans, seq.tolist(), strict=True)):
                a = dict(id=r["id"], text=t, truncated=gen.eos_token_id not in tk)
                if kind == "external":
                    end = len(tk) if a["truncated"] else tk.index(gen.eos_token_id) + 1
                    a.update(
                        tokens=tk[:end],
                        codes=r["codes"],
                        logits=logits[h],
                        choice=select(r["codes"], logits[h]),
                    )
                print(json.dumps(a, ensure_ascii=False, allow_nan=False), file=f)
            if i % 10 == 0 or seen == len(part):
                f.flush()
                if rank == 0:
                    progress = dict(
                        step=seen,
                        rank_target=len(part),
                        world=world,
                        elapsed_s=round(time.time() - start, 1),
                    )
                    print(progress, flush=True)
                    dump(out / "progress.json", progress)
    dist.barrier()
    if rank == 0:
        files = [out / f"pred-{r}.jsonl" for r in range(world)]
        recs = [a for f in files for a in rows(f)]
        assert len(recs) == len(data) and {r["id"] for r in recs} == {
            r["id"] for r in data
        }
        dump(
            out / "complete.json",
            dict(
                kind=kind,
                layout=layout,
                protocol="paired-option-v2" if kind == "external" else "location-v1",
                model=key,
                arm=arm,
                world=world,
                weight_hash=wh,
                parent=parent,
                input_sha=contract["inputs"][name],
                count=len(recs),
                prompts=ids,
                decode=f"greedy-{gen.max_new_tokens}-no-thinking",
                pred_sha={f.name: sha(f) for f in files},
                elapsed=time.time() - start,
            ),
        )
    dist.barrier()


if __name__ == "__main__":
    try:
        go()
    finally:
        if dist.is_initialized():
            dist.destroy_process_group()
