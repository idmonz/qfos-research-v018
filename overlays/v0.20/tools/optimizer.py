"""Direct conic MPC. Variables [w (3 x N), turnover epigraph, gross epigraph]."""

import numpy as np, clarabel
from scipy import sparse
from shared import check


def shrink(S):
    return 0.75 * S + 0.25 * np.diag(S.diagonal())


def solve(prev, eq, S, fee, reliability):
    D = shrink(S)
    n = len(eq)
    h = 3
    m = n * h
    eye = np.eye(3 * m)
    W = eye[:m]
    U = eye[m : m * 2]
    G = eye[m * 2 :]
    dx = W.copy()
    dx[n:] -= W[:-n]
    q0 = np.r_[prev, np.zeros(m - n)]
    # Positive objective scale improves numerical conditioning in fee-free cells.
    H = W.T @ np.kron(np.eye(h), 100 * D) @ W + 0.002 * dx.T @ dx
    mu = np.kron(2.0 ** (-np.arange(h) / 2), 100 * D @ eq * reliability)
    c = -W.T @ mu - 0.002 * dx.T @ q0 + fee * U.sum(0) + 1e-5 * G.sum(0)
    A = [dx - U, -dx - U, W - G, -W - G, G, np.kron(np.eye(h), np.ones((1, n))) @ G]
    b = [q0, -q0, np.zeros(m), np.zeros(m), np.full(m, 0.25), np.ones(h)]
    cones = [clarabel.NonnegativeConeT(sum(map(len, b)))]
    for cov in (S, D):
        R = np.linalg.cholesky(365 * cov).T
        for j in range(h):
            A.append(np.vstack([np.zeros(3 * m), R @ W[j * n : (j + 1) * n]]))
            b.append(np.r_[0.06, np.zeros(n)])
            cones.append(clarabel.SecondOrderConeT(n + 1))
    A = np.vstack(A)
    b = np.concatenate(b)
    H *= 100
    c *= 100
    opts = clarabel.DefaultSettings()
    opts.verbose = False
    opts.max_threads = 1
    solver = clarabel.DefaultSolver(
        sparse.csc_matrix(np.triu(H)), c, sparse.csc_matrix(A), b, cones, opts
    )
    res = solver.solve()
    check(str(res.status) in ("Solved", "AlmostSolved"), str(res.status))
    x = np.array(res.x)
    z = np.array(res.z)
    s = np.array(res.s)
    err = [
        np.max(abs(A @ x + s - b)),
        np.max(abs(H @ x + c + A.T @ z)),
        abs(s @ z),
        abs(res.obj_val - res.obj_val_dual),
    ]
    w = x[:m].reshape(h, n)
    violation = max(
        0,
        abs(w).sum(1).max() - 1,
        abs(w).max() - 0.25,
        *[np.sqrt(365 * np.sum(w * (w @ cov), axis=1)).max() - 0.06 for cov in [S, D]]
    )
    check(max(err) < 1e-6 and violation < 1e-8, "KKT or constraint residual")
    scale = max(
        1,
        abs(w[0]).sum(),
        abs(w[0]).max() / 0.25,
        *[np.sqrt(365 * w[0] @ cov @ w[0]) / 0.06 for cov in (S, D)]
    )
    return w[0] / scale, [*err, violation, res.iterations]


def confidence(past):
    # Nested forecast calibration. Only fully matured, nonoverlapping 30-day shadow blocks.
    n = len(past) // 30
    if n < 6:
        return 0.5
    folds = past[: 30 * n].reshape(n, 30).sum(1)
    mu = folds.mean()
    se = folds.std(ddof=1) / np.sqrt(n)
    return max(0, mu / (abs(mu) + se + 1e-20))
