"""Single-node FSDP2 training with sharded optimizer state and checkpoint verification."""

import datetime
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import torch
import torch.distributed as dist
import torch.distributed.checkpoint as dcp
import torch.nn.functional as F
from torch.distributed.checkpoint.state_dict import (
    StateDictOptions,
    get_model_state_dict,
    get_state_dict,
    set_state_dict,
)
from torch.distributed.fsdp import MixedPrecisionPolicy, fully_shard

from .config import (
    ARMS,
    MODELS,
    SEED,
    D,
    digest,
    order,
    require_contract,
    sha,
    verify,
    write_json,
)
from .dataset import Data


def main():
    from transformers import Qwen3_5ForConditionalGeneration

    t0 = time.time()
    rank = int(os.environ["LOCAL_RANK"])
    world = int(os.environ["WORLD_SIZE"])
    key, arm, kind, dirname = sys.argv[1:5]
    if key not in MODELS or arm not in ARMS or kind not in ("sft", "smoke", "gloo"):
        raise ValueError("Expected MODEL ARM {sft,smoke,gloo} OUT")
    out = Path(dirname)
    smoke = kind != "sft"
    cpu = kind == "gloo"
    if not cpu:
        import transformers.models.qwen3_5.modeling_qwen3_5 as mm
        from fla.ops.gated_delta_rule import chunk_gated_delta_rule

        mm.torch_chunk_gated_delta_rule = chunk_gated_delta_rule
        torch.cuda.set_device(rank)
        assert torch.cuda.is_bf16_supported()
    assert world >= 2 and world == int(os.environ["LOCAL_WORLD_SIZE"])
    torch.set_num_threads(6 if cpu else 2)
    device = torch.device("cpu") if cpu else torch.device("cuda", rank)
    device_name = "CPU" if cpu else torch.cuda.get_device_name()
    dist.init_process_group(
        "gloo" if cpu else "nccl",
        timeout=datetime.timedelta(minutes=30),
        device_id=None if cpu else device,
    )
    torch.manual_seed(SEED)
    random.seed(SEED)

    def say(*a):
        if rank == 0:
            print(round(time.time() - t0, 2), *a, flush=True)

    def write(name, x):
        write_json(out / name, x)

    say("distributed", dist.get_backend(), world, key, arm, kind, device_name)

    def checkkernel():
        with torch.no_grad():
            q, k, v = [
                torch.randn(1, 56, 4, 128, device=device, dtype=torch.bfloat16) * 0.2
                for i in range(3)
            ]
            z = chunk_gated_delta_rule(
                q,
                k,
                v,
                g=-torch.rand(1, 56, 4, device=device),
                beta=torch.ones(1, 56, 4, device=device, dtype=torch.bfloat16) * 0.5,
                use_qk_l2norm_in_kernel=True,
            )[0]
            assert z.isfinite().all()

    class Causal(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.net = Qwen3_5ForConditionalGeneration.from_pretrained(
                MODELS[key],
                dtype=torch.bfloat16,
                local_files_only=True,
                attn_implementation="sdpa",
                low_cpu_mem_usage=True,
            )
            self.net.model.visual.requires_grad_(False)
            self.net.model.language_model.gradient_checkpointing_enable(
                gradient_checkpointing_kwargs=dict(use_reentrant=False)
            )
            self.net.config.use_cache = False

        def forward(self, x, y):
            h = self.net.model(**x, use_cache=False, return_dict=True).last_hidden_state
            keep = y[:, 1:] != -100
            a = self.net.lm_head(h[:, :-1][keep])
            return F.cross_entropy(a.float(), y[:, 1:][keep])

    def go():
        assert key in MODELS
        contract = require_contract(key, rank, world)
        if kind == "sft" and contract["small"]:
            raise ValueError("Small fixtures cannot be used for formal training")
        names = [n + ".jsonl" for n in ("general", "common", arm)]
        verify(D, {name: contract["inputs"][name] for name in names}, rank, world)
        dist.barrier()
        mb = int(os.getenv("MICRO", "2" if smoke else "4"))
        batch = world * mb * 2 if smoke else 384
        accum = batch // world // mb
        assert world * mb * accum == batch
        steps = 2 if smoke else 521
        resume = os.getenv("RESUME", "")
        start = int(Path(resume).name.split("-")[-1]) if resume else 0
        if not 0 <= start < steps:
            raise ValueError("Resume step outside run")
        # Every example assigned once globally, no drop_last in the formal run.
        train = Data(key, arm, smoke, rank, world, mb, start * batch)
        assert len(train) >= accum * (steps - start)
        if not smoke:
            assert (
                len(train) == accum * (steps - start)
                and len(train.seq) == steps * batch
            )
        order_hash = order(train.seq)
        identity = digest(
            [
                key,
                arm,
                kind,
                contract["weights"][key],
                {n: contract["inputs"][n] for n in names},
                order_hash,
            ]
        )
        if not smoke:
            assert order_hash == contract["order"]
        dl = torch.utils.data.DataLoader(
            train,
            batch_size=None,
            num_workers=0 if cpu else (1 if smoke else 4),
            pin_memory=not cpu,
        )
        say("roster", len(train.seq), order_hash)
        if not cpu:
            checkkernel()
        net = Causal()
        net.train()
        net.net.model.visual.eval()
        learn = sum(p.numel() for p in net.parameters() if p.requires_grad)
        frozen = sum(p.numel() for p in net.parameters() if not p.requires_grad)
        say("loaded", learn, frozen)
        policy = MixedPrecisionPolicy(
            param_dtype=torch.bfloat16, reduce_dtype=torch.float32
        )
        for b in net.net.model.language_model.layers:
            b.float()
            fully_shard(b, mp_policy=policy)
        fully_shard(
            net.net.model.visual,
            mp_policy=MixedPrecisionPolicy(param_dtype=torch.bfloat16),
        )
        net.net.model.language_model.embed_tokens.float()
        net.net.model.language_model.norm.float()
        net.net.lm_head.float()
        # Root parameters (including the tied 4B input/output table) stay in fp32 between updates.
        for p in net.parameters():
            if p.requires_grad and p.dtype != torch.float32:
                p.data = p.data.float()
        fully_shard(net, mp_policy=policy)
        params = [p for p in net.parameters() if p.requires_grad]
        opt = torch.optim.AdamW(
            params,
            lr=1e-5,
            betas=(0.9, 0.95),
            weight_decay=0.01,
            fused=not cpu,
            foreach=False,
        )

        def save(path):
            model, optim = get_state_dict(net, opt)
            dcp.save({"model": model, "optim": optim}, checkpoint_id=path)
            dist.barrier()
            if rank == 0:
                (path / "_SUCCESS").write_text(identity)
            dist.barrier()

        def reload(path):
            assert (path / "_SUCCESS").read_text() == identity
            model, optim = get_state_dict(net, opt)
            state = {"model": model, "optim": optim}
            dcp.load(state, checkpoint_id=path)
            set_state_dict(
                net,
                opt,
                model_state_dict=state["model"],
                optim_state_dict=state["optim"],
            )
            dist.barrier()

        if resume:
            reload(Path(resume))
        if rank == 0:
            write(
                "init.json",
                dict(
                    model=key,
                    arm=arm,
                    backend=dist.get_backend(),
                    world=world,
                    gpu=device_name,
                    micro=mb,
                    batch=batch,
                    steps=steps,
                    order=order_hash,
                    trainable=learn,
                    frozen=frozen,
                    resumed=bool(resume),
                    contract=identity,
                ),
            )
        iterator = iter(dl)
        say("fsdp ready", mb, accum, batch)
        v = next(p for p in params if p.ndim == 2 and p.to_local().numel() > 8192)

        def probe():
            return v.to_local().detach().flatten()[:8192].clone()

        init = probe()
        total_tok = total_ans = 0
        for step in range(start + 1, steps + 1):
            lr = (
                1e-5
                if smoke
                else 1.0e-5
                * min(step / 20, 1)
                * (
                    0.1
                    + 0.9
                    * (1 + math.cos(math.pi * max(0, step - 20) / (steps - 20)))
                    / 2
                )
            )
            for g in opt.param_groups:
                g["lr"] = lr
            opt.zero_grad(set_to_none=True)
            vals = torch.zeros(3, device=device)
            for micro in range(accum):
                x, y = next(iterator)
                x = {k: t.to(device, non_blocking=True) for k, t in x.items()}
                y = y.to(device, non_blocking=True)
                with torch.autocast(device.type, dtype=torch.bfloat16):
                    loss = net(x, y)
                (loss / accum).backward()
                vals[0] += loss.detach()
                vals[1] += x["attention_mask"].sum()
                vals[2] += (y != -100).sum()
                if step == 1 and micro == 0:
                    say("first backward", float(loss.detach()), x["input_ids"].shape)
            dist.all_reduce(vals)
            avg, tok, supervised = vals.tolist()
            avg /= world * accum
            total_tok += int(tok)
            total_ans += int(supervised)
            norm = torch.nn.utils.clip_grad_norm_(params, 1.0, foreach=True)
            if hasattr(norm, "full_tensor"):
                norm = norm.full_tensor()
            assert math.isfinite(avg) and 0 < float(norm) < 1e8, (avg, norm)
            opt.step()
            stamp = dict(
                step=step,
                loss=round(avg, 6),
                grad_norm=round(float(norm), 6),
                tokens=total_tok,
                supervised=total_ans,
                lr=lr,
                elapsed_s=round(time.time() - t0, 3),
                peak_GiB=0
                if cpu
                else round(torch.cuda.max_memory_allocated() / 2**30, 2),
                seen=step * batch,
            )
            if rank == 0:
                say(stamp)
                write("progress.json", stamp)
                with open(out / "curve.jsonl", "a") as f:
                    print(json.dumps(stamp), file=f)
            if (smoke and step == 1) or (not smoke and step % 100 == 0):
                cp = out / ("state-" + str(step))
                save(cp)
                if smoke:
                    good = probe()
                    with torch.no_grad():
                        v.to_local().view(-1)[:8192].zero_()
                    reload(cp)
                    assert torch.equal(probe(), good)
                    say("checkpoint restored")
        delta = (probe() - init).abs().max()
        hits = torch.tensor(int(delta > 0), device=device)
        dist.all_reduce(hits)
        assert int(hits) == world
        if not smoke:
            ps = get_model_state_dict(
                net, options=StateDictOptions(full_state_dict=True, cpu_offload=True)
            )
            if rank == 0:
                from safetensors.torch import save_file

                folder = out / "final"
                folder.mkdir()
                # Use unwrapped, standard Transformers weights. The 4B vocabulary table is tied.
                tensors = {
                    n.removeprefix("net."): p.to(torch.bfloat16).contiguous()
                    for n, p in ps.items()
                    if not (key == "4b" and n == "net.lm_head.weight")
                }
                dst = folder / "model.safetensors"
                save_file(tensors, str(dst), metadata={"format": "pt"})
                import shutil

                for fn in [
                    "config.json",
                    "preprocessor_config.json",
                    "tokenizer.json",
                    "tokenizer_config.json",
                    "chat_template.jinja",
                    "processor_config.json",
                    "video_preprocessor_config.json",
                    "merges.txt",
                    "vocab.json",
                ]:
                    if (MODELS[key] / fn).is_file():
                        shutil.copy2(MODELS[key] / fn, folder / fn)
                write(
                    "weights.json",
                    dict(sha256=sha(dst), size=dst.stat().st_size, keys=len(tensors)),
                )
        dist.barrier()
        if rank == 0:
            write(
                "complete.json",
                dict(
                    model=key,
                    arm=arm,
                    kind=kind,
                    world=world,
                    updated_ranks=int(hits),
                    local_delta=float(delta),
                    smoke_restore=smoke,
                    order=order_hash,
                    parent=digest(contract["weights"][key]),
                    contract=identity,
                    **stamp,
                ),
            )
        say("complete")

    try:
        if rank == 0:
            out.mkdir(parents=True, exist_ok=True)
            if (out / "complete.json").exists() or (
                (out / "init.json").exists() and not os.environ.get("RESUME")
            ):
                raise FileExistsError(
                    "Run already initialized. Choose a new output or resume an incomplete run."
                )
        dist.barrier()
        go()
    finally:
        dist.destroy_process_group()


if __name__ == "__main__":
    main()
