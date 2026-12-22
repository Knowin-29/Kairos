"""Prompt and answer rules for the paired multiple-choice evaluation.

No answer keys enter prompt construction. The full source roster is retained.
"""

import re
from string import ascii_uppercase as ABC
from math import isfinite

ENDING = "Answer only with the option letter."
EENDING = "Please answer directly with only the letter of the correct option and nothing else."
STEM = "Answer:"
FREE = 32


def parse_items(text, pattern):
    marks = list(re.finditer(pattern, text))
    if not marks:
        raise ValueError("No options found")
    codes = "".join(m.group(1) for m in marks)
    if codes != ABC[: len(codes)] or not 2 <= len(codes) <= 8:
        raise ValueError(f"Expected consecutive letters, got {codes}")
    tail = [m.start() for m in marks[1:]] + [len(text)]
    return text[: marks[0].start()].rstrip(), [
        text[m.end() : j].strip() for m, j in zip(marks, tail)
    ]


def panel(task, question):
    """Return normalized prompt, displayed letters, and source-level flags."""
    flags = []
    if task.startswith("ERQA"):
        if not question.endswith(EENDING):
            raise ValueError("Unrecognized ERQA instruction")
        q = question[: -len(EENDING)].rstrip()
        if "Choices:" in q:
            stem, options = q.rsplit("Choices:", 1)
            if EENDING in stem:
                stem = stem.split(EENDING)[0].strip()
                stem = re.split(r"\s+A[.):]\s", stem, maxsplit=1)[0].rstrip()
                flags.append("repeat")
            # A period can also terminate a choice consisting of a single letter.
            start = []
            for m in re.finditer(r"(?:^|\s)([A-H])\.(?=\s|$)", options):
                if m.group(1) == ABC[len(start)]:
                    start.append(m)
            if not start or options[: start[0].start()].strip():
                raise ValueError("Bad ERQA list")
            ends = [m.start() for m in start[1:]] + [len(options)]
            variants = [options[m.end() : end].strip() for m, end in zip(start, ends)]
        else:
            stem, variants = parse_items(q, r"\s+([A-H])[:)]\s")
    else:
        if not question.endswith(ENDING):
            raise ValueError("Expected the source letter instruction")
        q = question[: -len(ENDING)].rstrip()
        if task.startswith("MMStar"):
            q, count = re.subn(
                r"(?m)^Hint: Please answer the question[^\n]+\nQuestion:\s*", "", q
            )
            if count:
                flags.append(
                    "numeric_instruction"
                    if re.search(r"Hint: .*?(floating-point|integer answer)", question)
                    else "choice_hint"
                )
            if "\nOptions: A:" in q:
                stem, variants = parse_items(q, r"(?:\nOptions: |, )([A-H]):\s*")
            else:
                stem, variants = parse_items(q, r"\n\(([A-H])\)\s*")
                stem = stem.removesuffix("Choices:").rstrip()
            if re.search(r"<image [2-9]\d*>", q):
                flags.append("numbered_references")
        elif task.startswith(("CV-Bench", "BLINK")):
            stem, variants = parse_items(q, r"\n\(([A-H])\)\s*")
            stem = stem.removesuffix("Select from the following choices.").rstrip()
        else:
            raise ValueError("Unknown task")
    if not 2 <= len(variants) <= 8:
        raise ValueError("Invalid number of options")
    if any(v.casefold() in ("nan", "") for v in variants):
        flags.append("incomplete_options")
    codes = ABC[: len(variants)]
    content = "\n".join(
        [
            stem.strip(),
            *(f"{k}. {v}".rstrip() for k, v in zip(codes, variants)),
            f"Reply with exactly one uppercase letter from [{', '.join(codes)}]. No words, punctuation or explanation.",
        ]
    )
    if (
        EENDING in content
        or ENDING in content
        or "Hint: Please answer" in content
        or content.count("<image>") != question.count("<image>")
    ):
        raise ValueError("Unexpected repeated instruction or missing image")
    return content, codes, flags


def letter_ids(tokenizer):
    stem = tokenizer.encode(STEM, add_special_tokens=False)
    ids = []
    for k in ABC[:8]:
        ix = tokenizer.encode(STEM + " " + k, add_special_tokens=False)
        if ix[:-1] != stem or tokenizer.decode(ix[-1:]) != " " + k:
            raise ValueError("This tokenizer needs sequence scoring")
        ids.append(ix[-1])
    if len(set(ids)) != 8:
        raise ValueError("Duplicate label tokens")
    return ids


def free_letter(text, truncated, codes):
    value = text.strip().upper()
    if truncated or len(value) != 1 or value not in codes:
        return None
    return value


def select(codes, values):
    if (
        not 2 <= len(codes) <= 8
        or codes != ABC[: len(codes)]
        or len(values) != len(codes)
    ):
        raise ValueError("Label and logit mismatch")
    if any(type(x) not in (int, float) or not isfinite(x) for x in values):
        raise ValueError("Non-finite score")
    return codes[max(range(len(codes)), key=values.__getitem__)]


def scores(model, x, tokenizer, codes):
    """One unmodified next-token logit per legal option after a fixed assistant prefix."""
    import torch

    ix = letter_ids(tokenizer)
    gen = model.generate(
        **x,
        max_new_tokens=1,
        do_sample=False,
        num_beams=1,
        use_cache=True,
        pad_token_id=tokenizer.pad_token_id,
        eos_token_id=tokenizer.convert_tokens_to_ids("<|im_end|>"),
        return_dict_in_generate=True,
        output_logits=True,
    )
    row = (
        gen.logits[0]
        .index_select(-1, torch.tensor(ix, device=gen.logits[0].device))
        .float()
        .cpu()
        .tolist()
    )
    return [s[: len(v)] for s, v in zip(row, codes, strict=True)]


def append_stem(x, tokenizer):
    import torch

    ids = tokenizer.encode(STEM, add_special_tokens=False)
    extra = x["input_ids"].new_tensor([ids]).expand(len(x["input_ids"]), -1)
    q = dict(x)
    for name in ("input_ids", "attention_mask", "mm_token_type_ids", "token_type_ids"):
        if name in q:
            suffix = (
                extra
                if name == "input_ids"
                else q[name].new_full(extra.shape, int(name == "attention_mask"))
            )
            q[name] = torch.cat([q[name], suffix], dim=-1)
    return q
