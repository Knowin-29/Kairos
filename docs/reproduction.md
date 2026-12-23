# Earlier experiment reproduction

[Release timing and physical placement](placement.md) covers the current placement study.

Run commands at the repository root with Python assertions enabled. Create a fresh output directory for each independent run. The CPU replay needs NumPy. The image packer and its tests also require Pillow. Training and generation run in the separate Linux environment in `requirements-vlm.txt`.

```bash
export KAIROS_DATA="$PWD/data"
export KAIROS_OUT="$PWD/runs"
export KAIROS_4B="$PWD/models/4b"
export KAIROS_9B="$PWD/models/9b"
export OPENBLAS_NUM_THREADS=1
```

## Replay inputs

Each CPU experiment writes to `$KAIROS_OUT/<experiment>/`. The optional `--data` and `--out` flags select an input root and an individual output directory. Provide non-pickled arrays. All paths below are relative to the input root.

### Controller replay

The axes of the binary outcome array are task, start, deadline and action. Deadlines are 20, 40 and 260 ticks from the decision, clipped at tick 260. The actions are immediate execution, waiting with the observation masked, and waiting with the observation available. These are paired branches of the same start.

| File in `events/` | Required arrays |
|---|---|
| `plate.npz`, `paired.npz`, `cap.npz` | Each has uint8 `events[10,16,3,240]`. Concatenate starts in this order. |
| `stages.npz` | `features[10,96,58]`, `spans[10,96,3,3]`, held-out `events[10,48,3,240]`. The first 48 starts are for fitting. |
| `match.npz` | `features[17,16,58]`, `events[17,16,3,240]`, `spans[17,16,3,3]`, `geometry[17,16,21]`, `train_geometry[10,48,21]`. |
| `room.npz` | `square[N,3]`, boolean `train[N]` and `gate[N,G]` for the surface moment. |

Feature 57 is the decision tick with zero indicating an inactive start. Features 0–56 describe the pre-decision state. The trace covers ticks 21–260. All bytes must have bit 7 set. A settled branch has low nibble 7 on each of its last five ticks, bit 4 set on the final tick and span at most 0.002 m. Bit 6 at tick 260 must agree with the terminal span check. See [event decoding](../kairos/events.py) for geometry and time transforms.

```bash
for experiment in room bowl transfer caps; do
    python -m kairos "$experiment"
done
```

Room includes all ten training tasks and 17 test tasks in four consecutive layout blocks of sizes 4, 5, 5 and 3. Bowl alternates held-out task parity. Calibration fits leave-one-task-out predictions within the training partition. The fixed action maximizes training successes. A candidate margin must improve mean utility by more than one task-level standard error to replace the fixed fallback. Five seeds and 2,000 task bootstrap draws quantify variation. The wait penalty is calibrated on training starts and does not guarantee a test-time quota.

Check `methods.full` and `contrasts.full-rule` in each replay's `metrics.json`. Success rates are percentages. Contrasts are percentage points. In `transfer` and `caps`, net gain is a count of rescues minus harms, with fractional credit at tied cutoffs. The exact quota is the floor of the requested fraction in each fold and deadline. Under a cap, only strictly positive predicted gains are eligible.

### Geometry and diagnostics

- `geometry/panel.npz` stores `data[N,13]` with normalized box center and size, normalized focal lengths and principal point, camera XYZ in metres and the two ratios X/Z and Y/Z. Supply `folds[N]` in 0–4, `conditioned[N]` indicating whether camera intrinsics K are known, and `components[N]` grouping related rows in a single fold. Build this file from the three location arms with `python -m kairos.vlm.panel`. Existing panels are preserved. Run `python -m kairos geometry`. Fold f is tested, the next fold calibrates the selector and the other three fit the predictors. The two decoders share depth. Intervals come from 5,000 within-fold component resamples of frozen predictions.
- `blind/panel.json` is an array of `[id, source, question, passed]` rows. Run `python -m kairos audit`. Each source family is held out once. Sources beginning with `vqa2_` form one family.
- `s4/features.json` maps each development pair ID to `box` in 0–1000 corner coordinates and `point` in camera metres. `s4/per-answer.json` is an array with fields `model`, `pair_id`, `condition`, `baseline_passed`, `oracle_ray_passed` and `oracle_z_passed`. Supply both `no_k` and `with_k` for every model and pair. Choose the calibration model with `python -m kairos s4 --model LABEL`. Five folds follow sorted pair index modulo five. Separate development from evaluation scenes.

## Vision-language experiments

### Data and checkpoints

Supply local Qwen3.5-compatible 4B and 9B model directories with safetensors, tokenizer, processor and chat template files. Run in a Linux CUDA environment with BF16-capable devices for formal runs. The two-rank Gloo test can run on CPU. Install the matching PyTorch build for the host before the other training dependencies.

Place JSONL files and their images under a separate source directory such as `raw/`. Each line holds a string `id`, a `task`, one or more relative `images`, and `messages`. The user message has one `<image>` placeholder per image. Only training records have a second, assistant message. Assign a common `component` ID for related images and split by scene before packing. Exact hash checks cannot detect every near duplicate.

| JSONL stem | Records | Contract |
|---|---:|---|
| general | 20,000 | General vision-language examples |
| common | 145,064 | Shared spatial examples |
| control | 35,000 | Location with K, camera XYZ output |
| xyz | 35,000 | Same images and labels, K omitted on half |
| ray | 35,000 | Same K mask as xyz, ray and depth output |
| evaluation | 2,646 | 1,002 paired locations under each K condition and 642 general questions |
| external | optional | Multiple-choice prompts with letter answers, grouped by task |

Each training arm includes general, common and **one** location file. The three location files share IDs, components, images and row order. Specify task `location`, the output instructions [XYZ and RAY](../kairos/vlm/config.py), and the camera suffix `Camera intrinsics K in original image pixels: [[fx,0,cx],[0,fy,cy],[0,0,1]]` when K is supplied. For the geometry builder include `Image width and height in pixels: W, H.` and `units: [xmin,ymin,xmax,ymax]` with normalized corners on a 0–1000 scale. Tests include a [minimal paired record](../tests/test_inputs.py).

Return `{"center_camera_m":[x,y,z]}` or `{"ray_xy":[x/z,y/z],"depth_m":z}` with positive z. Evaluation starts with the XYZ prompt and switches the request at generation time for the ray arm. Include a `condition` and a four-number `box` on each location prompt for routing. `gold.json` is a separate array of objects containing `id`, `task`, `component` and either `answer` for general questions or `xyz`, `condition`, `batch` and `band` for locations. Exactly one location per component and condition is required. Optional `external-gold.json` contains `id`, `task` and a single `answer` letter A–H. Custom private benchmark scorers are excluded.

```bash
python -m pip install -r requirements-vlm.txt
python -m kairos.vlm.prepare --source raw --models 4b 9b
python -m kairos.vlm.panel
python -m kairos geometry
```

The packer deduplicates by image bytes and records offsets, dimensions and hashes. Choose a fresh destination. Omit `--source` to recheck packed data. The manifest freezes split fingerprints, checkpoint hashes and the shuffled example order. Set `--small` only for smoke-test fixtures. Formal SFT rejects them.

### Launch and verify

```bash
bash scripts/launch.sh gloo 4b ray
bash scripts/run_sft_4b_xyz.sh
bash scripts/run_eval_4b_base.sh
bash scripts/run_eval_4b_xyz.sh
```

The Gloo check runs for two optimizer steps and restores a deliberately perturbed parameter shard after step one. It loads the selected checkpoint and needs enough host memory for the optimizer and sharded state. Formal SFT runs on [two, four or eight GPU processes](#distributed-layout), frozen vision layers, a global batch of 384 and 521 updates for 200,064 examples. All arms shuffle with seed 20261221. `MICRO` sets the per-rank microbatch and `NPROC` sets the local process count. Their product must divide the global batch. Resume an incomplete run by setting `RESUME` to a completed `state-N` directory. Change the three-digit `KAIROS_RUN` suffix for a fresh run.

For parallel scheduling set `KAIROS_SUBMIT` to an executable adapter that accepts the job name, process count, then the worker command as separate arguments. For a DLC deployment, the adapter supplies the site's image, resource queue, storage mounts and authentication. Run from the repository root with the same mounted inputs and outputs. Unset `KAIROS_SUBMIT` inside workers. The board launches six training jobs and two base evaluations first. After training completes, run the second phase for six trained evaluations and two external sweeps. Each external sweep evaluates all four checkpoints sequentially. Omit its board line when external inputs are absent.

```bash
KAIROS_DRY_RUN=1 bash todo_exp.sh train
KAIROS_DRY_RUN=1 bash todo_exp.sh evaluate
```

Inspect `logs/` before running with a scheduler. Without a scheduler, invoke one run script directly. `progress.json` and `curve.jsonl` track training. Check `complete.json` for all ranks updated, 521 steps and 200,064 examples seen. `weights.json` fingerprints the exported model. Predictions are sealed by rank before scoring. Invalid outputs count as failures. A location passes when Euclidean XYZ error divided by reference depth is at most 0.10.

```bash
base="$KAIROS_OUT/train-kairos-eval-4b-base-v1-001"
candidate="$KAIROS_OUT/train-kairos-eval-4b-xyz-v1-001"
python -m kairos.vlm.score "$candidate" --reference "$base"
python -m kairos.vlm.routing "$candidate" "$KAIROS_OUT/s4/models.json"
```

Check `metrics.json` for denominators, invalid counts and the paired effect of K. `vs-base.json` reports candidate minus reference with 5,000 component bootstrap draws. Routing computes and hashes assignments from the first answer and prompt box before joining held-out outcomes. `routing.json` reports request counts, rescues, harms and net changes. External runs report per-task letter accuracy and its unweighted macro average.

## Verify a complete replay

Consult the [results report](results.md) to match each table to its comparator. With the five output directories under one root, compare the reconstructed fields with the [public snapshot](data/summary.json).

```bash
python -m kairos.report --runs "$KAIROS_OUT" --check --output "$KAIROS_OUT/summary.json"
```

| Output | Fields to compare |
|:--|:--|
| `room/paired.npz` and `bowl/paired.npz` | `y`, `live`, `full`, `rule`. Preserve start order and group the three deadlines together. |
| `transfer/ranking.npz` and `transfer/metrics.json` | Match the saved targets to eligible starts and check the signed ranks and per-fold quotas. |
| `caps/metrics.json` | `summary` records requests spent, net gain and each hindsight bound. |
| `geometry/predictions.npz` | The two three-coordinate predictions share the same depth. Scores select the same number of switches in each fold. |
| `geometry/intervals.json` | `signed_difficulty` holds the paired difference at the 10% allowance, its interval and the five fold differences. |

For new inputs, omit `--check` to write your own summary. Running `python -m kairos.report` without arguments reads the bundled snapshot. Serve the interactive version locally with `python -m http.server 8000 --directory docs`.

## Check paired prompts

The following commands freeze the first-answer ranking before reading labels, then recompute the paired camera effect and the code-fence sensitivity check. For a formal run, supply a split containing 1,002 matched scene pairs and 642 general questions. The parent must match the checkpoint used for the comparison. The 9B parent has prior spatial training.

```bash
for size in 4b 9b; do
    run="$KAIROS_OUT/train-kairos-eval-$size-base-v1-001"
    python -m kairos.vlm.routing "$run" "$KAIROS_OUT/s4/models.json"
    python -m kairos.vlm.checkpoints "$run" --data "$KAIROS_DATA" \
        --routing "$run/routing.json" --output "$run/aggregate.json"
done
```

Check `effect` for paired rescues, harms and the 95% interval. `routing.10` records 100 selections, their outcomes and uncertainty. `without_fence` is a separate sensitivity analysis. The strict pass counts stay unchanged. Compare your files to the two keys in [the aggregate snapshot](data/parents.json).

### Distributed layout

The launcher assigns four examples per rank per microbatch. Each optimizer step covers the same 384 examples in the same global sequence. Within a step, the rank count determines the grouping of examples for token-averaged loss.

| Parent | Arm | GPUs | Accumulation steps | Examples per step |
|:--|:--|--:|--:|--:|
| 4B | control | 8 | 12 | 384 |
| 4B | xyz, ray | 2 | 48 | 384 |
| Spatial 9B | control, xyz, ray | 4 | 24 | 384 |

The two representation arms share a layout within each model family. The 4B control comparison also changes microbatch grouping. Each run makes 521 updates over 200,064 examples. Set `NPROC` and `MICRO` together to adapt the layout. Verify divisibility by their product before launch and record both values with the result.

## Paired external evaluation

The public run covers four multiple-choice snapshots. Provide one user turn per example in the packed `external.jsonl` and one record with a matching ID, task and uppercase key in `external-gold.json`. The [normalizer](../kairos/vlm/protocol.py) accepts the source layouts below. The [fixtures](../tests/test_options.py) show exact layouts. The task names are case sensitive.

| Task | Source form | Items | After filtering |
|:--|:--|--:|--:|
| `CV-Bench-local-all` | One parenthesized label per line | 2,638 | 2,638 |
| `BLINK-spatial5-val` | One parenthesized label per line | 642 | 642 |
| `ERQA-local-all` | A Choices list with periods, or inline labels followed by a colon or closing parenthesis | 400 | 398 |
| `MMStar-local-all` | An Options list with colon labels, or one parenthesized label per line | 1,500 | 1,320 |

The original ERQA suffix is `Please answer directly with only the letter of the correct option and nothing else.` The other three end with `Answer only with the option letter.` Pass the source text to the runner once. It removes the source instruction, lays out the original choices in order and appends one line. A two-option example ends as follows.

```text
A. left
B. right
Reply with exactly one uppercase letter from [A, B]. No words, punctuation or explanation.
```

The answer key never enters generation. The main split includes every item. The sensitivity split omits any row flagged `incomplete_options` or `numbered_references`. The checks concern these local snapshots. They do not change the sources.

```bash
export KAIROS_RUN=001 KAIROS_PANEL_RUN=002
bash scripts/run_external_4b_public.sh
bash scripts/run_external_9b_public.sh
```

Each launcher reads its three trained checkpoints from run 001 and writes the parent and three tuned models to separate folders under `$KAIROS_OUT/train-kairos-external-<size>-public-v1-002/`. Choose a new three-digit panel run number for each repeat. The training run number stays fixed. The default is two ranks, with batches separated by task and at most eight images per batch in this study.

1. **Strict.** Decode greedily for at most 32 new tokens. Require an end token and exactly one displayed letter after ignoring case and trimming surrounding whitespace.
2. **Format.** Rescore those same responses with the fixed whole-string pattern in [choice.py](../kairos/vlm/choice.py). It accepts one letter with optional parentheses and an optional `Answer:` prefix. Extra words, multiple letters, out-of-range choices and missing end tokens fail.
3. **Option.** In a separate pass append the assistant prefix `Answer:`. Each candidate consists of a space followed by one displayed letter. The tokenizer must represent each suffix as one distinct token at this boundary. Select the largest raw next-token logit, breaking ties in list order. The field `uniform_choice_macro_pct` also reports expected accuracy with uniform tie breaking. This forced selection returns exactly one choice per question.

Inspect the rank files for `text`, `tokens`, `truncated`, `codes`, `logits` and `choice`. The scorer reconstructs the option list and checks the stored choice against the logits. In each `metrics.json`, compare `macro_pct`, `wrapped_macro_pct` and `choice_macro_pct`. By task, compare `passes`, `wrapped_right`, `choice_right`, `invalid`, `wrapped_invalid` and `ties` against the [aggregate](data/comparison.json) under `external.models` (fields `free`, `wrapped`, `choice`, `invalid`, `wrapped_invalid`, `tie`). For the filtered analysis divide the three `complete_*` counts by `complete_n` in each task. Average the four percentages equally. The separate spatial study has task-specific scoring and contributes no rows to this comparison.

## Option letter formats

The following command replays the earlier single-pass run (001). New runs record all three measurements directly.

The main score requires one complete option letter. Inspect the same saved answers with a second rule that also accepts parentheses, an `Answer:` prefix or both. This check matches the full response, ignores case and trims surrounding whitespace. Truncated answers, multiple letters and extra prose count as misses. We fixed these patterns after inspecting 9B outputs and used them unchanged for the 4B panel. The primary score stays in `metrics.json`.

```bash
for size in 4b 9b; do
    panel="$KAIROS_OUT/train-kairos-external-$size-public-v1-001"
    for arm in base control xyz ray; do
        python -m kairos.vlm.choice "$panel/$arm" --data "$KAIROS_DATA"
    done
done
```

In each `format_sensitivity.json`, `recovered` counts newly readable answers and `recovered_right` counts how many match the key. The change in invalid responses must equal `recovered`. The change in correct responses must equal `recovered_right`. Compute accuracy on every question, then average the four dataset accuracies with equal weights. The 148 spatial prompts follow separate task-specific criteria and do not enter the four-dataset mean.

Run `python -m unittest discover -s tests -v` to verify the reported aggregates, direction of each paired comparison, training layouts and scoring code on CPU.

## Factored gain

Start with the coordinate panel from the geometry replay. The transfer step reads paired location rows and their targets from the data directory when both files are present. The two scripts run on CPU.

```bash
export KAIROS_DATA="$PWD/data"
export KAIROS_OUT="$PWD/runs"
bash scripts/run_geometry_factor_001.sh
bash scripts/run_geometry_features_001.sh
```

Each rotation fits the shared-depth regressions on three folds and fits selectors on a fourth. The fifth fold supplies the test outcomes. Rotate all five test folds at calibration offsets 1 to 4. The first offset matches the original split. Fit a logistic model to all calibration pairs for change probability and a second to discordant pairs for the conditional rescue rate. The score is $q(2p-1)$. A sum of binary cross-entropies with penalty $10\lVert\beta\rVert_2^2$ leaves the intercept free.

Inspect `runs/allocation/metrics.json` and `features.json` under `rotations → 1 → quotas → 10 → methods` in the first file and `1 → quotas → 10 → methods` in the second. The output archives contain per-example predictions and stay local. Each additional variant shares the assigned folds and coordinate predictions. The aggregate tables contain 240 combinations of ranking, fraction and offset, plus 72 transfer comparisons.

## Matched training formats

The control checkpoint and the original packed mixture are inputs to the comparison. The converter checks the original manifest and creates a separate tree. It rewrites enumerated training questions, preserves unmodified rows byte for byte and links immutable packs. In the reported mixture all 1,486 edits occur in the general shard. The held-out open questions and spatial JSON targets retain their protocols. Point `KAIROS_DATA` at the original tree for every command.

```bash
export KAIROS_FORMAT_DATA="$PWD/data-letters"
python -m kairos.vlm.normalize --out "$KAIROS_FORMAT_DATA"
cat "$KAIROS_FORMAT_DATA/changes.json"
bash scripts/run_sft_4b_format_001.sh
bash scripts/run_eval_4b_format_001.sh
```

Wait for each predecessor to finish when submitting through a scheduler. Both stages reserve one node of eight GPUs. Each worker receives four examples per microbatch. Twelve gradient accumulations give a batch of 384 across eight ranks for 521 updates. The evaluator divides the node into four disjoint pairs. Each pair answers the same 5,180 questions from the four multiple-choice suites with one checkpoint and prompt layout. A 32-token cap applies in every cell. The original and normalized layouts share the order of images, options, answer keys and both readout rules. The original control is regenerated. Supplied internal prompts are evaluated on both models as well.

Inspect `matched.json` in the evaluation run. Each response string has two readings and the separate option pass has its own score. Paired contrasts resample connected components of shared image identifiers 5,000 times. The full and filtered analyses retain invalid answers. The filtered set drops prompts with missing options or unresolved numbered image references. The private spatial replay uses a separate image panel with native task-specific scoring, outside the public multiple-choice input file.

## Pooling across deadlines

Run `python -m kairos transfer`, then `bash scripts/run_window_pool_001.sh`. Compare `allocation/windows.json` with `allocation/window-intervals.json`. Choose a suite, fraction and method. Both exact rules spend the sum of the per-window quotas. Scores and assignments stay fixed in 2,000 paired resamples of tasks. The results separate the maximum gain available under each constraint from the actual gain. Windows share trajectories. Each pooled rule operates within one evaluation fold.
