# Kairos · Paired results

[Explore the placement study](https://knowin-29.github.io/Kairos/) · [Recompute](placement.md) · [Task counts](data/placements.json)

## Same queries, different endings

A frozen π₀.₅ policy predicts ten commands per call. We evaluate two execution frequencies on the same 432 test starts across 27 LIBERO placements. Success requires five steps of stable placement, support and finger clearance, with bounds on motion of protected objects.

| Execution frequency | Total calls for either ending | Open in place | Open and lift | Paired difference |
|---|---:|---:|---:|---:|
| Five steps per query | 9,715 | 344 / 432 | **381 / 432** | +8.56 pp [3.47, 14.58] |
| Ten steps per query | 4,888 | 355 / 432 | **375 / 432** | +4.63 pp [2.08, 7.41] |

At five steps per query, **29 of the 37 additional placements** failed only the finger-clearance check before lifting. The native goal counts were 412 in both arms. The gain concerns independent support after release. Intervals resample tasks within the two suites.

## A common withdrawal changes the ranking

The original stopping rules sent different commands after their last prediction. We replayed each recorded decision with a short lift. The robot made exactly the same calls as before, including every extra call for a fresh observation.

| Actions per call | Stopping rule | Total queries | Original settled | Same timing with lift | Rescued / lost with lift |
|---:|---|---:|---:|---:|---:|
| 5 | Randomized trees | 10,161 | 373 | **389** | 26 / 2 |
| 5 | 30-step retention | 10,975 | 378 | 381 | 18 / 2 |
| 5 | One opportunity | 9,880 | 384 | 384 | 26 / 7 |
| 5 | Sequential handoff | 20,736 | 365 | 365 | 0 / 0 |
| 10 | Randomized trees | 5,129 | 363 | 383 | 21 / 6 |
| 10 | 30-step retention | 5,571 | 360 | **385** | 21 / 4 |
| 10 | One opportunity | 5,145 | 382 | 383 | 21 / 6 |
| 10 | Sequential handoff | 4,981 | 382 | 383 | 22 / 7 |

At ten actions per call, sequential handoff led the retention head by 22 placements with their original motions. With a common lift, it settled two fewer objects and made 590 fewer queries. The retention head gained 25 placements from changing the last motion alone. The sequential rule gained one. Rescues and losses compare against uninterrupted control at the same cadence.

Recalibration answers a separate question. We fitted the terminal heads to lifted outcomes and selected thresholds again. At five actions per call the trees then settled 382 objects in 9,755 calls. At ten actions per call a simple aperture and descent threshold settled 380 in 5,022 calls. These additional comparisons were designed after inspecting the first 432 test starts. The replay includes all 18 recorded schedules and 12 recalibrated controls per cadence.

## Motion inside an issued prediction

Three cutoffs start with exactly the same prediction. The arm can stop before the first opening command, execute that command once, or finish the block. Subsequent commands hold the gripper open with zero arm increments. Each row covers 432 starts and charges the same number of queries for all three cutoffs.

| Schedule | Queries per condition | Before opening | One step | Block end | Block end minus one step, pp |
|---|---:|---:|---:|---:|---:|
| Five actions | 9,715 | 335 | 330 | **344** | +3.24 [0.23, 6.48] |
| Ten actions | 4,888 | 338 | 336 | **355** | +4.40 [0.69, 9.03] |
| Temporal ensemble | 9,408 | 323 | 320 | **333** | +3.01 [0.69, 5.79] |

**Bowl at ten actions per call.** All three cuts reached the native goal on exactly the same 149 of 160 starts. Executing the first opening command gave 97 stable placements. Completing the block gave 118. Each made 1,752 calls. Among the 22 rescues, 20 failed only the finger-clearance check. One placement was lost. Without that check, the counts were 128 and 130. Room went from 239 to 237 of 272.

The [temporal ensemble](https://arxiv.org/abs/2304.13705) averages overlapping commands from the frozen policy. Uninterrupted ensembling reached 370 stable placements versus 365 for ordinary five-step control, with 20,736 queries each. It rescued 27 and lost 22. The paired difference was +1.16 percentage points [−3.24, 5.56]. [Per-task counts](https://github.com/Knowin-29/Kairos/blob/main/docs/data/placements.json) cover every cutoff and both suites.

## The value of delaying withdrawal

The controller estimates the probability of losing a placement that further policy calls could save. It compares immediate handoff with the value of waiting until a later opportunity. All decisions rely on observed motion and cached policy features. Simulator contacts enter the scoring code.

At ten steps per query, the sequential rule deferred 16 of 432 exits. All 16 would fail with an immediate lift. Eight succeeded after further control.

| Controller at ten steps per query | Total calls | Settled | Rescued | Lost |
|---|---:|---:|---:|---:|
| Uninterrupted | 10,368 | 368 | 0 | 0 |
| 30-step retention head | 5,571 | 360 | 17 | 25 |
| Lift at first release | 4,888 | 375 | 21 | 14 |
| Lift after four extra blocks | 6,610 | 382 | 20 | 6 |
| One decision, then exit or continue to the end | 5,145 | 382 | 21 | 7 |
| Sequential handoff | **4,981** | **382** | 22 | 8 |

The sequential rule made **51.96% fewer calls** than uninterrupted control. The paired change was +3.24 percentage points [−0.23, 7.41]. Bowl moved from 116 to 134 of 160. Room moved from 252 to 248 of 272. At five steps per query the calibrated sequential rule continued to the end, while the single-decision rule reached 384 of 432 in 9,880 calls.

**Timing at equal cost.** A retrospective check fixes the last motion to a lift. The selected delays give 383 settlements, compared with an exact mean of 376.25 after reassigning those same delays within each task. Both versions make 4,981 calls. The [exact calculation](../kairos/handoff/exact.py) preserves every task's count of feasible delays.

## Earlier deadline study and independent benchmarks

Immediate execution in Room produced 635 successes in 816 readings. Pooling 405 replans rescued eight placements and lost seven. Replanning at the middle deadline alone yielded 636 successes, with seven rescues and six losses from 270 calls. Only 11 of the original 181 failures could be repaired by the fresh plan. Earlier comparisons with equal allocation measure allocation efficiency. The localization and format panels below are separate experiments.

## Robot control

### Early stopping at a fixed ranking

Each simulated start has three branches. The robot can act immediately, wait eight steps and execute the original plan, or wait the same eight steps and replan with the new view. We score each branch at three deadlines. A successful placement must satisfy the five-step stability, release and motion checks in the [event decoder](../kairos/events.py).

The volume comparison compares immediate execution with replanning. A quota fills the allowed slots. A cap follows the same ranking and selects only positive predicted gains. Both rules round down within each evaluation fold and deadline. We count successes over all start–deadline pairs, including those without a release trigger.

| Suite | Allowance | Calls, quota → cap | Successes, quota → cap | Added | Change in pp [95% CI] |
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

Paired 95% intervals come from 2,000 task resamples stratified by layout on Room and task parity on Bowl. Each draw groups the three deadlines together and the fitted assignments fixed. Percentage points (pp) refer to the full number of scored pairs in each suite. The four rows per suite reuse the same starts.

### The effect of a fresh observation after an eight-step hold

| Suite | Deadline | Immediate | Wait and reuse | Wait and replan | Replan vs. reuse |
|:--|:--|--:|--:|--:|--:|
| Room | +20 | 173 | 8 | 5 | −3 |
| Room | +40 | 224 | 221 | 225 | +4 |
| Room | Final | 238 | 238 | 239 | +1 |
| Bowl | +20 | 396 | 332 | 357 | +25 |
| Bowl | +40 | 379 | 391 | 390 | −1 |
| Bowl | Final | 345 | 343 | 350 | +7 |

The short Bowl deadline shows why both comparisons matter. After the same wait, a fresh plan yields 25 more successes than executing the original plan. Acting immediately yields 39 more than waiting for the fresh plan. Each count measures settlement at the specified deadline. A placement can move again after settling. All windows end by tick 260.

### Request volume and ranking quality

At the shortest Room deadline, 270 starts reach a release trigger. Replanning rescues one placement, leaves 100 unchanged and disrupts 169. A perfect ranking can spend 101 calls before it must disturb a success. A quota of 135 therefore forces at least 34 disruptions, even with hindsight. Open the [interactive bound](https://knowin-29.github.io/Kairos/archive.html#bound) to vary the number of required calls.

For `n` cases, `r` rescues, `h` harms and allowance `k`, the best net gain under a cap is `min(k, r)`. An exact quota subtracts `max(0, k − (n − h))`. The [assignment audit](../kairos/allocation.py) applies this identity to the selected volume and the allowed volume separately.

### Three-action comparison

A separate controller comparison gives the policy access to all three branches. The calibrated policy selects the same actions as the deadline rule across all five seeds. The gain below is relative to the entropy policy with the same inputs. Rates average the three deadlines equally.

| Suite | Calibrated | Deadline rule | Matched entropy | Paired gain in pp [95% CI] |
|:--|--:|--:|--:|--:|
| Room | 77.94% | 77.94% | 59.36% | +18.58 [14.61, 22.50] |
| Bowl | 78.19% | 78.19% | 76.625% | +1.57 [0.89, 2.25] |

### Sharing the same number of calls

At 50%, Room starts with 635 successes across 816 start–deadline pairs. Separate quotas produce 556, separate caps produce 634 in 135 fewer calls, and one shared quota produces 636 in the original 405 calls. Pooling moves 135 calls out of the earliest deadline, with 127 moving into the middle window and eight into the final one.

The four score columns give net successes relative to immediate execution. For signed ridge, **Bound** is the increase in the hindsight maximum and **Gap** is the decrease in assignment loss. Their sum is the measured count difference. Paired intervals hold fitted assignments fixed over 2,000 task resamples. The counterfactual comparison pools offline windows within each fold.

| Suite | Rate | Calls | Ridge separate | Ridge pooled | Factored separate | Factored pooled | Bound | Gap | Sum | Change (pp) |
| :-- | :-- | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| Room | 5% | 39 | -4 | 0 | -2 | 0 | 0 | +4 | +4 | +0.49 [-0.25, 1.47] |
| Room | 10% | 81 | -8 | 0 | -8 | 0 | 0 | +8 | +8 | +0.98 [0.00, 2.70] |
| Room | 20% | 162 | -20 | 0 | -26 | 0 | 0 | +20 | +20 | +2.45 [0.98, 4.29] |
| Room | 50% | 405 | -79 | +1 | -72 | +1 | +34 | +46 | +80 | +9.80 [5.64, 13.97] |
| Bowl | 5% | 69 | -4 | -2 | +1 | -7 | +7 | -5 | +2 | +0.14 [-0.07, 0.28] |
| Bowl | 10% | 141 | -5 | -7 | -7 | -8 | +1 | -3 | -2 | -0.14 [-0.35, 0.07] |
| Bowl | 20% | 285 | -9 | -8 | -13 | -9 | 0 | +1 | +1 | +0.07 [-0.35, 0.42] |
| Bowl | 50% | 717 | -17 | -3 | -24 | -7 | 0 | +14 | +14 | +0.97 [0.28, 1.53] |

For the same scores, a larger feasible set raises or preserves the best attainable outcome. The assignment gap can move in either direction. At 10% on Bowl the maximum gains one settlement while the learned allocation loses two. At 50% both suites gain from pooling. The decomposition also clarifies why changing the estimator alone cannot recover forced losses.

### Price and fallback

Each entry subtracts the ablated policy from the full policy. Intervals pair starts and resample tasks. The full policy selects the deadline rule on every evaluated decision. This explains the exact tie in the last row.

| Removed from the controller | Room (pp) | Bowl (pp) |
| :-- | --: | --: |
| Price term | +0.000 [0.000, 0.000] | +0.222 [-0.167, 0.694] |
| Task-level fallback | +0.417 [-0.441, 1.250] | +0.458 [0.125, 0.972] |
| Price and fallback | +0.147 [-1.029, 1.250] | +0.792 [0.097, 1.500] |
| All learned overrides | +0.000 [0.000, 0.000] | +0.000 [0.000, 0.000] |

## Shared-depth localization

Two quadratic regressors share the same box and camera metadata. One predicts XYZ directly. The other predicts a ray and multiplies it by the same fitted depth. A case passes when the Euclidean center error is at most 10% of the reference depth. Direct prediction passes **6,260 of 35,000** cases. Reconstructing every ray passes **6,813**, with 786 rescues and 233 harms.

For a fixed number of switches, the signed score estimates the change in correctness. The risk score estimates whether the direct prediction fails. Each pair of rankings gets exactly the same switch count, rounded down per fold. The table gives rescues minus harms relative to direct prediction. Random selection reports its expected net gain.

| Rate | Switches | Signed gain | Failure risk | Random | Signed over risk |
|--:|--:|--:|--:|--:|--:|
| 5% | 1,748 | 123 − 26 = 97 | 70 − 17 = 53 | 27.6 | +44 |
| **10%** | **3,498** | **256 − 44 = 212** | **137 − 27 = 110** | **55.3** | **+102** |
| 20% | 6,997 | 428 − 80 = 348 | 227 − 38 = 189 | 110.6 | +159 |
| 50% | 17,499 | 673 − 161 = 512 | 475 − 85 = 390 | 276.5 | +122 |

At 10%, the signed score finds 119 additional rescues and introduces 17 additional harms. The result is **6,472 correct estimates vs. 6,370** at the same cost in switches, a difference of **0.29 pp [0.20, 0.38]**. The five fold differences are +20, −1, +23, +28 and +32. The interval comes from 5,000 bootstrap draws of 17,247 components within folds, holding predictions and assignments fixed.

### Factoring a change in correctness

The original paired regressions show that **the target matters**. The comparisons below separate that effect from the predictors and the estimator. At 3,498 switches, direct gain regression increases from 212 to 304 net correct centers when the first prediction and shape cues enter the model. Estimating change frequency and direction separately adds another 35. The combined difference of 229 relative to the original risk model spans changes in inputs, target and estimator.

All quota columns give net gains over the same direct XYZ prediction. The last four columns describe the 10% quota. The difference is the variant minus the full score in correct centers. The paired intervals give the corresponding accuracy difference across all 35,000 examples, resampling connected components 5,000 times within folds. Each removal starts with the full score.

| Estimator | 5% | 10% | 20% | 50% | Fixed | Lost | Difference | 95% interval (pp) |
| :-- | --: | --: | --: | --: | --: | --: | --: | --: |
| Factored gain | 224 | 339 | 462 | 574 | 406 | 67 | 0 | Reference |
| Change rate alone | 162 | 274 | 429 | 552 | 383 | 109 | -65 | [-0.260, -0.109] |
| Direction alone | 120 | 188 | 283 | 452 | 201 | 13 | -151 | [-0.534, -0.326] |
| Corrections alone | 198 | 315 | 445 | 556 | 407 | 92 | -24 | [-0.128, -0.009] |
| Factored, metadata only | 106 | 203 | 303 | 488 | 280 | 77 | -136 | [-0.475, -0.300] |
| Direct gain regression, same inputs | 190 | 304 | 473 | 561 | 352 | 48 | -35 | [-0.180, -0.026] |
| Failure risk, same inputs | 25 | 41 | 72 | 243 | 54 | 13 | -298 | [-0.973, -0.727] |
| Direct gain regression, metadata | 97 | 212 | 348 | 512 | 256 | 44 | -127 | [-0.460, -0.265] |
| Failure risk, metadata | 53 | 110 | 189 | 390 | 137 | 27 | -229 | [-0.774, -0.534] |
| Two unconditional events | 208 | 329 | 452 | 571 | 400 | 71 | -10 | [-0.066, 0.009] |
| Omit explicit depth | 123 | 208 | 326 | 495 | 270 | 62 | -131 | [-0.457, -0.292] |
| Omit absolute ray | 168 | 305 | 421 | 550 | 358 | 53 | -34 | [-0.163, -0.031] |
| Omit projection discrepancy | 173 | 285 | 410 | 535 | 359 | 74 | -54 | [-0.211, -0.097] |
| Omit log aspect ratio | 231 | 337 | 475 | 568 | 404 | 67 | -2 | [-0.046, 0.034] |
| Omit all first-estimate features | 115 | 198 | 320 | 488 | 261 | 63 | -141 | [-0.488, -0.317] |

Removing the explicit depth input leaves the first estimate's ray and projection discrepancy intact. Removing all first-estimate cues retains the aspect ratio. A second control estimates the unconditional probabilities of a rescue and a harm with two logistic regressions. Its gap of ten correct centers has an interval spanning zero.

**Changing the calibration split.** For each test fold, the offset chooses the next calibration fold modulo five. All rows fix the count at 3,498 switches. Each row revisits the same 35,000 targets. Offset one is the primary comparison. The projection and individual feature removals are follow-up analyses.

| Calibration offset | Factored | Two events | Single regression | Metadata regression | Metadata risk |
| :-- | --: | --: | --: | --: | --: |
| 1 | 339 | 329 | 304 | 212 | 110 |
| 2 | 359 | 343 | 331 | 238 | 95 |
| 3 | 354 | 339 | 351 | 215 | 86 |
| 4 | 335 | 333 | 296 | 196 | 96 |

**Transfer.** With 100 switches on 1,002 new scenes, the five frozen fits average their coordinates, rays and scores separately. When intrinsics are visible, direct regression passes 190, switching by factored gain reaches 208, and the same-input ridge ranker reaches 207. With intrinsics hidden, the corresponding counts are 152, 165 and 164. The gain over ridge is 0.10 pp [−0.30, 0.50] under either condition. These estimates come from metadata. The camera study below measures an image model's response to the camera matrix itself.

[Explore the switches](https://knowin-29.github.io/Kairos/archive.html#localization) · [Full aggregate tables](data/comparison.json) · [Compute the comparisons](reproduction.md#factored-gain)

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

The report checks assignment counts, matched outcome order, equality of predicted depths, paired differences and the published aggregate fields. For a new dataset, omit `--check` and save the output in the run directory. The [4B and 9B training protocol](reproduction.md#vision-language-experiments) has separate inputs, checkpoints and metrics.

## Camera intrinsics

The [camera study](https://knowin-29.github.io/Kairos/archive.html#camera-study) pairs two answers from each of 1,002 held-out scenes. It adds camera intrinsics K to the second prompt and holds the image, target box and checkpoint fixed. The 4B parent is a public checkpoint. The 9B parent has prior spatial fine-tuning. Each row compares prompts within one checkpoint.

| Parent | Without K | With K | Rescues | Harms | General exact match |
|:--|--:|--:|--:|--:|--:|
| 4B | 0 / 1,002 | 0 / 1,002 | 0 | 0 | 493 / 642 |
| Spatial 9B | 77 / 1,002 | 158 / 1,002 | 88 | 7 | 625 / 642 |

**What changed in the spatial 9B answers?** Seventy scenes pass twice and 837 miss twice. The remaining 95 cases explain the difference of 81 correct estimates. The gain is **8.08 percentage points** with a paired 95% interval of [6.29, 9.98] from 5,000 resamples of entire scene pairs. All 2,004 location answers have valid coordinates.

### Transfer from 96 scenes

Two score functions learned in a separate 96-scene experiment select which of the 1,002 scenes should receive K. Their inputs are the first prediction and the target box. The table gives the change in correct estimates from the original 77 on the spatial 9B parent. Each row allocates the same number of requests for both rankings.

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

Each model is evaluated twice on the same 1,002 scenes. Location passes require valid coordinates with positive depth and a center error at most 10% of reference depth. General exact match covers 642 questions. Invalid counts combine both location prompts. Changes compare the two prompts for a single checkpoint. Paired 95% intervals in percentage points come from 5,000 scene resamples.

Full K supplies camera intrinsics on all 35,000 center examples. XYZ supplies them on half, and Ray + depth receives those same inputs while changing the target. The 4B exposure comparison also changes the grouping of examples within microbatches. The two representation arms share a grouping.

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

Net changes in correct answers at 100 requests follow fixed rankings from a separate 96-scene study. The cap skips nonpositive gains. Averaging over ties can yield fractional changes. The final column compares signed gain with risk under an exact quota.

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

The three errors are medians over valid prompts. Center error is Euclidean distance divided by true depth. Depth error is absolute depth error divided by true depth. Ray error is the Euclidean distance between predicted and reference pairs of normalized camera coordinates. The pass rate always covers 2,004 prompts.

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

The 4B XYZ checkpoint illustrates how the population of correctable errors changes. Adding K repairs 26 answers and costs 27. With a limit of 100 requests, signed gain selects two repairs and seven losses. Risk selects four repairs and two losses. The same rankings favor different assignments as the checkpoint changes.

### Training traces

Each run contains 521 optimizer updates on 200,064 examples. Four examples per rank and the accumulation counts below yield a global batch of 384. Loss and gradient norm come from the last update. Memory is the peak allocation on rank zero.

| Model | Arm | GPUs | Accum. | Tokens | Supervised | Loss | Grad. norm | GiB | GPU h |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4B | Full K | 8 | 12 | 127,066,558 | 4,765,198 | 0.4333 | 1.842 | 13.77 | 21.04 |
| 4B | XYZ | 2 | 48 | 126,083,526 | 4,765,198 | 0.4395 | 1.752 | 37.51 | 17.23 |
| 4B | Ray + depth | 2 | 48 | 127,300,732 | 5,037,404 | 0.4846 | 1.955 | 37.51 | 17.23 |
| 9B | Full K | 4 | 24 | 127,066,558 | 4,765,198 | 0.4210 | 1.617 | 49.66 | 28.13 |
| 9B | XYZ | 4 | 24 | 126,083,526 | 4,765,198 | 0.4291 | 1.454 | 49.66 | 28.23 |
| 9B | Ray + depth | 4 | 24 | 127,300,732 | 5,037,404 | 0.4682 | 1.487 | 49.66 | 28.19 |

## Matched 4B training

The 4B Full K training pair shares the initial model, 200,064 examples, ordering, trainable weights, learning rates and 521 updates. The new training run changes both the instruction and the response for 1,486 explicit option lists. It supplies the question, one enumerated option per line, an instruction naming the available letters and a single uppercase target. Two open questions with one-character answers retain their original form. Of the changed rows, 552 have two choices, 120 have three, 179 have four and 635 have five.

The number of supervised tokens drops by 2,972 from 4,765,198 to 4,762,226. Overall token count increases by 15,170 to 127,081,728. The final step losses are 0.433317 and 0.428448 on the respective targets. Each model trains on one eight-GPU node, with microbatch four, twelve accumulation steps and global batch 384.

### Two training formats and two test layouts

Both test layouts allow 32 generated tokens. Strict accepts one listed letter after trimming and case normalization. Format additionally accepts a parenthesized letter or the fixed Answer prefix. Option takes the top listed score in a separate pass. All three include invalid answers in the denominator. Percentages average four benchmarks equally. Hit counts pool all 5,180 prompts.

| Training | Prompt | Valid | Strict hits | Format hits | Option hits | Strict % | Format % | Option % | Strict %, filtered |
| :-- | :-- | --: | --: | --: | --: | --: | --: | --: | --: |
| Prefix | Original | 0 | 0 | 2,685 | 3,740 | 0.00 | 53.51 | 64.09 | 0.00 |
| Letter | Original | 4,778 | 3,382 | 3,382 | 3,763 | 59.90 | 59.90 | 64.08 | 59.42 |
| Prefix | Aligned | 130 | 92 | 3,728 | 3,765 | 2.74 | 63.13 | 64.39 | 2.72 |
| Letter | Aligned | 5,180 | 3,805 | 3,805 | 3,802 | 64.13 | 64.13 | 64.40 | 63.67 |

**Aligned test layout.** The control pass produces 130 bare letters, 5,012 prefixed letters and 38 other responses. Every output from the letter checkpoint contains exactly one listed uppercase letter and a stop token. In the earlier pass on the control weights the strict rule counted 93 correct responses (2.84%). The new control pass counts 92 (2.74%). Two became correct and three became incorrect.

| Benchmark | Items | Prefix hits | Letter hits | Prefix strict % | Letter strict % | Prefix option % | Letter option % |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| CV-Bench | 2,638 | 24 | 2234 | 0.91 | 84.69 | 82.83 | 84.46 |
| BLINK | 642 | 62 | 422 | 9.66 | 65.73 | 67.13 | 65.42 |
| ERQA | 400 | 0 | 161 | 0.00 | 40.25 | 42.25 | 42.00 |
| MMStar | 1,500 | 6 | 988 | 0.40 | 65.87 | 65.33 | 65.73 |

**What changed.** Training with the aligned instruction and letter target adds 3,721 strict successes and removes eight. The forced option pass gains 222 and loses 185. The strict result measures a change in response convention. The option interval spans zero. Splitting tied top scores uniformly gives 64.05% and 64.36% for the two checkpoints on the aligned prompt.

| Change | Strict (pp) | Format (pp) | Option (pp) |
| :-- | --: | --: | --: |
| Training, aligned prompt | +61.392 [59.601, 63.185] | +1.008 [-0.357, 2.377] | +0.017 [-1.273, 1.315] |
| Training, original prompt | +59.901 [58.117, 61.685] | +6.391 [4.959, 7.814] | -0.013 [-1.342, 1.271] |
| Prompt, letter training | +4.232 [3.212, 5.268] | +4.232 [3.212, 5.268] | +0.322 [-0.627, 1.324] |
| Prompt, prefix training | +2.742 [2.150, 3.344] | +9.615 [8.625, 10.637] | +0.293 [-0.559, 1.170] |
| Interaction | +1.491 [0.350, 2.649] | -5.383 [-6.695, -4.031] | +0.030 [-1.099, 1.201] |

Intervals come from 5,000 paired bootstrap draws over 4,998 connected components of questions sharing images. The filtered panel has 4,998 questions in 4,827 components and a strict training difference of +60.95 pp [59.08, 62.79]. Interaction subtracts the training difference on original prompts from the training difference on aligned prompts. All estimates condition on one training pair.

### Localization after changing the answer convention

| Condition | N | Prefix | Letter | Gains | Losses | Change (pp) |
| :-- | --: | --: | --: | --: | --: | --: |
| With K | 1002 | 814 | 837 | 70 | 47 | +2.295 [0.197, 4.391] |
| Without K | 1002 | 763 | 689 | 108 | 182 | -7.385 [-10.679, -3.992] |
| Combined | 2004 | 1577 | 1526 | 178 | 229 | -2.545 [-4.641, -0.449] |
| General | 642 | 616 | 613 | 13 | 16 | -0.467 [-2.181, 1.090] |

All 2,004 center outputs per checkpoint are numeric. Supplying intrinsics gives 51 additional passes for the control and 148 for the letter checkpoint. For the frozen 100-request selector trained on 96 separate scenes, signed and risk ranking gain 21 and eight passes on the control. On the letter checkpoint they gain ten and 28. The new checkpoint improves single-letter compliance while changing the ranking of the camera interventions.

## Three spatial runs

The first two passes share 1,172 verdicts on 1,184 responses. Of the other 12, five become correct and seven become incorrect. Both answers in every changed case are numeric and satisfy the output schema. A second implementation reproduces all 3,552 decisions across three runs. Each third-run response below matches the first string exactly. Size reports the largest relative axis error. Camera pose also requires the center to be within 20 mm, and motion requires the correct movement state. Limits supply the units.

| Case | Checkpoint | Measure | Limit | First | Second | Third | Top gap |
| :-- | :-- | :-- | --: | --: | --: | --: | --: |
| S01 | 4B Ray + depth | Depth | 25% | 19.580 | 32.621 | Pass | 0.000 |
| S02 | 9B Parent | Size X | 25% | 26.582 | 24.747 | Fail | 0.000 |
| S03 | 9B Parent | Size Z | 25% | 23.046 | 1296.741 | Pass | 0.000 |
| S04 | 9B Parent | Size Y | 25% | 23.628 | 26.250 | Pass | 0.125 |
| S05 | 9B Parent | Rotation | 2° | 0.000 | 2.003 | Pass | 0.125 |
| S06 | 9B Full K | Distance | 10mm | 0.628 | 16.918 | Pass | 0.000 |
| S07 | 9B XYZ | Depth | 25% | 26.105 | 24.404 | Fail | 0.000 |
| S08 | 9B XYZ | Depth | 25% | 22.273 | 27.433 | Pass | 0.125 |
| S09 | 9B Ray + depth | Size Z | 25% | 25.141 | 22.277 | Fail | 0.000 |
| S10 | 9B Ray + depth | Size X/Y | 25% | 25.456 | 23.994 | Fail | 0.000 |
| S11 | 9B Ray + depth | Size X/Y | 25% | 23.994 | 25.456 | Pass | 0.000 |
| S12 | 9B Ray + depth | Size X/Y | 25% | 25.456 | 23.994 | Fail | 0.000 |

**Token sensitivity.** Top gap is the difference between the two highest logits in the third pass at the first token where the older strings differ. Nine rows show a tied maximum. In six, both historical token choices are among the top ties. The earlier passes have no step logits for attributing a change to a specific numerical kernel. S10 through S12 concern three conditions for one object. A one-millimeter difference in each of two axes changes those verdicts. S03 instead contains a large third-axis error.

**All cases.** Runs one and three share 846 strings and 1,180 decisions. The four other changes are one size loss, two depth gains and one pose gain. Runs two and three share 420 strings and 1,168 decisions, with ten gains and six losses. The table adds the letter-trained checkpoint in its own row.

| Checkpoint | Size | Focal | Depth | Pose | Sim. motion | Real motion | Passes |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| 4B · Parent | 5 / 48 | 1 / 12 | 33 / 48 | 0 / 24 | 2 / 12 | 0 / 4 | 41 |
| 4B · Full K | 12 / 48 | 0 / 12 | 0 / 48 | 1 / 24 | 4 / 12 | 1 / 4 | 18 |
| 4B · XYZ | 12 / 48 | 0 / 12 | 1 / 48 | 0 / 24 | 3 / 12 | 0 / 4 | 16 |
| 4B · Ray + depth | 12 / 48 | 3 / 12 | 26 / 48 | 1 / 24 | 4 / 12 | 0 / 4 | 46 |
| 4B · Full K, letter | 3 / 48 | 0 / 12 | 3 / 48 | 0 / 24 | 4 / 12 | 0 / 4 | 10 |
| 9B · Parent | 5 / 48 | 0 / 12 | 5 / 48 | 4 / 24 | 5 / 12 | 2 / 4 | 21 |
| 9B · Full K | 12 / 48 | 3 / 12 | 8 / 48 | 0 / 24 | 4 / 12 | 1 / 4 | 28 |
| 9B · XYZ | 10 / 48 | 4 / 12 | 8 / 48 | 0 / 24 | 4 / 12 | 0 / 4 | 26 |
| 9B · Ray + depth | 7 / 48 | 2 / 12 | 24 / 48 | 0 / 24 | 3 / 12 | 1 / 4 | 37 |

On these 148 prompts the letter checkpoint passes 10 vs. 18 for the repeated Full K control. The changes comprise three extra depth passes, nine fewer size passes, one fewer pose pass and one fewer real motion pass. This separate task measures physical quantities in structured outputs.

## External evaluation

The following tables retain the earlier eight-checkpoint evaluation. The matched retraining comparison above has its own control pass.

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

The original responses break down into 3,879 letters after `Answer:`, 74 parenthesized letters after that prefix and 1,227 other strings. Of the 3,953 letters, six fall outside the question’s alphabet. The remaining 3,947 contain 2,683 correct answers, for an original format mean of 53.42%. In the repeat, one of the 5,010 prefixed letters is out of range. A further 39 strings fail the fixed format. The prompt and the decoding length changed between runs. The two runs describe the same weights. A training-data check found that all 1,486 IconQA prompts ending in `Answer with the letter.` have a prefixed target. All fine-tuned checkpoints share these examples, so the pattern alone cannot explain the difference between checkpoints.

[Interactive comparison](https://knowin-29.github.io/Kairos/?panel=4b-control#external) · [Scoring protocol](reproduction.md#paired-external-evaluation) · [Integer counts](data/comparison.json)

### Accuracy by task

Each row reports strict, format and option accuracy. Percentages include every question. The parent and three fine-tuned checkpoints share the same images, questions and option order.

#### CV-Bench · 2,638 questions

| Model | Arm | Strict (%) | Format (%) | Option (%) | Invalid strict | Invalid format | Truncated | Option ties |
| :-- | :-- | --: | --: | --: | --: | --: | --: | --: |
| 4B | Parent | 86.50 | 86.50 | 86.16 | 0 | 0 | 0 | 22 |
| 4B | Full K | 0.83 | 82.52 | 82.90 | 2604 | 18 | 0 | 30 |
| 4B | XYZ | 68.16 | 71.53 | 84.72 | 469 | 374 | 0 | 24 |
| 4B | Ray + depth | 50.83 | 50.83 | 84.38 | 1007 | 1007 | 0 | 21 |
| 9B | Parent | 85.75 | 85.75 | 88.59 | 74 | 74 | 0 | 30 |
| 9B | Full K | 83.51 | 83.55 | 86.43 | 78 | 77 | 0 | 21 |
| 9B | XYZ | 79.91 | 80.67 | 85.41 | 155 | 134 | 0 | 21 |
| 9B | Ray + depth | 78.92 | 79.15 | 86.13 | 196 | 190 | 0 | 28 |

#### BLINK · 642 questions

| Model | Arm | Strict (%) | Format (%) | Option (%) | Invalid strict | Invalid format | Truncated | Option ties |
| :-- | :-- | --: | --: | --: | --: | --: | --: | --: |
| 4B | Parent | 69.78 | 69.78 | 70.09 | 0 | 0 | 0 | 16 |
| 4B | Full K | 10.12 | 66.36 | 66.67 | 554 | 1 | 0 | 22 |
| 4B | XYZ | 62.62 | 62.93 | 66.04 | 17 | 15 | 0 | 7 |
| 4B | Ray + depth | 60.75 | 60.75 | 63.40 | 25 | 25 | 0 | 10 |
| 9B | Parent | 67.91 | 67.91 | 67.91 | 0 | 0 | 0 | 13 |
| 9B | Full K | 68.38 | 68.38 | 67.45 | 0 | 0 | 0 | 14 |
| 9B | XYZ | 63.08 | 64.64 | 66.04 | 12 | 0 | 0 | 20 |
| 9B | Ray + depth | 66.04 | 66.04 | 66.36 | 0 | 0 | 0 | 10 |

#### ERQA · 400 questions

| Model | Arm | Strict (%) | Format (%) | Option (%) | Invalid strict | Invalid format | Truncated | Option ties |
| :-- | :-- | --: | --: | --: | --: | --: | --: | --: |
| 4B | Parent | 46.75 | 46.75 | 46.25 | 0 | 0 | 0 | 16 |
| 4B | Full K | 0.00 | 38.50 | 42.00 | 400 | 14 | 0 | 22 |
| 4B | XYZ | 25.75 | 36.00 | 42.00 | 145 | 48 | 0 | 21 |
| 4B | Ray + depth | 21.00 | 21.00 | 41.50 | 169 | 169 | 0 | 16 |
| 9B | Parent | 47.25 | 47.25 | 45.00 | 14 | 14 | 0 | 35 |
| 9B | Full K | 42.75 | 44.00 | 45.50 | 20 | 10 | 0 | 19 |
| 9B | XYZ | 30.75 | 34.25 | 46.00 | 102 | 74 | 0 | 19 |
| 9B | Ray + depth | 37.50 | 39.25 | 45.25 | 65 | 46 | 0 | 14 |

#### MMStar · 1,500 questions

| Model | Arm | Strict (%) | Format (%) | Option (%) | Invalid strict | Invalid format | Truncated | Option ties |
| :-- | :-- | --: | --: | --: | --: | --: | --: | --: |
| 4B | Parent | 64.00 | 64.00 | 63.87 | 0 | 0 | 0 | 43 |
| 4B | Full K | 0.40 | 64.80 | 65.60 | 1491 | 7 | 0 | 39 |
| 4B | XYZ | 32.87 | 64.80 | 65.07 | 703 | 1 | 0 | 36 |
| 4B | Ray + depth | 64.13 | 64.60 | 66.53 | 15 | 2 | 0 | 36 |
| 9B | Parent | 70.80 | 70.80 | 70.87 | 0 | 0 | 0 | 48 |
| 9B | Full K | 51.73 | 69.27 | 70.07 | 397 | 0 | 0 | 31 |
| 9B | XYZ | 36.60 | 69.07 | 70.73 | 664 | 0 | 0 | 29 |
| 9B | Ray + depth | 44.87 | 69.80 | 70.93 | 518 | 0 | 0 | 29 |

### Paired differences on all questions

The two readouts sometimes favor different choices. Each row counts cases where exactly one of the two methods matches the key. The difference equals the change in the pooled correct count. Ties among the largest logits go to the first listed letter. The strict change columns compare the two prompt versions on matched questions.

| Model | Arm | Strict gained | Strict lost | Format only | Option only | Net option change |
| :-- | :-- | --: | --: | --: | --: | --: |
| 4B | Parent | 3187 | 63 | 165 | 154 | -11 |
| 4B | Full K | 93 | 0 | 17 | 55 | 38 |
| 4B | XYZ | 2258 | 37 | 58 | 454 | 396 |
| 4B | Ray + depth | 1556 | 53 | 53 | 1066 | 1013 |
| 9B | Parent | 2520 | 63 | 63 | 130 | 67 |
| 9B | Full K | 3464 | 9 | 103 | 191 | 88 |
| 9B | XYZ | 3079 | 15 | 87 | 293 | 206 |
| 9B | Ray + depth | 3226 | 17 | 77 | 304 | 227 |

### Sensitivity to source formatting

The runner reduces six repeated ERQA instructions and 344 MMStar hints to one answer instruction per prompt. Three of those hints requested numbers. All displayed choices stay in their original order. Each question has two to six labels.

A second analysis excludes two ERQA and 176 MMStar rows with blank or literal `nan` options, plus six MMStar rows with multiple numbered image references. Two rows meet both criteria. Filtering by prompt text leaves 2,638 CV-Bench, 642 BLINK, 398 ERQA and 1,320 MMStar questions. We rescore these 4,998 items from the same predictions.

| Model | Arm | Strict (%) | Format (%) | Option (%) | Invalid strict | Invalid format |
| :-- | :-- | --: | --: | --: | --: | --: |
| 4B | Parent | 66.03 | 66.03 | 65.90 | 0 | 0 |
| 4B | Full K | 2.82 | 62.51 | 63.79 | 4869 | 40 |
| 4B | XYZ | 46.80 | 58.49 | 64.07 | 1268 | 436 |
| 4B | Ray + depth | 48.78 | 48.89 | 63.44 | 1211 | 1200 |
| 9B | Parent | 67.48 | 67.48 | 67.68 | 87 | 87 |
| 9B | Full K | 61.28 | 65.87 | 66.88 | 448 | 87 |
| 9B | XYZ | 52.28 | 61.71 | 66.53 | 849 | 206 |
| 9B | Ray + depth | 56.63 | 63.19 | 66.68 | 713 | 234 |

### Tied scores

Across 41,440 comparisons, 762 have more than one top option. The primary rule selects the first listed maximum. The uniform column gives expected accuracy when a tie of size m earns 1/m credit if the key is among the tied options. Each benchmark contributes one quarter of both means.

| Model | Arm | Ties | First (%) | Uniform (%) |
| :-- | :-- | --: | --: | --: |
| 4B | Parent | 97 | 66.59 | 66.49 |
| 4B | Full K | 113 | 64.29 | 64.06 |
| 4B | XYZ | 88 | 64.46 | 64.55 |
| 4B | Ray + depth | 83 | 63.95 | 63.83 |
| 9B | Parent | 126 | 68.09 | 68.28 |
| 9B | Full K | 85 | 67.36 | 67.48 |
| 9B | XYZ | 89 | 67.05 | 67.22 |
| 9B | Ray + depth | 81 | 67.17 | 67.40 |

### Physical measurements

Each model also answers the same 148 spatial prompts. The six columns count correct JSON answers out of all requests for that task. Size requires all axes within 25%, focal length within 10% and depth within 25%. For camera pose, the rotation error must be at most 2° and the center error at most 20 mm. Motion requires correct classification at a 2 mm movement threshold and a distance error at most 10 mm. Simulated and real movement are separate. These columns describe physical measurements and stay outside the four-benchmark average. Against the first run on identical spatial prompts, 1,172 of 1,184 pass decisions agree. Five answers newly pass and seven fall below the criterion. The table gives the repeat run throughout.

| Model | Arm | Size | Focal | Depth | Pose | Sim. motion | Real motion |
| :-- | :-- | --: | --: | --: | --: | --: | --: |
| 4B | Parent | 6 / 48 | 1 / 12 | 33 / 48 | 0 / 24 | 2 / 12 | 0 / 4 |
| 4B | Full K | 12 / 48 | 0 / 12 | 0 / 48 | 1 / 24 | 4 / 12 | 1 / 4 |
| 4B | XYZ | 12 / 48 | 0 / 12 | 1 / 48 | 0 / 24 | 3 / 12 | 0 / 4 |
| 4B | Ray + depth | 12 / 48 | 3 / 12 | 23 / 48 | 0 / 24 | 4 / 12 | 0 / 4 |
| 9B | Parent | 4 / 48 | 0 / 12 | 5 / 48 | 3 / 24 | 5 / 12 | 2 / 4 |
| 9B | Full K | 12 / 48 | 3 / 12 | 8 / 48 | 0 / 24 | 4 / 12 | 0 / 4 |
| 9B | XYZ | 10 / 48 | 4 / 12 | 8 / 48 | 0 / 24 | 4 / 12 | 0 / 4 |
| 9B | Ray + depth | 9 / 48 | 2 / 12 | 24 / 48 | 0 / 24 | 3 / 12 | 1 / 4 |

## Original prompts and responses

The tables below describe the first generation run. Its parser accepted any letter A through H as readable. The new parser also checks membership in the displayed list. This changes the invalid count for out-of-range letters. They are incorrect under either rule.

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

### Original responses with fixed prefix and parentheses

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

On MMStar, all 1,500 answers from the 9B ray and depth model have an output wrapper. The secondary rule reads 1,043 correct options from those same strings. The difference measures sensitivity to the output contract. Both scores come from identical model predictions.

[Download the aggregate counts, all four quotas and paired intervals](data/comparison.json).
