"""Signed utility estimation and cross-fitted deadline calibration."""

import numpy as np

from .events import context, settled, surface

SEEDS = [17, 29, 43, 71, 101]


def load_all_data(events_dir):
    training = []
    for name in ("plate", "paired", "cap"):
        with np.load(events_dir / f"{name}.npz", allow_pickle=False) as f:
            training.append(f["events"])
    with np.load(events_dir / "stages.npz", allow_pickle=False) as z:
        feat, span, e = z["features"], z["spans"], z["events"]
    x_tr, x_te = feat[:, :48], feat[:, 48:]
    y_tr = settled(np.concatenate(training, axis=1), x_tr, span[:, :48])
    y_te = settled(e, x_te, span[:, 48:])

    with np.load(events_dir / "room.npz", allow_pickle=False) as f:
        moment = f["square"][f["train"] & f["gate"].all(1)].mean(0)
    with np.load(events_dir / "match.npz", allow_pickle=False) as f:
        m = {k: f[k] for k in f.files}
    s_room = settled(m["events"], m["features"], m["spans"])
    x_room = m["features"]
    g_tr = m["train_geometry"]
    g_room = m["geometry"]
    return dict(
        x_tr=x_tr,
        y_tr=y_tr,
        x_te=x_te,
        y_te=y_te,
        x_room=x_room,
        s_room=s_room,
        g_tr=g_tr,
        g_room=g_room,
        moment=moment,
    )


def build_features(x, g=None, moment=None):
    """Build pre-decision covariates (timing + compact visual/state + optional 3D surface geometry)."""
    visual = context(x)
    time = visual[..., 57:]
    if g is None:
        return visual, time
    return np.concatenate([time, surface(x, g, moment)], axis=-1), time


def fit_ridge_flip(X_tr, Y_tr, reg=48.0, rng=None, subsample_frac=1.0):
    """Regress the gain from either wait action relative to acting immediately."""
    n = len(X_tr)
    if rng is not None and subsample_frac < 1.0:
        idx = rng.choice(n, size=max(10, int(n * subsample_frac)), replace=True)
        X_use, Y_use = X_tr[idx], Y_tr[idx]
    else:
        X_use, Y_use = X_tr, Y_tr

    mu = X_use.mean(0)
    sd = np.maximum(X_use.std(0), 1e-6)
    Xs = np.clip((X_use - mu) / sd, -5.0, 5.0)
    X_aug = np.column_stack([np.ones(len(Xs)), Xs])
    # Targets: signed flip relative to A (action 0): [u(B)-u(A), u(C)-u(A)] in {-1, 0, +1}
    Z = np.column_stack([Y_use[:, 1] - Y_use[:, 0], Y_use[:, 2] - Y_use[:, 0]])
    P = np.eye(X_aug.shape[1]) * reg
    P[0, 0] = 0.0  # unpenalized intercept
    W = np.linalg.solve(X_aug.T @ X_aug + P, X_aug.T @ Z)
    return dict(mu=mu, sd=sd, W=W)


def predict_flip(model, X):
    """Returns estimated signed flip [0, Delta(B-A), Delta(C-A)] clipped to [-1, 1]."""
    Xs = np.clip((X - model["mu"]) / model["sd"], -5.0, 5.0)
    X_aug = np.column_stack([np.ones(len(Xs)), Xs])
    pred2 = np.clip(X_aug @ model["W"], -1.0, 1.0)
    return np.column_stack([np.zeros(len(X)), pred2])


def fit_base_action_probs(X_tr, Y_tr, seed=17):
    """Fit the entropy-regularized softmax baseline by expected utility maximization."""
    rng = np.random.default_rng(seed)
    mu = X_tr.mean(0)
    sd = np.maximum(X_tr.std(0), 1e-6)
    Xs = np.clip((X_tr - mu) / sd, -5.0, 5.0)
    d = Xs.shape[1]
    W1 = rng.standard_normal((d, 32)) / np.sqrt(d)
    b1 = np.zeros(32)
    W2 = rng.standard_normal((32, 3)) / np.sqrt(32)
    b2 = np.zeros(3)
    m1 = np.zeros_like(W1)
    v1 = np.zeros_like(W1)
    mb1 = np.zeros_like(b1)
    vb1 = np.zeros_like(b1)
    m2 = np.zeros_like(W2)
    v2 = np.zeros_like(W2)
    mb2 = np.zeros_like(b2)
    vb2 = np.zeros_like(b2)
    for step in range(1, 129):
        h = np.tanh(Xs @ W1 + b1)
        z = h @ W2 + b2
        z -= z.max(1, keepdims=True)
        logp = z - np.log(np.exp(z).sum(1, keepdims=True))
        p = np.exp(logp)
        q = Y_tr - 0.02 * logp
        dz = p * (q - (q * p).sum(1, keepdims=True)) / len(Xs)
        dh = (dz @ W2.T) * (1.0 - h * h)
        gW2 = h.T @ dz
        gb2 = dz.sum(0)
        gW1 = Xs.T @ dh
        gb1 = dh.sum(0)
        lr = 0.004
        for param, grad, mm, vv in [
            (W1, gW1, m1, v1),
            (b1, gb1, mb1, vb1),
            (W2, gW2, m2, v2),
            (b2, gb2, mb2, vb2),
        ]:
            mm[:] = 0.9 * mm + 0.1 * grad
            vv[:] = 0.999 * vv + 0.001 * (grad * grad)
            mhat = mm / (1.0 - 0.9**step)
            vhat = vv / (1.0 - 0.999**step)
            param += lr * mhat / (np.sqrt(vhat) + 1e-8)
    return dict(mu=mu, sd=sd, W1=W1, b1=b1, W2=W2, b2=b2)


def predict_base_probs(net, X):
    Xs = np.clip((X - net["mu"]) / net["sd"], -5.0, 5.0)
    z = np.tanh(Xs @ net["W1"] + net["b1"]) @ net["W2"] + net["b2"]
    z -= z.max(1, keepdims=True)
    p = np.exp(z)
    p /= p.sum(1, keepdims=True)
    return p


def calibrate_kairos_group(
    X_tr_tasks, Y_tr_tasks, live_tr_tasks, reg=48.0, seed=17, price=True
):
    """Fit one deadline using leave-one-task-out predictions on live training starts.

    X and Y are indexed by task, start and feature or action. The chosen
    threshold maximizes mean improvement minus one task-level standard error.
    """
    K, N, D = X_tr_tasks.shape
    rng = np.random.default_rng(seed)

    # 1. Fixed baseline action on training tasks
    Y_flat = Y_tr_tasks.reshape(-1, 3)
    a_fixed = int(Y_flat.sum(0).argmax())

    # 2. Leave-one-task-out out-of-fold signed-flip predictions on training tasks
    oof_pred = np.zeros((K, N, 3))
    for k in range(K):
        mask_tr = np.ones(K, dtype=bool)
        mask_tr[k] = False
        tr_live = live_tr_tasks[mask_tr]
        Xk = X_tr_tasks[mask_tr][tr_live]
        Yk = Y_tr_tasks[mask_tr][tr_live]
        m = fit_ridge_flip(Xk, Yk, reg=reg)
        if live_tr_tasks[k].any():
            oof_pred[k, live_tr_tasks[k]] = predict_flip(
                m, X_tr_tasks[k, live_tr_tasks[k]]
            )

    live_flat = live_tr_tasks.reshape(-1)
    Y_live = Y_tr_tasks.reshape(-1, 3)[live_flat]

    # A fixed wait action permits waiting everywhere. Otherwise use the observed
    # fraction of starts where at least one wait would rescue an immediate failure.
    rho_B = float((Y_live[:, 1:].max(1) > Y_live[:, 0]).mean()) if a_fixed == 0 else 1.0

    # Projected dual ascent on the training pool.
    lam = 0.0
    wait_margin = (
        oof_pred.reshape(-1, 3)[live_flat][:, 1:].max(1)
        - oof_pred.reshape(-1, 3)[live_flat][:, 0]
    )
    eta = 0.05
    for step in range(1, 500):
        esc = (wait_margin > lam).astype(float)
        grad = esc.mean() - rho_B
        lam = max(0.0, lam + (eta / np.sqrt(step)) * grad)

    if not price:
        lam = 0.0
    # Retain the fixed action when no threshold improves the calibration criterion.
    oof_scores = oof_pred.copy()
    oof_scores[..., 1:] -= lam
    oof_gain = oof_scores - oof_scores[..., a_fixed : a_fixed + 1]

    best_eps = float("inf")  # inf => pure safe fallback a_fixed
    best_lcb = 0.0  # LCB of gain over a_fixed is 0.0 at eps = inf
    best_oof_gain = 0.0

    cand_eps = np.unique(
        np.concatenate(
            [
                [0.0, 0.005, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.20, 1.0],
                np.quantile(
                    np.maximum(oof_gain.max(-1)[live_tr_tasks], 0),
                    np.linspace(0.5, 0.99, 20),
                ),
            ]
        )
    )
    for eps in cand_eps:
        # Pick action with max score if gain > eps else a_fixed
        a_best = oof_scores.argmax(-1)
        max_g = oof_gain.max(-1)
        chosen = np.where(live_tr_tasks & (max_g > eps), a_best, a_fixed)
        # Task-clustered OOF gain over a_fixed
        u_chosen = np.take_along_axis(Y_tr_tasks, chosen[..., None], axis=-1)[..., 0]
        u_fixed = Y_tr_tasks[..., a_fixed]
        task_diffs = (u_chosen - u_fixed).mean(1)  # (K,)
        mean_diff = float(task_diffs.mean())
        se_diff = float(task_diffs.std(ddof=1) / np.sqrt(K)) if K > 1 else 0.0
        # Conservative lower confidence bound (1.0 * SE safety guard, heuristic only)
        lcb = mean_diff - 1.0 * se_diff
        if lcb > best_lcb + 1e-12:
            best_lcb = lcb
            best_eps = float(eps)
            best_oof_gain = mean_diff

    # Fit final ensemble of 5 bagged models (controlled by seed) on all training tasks
    final_models = []
    X_all = X_tr_tasks[live_tr_tasks]
    Y_all = Y_tr_tasks[live_tr_tasks]
    # Include full-data model + 4 bootstrap-regularized models for low variance
    final_models.append(fit_ridge_flip(X_all, Y_all, reg=reg))
    for _ in range(4):
        final_models.append(
            fit_ridge_flip(X_all, Y_all, reg=reg, rng=rng, subsample_frac=0.9)
        )

    return dict(
        a_fixed=a_fixed,
        rho_B=rho_B,
        lam=float(lam),
        eps_cal=float(best_eps),
        oof_gain_pct=float(best_oof_gain * 100),
        oof_lcb_pct=float(best_lcb * 100),
        models=final_models,
    )


def apply_kairos_group(cal, X_te, live_te, use_dual=True, use_shrinkage=True):
    """Apply calibrated Kairos policy to a single deadline stratum."""
    shape = X_te.shape[:2]
    pred = np.zeros((*shape, 3))
    if live_te.any():
        preds = [predict_flip(m, X_te[live_te]) for m in cal["models"]]
        pred[live_te] = np.mean(preds, axis=0)

    scores = pred.copy()
    if use_dual:
        scores[..., 1:] -= cal["lam"]

    a_fixed = cal["a_fixed"]
    if use_shrinkage:
        gain = scores - scores[..., a_fixed : a_fixed + 1]
        a_best = scores.argmax(-1)
        chosen = np.where(live_te & (gain.max(-1) > cal["eps_cal"]), a_best, a_fixed)
    else:
        chosen = np.where(live_te, scores.argmax(-1), 0)
    return np.where(live_te, chosen, 0)


def score_choices(chosen, Y_true):
    """chosen: (T, N, 3) int in {0,1,2}; Y_true: (T, N, 3, 3) float in {0,1}."""
    u = np.take_along_axis(Y_true, chosen[..., None], axis=-1)[..., 0]  # (T, N, 3)
    per_task_dl = u.mean(1) * 100.0  # (T, 3)
    by_window = per_task_dl.mean(0).tolist()
    mean_all = float(per_task_dl.mean())
    wait_rate_20 = float((chosen[:, :, 0] > 0).mean() * 100.0)
    wait_rate_all = float((chosen > 0).mean() * 100.0)
    return dict(
        mean=mean_all,
        window=by_window,
        task_dl=per_task_dl,
        wait_rate_20=wait_rate_20,
        wait_rate_all=wait_rate_all,
    )


def bootstrap_ci_room(per_task_vals, n_boot=2000, seed=4619):
    """Layout-stratified task-cluster bootstrap matching Room-272 protocol (4, 5, 5, 3 tasks)."""
    rng = np.random.default_rng(seed)
    layouts = [slice(0, 4), slice(4, 9), slice(9, 14), slice(14, 17)]
    per_task = per_task_vals.mean(1)  # (17,)
    draws = np.zeros(n_boot)
    for b in range(n_boot):
        samp = np.concatenate(
            [
                per_task[sl][rng.integers(sl.stop - sl.start, size=sl.stop - sl.start)]
                for sl in layouts
            ]
        )
        draws[b] = samp.mean()
    return [float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))]


def bootstrap_ci_bowl(per_task_vals, n_boot=2000, seed=2718):
    """Parity-stratified task-cluster bootstrap matching Bowl-480 protocol (5 even, 5 odd tasks)."""
    rng = np.random.default_rng(seed)
    per_task = per_task_vals.mean(1)  # (10,)
    even_t = per_task[0::2]
    odd_t = per_task[1::2]
    draws = np.zeros(n_boot)
    for b in range(n_boot):
        s_e = even_t[rng.integers(5, size=5)]
        s_o = odd_t[rng.integers(5, size=5)]
        draws[b] = 0.5 * (s_e.mean() + s_o.mean())
    return [float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))]
