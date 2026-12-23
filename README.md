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

## Which releases benefit from further control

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

**What the timing contributes.** A retrospective check fixes the last motion to a lift. The selected delays give 383 settlements, compared with an exact mean of 376.25 after reassigning those same delays within each task. Both versions make 4,981 calls. The [exact calculation](kairos/handoff/exact.py) preserves every task's count of feasible delays.

## Recompute the paired results

```bash
python -m pip install -r requirements.txt
python -m kairos.handoff.verify
python -m unittest discover -s tests
```

The verifier rebuilds total calls, gains, losses and task intervals for 44 rules at both frequencies from [the public task aggregates](docs/data/placements.json). The [reproduction guide](docs/placement.md) covers local arrays, the model heads and the frozen calibration settings. Individual trajectories and weights remain separate from this repository.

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
