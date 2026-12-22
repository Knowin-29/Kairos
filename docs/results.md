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
| 4B | XYZ | 771 | 770 | 26 | 27 | 0 | 613 | -0.10 [-1.50, 1.30] |
| 4B | Ray + depth | 752 | 798 | 99 | 53 | 0 | 615 | +4.59 [2.20, 7.09] |
| 9B | Parent | 77 | 158 | 88 | 7 | 0 | 625 | +8.08 [6.29, 9.98] |
| 9B | Full K | 670 | 866 | 249 | 53 | 0 | 628 | +19.56 [16.37, 22.75] |
| 9B | XYZ | 797 | 834 | 66 | 29 | 0 | 630 | +3.69 [1.80, 5.59] |
| 9B | Ray + depth | 756 | 807 | 117 | 66 | 0 | 627 | +5.09 [2.40, 7.68] |

### Requesting camera information

Net changes in correct answers at 100 requests use fixed rankings from a separate 96-scene study. The cap skips nonpositive gains. Averaging over ties can yield fractional changes. The final column compares signed gain with risk under an exact quota.

| Model | Arm | Uniform | Risk | Gain | Cap used | Cap net | Gain vs. risk in pp [95% CI] |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4B | Parent | 0.0 | 0.0 | 0.0 | 100 | 0.0 | +0.00 [0.00, 0.00] |
| 4B | Full K | 4.8 | 7.0 | 19.0 | 100 | 19.0 | +1.20 [-0.20, 2.59] |
| 4B | XYZ | -0.1 | 2.0 | -5.0 | 100 | -5.0 | -0.70 [-1.50, 0.00] |
| 4B | Ray + depth | 4.6 | 13.0 | 4.0 | 100 | 4.0 | -0.90 [-2.10, 0.30] |
| 9B | Parent | 8.1 | 9.0 | 15.0 | 100 | 15.0 | +0.60 [-0.20, 1.50] |
| 9B | Full K | 19.6 | 22.0 | 40.0 | 100 | 40.0 | +1.80 [0.10, 3.49] |
| 9B | XYZ | 3.7 | 0.0 | 8.0 | 100 | 8.0 | +0.80 [-0.10, 1.70] |
| 9B | Ray + depth | 5.1 | 8.0 | 10.0 | 100 | 10.0 | +0.20 [-1.00, 1.40] |

At 100 requests, signed gain recovers 27 misses and loses eight original successes. Risk ranking recovers 16 and loses nine. The difference is 12 correct answers, or 1.20 percentage points (95% CI [−0.20, 2.59]). The interval includes zero. At 501 requests, risk recovers four more answers on net. The table shows why request volume matters even when both rankings stay fixed.

| 4B full K · requests | Signed net | Risk net | Correct with signed gain | Correct with risk |
| --- | --- | ---: | ---: | ---: |
| 50 | 10 | 6 | 771 | 767 |
| 100 | 19 | 7 | 780 | 768 |
| 200 | 36 | 21 | 797 | 782 |
| 501 | 46 | 50 | 807 | 811 |

**Spatial 9B after full exposure.** At 100 requests, gain ranking corrects 44 misses and costs four initial successes. Risk ranking corrects 37 and costs 15. The 18-answer advantage comes from seven extra rescues and 11 fewer losses. It corresponds to 1.80 percentage points [0.10, 3.49] across the 1,002 scenes. Intervals apply to each exploratory comparison separately.

### Paired changes across checkpoints

Each contrast subtracts the second arm from the first. Both prompts for a scene stay together during resampling. Intervals condition on one fitted checkpoint per arm.

| Model | Contrast | Subset | Items | Rescued | Lost | Change in pp [95% CI] |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4B | XYZ vs. Full K | Without K | 1002 | 76 | 66 | +1.00 [-1.30, 3.29] |
| 4B | XYZ vs. Full K | With K | 1002 | 62 | 101 | -3.89 [-6.39, -1.49] |
| 4B | XYZ vs. Full K | Pooled | 2004 | 138 | 167 | -1.45 [-3.34, 0.40] |
| 4B | XYZ vs. Full K | General | 642 | 14 | 17 | -0.47 [-2.18, 1.25] |
| 4B | Ray + depth vs. XYZ | Without K | 1002 | 93 | 112 | -1.90 [-4.79, 1.00] |
| 4B | Ray + depth vs. XYZ | With K | 1002 | 123 | 95 | +2.79 [-0.10, 5.69] |
| 4B | Ray + depth vs. XYZ | Pooled | 2004 | 216 | 207 | +0.45 [-2.10, 2.99] |
| 4B | Ray + depth vs. XYZ | General | 642 | 15 | 13 | +0.31 [-1.25, 1.87] |
| 9B | XYZ vs. Full K | Without K | 1002 | 185 | 58 | +12.67 [9.68, 15.67] |
| 9B | XYZ vs. Full K | With K | 1002 | 47 | 79 | -3.19 [-5.39, -1.00] |
| 9B | XYZ vs. Full K | Pooled | 2004 | 232 | 137 | +4.74 [2.69, 6.69] |
| 9B | XYZ vs. Full K | General | 642 | 10 | 8 | +0.31 [-0.93, 1.56] |
| 9B | Ray + depth vs. XYZ | Without K | 1002 | 66 | 107 | -4.09 [-6.69, -1.40] |
| 9B | Ray + depth vs. XYZ | With K | 1002 | 90 | 117 | -2.69 [-5.59, 0.10] |
| 9B | Ray + depth vs. XYZ | Pooled | 2004 | 156 | 224 | -3.39 [-5.69, -1.10] |
| 9B | Ray + depth vs. XYZ | General | 642 | 6 | 9 | -0.47 [-1.71, 0.63] |

**9B under partial camera exposure.** Training on half of the center examples with intrinsics instead of all of them recovers 127 additional correct estimates when intrinsics are absent at test time. Supplying them at test time favors full exposure by 32. With the two conditions equally represented, half exposure yields 95 additional successes in 2,004 prompts.

### Ray accuracy and 3D localization

Both representations return valid answers on all 2,004 prompts per checkpoint. Switching from XYZ to ray and depth reduces median ray error by 10.9% at 4B and 16.4% at 9B. At 4B, nine additional estimates fall inside the 3D threshold, a change of 0.45 percentage points [−2.10, 2.99]. At 9B, XYZ places 68 more estimates inside the threshold. Median relative depth error is lower for XYZ at 9B. Direction alone cannot determine whether the center passes.

The three errors are medians over valid prompts. Center error is Euclidean distance divided by true depth. Depth error is absolute depth error divided by true depth. Ray error is the Euclidean distance between predicted and reference pairs of normalized camera coordinates. The pass rate always uses 2,004 prompts.

| Model | Arm | Valid | Correct | Pass (%) | Center | Depth | Ray |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4B | Parent | 48 | 0 | 0.00 | 0.47034 | 0.23782 | 0.38799 |
| 4B | Full K | 2004 | 1570 | 78.34 | 0.05312 | 0.04907 | 0.01029 |
| 4B | XYZ | 2004 | 1541 | 76.90 | 0.05555 | 0.05110 | 0.01099 |
| 4B | Ray + depth | 2004 | 1550 | 77.35 | 0.05333 | 0.04905 | 0.00979 |
| 9B | Parent | 2004 | 235 | 11.73 | 0.25093 | 0.22858 | 0.06786 |
| 9B | Full K | 2004 | 1536 | 76.65 | 0.05149 | 0.04590 | 0.00847 |
| 9B | XYZ | 2004 | 1631 | 81.39 | 0.04841 | 0.04386 | 0.00958 |
| 9B | Ray + depth | 2004 | 1563 | 77.99 | 0.04848 | 0.04530 | 0.00801 |

The 4B XYZ checkpoint illustrates how the population of correctable errors changes. Adding K repairs 26 answers and costs 27. With a budget of 100, signed gain selects two repairs and seven losses. Risk selects four repairs and two losses. The same rankings favor different assignments as the checkpoint changes.

### Training traces

Each run uses 521 optimizer updates on 200,064 examples. Four examples per rank and the accumulation counts below yield a global batch of 384. Loss and gradient norm come from the last update. Memory is the peak allocation on rank zero.

| Model | Arm | GPUs | Accum. | Tokens | Supervised | Loss | Grad. norm | GiB | GPU h |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4B | Full K | 8 | 12 | 127,066,558 | 4,765,198 | 0.4333 | 1.842 | 13.77 | 21.04 |
| 4B | XYZ | 2 | 48 | 126,083,526 | 4,765,198 | 0.4395 | 1.752 | 37.51 | 17.23 |
| 4B | Ray + depth | 2 | 48 | 127,300,732 | 5,037,404 | 0.4846 | 1.955 | 37.51 | 17.23 |
| 9B | Full K | 4 | 24 | 127,066,558 | 4,765,198 | 0.4210 | 1.617 | 49.66 | 28.13 |
| 9B | XYZ | 4 | 24 | 126,083,526 | 4,765,198 | 0.4291 | 1.454 | 49.66 | 28.23 |
| 9B | Ray + depth | 4 | 24 | 127,300,732 | 5,037,404 | 0.4682 | 1.487 | 49.66 | 28.19 |

### Four benchmark snapshots

Each row covers 2,638 CV-Bench questions, 642 BLINK questions on five spatial tasks, 400 ERQA questions and 1,500 MMStar questions. We count a complete single-letter response as correct when it matches the key. The last column averages the four percentages with equal weight.

| Model | Arm | CV-Bench | BLINK | ERQA | MMStar | Mean |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4B | Parent | 0.00 | 0.00 | 29.00 | 42.47 | 17.87 |
| 4B | Full K | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| 4B | XYZ | 5.12 | 19.63 | 19.50 | 15.73 | 14.99 |
| 4B | Ray + depth | 19.71 | 33.96 | 9.25 | 33.27 | 24.05 |
| 9B | Parent | 6.29 | 15.42 | 45.00 | 69.80 | 34.13 |
| 9B | Full K | 0.19 | 3.43 | 26.75 | 0.00 | 7.59 |
| 9B | XYZ | 0.72 | 1.56 | 23.00 | 0.00 | 6.32 |
| 9B | Ray + depth | 0.08 | 0.00 | 29.50 | 0.00 | 7.39 |

### What changes when the answer has a wrapper?

A second pass over the same saved responses also accepts a single option in parentheses or after the prefix **Answer** followed by a colon. It accepts the combination of these two wrappers. Matching ignores case and surrounding whitespace. Extra prose, multiple choices and truncated strings still fail. The rule was specified after examining the 9B response formats and fixed before scoring the 4B external panel. This is a post hoc sensitivity check. The primary evaluation above retains its single-letter rule.

| Model | Arm | CV-Bench | BLINK | ERQA | MMStar | Mean |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 4B | Parent | 15.20 | 14.49 | 29.00 | 42.87 | 25.39 |
| 4B | Full K | 42.99 | 64.64 | 41.50 | 64.53 | 53.42 |
| 4B | XYZ | 17.63 | 42.83 | 31.00 | 62.00 | 38.37 |
| 4B | Ray + depth | 21.23 | 41.28 | 9.25 | 63.27 | 33.76 |
| 9B | Parent | 54.36 | 66.51 | 45.00 | 70.00 | 58.97 |
| 9B | Full K | 84.53 | 65.73 | 43.75 | 69.07 | 65.77 |
| 9B | XYZ | 85.44 | 65.26 | 41.00 | 69.00 | 65.18 |
| 9B | Ray + depth | 86.01 | 66.67 | 43.25 | 69.53 | 66.37 |

The two mean columns weight the four datasets equally. Invalid counts cover all 5,180 responses. Every invalid answer stays in the denominator. Only the wrapper rule changes.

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

The per-task records include the number of newly readable answers, how many matched the key, and how many remain invalid. See the [format check](reproduction.md#option-letter-formats).

The 4B Full K checkpoint produced no bare letters. The secondary rule reads 3,953 answers with an Answer prefix, of which 2,683 match the key. The remaining 1,227 responses count as errors under both rules. The four dataset accuracies average to 53.42% with the secondary rule. This mean weights each dataset equally, while the count of 2,683 weights each question equally.

On MMStar, all 1,500 answers from the 9B ray and depth model have an output wrapper. The secondary rule reads 1,043 correct options from those same strings. The difference measures sensitivity to the output contract. The two scores use identical model predictions.

[Download the aggregate counts, all four budgets and paired intervals](data/comparison.json).
