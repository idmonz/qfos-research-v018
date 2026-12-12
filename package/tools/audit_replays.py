"""Validate persisted replay outputs against independently reconstructed accounting."""

import csv
import gzip
import json
import sys
from collections import defaultdict
from decimal import Decimal
from functools import lru_cache

import numpy as np

from audit_sources import DAY, ROOT, compact, digest, load, ms, require, sha

EVAL_START = ms("2024-01-01")
EVAL_END = ms("2026-12-01")
CLOCK = np.arange(EVAL_START, EVAL_END + DAY, DAY, dtype=np.int64)
INTERVALS = len(CLOCK) - 1
CASES = ("0bp_lag0", "10bp_lag0", "20bp_lag0", "40bp_lag0", "10bp_lag1")
MATCH = ("SAFE", "ACTIVE", "ADD", "ADDBN", "REPLACE", "TOP", "BN")
SLEEVES = ("F_TREND", "F_X", "F_FUND", "F_REV", "F_SHOCK")
C7_NAMES = (set("T30 LSC A_LSCVOL EQ1 EQ2 REV REV_BN RESID_REV RESID_BN C_STATIC AB_EW "
                "FAM_EW ERC_RAW ERC_CAP ERC_ACTIVE ERC_SAFE ADD_RESID ADD_BN REPLACE_REV".split())
            | set(SLEEVES)
            | {f"{p}_{mode}_{tag}" for p in MATCH for mode in ("risk", "gross") for tag in ("base", "test")})
C9_STANDARD = set("T30 EQ1 EQ2 FAM_EW T30_R EQ1_R T30_G EQ1_G PCA_R1 EQ1_SNAP".split())
C9_NET = {"net", "seg", "conditional_net"}
V10_NAMES = set(("T30 LSC A_LSCVOL6 EQ6 B_EQTOP2_6 C_STATIC FAM_EW AB_EW RESID_REV B_SOFT "
                 "ERC_RAW ERC_CAP ERC_ACTIVE ERC_SAFE RESID_BN REV_BN REV_RAW RV_BUFFER RV_RAW "
                 "C_MARKET C_ASSET C_STRATEGY C_HMM ERC_SAFE_M EW_SAFE_M ERC_CAP_M EW_CAP_M "
                 "RESID_BN_M RESID_ORIG_M RESID_BN_REV_M REV_BN_M RV_BUFFER_M RV_RAW_M "
                 "C_MARKET_M C_STATIC_M C_ASSET_M C_MARKET_A_M C_STRATEGY_M C_ASSET_S_M "
                 "C_HMM_M C_STATIC_H_M").split())


class Audit:
    def __init__(self):
        self.maxima = defaultdict(float)

    def compare(self, name, actual, expected, tolerance, context):
        a, b = np.asarray(actual), np.asarray(expected)
        require(a.shape == b.shape, f"{context}: {name} shape {a.shape} != {b.shape}")
        err = float(np.max(np.abs(a - b)))
        self.maxima[name] = max(self.maxima[name], err)
        require(np.isfinite(err) and err <= tolerance, f"{context}: {name} error {err:.12g} > {tolerance}")


def read_gzip(path, expected):
    require(sha(path) == expected, f"{path.name}: output SHA-256")
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return json.load(source, parse_constant=lambda value: require(False, value))


def case_parameters(key):
    cost, lag = key.split("bp_lag")
    return int(cost), int(lag)


@lru_cache(maxsize=32)
def market(symbols, snap=False):
    opening, funding = [], []
    moved = 0
    for symbol in symbols:
        data = load(ROOT / "exports" / (symbol + ".json"))
        opening.append([float(row[1]) for row in data["klines"] if row[0] >= EVAL_START - DAY])
        totals = [Decimal(0)] * INTERVALS
        for row in data["funding"]:
            t = row["fundingTime"]
            end_index = (t - EVAL_START - 1) // DAY
            if snap:
                near = EVAL_START + ((t-EVAL_START+DAY//2)//DAY)*DAY
                if abs(t-near) <= 1000:
                    revised = (near - EVAL_START - 1) // DAY
                    moved += int(revised != end_index and revised >= -1)
                    end_index = revised
            if 0 <= end_index < INTERVALS:
                totals[end_index] += Decimal(row["fundingRate"]) * Decimal(row["markPrice"])
        funding.append(list(map(float, totals)))
    prices, settled = np.array(opening).T, np.array(funding).T
    require(prices.shape == (len(CLOCK)+1, len(symbols)), "market opening grid")
    return prices, settled, moved


def manifest(folder, status, dataset, outputs):
    result = load(folder / "manifest.json")
    require(result["authority"] == 0 and result["status"] == status and "error" not in result,
            f"{folder.name}: manifest status/authority")
    config = result.get("config", result)
    require(config.get("dataset_id", config.get("dataset")) == dataset, f"{folder.name}: dataset receipt")
    require(config["code"] == {p.name: sha(p) for p in (ROOT / "code").glob("*.py")},
            f"{folder.name}: source code manifest")
    for name, expected in result[outputs].items():
        require(sha(folder / name) == expected, f"{folder.name}: {name} SHA-256")
    return result


def expected_cagr(ending):
    return 100 * ((ending / 10000) ** (365 / INTERVALS) - 1)


def ledger_summary(a):
    nav = np.r_[10_000, a[:, 0]]
    return {"cagr": expected_cagr(nav[-1]), "vol": 100 * a[:, 1].std(ddof=1) * np.sqrt(365),
            "mdd": 100 * (1 - nav/np.maximum.accumulate(nav)).max(), "price": a[:, 2].sum(),
            "funding": a[:, 3].sum(), "fees": a[:, 4:6].sum(), "final": nav[-1]}


def compare_metrics(audit, actual, expected, context):
    for name, value in expected.items():
        audit.compare("summary_" + name, actual[name], value, 2e-7, context)


def interval_accounting(audit, rows, symbols, cost, context, *, snap=False, net=False, separate=None):
    a = np.array(rows, dtype=float)
    prefix = 9
    require(a.shape == (INTERVALS, prefix+len(symbols)) and np.isfinite(a).all(),
            f"{context}: interval grid/finite")
    prices, funding, _ = market(symbols, snap)
    p, p_next = prices[1:-1], prices[2:]
    nav, ret, pnl, fund, entry, exit_fee = a[:, :6].T
    previous_nav = np.r_[10_000, nav[:-1]]
    q = a[:, prefix:]
    prior_q = np.vstack([np.zeros(q.shape[1]), q[:-1]])
    require((nav > 0).all() and (entry >= 0).all() and (exit_fee >= 0).all(), f"{context}: NAV/fees")
    gross = np.abs(q*p).sum(1) / (previous_nav-entry)
    require(gross.max() <= 1+1e-10, f"{context}: instrument gross")
    audit.compare("price_pnl", pnl, (q*(p_next-p)).sum(1), 2e-8, context)
    audit.compare("funding_pnl", fund, -(q*funding).sum(1), 1e-8, context)
    audit.compare("nav_accounting", nav, previous_nav+pnl+fund-entry-exit_fee, 2e-8, context)
    audit.compare("daily_return", ret, nav/previous_nav-1, 2e-12, context)
    audit.compare("gross", a[:, 7 if net else 6], gross, 2e-12, context)
    traded = (np.abs((q-prior_q)*p)).sum(1)
    terminal = np.abs(q[-1]*p_next[-1]).sum()
    if separate is not None:
        sleeve_q = separate * (previous_nav-entry)[:, None, None] / p[:, None, :]
        audit.compare("segregated_sleeve_quantity", sleeve_q.sum(1), q, 2e-8, context)
        lagged = np.concatenate([np.zeros_like(sleeve_q[:1]), sleeve_q[:-1]])
        traded = np.abs((sleeve_q-lagged)*p[:, None, :]).sum((1, 2))
        terminal = np.abs(sleeve_q[-1]*p_next[-1]).sum()
        audit.compare("segregated_virtual_gross", a[:, 8], np.abs(separate).sum((1, 2)), 2e-12, context)
    terminal_vector = np.r_[np.zeros(INTERVALS-1), terminal]
    audit.compare("entry_fee", entry, traded*cost/20000, 2e-8, context)
    audit.compare("terminal_close_fee", exit_fee, terminal_vector*cost/20000, 2e-8, context)
    audit.compare("turnover", a[:, 6 if net else 8], (traded+terminal_vector)/previous_nav, 2e-10, context)
    audit.compare("terminal_nav_accounting", nav[-1], 10_000+sum(pnl)+sum(fund)-sum(entry)-sum(exit_fee),
                  1e-6, context)
    return a


def c7_audit(symbols, dataset):
    folder = ROOT / "results/C7_full"
    m = manifest(folder, "HISTORICAL_REPLAY_NOT_PROMOTED", dataset, "output_hashes")
    require(set(m["runs"]) == set(CASES), "C7 condition inventory")
    summary = load(folder / "summary.json")
    index = {(r["config"], r["model"]): r for r in summary}
    require(len(index) == len(summary) == 260, "C7 summary inventory")
    audit = Audit()
    comparisons = {}
    funding_prices, _, _ = market(symbols)
    for case in CASES:
        bp, _ = case_parameters(case)
        block = read_gzip(folder / (case + ".json.gz"), m["runs"][case])
        require(block["authority"] == 0 and set(block["ledger"]) == C7_NAMES, f"C7 model inventory {case}")
        require(np.asarray(block["factors"]).shape == (INTERVALS, 5), f"C7 factor grid {case}")
        for model, values in block["ledger"].items():
            a = interval_accounting(audit, values, symbols, bp, f"C7/{case}/{model}")
            compare_metrics(audit, index[case, model], ledger_summary(a), f"C7/{case}/{model}")
        prior = np.array([block["ledger"][key] for key in SLEEVES]).transpose(1, 0, 2)
        nav = np.vstack([np.ones(5)*10000, prior[:-1, :, 0]])
        comparisons[case] = prior[:, :, 9:] * funding_prices[1:-1, None, :] / (nav-prior[:, :, 4])[:, :, None]
    evidence = load(ROOT / "experiments/C7_R1/actual_evidence.json")
    require(evidence["authority"] == 0 and evidence["days"] == INTERVALS
            and evidence["independent_return_parity"]["cells"] == 260, "C7 reference receipt scope")
    remote_primary, remote_matched = Audit(), Audit()
    compared = 0
    with (ROOT / "experiments/C7_R1/actual_primary_metrics.csv").open(newline="") as source:
        for row in csv.DictReader(source):
            model = row.pop("model")
            for key, value in row.items():
                if not value:
                    continue
                name, case = key.split("_", 1) if key.startswith("cagr_") else (key, "10bp_lag0")
                name = {"vol_sample_10bp": "vol", "mdd_10bp": "mdd", "final_nav_10bp": "final",
                        "price_pnl_10bp": "price", "funding_pnl_10bp": "funding",
                        "fees_10bp": "fees"}.get(name, name)
                remote_primary.compare(name, index[case, model][name], float(value), 1e-7, model)
                compared += 1
    with (ROOT / "experiments/C7_R1/actual_matched_primary.csv").open(newline="") as source:
        rows = list(csv.DictReader(source))
    block = read_gzip(folder / "10bp_lag0.json.gz", m["runs"]["10bp_lag0"])
    multiple = load(folder / "multiple_tests.json")
    bootstrap = multiple["results"]
    require(bootstrap["n"] == INTERVALS and bootstrap["k"] == 70 and bootstrap["authority"] == 0,
            "C7 multiple-testing scope")
    matched = []
    for row in rows:
        label = row["comparison"] + "_risk"
        x, y = label+"_test", label+"_base"
        diff = np.array(block["ledger"][x])[:, 1] - np.array(block["ledger"][y])[:, 1]
        cagr = index["10bp_lag0", x]["cagr"] - index["10bp_lag0", y]["cagr"]
        remote_matched.compare("cagr_diff_pct_point", cagr, float(row["cagr_diff_pct_point"]), 1e-7, label)
        remote_matched.compare("annual_mean_diff_pct_point", diff.mean()*36500,
                               float(row["annual_mean_diff_pct_point"]), 1e-7, label)
        i = multiple["labels"].index(["10bp_lag0", label])
        matched.append({"label": label, "local_p_70_contrasts": bootstrap["p_stepdown"][i],
                        "remote_p_7_contrasts": float(row["primary_family_stepdown_p"]),
                        "local_ci_70_contrasts": bootstrap["simultaneous95_pct"][i],
                        "remote_ci_7_contrasts": [float(row[k]) for k in
                                                  ("simultaneous_ci95_low", "simultaneous_ci95_high")]})
    require(len(rows) == 7, "C7 matched reference coverage")
    return ({"status": "PASS", "cells": len(index), "interval_rows": len(index)*INTERVALS,
             "days": INTERVALS, "max_errors": dict(audit.maxima), "models": sorted(C7_NAMES),
             "reference_primary_metrics": compared, "reference_primary_max_errors": dict(remote_primary.maxima),
             "reference_matched_point_estimates": 2*len(rows),
             "reference_matched_max_errors": dict(remote_matched.maxima), "bootstrap_scope": matched},
            index, comparisons)


def c8_audit(symbols, dataset, c7):
    folder = ROOT / "results/C8_loao"
    m = manifest(folder, "HISTORICAL_NOT_PROMOTED", dataset, "output_hashes")
    require(set(m["runs"]) == {"ALL", *symbols}, "C8 fold inventory")
    summary = load(folder / "summary.json")
    index = {(r["excluded"], r["model"]): r for r in summary}
    require(len(index) == len(summary) == 468, "C8 cell count")
    audit = Audit()
    for fold, field_hash in m["runs"].items():
        data = read_gzip(folder / (fold + ".json.gz"), field_hash)
        require(set(data) == C7_NAMES, f"C8 model inventory: {fold}")
        sy = tuple(s for s in symbols if s != fold)
        if fold == "ALL":
            c7_manifest = load(ROOT / "results/C7_full/manifest.json")
            reference = read_gzip(ROOT / "results/C7_full/10bp_lag0.json.gz",
                                  c7_manifest["runs"]["10bp_lag0"])["ledger"]
            require(digest(compact(data, sort=True)) == digest(compact(reference, sort=True)),
                    "C8 full vs C7 10bp lag0 ledger equality")
        for name, rows in data.items():
            a = interval_accounting(audit, rows, sy, 10, f"C8/{fold}/{name}")
            compare_metrics(audit, index[None if fold == "ALL" else fold, name], ledger_summary(a), f"C8/{fold}/{name}")
            if fold == "ALL":
                require(all(index[None, name][k] == v for k, v in c7["10bp_lag0", name].items()
                            if k not in {"config", "model"}), f"full-run common summary: {name}")
    compared = 0
    with (ROOT / "experiments/C8_v12/loao_selected_cagr.csv").open(newline="") as source:
        for row in csv.DictReader(source):
            symbol = row.pop("excluded")
            for model, value in row.items():
                audit.compare("loao_cagr", index[symbol, model]["cagr"], float(value), 1e-7, f"{symbol}/{model}")
                compared += 1
    require(compared == 80, "C8 reference selected CAGR coverage")
    governance = load(folder / "governance.json")
    require(governance["authority"] == 0 and governance["global_complete"] is False
            and set(governance["names"]) == C7_NAMES-{
                n for n in C7_NAMES if "_risk_" in n or "_gross_" in n}
            and len(governance["names"]) == 24 and len(governance["spa"]) == 2
            and [p["splits"] for p in governance["pbo"]] == [70, 252, 924],
            "C8 governance scope")
    return {"status": "PASS", "cells": len(index), "loao_cells": 416,
            "interval_rows": len(index)*INTERVALS, "reference_selected_cagr": compared,
            "max_errors": dict(audit.maxima), "governance_candidates": len(governance["names"]),
            "full_c7_daily_parity": True}


def c9_audit(symbols, dataset, lake_id, sleeves):
    folder = ROOT / "results/C9_local"
    m = manifest(folder, "HISTORICAL_NOT_PROMOTED", dataset, "outputs")
    require(m["lake_id"] == lake_id, "C9 lake identity")
    summary = load(folder / "summary.json")
    index = {(r["case"], r["model"]): r for r in summary["summary"]}
    require(len(index) == len(summary["summary"]) == 39 and summary["authority"] == 0, "C9 cell inventory")
    data = read_gzip(folder / "ledger.json.gz", m["outputs"]["ledger.json.gz"])
    require(set(data) == {"10bp_lag0", "40bp_lag0", "10bp_lag1"}, "C9 condition inventory")
    audit = Audit()
    _, _, moved = market(symbols, snap=True)
    require(summary["moved_boundary"] == moved, "C9 boundary funding count")
    conditions = []
    for case, ledgers in data.items():
        cost, _ = case_parameters(case)
        require(set(ledgers["standard"]) == C9_STANDARD and set(ledgers["netting"]) == C9_NET,
                f"C9 model inventory: {case}")
        for model, rows in ledgers["standard"].items():
            a = interval_accounting(audit, rows, symbols, cost, f"C9/{case}/{model}", snap=model=="EQ1_SNAP")
            compare_metrics(audit, index[case, model], ledger_summary(a), f"C9/{case}/{model}")
        for model, rows in ledgers["netting"].items():
            separate = None
            if model == "seg":
                separate = sleeves[case] / len(SLEEVES)
                gross = np.abs(separate.sum(1)).sum(1)
                ratio = np.divide(np.array(rows)[:, 7], gross, out=np.ones_like(gross), where=gross > 1e-12)
                separate *= ratio[:, None, None]
            a = interval_accounting(audit, rows, symbols, cost, f"C9/{case}/{model}", net=True, separate=separate)
            compare_metrics(audit, index[case, model], ledger_summary(a), f"C9/{case}/{model}")
        conditional = index[case, "conditional_net"]
        baseline = index[case, "net"]
        conditions.append({"case": case, "conditional_cagr": conditional["cagr"],
                           "net_cagr": baseline["cagr"], "cagr_difference_pp": conditional["cagr"]-baseline["cagr"],
                           "fee_difference": conditional["fees"]-baseline["fees"]})
    tests = summary["tests"]
    require(len(tests["labels"]) == tests["result"]["k"] == 15 and tests["result"]["n"] == INTERVALS,
            "C9 stepdown inventory")
    receipt = load(ROOT / "logs/c9_parity_final.stdout")
    rows = receipt["comparisons"]
    require(receipt["authority"] == 0 and receipt["status"] == "ACTUAL_SUMMARY_PARITY_ONLY" and
            len({(r["case"], r["model"]) for r in rows}) == len(rows) == 33, "C9 summary parity receipt")
    return {"status": "PASS", "cells": len(index), "interval_rows": len(index)*INTERVALS,
            "reference_summary_cells": len(rows), "reference_numeric_comparisons": sum(len(x["errors"]) for x in rows),
            "reference_max_abs_error": max(v for x in rows for v in x["errors"].values()),
            "remote_daily_ledger": "UNVERIFIED", "conditional": conditions, "cases": list(data),
            "moved_funding_boundary_events": moved, "max_errors": dict(audit.maxima)}


def v010_accounting(audit, rows, symbols, cost, decisions, summary, context):
    prices, funding, _ = market(symbols)
    fields = {key: np.asarray([row[key] for row in rows], dtype=float) for key in (
        "nav", "ret", "price", "fund", "fee", "gross", "turnover", "oldq", "q", "orders", "prices",
        "priceByAsset", "fundByAsset", "feeByAsset", "target", "forecast_vol")}
    require(len(rows) == len(CLOCK) and all(np.isfinite(a).all() for a in fields.values()),
            f"{context}: finite ledger")
    require(np.array_equal([row["t"] for row in rows], CLOCK)
            and np.array_equal([row["decision_source"] for row in rows], decisions),
            f"{context}: evaluation or decision clock")
    q, oldq, nav = fields["q"], fields["oldq"], fields["nav"]
    audit.compare("quantity_chain", oldq, np.vstack([np.zeros(q.shape[1]), q[:-1]]), 0, context)
    require((q[-1] == 0).all() and (fields["target"][-1] == 0).all() and fields["gross"][-1] == 0,
            f"{context}: terminal flat")
    require((nav > 0).all() and (fields["fee"] >= 0).all() and fields["gross"].max() <= 1+1e-10,
            f"{context}: positive NAV/fees and gross cap")
    oldnav = np.r_[10_000, nav[:-1]]
    delta = q-oldq
    price_pnl = oldq*np.diff(prices, axis=0)
    fund_pnl = -oldq*np.vstack([np.zeros(q.shape[1]), funding])
    fee = np.abs(delta)*prices[1:]*cost/20_000
    expected = {"prices": prices[1:], "orders": delta, "priceByAsset": price_pnl,
                "fundByAsset": fund_pnl, "feeByAsset": fee, "price": price_pnl.sum(1),
                "fund": fund_pnl.sum(1), "fee": fee.sum(1),
                "turnover": (np.abs(delta)*prices[1:]).sum(1)/oldnav,
                "ret": nav/oldnav-1, "target": q*prices[1:]/nav[:, None],
                "gross": (np.abs(q)*prices[1:]).sum(1)/nav}
    for name, values in expected.items():
        audit.compare(name, fields[name], values, 2e-8, context)
    audit.compare("nav_accounting", nav, oldnav+expected["price"]+expected["fund"]-expected["fee"],
                  2e-8, context)
    audit.compare("terminal_nav", nav[-1], 10_000+sum(fields["price"])+sum(fields["fund"])-sum(fields["fee"]),
                  1e-6, context)
    audit.compare("initial_no_pnl", [fields["price"][0],fields["fund"][0]], np.zeros(2), 0, context)
    compare_metrics(audit, summary, {"cagr": expected_cagr(nav[-1]), "total": 100*(nav[-1]/10_000-1),
                                     "vol": 100*fields["ret"].std(ddof=0)*np.sqrt(365),
                                     "turnover": fields["turnover"].sum(),
                                     "mdd": 100*(1-nav/np.maximum.accumulate(np.r_[10000, nav])[1:]).max()},
                    context)


def hmm_audit(audit, block, symbols, decisions, context):
    diagnostics = block["diag"]
    require(np.array_equal([x["t"] for x in diagnostics], CLOCK) and
            np.array_equal([x["source"] for x in diagnostics], decisions), f"{context}: HMM diagnostic dates")
    raw_start = ms("2023-07-01")
    source_indices = (decisions-raw_start)//DAY
    shadow_ends = np.arange(EVAL_START+DAY, EVAL_END+DAY, DAY)
    require(np.array_equal([row["end"] for row in block["shadow"]],
                           (shadow_ends-raw_start)//DAY), f"{context}: shadow label grid")
    first = 75+120
    refreshes = []
    fit_index = None
    for i, (source, row) in enumerate(zip(source_indices, diagnostics)):
        eligible = shadow_ends[shadow_ends < decisions[i]]
        require(row["history_end"] == (int(eligible[-1]) if eligible.size else None),
                f"{context}: HMM shadow-label causality")
        if source < first:
            require(row["hmm_fit_source"] is None and row["hmm_prob"] is None, f"{context}: HMM warmup")
            continue
        if fit_index is None or source-fit_index >= 30:
            fit_index = int(source)
            refreshes.append(i)
        require(row["hmm_fit_source"] == raw_start+(fit_index-1)*DAY
                and row["hmm_fit_source"] < row["source"], f"{context}: HMM fit clock")
        p = np.asarray(row["hmm_prob"])
        b = np.asarray(row["hmm_budget"])
        require(p.shape == (2,) and b.shape == (5,) and np.isfinite(p).all() and np.isfinite(b).all()
                and (p >= 0).all() and (b >= 0).all() and abs(p.sum()-1) < 1e-10
                and abs(b.sum()-1) < 1e-10, f"{context}: HMM probability / budget simplex")
    require(len(refreshes) == 36, f"{context}: HMM refit coverage")
    # Rebuild actual input features from original decimal closes and replay three
    # sampled causal training slices with the frozen model's fit/filter primitives.
    sys.path.insert(0, str(ROOT / "code"))
    from conditional_v10 import fit_hmm, hmm_predict
    closes = np.array([[float(row[4]) for row in load(ROOT/"exports"/(s+".json"))["klines"]]
                       for s in symbols]).T
    asset_returns = np.vstack([np.zeros(len(symbols)), np.log(closes[1:]/closes[:-1])])
    market_returns = asset_returns.mean(1)
    windows = np.lib.stride_tricks.sliding_window_view(market_returns, 30)[45:1220]
    features = np.column_stack([windows.sum(1), windows.std(1, ddof=0)*np.sqrt(365)])
    for idx in (refreshes[0], refreshes[len(refreshes)//2], refreshes[-1]):
        j = int(source_indices[idx])
        lo = max(75, j-180)
        model = fit_hmm(features[lo-75:j-75])
        posterior = hmm_predict(model, features[lo-75:j-75+1])[-1]
        audit.compare("sampled_HMM_posterior", diagnostics[idx]["hmm_prob"], posterior, 1e-9, context)
    return {"refits": len(refreshes), "sampled_refits_reproduced": 3,
            "posterior_days": sum(r["hmm_prob"] is not None for r in diagnostics),
            "non_equal_weight_hmm_days": int(sum(np.max(np.abs(np.asarray(r["hmm_budget"])-.2)) > 1e-10
                                                  for r in diagnostics))}


def v010_audit(symbols, dataset):
    folder = ROOT / "results/v010_long"
    m = manifest(folder, "HISTORICAL_REPLAY_NOT_PROMOTED", dataset, "output_hashes")
    config = m["config"]
    require(config["loo"] is True and config["hmm"] is True and config["start"] == "2024-01-01"
            and config["end"] == "2026-12-01", "v0.10 run configuration")
    summary = load(folder / "summary.json")
    key = lambda job: (job["group"], job["cost"], job["lag"])
    index = {(key(r["job"]), r["model"]): r for r in summary}
    jobs = {("ALL", *case_parameters(k)) for k in CASES} | {("LOO_"+s,10,0) for s in symbols}
    require({key(r["job"]) for r in m["runs"].values()} == jobs and len(m["runs"]) == len(jobs) == 13
            and len(index) == len(summary) == 13*41, "v0.10 replay/summary inventory")
    require({p.name for p in folder.glob("*.json.gz")} ==
            {"independent_T30.json.gz", *(run_id + ".json.gz" for run_id in m["runs"])},
            "v0.10 compressed ledger inventory")
    multiple = load(folder / "multiple_tests.json")
    stats = multiple["results"]
    require(len({tuple(r) for r in multiple["labels"]}) == len(multiple["labels"]) == stats["k"] == 45
            and stats["n"] == len(CLOCK) and stats["authority"] == 0, "v0.10 legacy bootstrap accounting rows")
    audit = Audit()
    evidence = []
    for run_id, record in m["runs"].items():
        job = record["job"]
        require(run_id == digest(compact(config | job, sort=True)), "v0.10 job digest")
        sy = tuple(s for s in symbols if job["group"] != "LOO_"+s)
        block = read_gzip(folder / (run_id + ".json.gz"), record["sha256"])
        context = f'v0.10/{job["group"]}/{job["cost"]}/{job["lag"]}'
        require(tuple(job["symbols"]) == sy == tuple(block["symbols"]) and block["authority"] == 0
                and block["days"] == INTERVALS and set(block["metrics"]) == set(block["ledger"]) == V10_NAMES
                and np.asarray(block["factor_series"]).shape == (INTERVALS, 6), f"{context}: models/source coverage")
        decisions = np.minimum(CLOCK-job["lag"]*DAY, CLOCK[-2])
        details = hmm_audit(audit, block, sy, decisions, context)
        for model, rows in block["ledger"].items():
            public = {k: v for k, v in index[key(job),model].items() if k not in {"job", "model"}}
            require(public == block["metrics"][model], f"{context}/{model}: summary identity")
            v010_accounting(audit, rows, sy, job["cost"], decisions, public, f"{context}/{model}")
        evidence.append({"run_id": run_id, "sha256": record["sha256"], "job": job, "models": 41,
                         "ledger_rows_per_model": len(CLOCK), "intervals_per_model": INTERVALS, **details})
    t30 = read_gzip(folder / "independent_T30.json.gz", m["output_hashes"]["independent_T30.json.gz"])
    require(set(t30) == {"0", "1"}, "independent T30 covariance conventions")
    t30_end = {ddof: expected_cagr(interval_accounting(audit, rows, symbols, 10, f"T30/ddof={ddof}")[-1,0])
               for ddof, rows in t30.items()}
    return {"status": "PASS", "jobs": len(jobs), "model_cells": len(index), "economic_intervals": INTERVALS,
            "total_ledger_rows": len(index)*len(CLOCK), "all_final_quantities_zero": True,
            "max_errors": dict(audit.maxima), "job_details": evidence, "t30_independent_cagr": t30_end,
            "legacy_bootstrap_accounting_rows_per_contrast": stats["n"], "legacy_bootstrap_contrasts": stats["k"]}


def main():
    lake = load(ROOT / "datasets/C8/manifest.json")
    symbols = tuple(asset["symbol"] for asset in load(ROOT / "registry/C7_page_manifest.json")["assets"])
    dataset = lake["perp_dataset_id"]
    c7, c7_summary, sleeves = c7_audit(symbols, dataset)
    c8 = c8_audit(symbols, dataset, c7_summary)
    c9 = c9_audit(symbols, dataset, lake["lake_id"], sleeves)
    report = {"status": "PASS", "authority": 0, "C7": c7, "C8": c8, "C9": c9}
    if "--without-v010" not in sys.argv:
        report["v010"] = v010_audit(symbols, dataset)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
