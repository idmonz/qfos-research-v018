"""Capture the first legacy ERC optimizer failure against the verified real lake."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--legacy-code", type=Path, default=ROOT / "code")
args = parser.parse_args()
sys.path.insert(0, str(args.legacy_code.resolve()))

import conditional_v10
import economic_diagnostics
import replay_v10
from dataset_v10 import perp_input
from dataset_v11 import verify

original = economic_diagnostics.minimize
original_budget = replay_v10.budgets
last_optimizer = {}


def optimizer(*args, **kwargs):
    result = original(*args, **kwargs)
    last_optimizer.update(status=int(result.status), message=str(result.message),
                          success=bool(result.success), iterations=int(result.nit),
                          max_gradient=float(np.max(np.abs(result.jac))), x=result.x.tolist())
    return result


def erc(cov, budgets=None):
    try:
        return economic_diagnostics.erc(cov, budgets)
    except ValueError:
        solve_frame = sys._getframe(1)
        budget_frame = solve_frame.f_back
        replay_frame = budget_frame.f_back.f_back
        at = replay_frame.f_locals
        x = np.array(last_optimizer["x"])
        w = x / x.sum()
        rc = w * (cov @ w) / (w @ cov @ w)
        print(json.dumps({"covariance": cov.tolist(), "eigvalsh": np.linalg.eigvalsh(cov).tolist(),
                          "active_count": len(cov), "budget_counts": budget_frame.f_locals["cnt"].tolist(),
                          "cost": at["cost"], "lag": at["lag"],
                          "optimizer": last_optimizer,
                          "max_rc_error": float(np.max(np.abs(rc - 1 / len(rc)))),
                          "date_ms": int(at["ts"][at["t"]]),
                          "decision_ms": int(at["ts"][at["u"]])}, allow_nan=False), flush=True)
        raise


def budget(*args, **kwargs):
    return original_budget(*args, **kwargs)


if __name__ == "__main__":
    economic_diagnostics.minimize = optimizer
    conditional_v10.erc = erc
    replay_v10.budgets = budget
    data, manifest = verify(ROOT / "datasets/C8/perp")
    source, buy = perp_input(data)
    replay_v10.replay_v10(source, buy, manifest["config"]["evaluation_start"],
                         manifest["config"]["end"], cost=0, lag=0)
