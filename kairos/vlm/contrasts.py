"""Paired macro differences across a 2 by 2 question panel, clustered by image.

Connected components of the question-image graph are sampled as units. A
component can cross benchmarks. One resampling vector applies to all response
rules and cells, keeping both within-question contrasts paired.
"""

import numpy as np

CONTRASTS = {
    "training_current": [-1, 1, 0, 0],
    "training_original": [0, 0, -1, 1],
    "prompt_control": [1, 0, -1, 0],
    "prompt_format": [0, 1, 0, -1],
    "interaction": [-1, 1, 1, -1],
}
CELLS = ("control-current", "format-current", "control-original", "format-original")
FIELDS = ("strict", "valid", "wrapped", "choice")


def components(roster):
    parents = list(range(len(roster)))
    first = {}

    def find(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, item in enumerate(roster):
        if not item["images"]:
            raise ValueError("Missing image key")
        for image in item["images"]:
            parents[find(i)] = find(first.setdefault(image, i))
    return np.unique([find(i) for i in range(len(roster))], return_inverse=True)[1]


def compare(roster, flags, draws=5000, seed=20261222):
    """flags[cell][question ID] is a binary tuple in FIELDS order."""
    ids = [row["id"] for row in roster]
    if len(set(ids)) != len(ids) or not ids:
        raise ValueError("Expected unique questions")
    if any(set(flags[k]) != set(ids) for k in CELLS):
        raise ValueError("All cells must cover the same questions")
    y = np.asarray([[flags[k][i] for k in CELLS] for i in ids], dtype=float)
    if y.shape != (len(ids), 4, 4) or not np.isin(y, [0, 1]).all():
        raise ValueError("Expected binary outcomes")
    comps = components(roster)
    n = int(comps.max()) + 1
    tasks, groups = np.unique([r["task"] for r in roster], return_inverse=True)
    coeffs = np.asarray(list(CONTRASTS.values()))
    changes = np.einsum("ij,kjl->kil", coeffs, y)
    rng = np.random.default_rng(seed)
    # Sparse component sums, then aggregate all tasks in the original proportions
    # within task and average tasks uniformly.
    by_task = []
    for t in range(len(tasks)):
        subset = groups == t
        a, inverse = np.unique(comps[subset], return_inverse=True)
        z = np.zeros((len(a), changes.shape[1] * changes.shape[2] + 1))
        z[:, 0] = np.bincount(inverse)
        np.add.at(z[:, 1:], inverse, changes[subset].reshape(subset.sum(), -1))
        by_task.append((a, z))
    point = 100 * np.mean([changes[groups == j].mean(0) for j in range(len(tasks))], 0)
    results = []
    for start in range(0, draws, 64):
        batch = min(64, draws - start)
        picks = rng.integers(n, size=(batch, n)) + n * np.arange(batch)[:, None]
        weights = np.bincount(picks.ravel(), minlength=n * batch).reshape(batch, n)
        stats = []
        for a, z in by_task:
            totals = weights[:, a] @ z
            if np.any(totals[:, 0] < 1):
                raise ValueError("Empty benchmark in a bootstrap sample")
            stats.append(totals[:, 1:] / totals[:, :1])
        results.append(100 * np.mean(stats, 0))
    samples = np.concatenate(results).reshape(draws, *point.shape)
    intervals = np.quantile(samples, [0.025, 0.975], axis=0)
    summary = {}
    for i, name in enumerate(CONTRASTS):
        summary[name] = {}
        for j, field in enumerate(FIELDS):
            d = changes[:, i, j]
            rec = dict(pp=float(point[i, j]), ci95=intervals[:, i, j].tolist())
            if name != "interaction":
                rec.update(gained=int((d > 0).sum()), lost=int((d < 0).sum()))
            summary[name][field] = rec
    return dict(
        n=len(ids),
        components=n,
        draws=draws,
        seed=seed,
        tasks=list(map(str, tasks)),
        contrasts=summary,
    )
