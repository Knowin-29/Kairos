# Replaying release decisions

The placement study compares the timing of the final model call with the timing of the final arm command. The two schedules execute five or ten actions from the same frozen policy. All comparisons run through simulator step 260.

## Recompute the published aggregates

Run these commands in a Python 3.12 environment from the repository root.

```bash
python -m pip install -r requirements.txt
python -m kairos.handoff.verify
python -m unittest discover -s tests
```

[Task aggregates](data/placements.json) contain 27 ordered tasks and 16 held-out starts per task. Each row gives the number of strict successes, the sum of policy calls, the number of original successes lost, and the number of original failures rescued. The first 17 rows are Room and the last ten are Bowl. The verifier rebuilds both frequencies and checks every row against its corresponding uninterrupted controller. It also checks all same-cost comparisons within the final action block.

The paired 95% intervals resample whole tasks, preserving the 17 and 10 task counts. For the combined interval the verifier draws two independent multinomial task counts per replicate, with 10,000 replicates and seed 45239. The unit is a percentage point. Each start contributes once to each comparison. Separate branches from the same start share a denominator.

## Actions and outcomes

[control.py](../kairos/handoff/control.py) implements the causal release trigger, three arm cutoffs, temporal blending and the physical scoring function. A closed stretch of five commands must precede a block with a negative gripper command. Only blocks ending before the final step are eligible. The robot can interrupt arm motion immediately before the first opening command, just after it, or after completing the block. The remainder sends zero arm increments and opens the gripper. All three arms have already paid for the same block.

[Zhao et al.](https://arxiv.org/abs/2304.13705) introduced temporal ensembling. Our five-step adaptation averages the overlapping predictions of the previous and current ten-step forecasts, oldest first, with weights proportional to 1 and exp(−0.01). It preserves all seven continuous command dimensions. The policy stays frozen.

The input to `settle` has shape `[240, 10]`. The columns are simulator step (21 through 260), native goal, opening command, target support contact, target finger contact, three target position coordinates, cumulative maximum displacement of protected objects and cumulative maximum lift. Distances are in meters. Each reading requires the native goal, opening, support and no finger contact throughout the last five steps, a target position diameter of at most 2 mm, displacement at most 10 mm and lift at most 30 mm. The three readings fall at steps 180, 220 and 260. The last is primary. This is a custom placement metric.

## Fit and evaluate from prepared trajectories

The public snapshot carries task aggregates and the analysis code. Refitting the heads requires local rollouts with the following arrays, including the model activations. Individual rollouts, checkpoint weights and environment assets remain separate. The score commands take no cluster credentials.

```bash
python -m pip install -r requirements-placement.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python -m kairos.handoff.compare freeze data/placement selection.json
python -m kairos.handoff.common freeze data/placement selection.json results
python -m kairos.handoff.compare score data/placement selection.json results
python -m kairos.handoff.common score data/placement selection.json results
python -m kairos.handoff.metrics data/placement selection.json results
python -m kairos.handoff.timing data/within results/summary.json selection.json results/timing.json
```

The first command for `compare` seals the sources, all fitting inputs, calibration inputs and selected settings. The scorer checks those digests. Choose a fresh output location for the lock. Each of 27 task numbers `00` through `26` has `fit-NN.npz`, `cal-NN.npz` and `test-NN.npz`. The split indices are 17–24, 41–48 and 65–80. Sort each group by initialization, then by the executed block size 5 or 10. Both schedules share the same first forecast. Seed the sampling noise at tick t with the first eight hexadecimal digits of SHA-256 on `kairos9/run1/{task}/{initialization}/{t}` interpreted as an unsigned integer. Task order follows the sorted LIBERO-90 filenames matching `LIVING_ROOM_SCENE*_pick_up_the_*_and_put_it_in_the_*.bddl`, followed by the sorted LIBERO-Spatial bowl filenames. The language input is the filename stem with underscores replaced by spaces. For Bowl this yields “pick up the black bowl” and the task-specific location, consistently across all arms.

| Array | Shape after batch axis | Definition |
|---|---|---|
| `id` | 3 | task, initialization, actions per query |
| `clock` and `mask` | 5 | release block end plus 0, 1, 2, 4 or 8 blocks. 260 marks missing slots |
| `feat` | 5 × 91 | observed motion and gripper descriptors through that boundary |
| `phi` and `query` | 5 × 4104 | cached and next-query features. Mean valid token, last valid token and eight state coordinates |
| `full` | 3 × 2 | uninterrupted strict and native outcomes at each clock |
| `fixed` | 3 × 3 × 2 | same outcomes for last-gripper holds starting after steps 140, 180 and 220 |
| `y` | 5 × 3 × 3 × 2 | opportunity, motion (open, lift, last gripper), clock, endpoint |
| `instant` and `hold` | 5 | native goal at the decision and 30 steps after holding. A negative hold label indicates insufficient time |

[features.py](../kairos/handoff/features.py) specifies the observed descriptors. The feature vector excludes object states, contact predicates, target identities and evaluation labels. The calibrated regression heads train on the first six fitting indices and select by error on the next two before refitting on all eight. The 30-step retention comparison adapts the target of [Yang et al.](https://arxiv.org/pdf/2612.19947) to these opportunities and the common endpoint. A prediction from a fresh query costs an additional pass on a stopped episode. The heads have access to the previous prediction at no additional query cost when labeled as cached.

The optional within-block input has files `tNN.npz` with 80 rows per task. The 64 standard rows carry block sizes 5 and 10 for every start. Add one ensemble row with size code 0 after each test start. Each row stores `id`, `stamp` (initial image fingerprint), `y[4,3,2]` for cut, one, end and full in that order, `cost` at the release block, `total` calls to finish, `eligible`, `tail` (number of affected arm commands including the opening action) and `why[4,7]`. The seven terminal flags cover goal, opening, support, finger clearance, stability, protected displacement and lift.

## Replaying the same timing with a common lift

[Common motion](../kairos/handoff/common.py) reconstructs 18 original stopping schedules and 12 new calibration choices per cadence. The common settings lock covers the original calibration inputs and the source files. A name ending in `_replay` changes the motion after the decision and preserves the original query charges. Full control is an identity check. Methods without that suffix obtain their own thresholds on the 216 calibration starts. The input arrays remain the same. Compare `results/common-5.json` and `results/common-10.json` to `common_lift.h5.by_task` and `common_lift.h10.by_task` in the published data.

[Matched controls](../kairos/handoff/matched.py) include a gripper aperture threshold, a rule that also checks the last vertical increment, a single delay across tasks and a separate delay for each known task. The latter solves a finite assignment problem on calibration starts, minimizing calls subject to four losses in total. The tree, nearest-state, and retention baselines receive the same lift. Heads that predict terminal outcomes train on lifted branches. The 30-step retention target stays fixed.

## Within-block controls

In `within_block`, each of `h5`, `h10` and `te` has a `by_task` array. The four columns of `settled`, `goal` and `without_clearance` correspond to cutting before opening, allowing one opening command, completing the block and full control. The first three columns cost `calls` each. The fourth costs `full_calls`. The count `unchanged_goal` requires identical native labels per start across all three cuts. The paired fields `end_rescues`, `end_losses` and `contact_only` compare block end to one opening step. The source data use the same test starts for all three schedules. Adding an ensemble does not expand the denominator.

## Reading the controls

- `full` queries every block. `simple` selects among 19 fixed rules on calibration data. `open0` always stops at the first eligible block and opens in place.
- `paired` fits the expected loss of a placement and the value of waiting until a later available decision. The empirical target is at most two lost placements per 100 starts relative to full control. Rescues are counted separately.
- `only_now` drops the projected value of waiting. `single_gate` offers one intervention. `only_open`, `only_rise` and `only_hold` restrict the final motion.
- `failure` charges every failure. `net` estimates the signed change. `no_vision` retains the motion descriptors. `no_state` retains the frozen representation, which still includes proprioception.
- `hold30`, `instant`, `terminal` and `harm_head` read a fresh observation. `fixed_sequence_5pct` is a separate sensitivity at a 5% target. `forest` fits 256 randomized trees. `nearest` compares hidden representations to successful held states.

The earlier deadline allocation, independent 3D localization and answer-format studies are documented in the [archive](archive.html). Their starts do not enter the placement counts.
