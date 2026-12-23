"""Frozen prefix readouts over matched event clocks and common rollout-level risk accounting."""

import numpy as np
from scipy.linalg import eigh

from .decisions import SEED, scale


def view(d, kind, motion=2):
    mask = d["mask"].copy()
    if kind == "retain":
        mask &= d["hold"] >= 0
        y = d["hold"]
    elif kind == "now":
        y = d["instant"]
    elif kind == "terminal":
        y = d["y"][:, :, motion, 2, 0]
    elif kind == "learned_loss":
        y = 1.0 - d["full"][:, None, 2, 0] * (1.0 - d["y"][:, :, motion, 2, 0])
    else:
        raise ValueError(kind)
    return mask, y


def nn(train, y, other):
    import torch

    torch.set_num_threads(1)
    torch.manual_seed(SEED)
    # Standardized frozen features, binary targets on a unit scale, 256-wide ReLU.
    x = torch.as_tensor(train, dtype=torch.float32)
    t = torch.tensor(y, dtype=torch.float32)
    model = torch.nn.Sequential(
        torch.nn.Linear(x.shape[1], 256), torch.nn.ReLU(), torch.nn.Linear(256, 1)
    )
    opt = torch.optim.AdamW(model.parameters(), lr=0.0002, weight_decay=0.01)
    for j in range(14):
        for k in torch.randperm(len(x)).split(128):
            loss = (model(x[k])[:, 0] - t[k]).square().mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
    with torch.no_grad():
        return (
            model(torch.as_tensor(other, dtype=torch.float32))[:, 0]
            .cpu()
            .numpy()
            .astype(float)
        )


def ridge(x, y, z, grid):
    x = x.astype("d")
    z = z.astype("d")
    lam, Q = eigh(x @ x.T, check_finite=False)
    # Dual ridge, centered labels. Only the training fold defines the intercept.
    return ((z @ x.T) @ Q) @ (
        (Q.T @ (y - y.mean()))[:, None]
        / (np.maximum(lam, 0)[:, None] + np.asarray(grid))
    ) + y.mean()


def head(fit, q, kind, field="query", network=True, motion=2):
    mask, truth = view(fit, kind, motion)
    parts = fit["id"][:, 1]
    left = mask & (parts[:, None] <= 22)
    right = mask & ~left
    training = fit[field]
    if not left.any() or not right.any():
        raise ValueError("Missing training or validation examples")
    a, b = scale(training[left], training[right])
    grid = [1, 10, 100, 1000, 10000]
    val = ridge(a, truth[left].astype(float), b, grid)
    if network:
        val = np.column_stack([val, nn(a, truth[left], b)])
    mse = np.mean((val - truth[right, None]) ** 2, axis=0)
    i = int(np.argmin(mse))
    avail = q["mask"]
    score = np.full(avail.shape, -1.0e5)
    a, b = scale(training[mask], q[field][avail])
    y = truth[mask].astype(float)
    if i == len(grid):
        p = nn(a, y, b)
        name = "MLP-256"
    else:
        p = ridge(a, y, b, [grid[i]])[:, 0]
        name = "Ridge-" + str(grid[i])
    score[avail] = p
    return score, dict(
        model=name,
        mse=mse.tolist(),
        fit_count=int(mask.sum()),
        validation_count=int(right.sum()),
    )


def cosine(fit, q):
    mask, y = view(fit, "retain")
    a = fit["query"][mask & (y == 1), :4096].astype("d")
    b = q["query"][q["mask"], :4096].astype("d")

    def unit(x):
        x -= x.mean(1, keepdims=True)
        return x / np.maximum(1.0e-12, np.linalg.norm(x, axis=1, keepdims=True))

    score = np.zeros_like(q["mask"], float)
    score[q["mask"]] = (unit(b) @ unit(a).T).max(1)
    return score


def physical_risk(fit, q, motion=0):
    from sklearn.ensemble import ExtraTreesRegressor

    valid = fit["mask"]
    y = 1.0 - fit["full"][:, None, 2, 0] * (1.0 - fit["y"][:, :, motion, 2, 0])
    model = ExtraTreesRegressor(
        n_estimators=256,
        min_samples_leaf=4,
        max_features=0.6,
        random_state=SEED,
        n_jobs=1,
    )
    model.fit(fit["feat"][valid], y[valid].astype(float))
    score = np.zeros_like(q["mask"], float)
    if q["mask"].any():
        score[q["mask"]] = model.predict(q["feat"][q["mask"]])
    return score
