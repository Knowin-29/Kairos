# Kairos · Joint Identifiability and Process-Aligned Verification for Scaling 3D Embodied Intelligence (ICML 2027 v2.0)

[**Live ICML 2027 Progress Dashboard ↗**](https://knowin-29.github.io/Kairos/) · [**English View**](https://knowin-29.github.io/Kairos/?lang=en) · [**8-Page Draft PDF (v2.0)**](docs/assets/v2/Kairos_ICML2027_v2_Preview.pdf) · [**Earlier Placement Study**](https://knowin-29.github.io/Kairos/placement.html) · [**Archive**](https://knowin-29.github.io/Kairos/archive.html)

> **Status (Revision v2.0):** Gemini v2.0 proposal, 8-page ICML draft (3 theorems with proofs, 3 vector figures, 51 verified citations, SOTA-extended experiment tables), and Codex execution queue are complete and synced. Phase 0 necessity gate and Phase 1–2 GPU experiments are queued for Codex execution and verification.

| Stage | Module / Scope | Status |
|---|---|---|
| **Draft & Theory** | `Kairos-Forge` + `Kairos-Verify/Route` + `Kairos-Learn` + `Kairos-Bench` (8p ICML) | Completed (Gemini v2.0) |
| **Phase 0 (Gate)** | Deterministic Blender scripts & light GBDT necessity boundary (1,600 stratified items) | Queued (Codex) |
| **Phase 1 (P0)** | Tables 1–3: `Kairos-Verify-4B/9B` (PA-GRPO + 5% Route), Multi-Layer Stereo, 105K `(r, log d)` + `L_JMC`, 12 Spatial Benchmarks | Queued (Codex) |
| **Phase 2 (P0/P1)** | Pipeline/paradigm contrasts, 7-row ablations, 1×→8× scaling, SpaVLA SimplerEnv-Spatial & LIBERO transfer (Table 4) | Queued (Codex) |

---

<details>
<summary><strong>Historical Release Notes: Earlier Robotic Placement Study (archived at <code>placement.html</code>)</strong></summary>

# Kairos · Timing the last motion in robotic placement

[**Interactive replay ↗**](https://knowin-29.github.io/Kairos/) · [中文演示](https://knowin-29.github.io/Kairos/?lang=zh) · [Results](docs/results.md) · [Reproduction](docs/placement.md) · [Task counts](docs/data/placements.json)

A robot can put a bowl on a plate while its fingers still touch the rim. Kairos separates two choices at release. **The robot can request another block of actions, or finish the placement with a short withdrawal.** We compare these decisions from the same simulated states and let every trajectory run to step 260.

<table><tr>
<td width="50%"><img alt="Bowl and gripper in contact after opening in place" width="100%" src="docs/assets/placement/open-bowl.png"></td>
<td width="50%"><img alt="The raised fingers leave the bowl on the plate" width="100%" src="docs/assets/placement/lift-bowl.png"></td>
</tr><tr>
<td align="center">Open in place · fingers touching</td>
<td align="center">Open and lift · fingers clear</td>
</tr></table>

Both simulated trajectories make **eight policy calls** before the handoff at step 100. The bowl satisfies the native task goal in both final frames. Only the lifted hand clears the bowl.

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

**Timing at equal cost.** A retrospective check fixes the last motion to a lift. The selected delays give 383 settlements, compared with an exact mean of 376.25 after reassigning those same delays within each task. Both versions make 4,981 calls. The [exact calculation](kairos/handoff/exact.py) preserves every task's count of feasible delays.

## Recompute the paired results

```bash
python -m pip install -r requirements.txt
python -m kairos.handoff.verify
python -m unittest discover -s tests
```

The verifier rebuilds total calls, gains, losses and task intervals for 44 original rules and 30 common-lift comparisons at each frequency from [the public task aggregates](docs/data/placements.json). The [reproduction guide](docs/placement.md) covers local arrays, the model heads and the frozen calibration settings. Individual trajectories and weights remain separate from this repository.

| Implementation | Purpose |
|---|---|
| [Control](kairos/handoff/control.py) | Release trigger, action suffixes and physical checks |
| [Decisions](kairos/handoff/decisions.py) | Paired losses and the value of waiting |
| [Comparators](kairos/handoff/compare.py) | Fixed rules, fitted heads and ablations |
| [Analysis](kairos/handoff/metrics.py) | Matched outcomes and task-stratified intervals |
| [Experiments](todo_exp.sh) | Runnable analysis wrappers |

## Earlier studies

The original Room comparison used three deadlines per start. Acting immediately gave 635 successes out of 816 readings. Sharing 405 replans gave 636. Replanning 270 times at the middle deadline also gave 636. This comparison motivates the direct references above.

[Earlier control experiments](https://knowin-29.github.io/Kairos/archive.html#control) · [Independent 3D localization](https://knowin-29.github.io/Kairos/archive.html#localization) · [4B answer-format study](https://knowin-29.github.io/Kairos/archive.html#format-study) · [Earlier engineering guide](docs/archive-guide.md)

## Related work

The [LIBERO benchmark](https://arxiv.org/abs/2306.03310) supplies the environments. We evaluate a frozen [π₀.₅ policy](https://arxiv.org/abs/2504.16054). The retention head adapts the 30-step target from [Yang et al.](https://arxiv.org/pdf/2612.19947) to the same release opportunities as the other controllers. The custom physical score and observation grid define the comparisons here.

</details>
