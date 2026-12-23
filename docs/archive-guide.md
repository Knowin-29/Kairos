# Earlier engineering guide

[Placement study](../README.md) · [Archived comparisons](archive.html)

## Signed gains and the value of one more request

For case $i$, let $Z_i=Y_i(1)-Y_i(0)$ be the change in success when a second decision replaces the first. A rescue contributes $+1$, a lost success contributes $-1$, and an unchanged outcome contributes zero. At decision time the model predicts $v_i=\mathbb E[Z_i\mid\mathcal F]$ from information already available.

$$
V_\diamond(v,k)=\max_{\substack{u\in\{0,1\}^n \\ \mathbf 1^\top u\diamond k}}\langle u,v\rangle
=\min_{\lambda\in\Lambda_\diamond}\left(k\lambda+\sum_{i=1}^{n}[v_i-\lambda]_+\right).
$$

An exact quota permits any threshold $\lambda\in\mathbb R$. A cap restricts it to $\lambda\geq 0$ and leaves slots empty once every remaining gain is nonpositive. [The solver](../kairos/allocation.py) returns a threshold, selection weights and the two objective values. Substituting the realized differences for the predictions gives the best achievable gain at each count.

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
- **Inspect the measurements.** `python -m kairos.report` reads the [published aggregate data](../docs/data/summary.json). Supply `--runs runs --check` to compare your five replay outputs against the same file.
- **Explore locally.** From the project root, run `python -m http.server 8000 --directory docs` and open `archive.html` on port 8000. Drag the request slider to see when even perfect ranking runs out of safe choices.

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

The third request would disrupt a success. The cap selects the first two. [`audit`](../kairos/allocation.py) also returns the best possible gain at each volume, separating the cost of compulsory requests from the cost of choosing the wrong cases. A tie at the cutoff splits credit uniformly.

## Experiments

| Study | Run from the repository root | Inspect |
|:--|:--|:--|
| Deadline-dependent control | `python -m kairos room` and `python -m kairos bowl` | `metrics.json`, `calibration.json`, `paired.npz` |
| Request volume and selection | `python -m kairos transfer` and `python -m kairos caps` | `by_budget` and `summary` in the respective metrics files |
| Coordinates at shared depth | `python -m kairos geometry` | `metrics.json`, `intervals.json` |
| Factored gain | `bash scripts/run_geometry_factor_001.sh` then `bash scripts/run_geometry_features_001.sh` | `allocation/metrics.json` and `allocation/features.json` |
| Matched training formats | [Prepare an isolated data tree and launch both stages](../docs/reproduction.md#matched-training-formats) | `changes.json`, `matched.json` |
| Question-only screening | `python -m kairos audit` | `groups` in `metrics.json` |
| Shared deadline quota | `bash scripts/run_window_pool_001.sh` after transfer | `windows.json`, `window-intervals.json` |
| Transfer to new camera prompts | `python -m kairos s4 --model LABEL` and `python -m kairos.vlm.routing` | `models.json`, `assignment.json`, `routing.json` |
| Fine-tuning by target | `bash scripts/run_sft_4b_xyz.sh` and `bash scripts/run_eval_4b_xyz.sh` | `complete.json`, `weights.json`, `metrics.json` |
| External transfer | `bash scripts/run_external_4b_public.sh` and `bash scripts/run_external_9b_public.sh` | `metrics.json` for each of four checkpoints per size |

The [reproduction guide](../docs/reproduction.md) specifies the external data, splits, and parent checkpoints for the full experiments. The 9B protocol starts from a spatially adapted parent. For the 4B and 9B experiment matrix, preview the first eight launches with `KAIROS_DRY_RUN=1 bash todo_exp.sh train` and inspect `logs/`. The [experiment board](../todo_exp.sh) lists both phases.

The repository includes the control and localization code, training and evaluation scripts, tests, selected simulation frames and aggregate results. Store full replay logs, annotations, model weights and run outputs in the separate input and output directories described in the guide.
