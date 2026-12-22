# Kairos · Signed Gains for Selective Replanning and 3D Localization

[**Explore the project ↗**](https://knowin-29.github.io/Kairos/) · [中文演示](https://knowin-29.github.io/Kairos/?lang=zh) · [4B format study](https://knowin-29.github.io/Kairos/#format-study) · [Results](docs/results.md) · [Reproduction guide](docs/reproduction.md) · [Experiment scripts](todo_exp.sh)

A robot holds a bowl over a plate. Waiting eight steps gives it a fresh view, but leaves less time to release the bowl. **Kairos measures the value of that choice by replaying both actions from the same state.** The signed difference determines both the request count and the cases selected.

[![In Room, 270 calls under a cap recover 78 placements compared with 405 under a quota. At 3,498 switches, factored gain adds 339 correct centers and direct regression adds 304.](docs/assets/overview.svg)](https://knowin-29.github.io/Kairos/#control)

| Experiment | What stays fixed | What changes | Paired result |
|:--|:--|:--|:--|
| [Room control](https://knowin-29.github.io/Kairos/#control) | Replanning scores, 50% allowance | Allow the selector to stop at zero gain | **135 fewer calls, 78 more successes** across 816 start–deadline pairs |
| [Shared quota](docs/results.md#sharing-the-same-number-of-calls) | Same 405 Room calls and scores | Allocate calls across the three deadlines | **80 more successes**, including 34 from a higher attainable maximum |
| [Bowl control](docs/results.md#robot-control) | Replanning scores, 50% allowance | Skip requests with nonpositive predicted gain | **240 fewer calls, 9 more successes** across 1,440 pairs |
| [3D localization](https://knowin-29.github.io/Kairos/#localization) | Same predicted depth, 3,498 switches | Fit separate models for the incidence and direction of a change | **35 more correct centers** than direct gain regression with identical inputs |
| [Camera intrinsics](https://knowin-29.github.io/Kairos/#camera-study) | Spatial 9B checkpoint, image and target box | Supply camera intrinsics on 1,002 matched scenes | **77 → 158 correct centers**, an increase of 8.08 pp [6.29, 9.98] |

### [Watch the robot decide ↗](https://knowin-29.github.io/Kairos/#replay)

<p align="center">
  <a href="https://knowin-29.github.io/Kairos/#replay"><img src="docs/assets/bowl/main-2.png" width="23%" alt="Bowl at the first release trigger"></a>
  <a href="https://knowin-29.github.io/Kairos/#replay"><img src="docs/assets/bowl/main-5.png" width="23%" alt="Bowl after replanning at step 18"></a>
  <a href="https://knowin-29.github.io/Kairos/#replay"><img src="docs/assets/room/main-2.png" width="23%" alt="Can at the first release trigger"></a>
  <a href="https://knowin-29.github.io/Kairos/#replay"><img src="docs/assets/room/main-6.png" width="23%" alt="Can in the basket at step 20"></a>
</p>

**Left pair** · The robot replans after eight steps and settles the bowl on the plate. **Right pair** · The robot acts immediately and settles the can in the basket. The interactive replay synchronizes the main and wrist cameras for both simulated placements. The [results report](docs/results.md) covers every start at all three deadlines.

**The same 405 calls can also be moved.** At a 50% quota in Room, each deadline receives 135 calls. A single threshold reallocates them to 0, 262 and 143. The same scores now yield **636 successful start–deadline pairs**, up from 556. This offline comparison holds volume fixed. The optional cap answers a different question, reaching 634 successes in 270 calls.

### [From a first estimate to a switch ↗](https://knowin-29.github.io/Kairos/#localization)

Only **1,019 of 35,000** paired 3D estimates disagree on correctness. Predict the probability $q$ that a switch changes the outcome and the conditional probability $p$ that the change fixes an error. The signed gain is $q(2p-1)$. At the same number of switches, a rescue-only score fixes one more error but loses 25 more correct answers.

| Ranking at 3,498 switches | Corrected | Lost | Net | Total correct |
| :-- | --: | --: | --: | --: |
| Factored gain | 406 | 67 | **339** | **6,599** |
| Rescue probability | 407 | 92 | 315 | 6,575 |
| Direct gain regression, same inputs | 352 | 48 | 304 | 6,564 |
| Gain regression, box and camera metadata | 256 | 44 | 212 | 6,472 |
| Failure risk, box and camera metadata | 137 | 27 | 110 | 6,370 |

**Where the difference comes from.** Omitting the change rate, the explicit depth input or the direction term costs 151, 131 or 65 correct centers, respectively. At a 20% switch rate, same-input gain regression leads by 11. [All 15 comparisons and paired intervals](docs/results.md#factoring-a-change-in-correctness) · [Estimator](kairos/discordance.py) · [Ablations](kairos/feature_ablation.py)

### [4B Full K · A single letter on every question ↗](https://knowin-29.github.io/Kairos/#format-study)

[![Under the same aligned prompt, 4B strict accuracy rises from 2.74% to 64.13%. Comparing listed options changes the mean by 0.02 percentage points.](docs/assets/training.svg)](https://knowin-29.github.io/Kairos/#format-study)

We aligned the prompt and supervised target for **1,486 multiple-choice examples** in a 200,064-example mixture. Both checkpoints start from the same weights and share all 521 updates, example order and learning rates. With the aligned prompt, all **5,180** responses from the new checkpoint contain exactly one listed letter.

| Training | Test layout | Strict | Format | Option | Valid letters | Strict hits |
| :-- | :-- | --: | --: | --: | --: | --: |
| Prefixed | Original | 0.00% | 53.51% | 64.09% | 0 | 0 |
| Letter | Original | 59.90% | 59.90% | 64.08% | 4,778 | 3,382 |
| Prefixed | Aligned | 2.74% | 63.13% | 64.39% | 130 | 92 |
| Letter | Aligned | **64.13%** | **64.13%** | **64.40%** | **5,180** | **3,805** |

The four benchmarks contribute equally to percentages. Counts pool questions. The earlier 2.84% result came from a separate pass on the original weights. **The strict gain is primarily format compliance.** Comparing listed options at a fixed prefix yields a difference of +0.02 pp [−1.27, 1.32]. On the separate localization panel the new checkpoint gains 23 correct centers with intrinsics and loses 74 without them.

[Matched training and paired intervals](docs/results.md#matched-4b-training) · [Spatial replay](docs/results.md#three-spatial-runs) · [Reproduce both stages](docs/reproduction.md#matched-training-formats)

### [Try 100 requests for camera intrinsics ↗](https://knowin-29.github.io/Kairos/#camera-study)

A ranking learned on 96 separate scenes selects 100 of 1,002 scenes for a second answer. On the spatial 9B parent, it preserves all 77 original successes and corrects **15 more**. Ranking by failure risk corrects nine. [Inspect the paired interval, both parent models and the output-format analysis](docs/results.md#camera-intrinsics).

### [Compare camera exposure and output formats ↗](docs/results.md#camera-exposure-and-representation)

**Original 4B run.** The full-exposure model returns valid locations for all 2,004 prompts. Supplying camera intrinsics raises the pass count from **761 to 809** on 1,002 scenes. With 100 requests, signed gain reaches 780 correct answers and risk ranking reaches 768. [Explore all four request counts ↗](https://knowin-29.github.io/Kairos/?checkpoint=4b-control#camera-study)

**Sources of the difference.** On the 9B model trained with full camera exposure, the same 100 requests yield **710 correct estimates with gain ranking and 692 with risk ranking**. Seven extra rescues and 11 avoided losses account for the difference. [Compare both rankings ↗](https://knowin-29.github.io/Kairos/?checkpoint=9b-control#camera-study)

Full K supplies camera intrinsics on all 35,000 center examples. XYZ supplies them on half, and Ray + depth receives those same inputs while changing the target. The 4B exposure comparison also changes the grouping of examples within microbatches. The two representation arms share a grouping.

**Direction and distance.** Predicting ray and depth reduces median ray error by **10.9% at 4B** and **16.4% at 9B** relative to XYZ. On the full 3D criterion, the ray output passes nine more prompts at 4B, while XYZ passes 68 more at 9B. [Inspect the paired changes and error medians](docs/results.md#ray-accuracy-and-3d-localization).

Correct responses for each checkpoint on 1,002 matched scenes per condition and 642 general questions.

| Model | Arm | Without K | With K | General |
| --- | --- | ---: | ---: | ---: |
| 4B | Parent | 0 | 0 | 493 |
| 4B | Full K | 761 | 809 | 616 |
| 4B | XYZ | 771 | 770 | 613 |
| 4B | Ray + depth | 752 | 798 | 615 |
| 9B | Parent | 77 | 158 | 625 |
| 9B | Full K | 670 | 866 | 628 |
| 9B | XYZ | 797 | 834 | 630 |
| 9B | Ray + depth | 756 | 807 | 627 |

### [Eight reference checkpoints · prior aligned evaluation ↗](https://knowin-29.github.io/Kairos/?panel=4b-control#external)

[![4B Full K produces 131 bare letters and 5,010 prefixed letters. A separate pass selects 3,767 correct options.](docs/assets/answers.svg)](https://knowin-29.github.io/Kairos/?panel=4b-control#external)

**Four benchmarks, three measurements.** Each checkpoint answers the same 5,180 questions. Strict scoring requires one listed letter. Format rescoring also reads a letter in parentheses or after `Answer:` in those same strings. A separate pass scores the listed options after a fixed prefix. The three percentages give each benchmark equal weight. Invalid counts cover all questions.

| Model | Arm | Strict (%) | Format (%) | Option (%) | Invalid strict | Invalid format |
| :-- | :-- | --: | --: | --: | --: | --: |
| 4B | Parent | 66.76 | 66.76 | 66.59 | 0 | 0 |
| 4B | Full K | 2.84 | 63.04 | 64.29 | 5,049 | 40 |
| 4B | XYZ | 47.35 | 58.81 | 64.46 | 1,334 | 438 |
| 4B | Ray + depth | 49.18 | 49.30 | 63.95 | 1,216 | 1,203 |
| 9B | Parent | 67.93 | 67.93 | 68.09 | 88 | 88 |
| 9B | Full K | 61.59 | 66.30 | 67.36 | 495 | 87 |
| 9B | XYZ | 52.59 | 62.16 | 67.05 | 933 | 208 |
| 9B | Ray + depth | 56.83 | 63.56 | 67.17 | 779 | 236 |

The **4B Full K** checkpoint selects **3,767** correct options in the separate pass. In free generation, **5,010** outputs contain only the `Answer:` prefix and one letter. The fixed format rule recovers **3,636** correct answers beyond the 93 bare-letter matches. The original run scored 0.00% under the strict rule because it produced no bare letters.

[Per-benchmark scores and filtered results](docs/results.md#external-evaluation) · [Six physical measurements on 148 prompts](docs/results.md#physical-measurements) · [Exact protocol](docs/reproduction.md#paired-external-evaluation)

## Signed gains and the value of one more request

For case $i$, let $Z_i=Y_i(1)-Y_i(0)$ be the change in success when a second decision replaces the first. A rescue contributes $+1$, a lost success contributes $-1$, and an unchanged outcome contributes zero. At decision time the model predicts $v_i=\mathbb E[Z_i\mid\mathcal F]$ from information already available.

$$
V_\diamond(v,k)=\max_{\substack{u\in\{0,1\}^n \\ \mathbf 1^\top u\diamond k}}\langle u,v\rangle
=\min_{\lambda\in\Lambda_\diamond}\left(k\lambda+\sum_{i=1}^{n}[v_i-\lambda]_+\right).
$$

An exact quota permits any threshold $\lambda\in\mathbb R$. A cap restricts it to $\lambda\geq 0$ and leaves slots empty once every remaining gain is nonpositive. [The solver](kairos/allocation.py) returns a threshold, selection weights and the two objective values. Substituting the realized differences for the predictions gives the best achievable gain at each count.

## Quick start

Python 3.11 and 3.12 are supported. The example and result explorer run on a CPU.

```bash
git clone https://github.com/Knowin-29/Kairos.git
cd Kairos
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m kairos demo
python -m kairos.report
python -m unittest discover -s tests -v
```

- **Try the policy.** The seeded synthetic example fits on eight tasks and evaluates on four held-out tasks. Open `runs/demo/metrics.json` for the 160 starts, 141 active starts and quota of 28.
- **Inspect the measurements.** `python -m kairos.report` reads the [published aggregate data](docs/data/summary.json). Supply `--runs runs --check` to compare your five replay outputs against the same file.
- **Explore locally.** Run `python -m http.server 8000 --directory docs` and open [localhost:8000](http://localhost:8000/). Drag the request slider to see when even perfect ranking runs out of safe choices.

## Audit your own paired outcomes

A switch earns +1 when it repairs an error, −1 when it spoils a success, and 0 when the outcome stays the same. Pass one score per eligible case, computed before seeing the outcomes. This miniature example allows up to three requests.

```python
from kairos.allocation import audit

result = audit(
    default=[0, 1, 1, 0],
    alternative=[1, 1, 0, 0],
    scores=[0.8, 0.2, -0.1, -0.4],
    k=3,
)
for policy in ("quota", "cap"):
    row = result[policy]
    print(policy, row["used"], row["net"])
# quota 3 0.0
# cap 2 1.0
```

The third request would disrupt a success. The cap selects the first two. [`audit`](kairos/allocation.py) also returns the best possible gain at each volume, separating the cost of compulsory requests from the cost of choosing the wrong cases. A tie at the cutoff splits credit uniformly.

## Experiments

| Study | Run from the repository root | Inspect |
|:--|:--|:--|
| Deadline-dependent control | `python -m kairos room` and `python -m kairos bowl` | `metrics.json`, `calibration.json`, `paired.npz` |
| Request volume and selection | `python -m kairos transfer` and `python -m kairos caps` | `by_budget` and `summary` in the respective metrics files |
| Coordinates at shared depth | `python -m kairos geometry` | `metrics.json`, `intervals.json` |
| Factored gain | `bash scripts/run_geometry_factor_001.sh` then `bash scripts/run_geometry_features_001.sh` | `allocation/metrics.json` and `allocation/features.json` |
| Matched training formats | [Prepare an isolated data tree and launch both stages](docs/reproduction.md#matched-training-formats) | `changes.json`, `matched.json` |
| Question-only screening | `python -m kairos audit` | `groups` in `metrics.json` |
| Shared deadline quota | `bash scripts/run_window_pool_001.sh` after transfer | `windows.json`, `window-intervals.json` |
| Transfer to new camera prompts | `python -m kairos s4 --model LABEL` and `python -m kairos.vlm.routing` | `models.json`, `assignment.json`, `routing.json` |
| Fine-tuning by target | `bash scripts/run_sft_4b_xyz.sh` and `bash scripts/run_eval_4b_xyz.sh` | `complete.json`, `weights.json`, `metrics.json` |
| External transfer | `bash scripts/run_external_4b_public.sh` and `bash scripts/run_external_9b_public.sh` | `metrics.json` for each of four checkpoints per size |

The [reproduction guide](docs/reproduction.md) specifies the external data, splits, and parent checkpoints for the full experiments. The 9B protocol starts from a spatially adapted parent. For the 4B and 9B experiment matrix, preview the first eight launches with `KAIROS_DRY_RUN=1 bash todo_exp.sh train` and inspect `logs/`. The [experiment board](todo_exp.sh) lists both phases.

The repository includes the control and localization code, training and evaluation scripts, tests, selected simulation frames and aggregate results. Store full replay logs, annotations, model weights and run outputs in the separate input and output directories described in the guide.
