# Kairos paired results

[Interactive experiments](https://knowin-29.github.io/Kairos/) · [Aggregate JSON](data/summary.json) · [Reproduction guide](reproduction.md) · [Report code](../kairos/report.py)

**Two decisions determine the value of a second look.** In robot control, changing how many calls the policy makes recovers 78 successes on Room. In localization, changing which estimates receive the same number of switches recovers 102 correct estimates. Both comparisons use matched outcomes.

![Matched results for Room and 3D localization](assets/overview.svg)

## Robot control

### Use the same ranking and let the robot stop early

Each simulated start has three branches. The robot can act immediately, wait eight steps and reuse the original proposal, or wait the same eight steps and replan with the new view. We score each branch at three deadlines. A successful placement must satisfy the five-step stability, release and motion checks in the [event decoder](../kairos/events.py).

The spending experiment compares immediate execution with replanning. A quota fills the allowed slots. A cap uses the same ranking and selects only positive predicted gains. Both rules round down within each evaluation fold and deadline. We count successes over all start–deadline pairs, including those without an eligible proposal.

| Suite | Budget | Calls, quota → cap | Successes, quota → cap | Added | Change in pp [95% CI] |
|:--|--:|--:|--:|--:|--:|
| Room | 5% | 39 → 26 | 631 → 635 | +4 | +0.49 [0.00, 1.47] |
| Room | 10% | 81 → 54 | 627 → 634 | +7 | +0.86 [0.00, 2.57] |
| Room | 20% | 162 → 108 | 615 → 636 | +21 | +2.57 [1.10, 4.41] |
| **Room** | **50%** | **405 → 270** | **556 → 634** | **+78** | **+9.56 [5.63, 13.60]** |
| Bowl | 5% | 69 → 69 | 1,116 → 1,116 | 0 | 0.00 [0.00, 0.00] |
| Bowl | 10% | 141 → 131 | 1,115 → 1,115 | 0 | 0.00 [0.00, 0.00] |
| Bowl | 20% | 285 → 251 | 1,111 → 1,112 | +1 | +0.07 [0.00, 0.21] |
| **Bowl** | **50%** | **717 → 477** | **1,103 → 1,112** | **+9** | **+0.625 [0.07, 1.04]** |

**Room** has 272 starts and 816 scored pairs. Immediate execution succeeds in 635. At the 50% allowance, the cap skips all 135 calls at the earliest deadline. It preserves 79 placements, leaves 55 outcomes unchanged and gives up one rescue. The net improvement over the quota is 78.

**Bowl** has 480 starts and 1,440 scored pairs. Immediate execution succeeds in 1,120. The cap skips 240 calls at 50%, preserving 12 placements and giving up three rescues. At 10% it saves ten calls with exactly the same placement outcomes.

Paired 95% intervals use 2,000 task resamples stratified by layout on Room and task parity on Bowl. Each draw keeps the three deadlines together and the fitted assignments fixed. Percentage points (pp) use the full number of scored pairs in each suite. The four rows per suite reuse the same starts.

### See what the extra observation buys

| Suite | Deadline | Immediate | Wait and reuse | Wait and replan | Replan vs. reuse |
|:--|:--|--:|--:|--:|--:|
| Room | +20 | 173 | 8 | 5 | −3 |
| Room | +40 | 224 | 221 | 225 | +4 |
| Room | Final | 238 | 238 | 239 | +1 |
| Bowl | +20 | 396 | 332 | 357 | +25 |
| Bowl | +40 | 379 | 391 | 390 | −1 |
| Bowl | Final | 345 | 343 | 350 | +7 |

The short Bowl deadline shows why both comparisons matter. After the same wait, a fresh plan yields 25 more successes than reusing the original proposal. Acting immediately yields 39 more than waiting for the fresh plan. Each count measures settlement at the specified deadline. A placement can move again after settling. All windows end by tick 260.

### Separate request volume from ranking quality

At the shortest Room deadline, 270 starts have a proposal. Replanning rescues one placement, leaves 100 unchanged and disrupts 169. A perfect ranking can spend 101 calls before it must disturb a success. A quota of 135 therefore forces at least 34 disruptions, even with hindsight. Open the [interactive bound](https://knowin-29.github.io/Kairos/#bound) to vary the number of required calls.

For `n` cases, `r` rescues, `h` harms and allowance `k`, the best net gain under a cap is `min(k, r)`. An exact quota subtracts `max(0, k − (n − h))`. The [budget audit](../kairos/budget.py) applies this identity to the selected volume and the allowed volume separately.

### Choose among all three actions

A separate controller comparison lets the policy use all three branches. The calibrated policy selects the same actions as the deadline rule across all five seeds. The gain below is relative to the entropy policy with the same inputs. Rates average the three deadlines equally.

| Suite | Calibrated | Deadline rule | Matched entropy | Paired gain in pp [95% CI] |
|:--|--:|--:|--:|--:|
| Room | 77.94% | 77.94% | 59.36% | +18.58 [14.61, 22.50] |
| Bowl | 78.19% | 78.19% | 76.625% | +1.57 [0.89, 2.25] |

## Shared-depth localization

Two quadratic regressors use the same box and camera metadata. One predicts XYZ directly. The other predicts a ray and multiplies it by the same fitted depth. A case passes when the Euclidean center error is at most 10% of the reference depth. Direct prediction passes **6,260 of 35,000** cases. Reconstructing every ray passes **6,813**, with 786 rescues and 233 harms.

With a switch budget, the signed score estimates the change in correctness. The risk score estimates whether the direct prediction fails. Each pair of rankings gets exactly the same switch count, rounded down per fold. The table gives rescues minus harms relative to direct prediction. Random selection reports its expected net gain.

| Rate | Switches | Signed gain | Failure risk | Random | Signed over risk |
|--:|--:|--:|--:|--:|--:|
| 5% | 1,748 | 123 − 26 = 97 | 70 − 17 = 53 | 27.6 | +44 |
| **10%** | **3,498** | **256 − 44 = 212** | **137 − 27 = 110** | **55.3** | **+102** |
| 20% | 6,997 | 428 − 80 = 348 | 227 − 38 = 189 | 110.6 | +159 |
| 50% | 17,499 | 673 − 161 = 512 | 475 − 85 = 390 | 276.5 | +122 |

At 10%, the signed score finds 119 additional rescues and introduces 17 additional harms. The result is **6,472 correct estimates vs. 6,370** at the same cost in switches, a difference of **0.29 pp [0.20, 0.38]**. The five fold differences are +20, −1, +23, +28 and +32. The interval uses 5,000 bootstrap draws of 17,247 components within folds, holding predictions and assignments fixed.

## Reproduce the counts

```bash
python -m kairos.report
```

The command prints the aggregate snapshot used by the project page. To regenerate the snapshot from the [full input panels](reproduction.md#replay-inputs), run these commands from the repository root.

```bash
export OPENBLAS_NUM_THREADS=1
export KAIROS_OUT="$PWD/runs"
for experiment in room bowl transfer caps geometry; do
    python -m kairos "$experiment"
done
python -m kairos.report --runs "$KAIROS_OUT" --check --output "$KAIROS_OUT/summary.json"
```

The report checks assignment counts, matched outcome order, equality of predicted depths, paired differences and the published aggregate fields. For a new dataset, omit `--check` and keep the output in the run directory. The [4B and 9B training protocol](reproduction.md#vision-language-experiments) has separate inputs, checkpoints and metrics.

## Camera intrinsics

The [camera study](https://knowin-29.github.io/Kairos/#camera-study) pairs two answers from each of 1,002 held-out scenes. It adds camera intrinsics K to the second prompt and keeps the image, target box and checkpoint fixed. The 4B parent is a public checkpoint. The 9B parent has prior spatial fine-tuning. Each row compares prompts within one checkpoint.

| Parent | Without K | With K | Rescues | Harms | General exact match |
|:--|--:|--:|--:|--:|--:|
| 4B | 0 / 1,002 | 0 / 1,002 | 0 | 0 | 493 / 642 |
| Spatial 9B | 77 / 1,002 | 158 / 1,002 | 88 | 7 | 625 / 642 |

**What changed in the spatial 9B answers?** Seventy scenes pass twice and 837 miss twice. The remaining 95 cases explain the difference of 81 correct estimates. The gain is **8.08 percentage points** with a paired 95% interval of [6.29, 9.98] from 5,000 resamples of entire scene pairs. All 2,004 location answers have valid coordinates.

### Transfer from 96 scenes

Two score functions learned in a separate 96-scene experiment select which of the 1,002 scenes should receive K. Their inputs are the first prediction and the target box. The table gives the change in correct estimates from the original 77 on the spatial 9B parent. Each row uses the same number of requests for both rankings.

| Requests | Gain ranking | Risk ranking | Uniform expectation | Total correct with gain |
|--:|--:|--:|--:|--:|
| 50 | 6 − 0 = 6 | 3 − 0 = 3 | 4.04 | 83 |
| **100** | **15 − 0 = 15** | **9 − 0 = 9** | **8.08** | **92** |
| 200 | 32 − 0 = 32 | 22 − 2 = 20 | 16.17 | 109 |
| 501 | 63 − 2 = 61 | 59 − 3 = 56 | 40.50 | 138 |

The 100-request gain ranking preserves all 77 original successes and repairs 15 additional cases. Its observed advantage over risk is six cases, or **0.60 pp** across the 1,002 pairs. The paired interval [−0.20, 1.50] spans zero. It resamples scenes with the transferred scores and assignments fixed.

### Format sensitivity

Primary scoring requires a single JSON object with the specified keys, finite coordinates and positive depth. On the 4B parent, 48 answers satisfy this contract without K and zero satisfy it with K. A secondary analysis removes one complete Markdown fence from 1,739 responses while preserving their numeric content. Valid counts rise to 78 and 263. One and three centers, respectively, meet the geometric threshold. This isolates the effect of formatting while preserving the original score and denominator.

The [parent aggregates](data/parents.json) include both scoring passes. The [reproduction commands](reproduction.md#check-paired-prompts) regenerate them from sealed predictions.

## Camera exposure and representation

Each model is evaluated twice on the same 1,002 scenes. Location passes require valid coordinates with positive depth and a center error at most 10% of reference depth. General exact match uses 642 questions. Invalid counts combine both location prompts. Changes compare the two prompts for a single checkpoint. Paired 95% intervals in percentage points use 5,000 scene resamples.

Full K supplies camera intrinsics on all 35,000 center examples. XYZ supplies them on half, and Ray + depth keeps those same inputs while changing the target. The 4B exposure comparison also changes the grouping of examples within microbatches. Both representation arms use the same grouping.

**4B after full exposure.** The model produced valid coordinates for all 2,004 prompts. Adding intrinsics corrected 112 answers and displaced 64 correct ones, a net gain of 48. This raised the pass rate from 75.95% to 80.74%. General exact match was 616/642. The strict scoring rule is identical to the one used for the parent checkpoints.

| Model | Arm | Without K | With K | Rescued | Lost | Invalid | General | Change in pp [95% CI] |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4B | Parent | 0 | 0 | 0 | 0 | 1956 | 493 | +0.00 [0.00, 0.00] |
| 4B | Full K | 761 | 809 | 112 | 64 | 0 | 616 | +4.79 [2.20, 7.39] |
| 9B | Parent | 77 | 158 | 88 | 7 | 0 | 625 | +8.08 [6.29, 9.98] |

### Requesting camera information

Net changes in correct answers at 100 requests use fixed rankings from a separate 96-scene study. The cap skips nonpositive gains. Averaging over ties can yield fractional changes. The final column compares signed gain with risk under an exact quota.

| Model | Arm | Uniform | Risk | Gain | Cap used | Cap net | Gain vs. risk in pp [95% CI] |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4B | Parent | 0.0 | 0.0 | 0.0 | 100 | 0.0 | +0.00 [0.00, 0.00] |
| 4B | Full K | 4.8 | 7.0 | 19.0 | 100 | 19.0 | +1.20 [-0.20, 2.59] |
| 9B | Parent | 8.1 | 9.0 | 15.0 | 100 | 15.0 | +0.60 [-0.20, 1.50] |

At 100 requests, signed gain recovers 27 misses and loses eight original successes. Risk ranking recovers 16 and loses nine. The difference is 12 correct answers, or 1.20 percentage points (95% CI [−0.20, 2.59]). The interval includes zero. At 501 requests, risk recovers four more answers on net. The table shows why request volume matters even when both rankings stay fixed.

| 4B full K · requests | Signed net | Risk net | Correct with signed gain | Correct with risk |
| --- | --- | ---: | ---: | ---: |
| 50 | 10 | 6 | 771 | 767 |
| 100 | 19 | 7 | 780 | 768 |
| 200 | 36 | 21 | 797 | 782 |
| 501 | 46 | 50 | 807 | 811 |

### Training traces

Each run uses 521 optimizer updates on 200,064 examples. Four examples per rank and the accumulation counts below yield a global batch of 384. Loss and gradient norm come from the last update. Memory is the peak allocation on rank zero.

| Model | Arm | GPUs | Accum. | Tokens | Supervised | Loss | Grad. norm | GiB | GPU h |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4B | Full K | 8 | 12 | 127,066,558 | 4,765,198 | 0.4333 | 1.842 | 13.77 | 21.04 |

[Download the aggregate counts, all four budgets and paired intervals](data/comparison.json).
