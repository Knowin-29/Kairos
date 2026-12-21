# Kairos

Kairos estimates when a second observation will change a decision for the better. For a paired example, the target is the success of the alternative action minus the success of the immediate action. A rescue contributes +1, a regression contributes −1, and an unchanged outcome contributes 0.

The repository contains deadline-aware policies, fixed-quota and upper-budget comparisons, a shared-depth coordinate probe, and paired vision-language training and evaluation. The replay logs, images, annotations, pretrained weights and experiment outputs are separate inputs.

## Quick start

Run from the repository root with Python 3.11 or 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m kairos demo
python -m unittest discover -s tests -v
```

The demo uses only NumPy. It generates paired outcomes, fits a policy on eight tasks and evaluates it on four held-out tasks. Check `runs/demo/metrics.json` for `synthetic: true`, 160 starts, 141 active starts and a quota of 28. These counts describe the generated fixture.

## Experiments

| Question | Entry point | Inspect |
|---|---|---|
| When should a controller wait? | `python -m kairos room` or `bowl` | `metrics.json`, `calibration.json`, `paired.npz` |
| What changes when a budget is optional? | `python -m kairos transfer` and `caps` | `by_budget` and `summary` in the two metrics files |
| How does coordinate representation affect accuracy at identical depth? | `python -m kairos geometry` | `metrics.json`, `intervals.json` |
| Can a question alone predict failure? | `python -m kairos audit` | `groups` in `metrics.json` |
| Does a selector transfer to held-out camera prompts? | `python -m kairos s4 --model LABEL` and `python -m kairos.vlm.routing` | `models.json`, `assignment.json`, `routing.json` |
| Does the representation effect persist after fine-tuning? | `bash scripts/run_sft_4b_xyz.sh` and `bash scripts/run_eval_4b_xyz.sh` | `complete.json`, `weights.json`, `metrics.json` |

[Reproduction guide](docs/reproduction.md) covers input schemas, the 4B and 9B experiment matrix, checkpoint recovery, prediction integrity and paired confidence intervals. [Experiment board](todo_exp.sh) lists the individual launch commands. Use `KAIROS_DRY_RUN=1 bash todo_exp.sh train` to inspect the first batch in `logs/` without starting workers.

Full numerical replication requires the same data splits and parent checkpoints. The 9B study uses a spatially adapted parent. A stock 9B checkpoint defines a different baseline.
