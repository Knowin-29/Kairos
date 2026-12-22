# Kairos · When is a second look worth the wait?

[**Explore the project ↗**](https://knowin-29.github.io/Kairos/) · [中文演示](https://knowin-29.github.io/Kairos/?lang=zh) · [Results](docs/results.md) · [Reproduction guide](docs/reproduction.md) · [Experiment scripts](todo_exp.sh)

A robot holds a bowl over a plate. Waiting eight steps gives it a fresh view, but leaves less time to release the bowl. **Kairos measures the value of that choice by replaying both actions from the same state.** It asks how many requests to make and which cases will benefit most.

[![In Room, 270 calls under a cap recover 78 placements compared with 405 under a quota. At 3,498 switches, gain ranking adds 212 correct estimates and risk ranking adds 110.](docs/assets/overview.svg)](https://knowin-29.github.io/Kairos/#control)

| Experiment | What stays fixed | What changes | Paired result |
|:--|:--|:--|:--|
| [Room control](https://knowin-29.github.io/Kairos/#control) | Replanning scores, 50% allowance | Use the budget as a cap instead of filling every slot | **135 fewer calls, 78 more successes** across 816 start–deadline pairs |
| [Bowl control](docs/results.md#robot-control) | Replanning scores, 50% allowance | Skip requests with nonpositive predicted gain | **240 fewer calls, 9 more successes** across 1,440 pairs |
| [3D localization](https://knowin-29.github.io/Kairos/#localization) | Same predicted depth, 3,498 switches | Rank by expected improvement over the original estimate instead of failure risk | **102 more correct estimates** across 35,000 targets |
| [Camera intrinsics](https://knowin-29.github.io/Kairos/#camera-study) | Spatial 9B checkpoint, image and target box | Supply camera intrinsics on 1,002 matched scenes | **77 → 158 correct centers**, an increase of 8.08 pp [6.29, 9.98] |

### [Watch the robot decide ↗](https://knowin-29.github.io/Kairos/#replay)

<p align="center">
  <a href="https://knowin-29.github.io/Kairos/#replay"><img src="docs/assets/bowl/main-2.png" width="23%" alt="Bowl at the first proposal"></a>
  <a href="https://knowin-29.github.io/Kairos/#replay"><img src="docs/assets/bowl/main-5.png" width="23%" alt="Bowl after replanning at step 18"></a>
  <a href="https://knowin-29.github.io/Kairos/#replay"><img src="docs/assets/room/main-2.png" width="23%" alt="Can at the first proposal"></a>
  <a href="https://knowin-29.github.io/Kairos/#replay"><img src="docs/assets/room/main-6.png" width="23%" alt="Can in the basket at step 20"></a>
</p>

**Left pair** · The robot replans after eight steps and settles the bowl on the plate. **Right pair** · The robot acts immediately and settles the can in the basket. The interactive replay synchronizes the main and wrist cameras for both simulated placements. The [results report](docs/results.md) covers every start at all three deadlines.

### [Try a 100-request camera budget ↗](https://knowin-29.github.io/Kairos/#camera-study)

A ranking learned on 96 separate scenes selects 100 of 1,002 scenes for a second answer. On the spatial 9B parent, it preserves all 77 original successes and corrects **15 more**. Ranking by failure risk corrects nine. [Inspect the paired interval, both parent models and the output-format analysis](docs/results.md#camera-intrinsics).

### [Compare camera exposure and output formats ↗](docs/results.md#camera-exposure-and-representation)

**4B after one training pass.** The full-exposure model returns valid locations for all 2,004 prompts. Supplying camera intrinsics raises the pass count from **761 to 809** on 1,002 scenes. With 100 requests, signed gain reaches 780 correct answers and risk ranking reaches 768. [Explore all four request budgets ↗](https://knowin-29.github.io/Kairos/?checkpoint=4b-control#camera-study)

**Where do the extra answers come from?** On the 9B model trained with full camera exposure, the same 100 requests yield **710 correct estimates with gain ranking and 692 with risk ranking**. Seven extra rescues and 11 avoided losses account for the difference. [Compare both rankings ↗](https://knowin-29.github.io/Kairos/?checkpoint=9b-control#camera-study)

Full K supplies camera intrinsics on all 35,000 center examples. XYZ supplies them on half, and Ray + depth keeps those same inputs while changing the target. The 4B exposure comparison also changes the grouping of examples within microbatches. Both representation arms use the same grouping.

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

### [How much does the answer format matter?](docs/results.md#what-changes-when-the-answer-has-a-wrapper)

Each checkpoint answers 5,180 multiple-choice questions. The primary rule counts only a single option letter. A second, post hoc pass accepts an unambiguous letter in parentheses or with an Answer prefix. Both means weight CV-Bench, BLINK, ERQA and MMStar equally and retain every question.

| Model | Arm | Strict mean (%) | Wrapper mean (%) | Strict invalid | Wrapper invalid |
| --- | --- | ---: | ---: | ---: | ---: |
| 4B | Parent | 17.87 | 25.39 | 3,869 | 3,215 |
| 4B | Full K | 0.00 | 53.42 | 5,180 | 1,227 |
| 4B | XYZ | 14.99 | 38.37 | 4,197 | 2,516 |
| 4B | Ray + depth | 24.05 | 33.76 | 3,249 | 2,452 |
| 9B | Parent | 34.13 | 58.97 | 3,015 | 988 |
| 9B | Full K | 7.59 | 65.77 | 4,922 | 60 |
| 9B | XYZ | 6.32 | 65.18 | 4,941 | 31 |
| 9B | Ray + depth | 7.39 | 66.37 | 4,922 | 21 |

4B Full K returns no bare letters. The same predictions yield **2,683 correct choices** once the scorer accepts the Answer prefix. The 53.42% mean gives each dataset equal weight. [Reproduce both scores](docs/reproduction.md#option-letter-formats).

## Quick start

Use Python 3.11 or 3.12. The example and result explorer run on a CPU.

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
- **Inspect the measurements.** `python -m kairos.report` reads the [published aggregate data](docs/data/summary.json). Use `--runs runs --check` to compare your five replay outputs against the same file.
- **Explore locally.** Run `python -m http.server 8000 --directory docs` and open [localhost:8000](http://localhost:8000/). Drag the request slider to see when even perfect ranking runs out of safe choices.

## Audit your own paired outcomes

A switch earns +1 when it repairs an error, −1 when it spoils a success, and 0 when the outcome stays the same. Pass one score per eligible case, computed before seeing the outcomes. This miniature example allows up to three requests.

```python
from kairos.budget import audit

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

The third request would disrupt a success. The cap keeps the first two. [`audit`](kairos/budget.py) also returns the best possible gain at each volume, separating the cost of compulsory requests from the cost of choosing the wrong cases. A tie at the cutoff splits credit uniformly.

## Experiments

| Question | Run from the repository root | Inspect |
|:--|:--|:--|
| When should the controller wait? | `python -m kairos room` and `python -m kairos bowl` | `metrics.json`, `calibration.json`, `paired.npz` |
| How much of the allowance helps? | `python -m kairos transfer` and `python -m kairos caps` | `by_budget` and `summary` in the respective metrics files |
| How do coordinate choices affect accuracy at the same depth? | `python -m kairos geometry` | `metrics.json`, `intervals.json` |
| Can the question predict a review flag? | `python -m kairos audit` | `groups` in `metrics.json` |
| Does selection transfer to held-out camera prompts? | `python -m kairos s4 --model LABEL` and `python -m kairos.vlm.routing` | `models.json`, `assignment.json`, `routing.json` |
| How does fine-tuning affect each representation? | `bash scripts/run_sft_4b_xyz.sh` and `bash scripts/run_eval_4b_xyz.sh` | `complete.json`, `weights.json`, `metrics.json` |

The [reproduction guide](docs/reproduction.md) specifies the external data, splits, and parent checkpoints for the full experiments. The 9B protocol starts from a spatially adapted parent. For the 4B and 9B experiment matrix, preview the first eight launches with `KAIROS_DRY_RUN=1 bash todo_exp.sh train` and inspect `logs/`. The [experiment board](todo_exp.sh) lists both phases.

The repository includes the control and localization code, training and evaluation scripts, tests, selected simulation frames and aggregate results. Keep full replay logs, annotations, model weights and run outputs in the separate input and output directories described in the guide.
