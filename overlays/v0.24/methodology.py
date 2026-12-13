"""Read only pinned historical evidence. Run in original workspace, never call trade engines."""

import collections
import hashlib
import json
import re
import subprocess
from pathlib import Path

D = Path(__file__).resolve().parent
W = D.parents[1]
F = W / "QFOS_Foundation"
Q = D.parent / "v0.23"
P = W / "QFOS_Research_v0.18"
PR_LOOKUP = {
    1: ("reports/SESSION_001_EXTERNAL_REPO_AVAILABILITY.md", None),
    2: ("docs/AF0_AF1A_PINE_SIGNAL_CONTRACT_REPORT.md", None),
    3: ("docs/AF1B_PINE_SIGNAL_CONTRACT_REPORT.md", None),
    4: ("docs/AF2_CLEANROOM_PORT_REPORT.md", None),
    5: ("docs/AF3_POINT_IN_TIME_OOS_REPORT.md", None),
    6: ("research/pine_registry/af3r_preregistration_v1.json", None),
    7: (
        "docs/AF3R_NEW_WINDOW_REPLICATION_REPORT.md",
        "research/pine_registry/handoff_af3r_v1.json",
    ),
    8: ("docs/AF1C_CANDIDATE_RESELECTION_REPORT.md", None),
    9: ("research/pine_registry/af2b_preregistration_v1.json", None),
    10: ("docs/AF2B_CONFIRMED_TREND_PORT_REPORT.md", None),
    11: ("docs/AF2C_PARITY_HARNESS_REPORT.md", None),
    12: ("docs/ALPHA_RESEARCH_FACTORY_V1.md", None),
    13: ("docs/ARCHITECTURE.md", None),
    14: ("docs/INDEPENDENT_HYPOTHESIS_ROUTER_V1.md", None),
    15: (
        "docs/CHEAP_SCREEN_BATCH_V1.md",
        "research/alpha_factory/csb1_results_v1.json",
    ),
    16: ("docs/FAILURE_INFORMED_SPARSE_GENESIS_V1.md", None),
    17: (
        "docs/SPARSE_CHEAP_SCREEN_BATCH_V1.md",
        "research/alpha_factory/scsb1_results_v1.json",
    ),
    18: ("docs/PROMOTION_PREFLIGHT_V1.md", None),
    19: ("docs/SELECTION_EVIDENCE_V2.md", None),
    20: ("docs/FAILURE_INFORMED_PROSPECTIVE_GENESIS_V2.md", None),
    21: (
        "docs/PROSPECTIVE_EVIDENCE_SCREEN_V2.md",
        "research/alpha_factory/pesv2_results_v1.json",
    ),
    22: ("docs/FAILURE_ATTRIBUTION_DISCOVERY_V2.md", None),
    23: ("docs/ALPHA_OPPORTUNITY_GENESIS_V3.md", None),
    24: (
        "docs/ALPHA_OPPORTUNITY_SCREEN_V3.md",
        "research/alpha_factory/aosv3_results_v1.json",
    ),
    70: ("reports/FUND_OS_FOUNDATION_V1_FINAL_REPORT_KO.md", None),
    71: ("reports/FUND_OS_RUNTIME_V1_BASELINE_KO.md", None),
    72: ("reports/FUND_OS_CORE_FORWARD_V2_KO.md", None),
    73: ("reports/FUND_OS_FIRST_ALPHA_SHADOW_V1_KO.md", None),
    74: ("reports/FUND_OS_CROSS_INSTRUMENT_V3_KO.md", None),
    75: ("reports/FUND_OS_PROFIT_FIRST_NEXT_MECHANISM_KO.md", None),
    76: ("reports/FUND_OS_RESEARCH_TO_PROFIT_V1_KO.md", None),
    77: ("reports/FUND_OS_CORE_MONTHLY_CONSUMER_KO.md", None),
    78: ("reports/FUND_OS_EXACT_DUE_V1_KO.md", None),
    79: (
        "reports/FUND_OS_FIRST_ECONOMIC_ALPHA_V1_KO.md",
        "research/fund_os_first_economic_alpha_v1/ECONOMIC_RESULT.json",
    ),
    92: (
        "reports/PROFIT_RECOVERY_V12_KO.md",
        "research/profit_recovery_v12/ECONOMIC_RESULTS_AND_HANDOFF.json",
    ),
    93: (
        "reports/PROFIT_V13_KO.md",
        "research/profit_v13/RESULTS_AND_ATTRIBUTION.json",
    ),
    94: (
        "reports/PROFIT_V14_KO.md",
        "research/profit_v14/ECONOMIC_RESULT_AND_HANDOFF.json",
    ),
    95: (
        "reports/PROFIT_V15_MULTI_INDICATOR_FUSION_KO.md",
        "research/profit_v15/TRADE_LEVEL_RESULTS_AND_HANDOFF.json",
    ),
    96: (
        "reports/PROFIT_V16_71_PINE_ECONOMIC_RESEARCH_KO.md",
        "research/profit_v16/ECONOMIC_RESULTS_AND_HANDOFF.json",
    ),
    97: (
        "reports/PROFIT_V17_DECISION_RESEARCH_KO.md",
        "research/profit_v17/ECONOMIC_RESULTS_AND_HANDOFF.json",
    ),
    98: (
        "reports/PROFIT_V18_ECONOMIC_DISCOVERY_KO.md",
        "research/profit_v18/ECONOMIC_RESULTS_AND_HANDOFF.json",
    ),
    104: (
        "reports/VSE1_VOLUME_ENTRY_DZD_EXIT_MARKET_STRUCTURE_KO.md",
        "research/profit_vse1/GRID_RESULTS.json",
    ),
    105: ("reports/VSE2_VOLUME_RECLAIM_DZD_INDEPENDENT_QUALIFICATION_KO.md", None),
    106: (
        "reports/VSE3_STAI_RAW_V6_DUAL_VOLUME_GRID_KO.md",
        "research/profit_vse3/GRID_RESULTS.json",
    ),
    107: (
        "reports/VSE4_USER_APPROVED_REALTIME_VAT_DZD_KO.md",
        "research/profit_vse4/RESULTS.json",
    ),
    122: (
        "research/qfos3_economic_replay/REPORT_KO.md",
        "research/qfos3_economic_replay/outcomes.json",
    ),
    123: (
        "research/qfos3_exposure_followup/REPORT_KO.md",
        "research/qfos3_exposure_followup/OUTCOMES.json",
    ),
}
U = "UNKNOWN"


def read(p):
    return json.loads(Path(p).read_bytes())


def emit(name, obj):
    (D / name).write_bytes(
        (json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    )


def git(k, *args):
    return subprocess.check_output(["git", "-C", F / f"proof/{k}.git", *args])


def source(repo, commit, path, b):
    obj = hashlib.sha1(b"blob " + str(len(b)).encode() + b"\x00" + b).hexdigest()
    return {
        "repository": repo,
        "commit": commit,
        "path": path,
        "blob": obj,
        "sha256": hashlib.sha256(b).hexdigest(),
    }


g = read(Q / "GIT_RESEARCH_GRAPH.json")["core"]
catalog = read(Q / "HISTORICAL_CONCORDANCE.json")
old = read(Q / "QFOS_BREAKTHROUGH_AND_FAILURE_MAP.json")
q23 = "dda5cc8fc950ddccc0c43eb5ae074dcc79db4742"
q18 = g["research"]["branches"]["main"]
assert q18 == "789ae30801ad418b672cb60fbb31553d378726b9"
tree = {
    line.split("\t")[1]: line.split()[2]
    for line in git("research", "ls-tree", "-r", q18).decode().splitlines()
}


def package(p):
    b = (P / p).read_bytes()
    a = source("research", q18, "package/" + p, b)
    if p in catalog["files"]:
        assert a["sha256"] == catalog["files"][p]["sha256"], p
    assert tree[a["path"]] == a["blob"], p
    return a


def report(n):
    d = catalog["reports"][f"{n:02}"]
    a = package(d["path"])
    assert a["sha256"] == d["sha256"]
    return a


def overlay(p):
    return source("research", q23, "overlays/v0.23/" + p, (Q / p).read_bytes())


def series(n):
    if n < 25:
        return "Alpha Factory & successors"
    if n < 80:
        return "Fund OS"
    if n < 100:
        return "Profit V12–18"
    if n < 110:
        return "VSE1–4"
    return "QFOS 3.0"


def role(n):
    if n in [
        5,
        7,
        15,
        17,
        21,
        24,
        79,
        92,
        93,
        94,
        95,
        96,
        97,
        98,
        104,
        106,
        107,
        122,
        123,
    ]:
        return "PnL"
    if n in [18, 22]:
        return "diagnostic"
    if n in [6, 9, 14, 16, 20, 23, 75, 76, 105]:
        return "contract_or_source"
    if n in [72, 73, 74, 77, 78]:
        return "forward_or_shadow"
    return "infrastructure_or_inventory"


docs = {}
primary = {}
prs = {}
for n, (doc, path) in sorted(PR_LOOKUP.items()):
    h = g["quant"]["pr"][str(n)]["head_sha"]
    b = git("quant", "show", h + ":" + doc)
    docs[n] = b.decode("utf-8-sig")
    refs = [source("quant", h, doc, b)]
    if role(n) == "PnL" and n != 5:
        b = git("quant", "show", h + ":" + path)
        primary[n] = json.loads(b)
        refs.append(source("quant", h, path, b))
    prs[n] = {"series": series(n), "pr": n, "role": role(n), "evidence": refs}
rows = []


def add(n, key, mechanism, clock, universe, gross, net, frequency, unit, control=False):
    rows.append(
        {
            "pr": n,
            "series": series(n),
            "experiment": key,
            "hypothesis": mechanism,
            "clock": clock,
            "universe": universe,
            "role": "control" if control else "candidate",
            "gross": gross,
            "net": net,
            "frequency": frequency,
            "frequency_unit": unit,
            "unit": "return" if n < 25 else "USDT",
            "source_ref": f"PRODUCTIVITY.json#/prs/{n}",
        }
    )


af3 = re.findall(
    r"^\| (?:Z Score Flow|SuperTrend Cluster|Liquid Reversal Bands) \| (\d+) \| (-?[\d.]+)%",
    docs[5],
    re.MULTILINE,
)
assert len(af3) == 3
for r, (events, net) in zip(primary[7]["candidates"], af3):
    k = r["alpha_id"]
    add(5, k, k, "15m", "BTC", None, float(net) / 100, int(events), "events")
    add(
        7,
        k,
        k,
        "15m",
        "BTC",
        r["gross_total_return"],
        r["net_total_return"],
        r["evaluated_events"],
        "events",
    )
for n in (15, 17, 21, 24):
    for r in primary[n]["results"]:
        k = r["hypothesis_id"]
        add(
            n,
            k,
            k,
            "1h",
            "BTC",
            r.get("gross_oos_return"),
            r.get("net_oos_return", r.get("baseline_net_oos_return")),
            r.get("independent_entries", r.get("average_turnover_per_bar")),
            "turnover/bar" if n == 15 else "entries",
        )
r = primary[79]["USDT_reference"]
add(
    79,
    "USDT_reference",
    "direction/trail",
    "1d+4h",
    "BTC ETH",
    r["gross_native"],
    r["trading_net_native"],
    r["nonoverlapping_trades"],
    "trades",
)
six = "BTC ETH BNB ADA XRP DOT"
for r in primary[92]["all10_profiles_rows"]:
    if r[1] == "PRIMARY":
        add(92, r[0], r[0], "daily inputs", six, r[3], r[9], r[2], "trades")
for r in primary[93]["all_profiles_and_immutable_references"]:
    if r[0].endswith("PRIMARY"):
        add(93, r[0], "W1", "daily inputs", six, r[2], r[1], r[-1], "trades", True)
for r in primary[94]["all_profiles_rows"]:
    if r[0] in ("PRIMARY", "GROSS_CONTROL", "RISK_CONTROL", "BUY_HOLD"):
        add(
            94,
            r[0],
            "VWB",
            "daily",
            six,
            r[2],
            r[1],
            r[-1],
            "trades",
            r[0] != "PRIMARY",
        )
for n, field in [
    (95, "primary"),
    (96, "primary"),
    (97, "all36_metrics"),
    (98, "all50_metrics"),
]:
    for k, r in primary[n][field].items():
        if n != 95 and not k.endswith(".PRIMARY"):
            continue
        h = {95: "V15-" + k[0], 96: k[:2], 97: "P1", 98: "T"}[n]
        ctrl = (
            k in ["S1.PLACEBO.PRIMARY", "S1.BASE.PRIMARY", "S2.BASE.PRIMARY"]
            or n == 97
            and not k.startswith("P1.")
            or n == 98
            and not k.startswith("T.")
        )
        if k in ("S2.BASE.PRIMARY", "P0.PRIMARY", "W1.PRIMARY"):
            h = "W1"
        clock = "15m" if n == 95 else "1h" if h == "S1" else "month"
        add(
            n,
            k,
            h,
            clock,
            "BTC" if n == 95 else U if h == "S1" else six,
            r["gross"],
            r["net"],
            r.get("fills", r.get("trades")),
            "trades" if n == 95 else "fills",
            ctrl,
        )
for n in (104, 106):
    for k, r in primary[n]["results"].items():
        if (
            r["status"] == "MODELED_NATIVE_CASH_UNVALIDATED"
            and r["profile"] == "PRIMARY"
        ):
            add(
                n,
                k,
                "VSE1 volume" if n == 104 else "VSE3 STAI",
                "15m" if n == 104 else "15m+1h",
                "BTC",
                r["gross_USDT"],
                r["net_USDT"],
                r["n_episodes"],
                "episodes",
            )
r = primary[107]
add(
    107,
    "VAT/DZD",
    "VSE4 VAT/DZD",
    "15m",
    "BTC",
    r["overall"]["gross_USDT"],
    r["account_net_USDT"],
    r["overall"]["trades"],
    "trades",
)
for n, field, book in [(122, "case_receipts", "spot"), (123, "trials", "candidate")]:
    for c in primary[n][field]:
        if not c["id"].endswith("-15BP"):
            continue
        r = c[book]
        net = r.get("net_profit", r.get("net_usdt"))
        gross = net + sum(
            r[k] for k in ["operating_usdt", "fees_usdt", "slippage_usdt"]
        )
        add(
            n,
            c["id"],
            c["case"],
            "daily",
            c["symbol"],
            gross,
            net,
            r.get("transactions", r.get("round_trips")),
            "round trips" if n == 122 else "transactions",
            c["case"] in ("HOLD", "CASH"),
        )


def metrics(items):
    pairs = [r for r in items if r["net"] is not None and r["gross"] is not None]
    return {
        "cells": len(items),
        "observed_net": sum(r["net"] is not None for r in items),
        "pairs": len(pairs),
        "gross_nonpositive": sum(r["gross"] <= 0 for r in pairs),
        "net_nonpositive": sum(r["net"] <= 0 for r in pairs),
        "lost": sum(r["gross"] > 0 >= r["net"] for r in pairs),
        "gained": sum(r["net"] > 0 >= r["gross"] for r in pairs),
    }


stats = {}
for s in dict.fromkeys(r["series"] for r in prs.values()):
    sample = [r for r in rows if r["series"] == s]
    c = [r for r in sample if r["role"] == "candidate" and r["net"] is not None]
    active = {r["hypothesis"] for r in c}
    counts = collections.Counter(r["role"] for r in prs.values() if r["series"] == s)
    stats[s] = {
        "PRs": sum(counts.values()),
        "by_role": counts,
        "observed_hypotheses": sorted(active),
        "observed_groups": len(active),
        "repetitions_or_variants": len(c) - len(active),
        "controls": sum(r["role"] == "control" for r in sample),
        "metrics": metrics(sample),
        "candidates": metrics(c),
    }
repeated = []
seen = {}
for r in rows:
    if r["net"] is None or r["gross"] is None:
        continue
    label = (r["hypothesis"], r["universe"], round(r["gross"], 7), round(r["net"], 7))
    if label in seen and seen[label][0] != r["pr"]:
        repeated.append({"first": seen[label], "again": [r["pr"], r["experiment"]]})
    else:
        seen[label] = [r["pr"], r["experiment"]]


import csv


def historical(n, p):
    h = (
        g["research"]["pr"][str({19: 1, 20: 2, 21: 3, 22: 5}[n])]["head_sha"]
        if n < 23
        else q23
    )
    fp = f"overlays/v0.{n}/" + p
    b = subprocess.check_output(
        ["git", "-C", Q / "internal/q23.git", "show", h + ":" + fp]
    )
    if n == 23:
        assert (Q / p).read_bytes() == b, (n, p)
    return source("research", h, fp, b)


base = [
    historical(23, p)
    for p in [
        "QFOS_HISTORICAL_RESEARCH_ROOT_CAUSE_KO.md",
        "QFOS_V01_V22_METHODOLOGY_EVOLUTION_KO.md",
        "QFOS_BREAKTHROUGH_AND_FAILURE_MAP.json",
        "HISTORICAL_CONCORDANCE.json",
        "QFOS_CROSS_REPOSITORY_CAPABILITY_MATRIX.csv",
        "RESEARCH_METHODOLOGY_REGISTRY.json",
        "GIT_RESEARCH_GRAPH.json",
    ]
]
audit = read(P / "P0P1_ACCEPTANCE.json")["gates"]["p1_v010"]["evidence"]
jobs = audit["job_details"]
assert len(jobs) == 13 and sum(j["models"] for j in jobs) == 533
assert sum(j["models"] * j["ledger_rows_per_model"] for j in jobs) == 568178
assert (
    sum(j["refits"] for j in jobs) == 468
    and sum(j["sampled_refits_reproduced"] for j in jobs) == 39
)
assert audit["all_final_quantities_zero"] and audit["economic_intervals"] == 1065


def csvfile(path):
    return list(csv.DictReader((P / path).read_text(encoding="utf-8-sig").splitlines()))


c7 = read(P / "results/C7_full/summary.json")
cells = {(r["model"], r["config"]): r["cagr"] for r in c7}
models = sorted(
    k for k, c in cells if c == "10bp_lag0" and not k.endswith(("_base", "_test"))
)
cmp = [
    {"experiment": k, "gross": cells[k, "0bp_lag0"], "net": cells[k, "10bp_lag0"]}
    for k in models
]
c4 = csvfile("experiments/C4_connector/C4_70_cells.csv")
c10 = csvfile("results/C10_attribution/attribution.csv")
assert (
    len(c4) == 70 and len(c7) == len(cells) == 260 and len(cmp) == 24 and len(c10) == 75
)
assert min(float(r["holm_p_75"]) for r in c10) > 0.05
cross = F / "proof/q21/overlays/v0.21/crosswalk_receipt.json"
receipt = read(cross)
assert sum(receipt["roles"].values()) == 3287
q23fee = read(Q / "Q23_ATTRIBUTION.json")
assert all(
    round(q23fee[k]["actual_fee"], 1) == v for k, v in [("EQ1", 461.1), ("EQ2", 401.2)]
)
assert len(prs) == 47 and len(rows) == 260 and len(repeated) == 7
assert metrics(rows) == {
    "cells": 260,
    "observed_net": 259,
    "pairs": 248,
    "gross_nonpositive": 123,
    "net_nonpositive": 210,
    "lost": 87,
    "gained": 0,
}
assert (len(catalog["reports"]), len(catalog["files"])) == (48, 162)
emit(
    "PRODUCTIVITY.json",
    {
        "unknown": {
            "hours": U,
            "global_unique_economic_hypotheses": U,
            "global_independent_trials": U,
            "global_duplicate_rate": U,
            "promotion_only_denominator": U,
            "avoidable_rework_hours": U,
        },
        "parent": base,
        "definition": "Q23_METHODOLOGY_AUDIT_SUPPLEMENT_KO.md",
        "prs": prs,
        "series": stats,
        "all_cells": metrics(rows),
        "candidate_cells": metrics([r for r in rows if r["role"] == "candidate"]),
        "cross_PR_reappearances": repeated,
        "matched_denominator": metrics(rows)["pairs"],
        "cells": rows,
        "C7": {
            "unit": "CAGR percent, 0 vs 10bp lag0 including funding, rebalanced paths",
            "summary": metrics(cmp),
            "evidence": package("results/C7_full/summary.json"),
            "observations": cmp,
        },
        "Q21": {
            "local_receipt": "overlays/v0.21/crosswalk_receipt.json",
            "publication": "aggregate only, receipt local",
            "sha256": hashlib.sha256(cross.read_bytes()).hexdigest(),
            "roles": receipt["roles"],
            "records": receipt["records"],
            "same_path_links": receipt["same_path_links"],
            "recovered_paths": receipt["recovered_paths"],
            "c7_already_in_c8": receipt["c7_already_in_c8"],
            "evidence": historical(21, "tools/crosswalk.py"),
        },
    },
)

maps = []
long = "2024-01-01~2026-12-01 UTC 시가 1,065구간, Binance BTC ETH SOL BNB XRP ADA DOGE LINK 무기한"
p1 = [
    package(p)
    for p in [
        "P0P1_REPRODUCIBILITY_REPORT_KO.md",
        "P0P1_ACCEPTANCE.json",
        "code/run_v11.py",
        "code/replay_v10.py",
        "code/audit_v14.py",
    ]
]
c7ref = [package("results/C7_full/summary.json")]
q23ref = [
    historical(23, p)
    for p in ["Q23_REPORT_KO.md", "Q23_STATS.json", "Q23_ATTRIBUTION.json"]
]


def addmap(
    i,
    title,
    experiments,
    prior,
    method,
    period,
    contract,
    control,
    effect,
    negative,
    why,
    strength,
    reuse,
    rule,
    refs,
    **states,
):
    src = next(m for m in old if m["id"] == i)
    ev = [report(int(n)) for n in src["evidence"].split(",") if n.isdigit()]
    status = {
        "implementation": "HISTORICAL_EVIDENCE",
        "long_replay": "SCOPE_DEPENDENT",
        "clock": "SCOPE_DEPENDENT",
        "economic_superiority": "NOT_ESTABLISHED",
        "prospective": "UNTESTED",
    }
    status.update(states)
    maps.append(
        dict(
            id=i,
            title=title,
            bottleneck=src["problem"],
            prior_method=prior,
            method=method,
            experiment_id=experiments,
            comparison_contract=contract,
            period_universe=period,
            control=control,
            effect_size=effect,
            negative_result=negative,
            alternative_explanation=why,
            causal_identification=False,
            evidence_strength=strength,
            reuse_conditions=reuse,
            rule=rule,
            evidence=ev + refs,
            origin="QFOS_BREAKTHROUGH_AND_FAILURE_MAP.json#" + i,
            state=src["classification"],
            scope=period,
            **status,
        )
    )


addmap(
    "frequency",
    "거래 빈도와 보유 방식",
    "QF-T01 / QF-X01 / SCSB1",
    "2025 BTC·ETH 단기 모멘텀·돌파, 10bp에서 모두 음수",
    "30일 양수 현물 추세 T01과 주간 횡단면 무기한 X01을 분리한다. X01은 주중 수량을 고정한다.",
    "2022~2025 BTC ETH SOL BNB 중심 T01 현물과 X01 무기한, 별도 BTC 시간봉 SCSB1",
    "10bp 원 보고서의 연간 재설정 수치를 보존한다. 빈도만 바꾼 쌍은 없다.",
    "단기 실패군은 역사 참조다. 동일 신호 지연·비용 대조는 Quant #17→18에서 가능하다.",
    "T01 CAGR 45.54%, X01 27.57%. #17 충격 지속 210회 진입, 순수익 +9.9208%.",
    "#18 비용 1.5배 −1.8107%, 두 봉 지연 −2.7083%. T01·X01 공통 자본 일별 원장은 미복원.",
    "시장 국면, 상품과 현물 베타, 기간이 함께 변했다.",
    "초기 보고 요약 한정, #18 동일 가설 스트레스",
    "동일 소스와 노출을 고정하고 보유 시계만 바꿀 수 있어야 한다.",
    "신호 갱신 주기와 실제 수량 변경을 따로 기록하고 회전율·순비용·지연 민감도를 함께 계산한다.",
    [report(23), prs[17]["evidence"][1], prs[18]["evidence"][0]],
)

addmap(
    "objective",
    "롱·숏·현금의 목적",
    "S06 / C7 T30 LSC / Profit V18 T",
    "연간 CAGR 합성과 단독 누적손익을 사용했다. P01은 공통 일별 수량 근거가 없다.",
    "Long/Short/Cash와 현금 유보를 허용하고 공통 NAV와 위험·베타 대조를 붙인다.",
    "2022~24 6개 현물 V18 및 " + long,
    "C7 10bp lag0 CAGR과 V18 1,000 USDT 36개월 순손익을 각 장부 안에서 비교한다.",
    "C7 T30, V18 동일 사전 총노출·위험·비예측 정책",
    "C7 T30 3.751%, LSC 2.966%. V18 T +188.51, 총노출 +322.32, 위험 +331.59, 비예측 +305.70 USDT.",
    "V18 T는 세 대조군 모두에 열위다. C7 LSC도 T30 대비 −0.785%p다.",
    "레버리지, 방향 베타, 위험 예산과 현금 보유일이 다르다.",
    "원장 기반 비교, 목적 변경 효과는 미식별",
    "허용 숏과 증거금, 현금 이자 가정을 고정한다.",
    "절대 손익과 예측 증분을 구분하고 현금·총노출·위험 대조를 등록한다.",
    c7ref + prs[98]["evidence"],
)

addmap(
    "universe",
    "단기 종목 선택의 이식성",
    "C2 EQ_TOP2_6 / C4 B_EQTOP2_6",
    "단일 BTC 중심 탐색에서 종목 간 분산과 특정 종목 의존도를 분리하기 어려웠다.",
    "단순 EQ6 대비 상위 2개 선택을 8종 공동 표본과 분리된 두 4종 집단에 적용했다.",
    "C2 8종 2026-07-14~12-01, C4 BTC ETH SOL BNB / XRP ADA DOGE LINK 2024-01-01~2026-12-01",
    "C2 6% 위험 한도 10bp 누적수익률, C4 10bp lag0 CAGR을 각각 EQ6과 비교한다.",
    "EQ6 및 C2 8회 종목 제외",
    "C2 6.28% 대 5.54%, 회전율 −15.58%. C4 A 회전율 50.61 대 57.38, B 51.08 대 58.24.",
    "C4 A CAGR 4.773% 대 8.318%, B 6.289% 대 6.459%. 저회전이 순성과를 보장하지 않았다.",
    "유니버스 크기와 관측기간, 장세가 바뀌었다.",
    "C4 70셀 전사 요약, 원시 전체 원장 부재",
    "동시점 적격 종목과 탈락 사유, 동일 위험 규칙을 보존한다.",
    "공통 기간·단순 EW·종목별 제외·유니버스 분할을 함께 보고한다.",
    [report(23), report(30), package("experiments/C4_connector/C4_70_cells.csv")],
)

addmap(
    "complexity",
    "적응형 배분의 대조군",
    "C0 Ridge / C3 C_SHRINK / C7 FAM_EW",
    "복잡한 위험 게이트가 노출 축소나 거래 절감으로 개선돼 보일 수 있었다.",
    "축소 추정, 정적 배분, 노출 일치 대조군과 단순 동일가중을 분리했다.",
    "C3 8종 2026-08-15~12-01 및 " + long,
    "C3 lag0 10bp 총수익률과 C7 lag0 10bp CAGR을 별도 비교한다.",
    "C_STATIC, gross 일치 대조 및 FAM_EW",
    "C3 축소 −0.1201%, gross 대조 −0.0386%, 정적 +3.4603%. C7 FAM_EW 2.6815%.",
    "C0 40bp 두 그룹 Ridge 게이트 음수. C3 축소는 gross 대조보다 0.0815%p 낮다.",
    "낮은 적응 예산과 짧은 훈련 이력이 차이를 희석할 수 있다.",
    "모델별 결과표, 통계적 우월성 미확립",
    "정보 가용 시각과 재학습 구간을 고정한다.",
    "복잡도 추가마다 고정 EW와 노출 일치 대조 대비 비용 후 증분을 보존한다.",
    c7ref + [package("legacy_v07/experiments/C3_48_cells.csv")],
)


addmap(
    "HMM",
    "HMM 장기 재생과 시계",
    "v0.10 P1 run_v11 --loo / HMM",
    "초기 단기 및 미완료 시점의 기록이 마지막 상태로 남았다.",
    "v0.14에서 HMM 활성, 전체 5조건과 종목 제외 8작업을 재생했다.",
    long,
    "41모델 × 13작업, 훈련 종료·주기·과거 shadow label 가용성과 일별 확률·예산을 검사했다.",
    "원본 종가로 작업별 초기·중간·마지막 재적합의 특징을 독립 재구성했다.",
    "533셀, 568,178행, 재적합 468회 시계 점검. 특징 재생 39회 posterior 최대 절대차 5.8981×10⁻¹⁷.",
    "39회만 특징 재계산했다. 적응 게이트가 단순 고정 배분을 이긴다는 검증은 남았다.",
    "동일 표본 재계산은 예측력이나 차기 체제에서의 정확도를 측정하지 않는다.",
    "구현과 시계는 강함, 경제성은 미판정",
    "동결된 v0.10 특징·재적합 주기·라벨 지연과 v0.14 수리본을 사용한다.",
    "기존 구현과 수용 영수증을 먼저 조회한다. 추가 경제성은 같은 위험과 비용의 고정 대조군으로만 검정한다.",
    p1 + [report(44)],
    implementation="PASS",
    long_replay="PASS",
    clock="PASS",
)

addmap(
    "ERC",
    "ERC 수치 오류와 경제성",
    "v0.10 ERC active / C7 ERC_RAW ERC_SAFE",
    "수치 최적화 종료 상태만으로 유효한 해를 거절했다.",
    "유한한 양수 가중치와 위험기여 잔차를 직접 검사한다. 기존 허용치 10⁻⁶은 유지한다.",
    long + " 중 2024-09-02 ERC active 업데이트",
    "0bp lag0 실패점, 활성 4개 공분산 최소 고유치 8.21×10⁻⁶. 별도 C7 경제성은 10bp lag0.",
    "수리 전후 C7·C8·C9 해시, 무효 후보 회귀시험 및 C7 FAM_EW",
    "L-BFGS-B 9회 후 ABNORMAL, 잔차 1.75×10⁻¹⁰. 시험 76→79 통과, 세 연구 원장·요약 해시 동일.",
    "C7 CAGR RAW 1.101%, SAFE 3.140%, EW 2.681%. SAFE 양의 차이도 우월성을 확증하지 않는다.",
    "비활성 열, 상한 및 현금량 변화의 효과가 위험 균등화와 섞인다.",
    "수치 결함 교정 강함, 동일 명칭의 다른 실험 간 우월성 미식별",
    "동일 공분산 정의와 허용치, 부적합 해 거절 시험을 보존한다.",
    "해 검증에 실패하면 중단한다. 종료 코드 무시나 허용치 완화로 수리하지 않는다.",
    p1
    + c7ref
    + [
        package(p)
        for p in [
            "code/economic_diagnostics.py",
            "patches/erc-certified-result.patch",
            "logs/erc_failure_diagnostic.stdout",
            "logs/patch_scope.stdout",
        ]
    ],
    implementation="REPAIRED_VALIDATED",
    long_replay="PASS",
    clock="NOT_SEPARATELY_VERIFIED",
)

addmap(
    "timing",
    "실제 Binance 자료와 독립 회계",
    "C4 / v0.14 P0 P1 / C7 C8 C9",
    "커넥터 부분 응답과 결측 지급가격만으로 과거 수량과 비용을 재검산할 수 없었다.",
    "Binance projection 배열 해시를 고정하고 자산별 가격손익·펀딩·수수료로 NAV를 다시 계산했다.",
    "2023-07-01 준비구간, BTC ETH 현물과 mark는 2024년부터, " + long,
    "종단 행 포함 여부를 구분하고 첫 시가 진입부터 최종 시가 청산까지 검산한다.",
    "원배열과 stage·lake 역직렬화, 저장된 시가·수량과 독립 현금 흐름",
    "20개 배열 44,248행. 533셀 종단 순수량 0, 최대 종단 NAV 차이 1.725×10⁻⁹ USDT.",
    "준비구간 지급가격 2,936건 결측. C9 원격 33셀은 요약값 330개만 대조했다.",
    "기록된 시가와 실제 수신·체결 시각의 차이는 남는다.",
    "보존된 배열과 원장에 강함, 원격 전체 일별 대조 미완료",
    "결측 구간 보유 금지와 가격 없는 펀딩 이벤트의 용도를 명시한다.",
    "입력 해시와 시계, 최종 수량 0 및 수수료 포함 현금 흐름까지 독립 대사한다.",
    p1,
)

addmap(
    "netting",
    "상계와 공통 순수량",
    "C9 FAM_EW / Q23 EQ1 EQ2",
    "슬리브별 거래량 합산으로 비용을 과대계상할 수 있다.",
    "공통 NAV에서 자산별 목표수량을 더한 뒤 순변경량에 비용을 한 번 부과한다.",
    long,
    "C9 FAM_EW 10bp lag0 종단 청산 포함. Q23은 별도 lag1 장부 분해다.",
    "같은 목표와 공통 NAV에서 슬리브별 절대 주문량으로 계산한 가상 비용",
    "C9 수수료 307.1532→198.9045 USDT, CAGR 2.3131→2.6815%. Q23 EQ1 761.4→461.1, EQ2 740.8→401.2 USDT.",
    "상계액은 이미 장부에 반영됐다. 여러 계좌의 증거금 이전·호가 충격 절감은 미확인이다.",
    "선형 비용, 교차 주문 가능성, 한 거래소 가정에 의존한다.",
    "가상 비용 차이는 회계적으로 식별, 시장 성과에 대한 인과 추론 불가",
    "동일 종목·시각·정산 계정·주문 방향과 동시 가용성을 확인한다.",
    "순주문 비용만 차감하고 가상 절감액의 손익 재가산을 금지한다.",
    [package("experiments/C9_v13/actual_summary.csv")] + q23ref,
)

addmap(
    "execution",
    "미시구조의 적격성과 대안 경로",
    "C11 C12 / Q19 M3 / Q21 QA / VSE4",
    "수신 시각과 대기열 및 동시 호가가 입증되지 않았다.",
    "원자료 구조검사와 실시간 적격성을 분리하고 가능한 일봉 가설의 비용 후 성과만 계산한다.",
    "Q21 동결 M3 2,964배치, C12 " + long,
    "구조, 품질 플래그, 연속성은 별도 지표다. C12 10bp lag0과 VSE4 모형 거래도 구분한다.",
    "C12 FAM_EW, VSE4 체결비·펀딩·운영비 차감 단계",
    "Q21 구조 통과 2,963, 격리 1. 적격 13주 중 최장 연속 10주. VSE4 78거래 gross +49.21→운영비 전 −1.01→순 −31.01 USDT.",
    "Q21 검토 대상 914배치, 신규 알파 시행 0. C12 LV CAGR −0.886%, EW +2.681%.",
    "일봉 대체변수나 모의체결로 수신 지연·실제 충격을 식별할 수 없다.",
    "품질 집계 강함, 실제 체결 적격성 미확인",
    "동일 수신 시계·호가 공백·대기열 근거를 확보한 표본만 체결 연구에 사용한다.",
    "체결 가설만 차단하고 독립 일봉 실험의 가정과 부정 결과를 별도 보존한다.",
    [
        historical(19, "Q19_ACCEPTANCE.json"),
        historical(21, "ACCEPTANCE.json"),
        package("results/C12_portfolio/metrics.csv"),
    ]
    + prs[107]["evidence"],
)

addmap(
    "implementation",
    "수용량 단위 수리",
    "Q20 capacity / Q21 repair / Q22 parity",
    "자산 수량과 호가통화 거래액 단위가 혼재했다.",
    "호가통화 거래대금 분모와 종단 청산을 별도 오버레이에서 검증했다.",
    long + " 10,000개 준비·평가 일봉",
    "Q20 원본 손익을 고정하고 지표만 수리했다. 920경로 × 1,065구간 독립 계산.",
    "Q20 metrics, comparison, attribution 원본 바이트 및 수리 후 배열",
    "640행 중 600행 교정, 979,800구간 최대 현금 흐름 오차 1.137×10⁻¹³. 세 CSV 바이트 동일.",
    "종단 청산이 최대치인 12행이 있다. 거래대금 비율로 실제 수용량을 인증할 수 없다.",
    "시간대별 유동성 편차와 비선형 충격은 보정 외부에 있다.",
    "단위와 회계 동등성 강함, 실거래 수용량 미판정",
    "원본과 projection 인덱스, USDT/USDT 차원과 종단 수량을 확인한다.",
    "단위 회귀시험, 기존 손익 해시, 독립 장부 대사를 모두 통과해야 수리를 수용한다.",
    [
        historical(20, "Q20_ACCEPTANCE.json"),
        historical(21, "receipts/repair.json"),
        historical(21, "capacity_repair.csv"),
        historical(22, "Q22_ACCOUNTING_PARITY.json"),
    ],
    implementation="REPAIRED_VALIDATED",
    long_replay="PASS",
)

addmap(
    "multiplicity",
    "기여도와 선택 편의",
    "C10 Shapley / Q22 / Q23",
    "사후에 큰 슬리브나 유리한 기간을 골라 독립 가설처럼 해석할 수 있었다.",
    "5개 가족의 32개 연합을 3모델·5조건으로 재계산하고 기여도 75개를 함께 보정했다.",
    long,
    "C10 10bp lag0 연 산술 기여도와 Q23 lag1 8개 사전등록 대조의 통계군을 분리한다.",
    "가족을 포함하거나 제외한 동일 연합, Q23 현금 및 기존 포트폴리오",
    "EQ1 반전 +4.043%p, EQ2 펀딩 +2.855%p. Q23 1%p 효과 검정력 약 0.8~13.9%.",
    "C10 Holm 통과 0/75. Q22 0/5, Q23 0/8. 독립 전역 시행 수는 UNKNOWN이다.",
    "연합 사이의 의존성과 사후 표본 소비, 낮은 검정력이 남는다.",
    "회계 분해 강함, 미래 효과와 인과 미식별",
    "동일 비용·현금·공통 자본과 연합별 재실행 가능성이 필요하다.",
    "연합을 시행으로 중복 집계하지 않는다. 검정군·최소 효과·블록·검정력과 보정 결과를 보존한다.",
    [
        package("results/C10_attribution/attribution.csv"),
        package("results/C10_attribution/coalitions.csv"),
        historical(22, "Q22_ACCEPTANCE.json"),
    ]
    + q23ref,
)

addmap(
    "portfolio",
    "단독 성과와 전체 장부 증분",
    "C7 EQ1 EQ2 / C9 / Q23 L",
    "양수인 단독 슬리브를 추가하면 기존 포트폴리오도 개선된다고 가정했다.",
    "단독·추가·대체 장부를 비교하고 동일 위험과 총노출, 최선 월 제거와 추가 지연으로 반증한다.",
    long,
    "C7 10bp lag0 CAGR과 Q23 10bp lag1 연 산술 증분을 각각 비교한다.",
    "C7 T30 및 FAM_EW, Q23 현금·EQ1·EQ2 유지",
    "C7 EQ1 9.1833%, EQ2 8.3984%, T30 3.7507%. Q23 L 단독 +3.876%p, EQ2 반전 대체 +0.048%p, 낙폭 2.846%p 완화.",
    "EQ1 및 EQ2 추가 −0.430, −0.450%p. EQ2 대체 최선 월 제외 −0.658%p, 지연 −0.012%p, Holm p=1.",
    "공통 반전 노출, 특정 월과 일별 위험 조정에 민감하다.",
    "대조군별 역사적 차이 강함, 외부 일반화 미판정",
    "기존 EQ1·EQ2의 회계와 거래비용을 먼저 재현해야 한다.",
    "현금과 현행 포트폴리오의 비용 후 순자산, 낙폭, 체결일 위험을 동시에 통과하기 전 승격하지 않는다.",
    c7ref + [historical(22, "Q22_ACCEPTANCE.json")] + q23ref,
)
assert [r["id"] for r in maps] == [r["id"] for r in old]
for r in maps:
    if r["id"] == "implementation":
        r["state"] = "CAPACITY_REPAIRED"
    if r["id"] in ("HMM", "ERC"):
        r["state"] = "REPLAY_VERIFIED_ECONOMICS_OPEN"
    assert all(
        len(x["commit"]) == 40 and len(x["blob"]) == 40 and len(x["sha256"]) == 64
        for x in r["evidence"]
    )
emit("METHODOLOGY_MAP.json", maps)
emit(
    "METHODOLOGY_REGISTRY.json",
    [
        {
            k: r[k]
            for k in [
                "id",
                "title",
                "scope",
                "state",
                "method",
                "rule",
                "reuse_conditions",
                "experiment_id",
                "implementation",
                "long_replay",
                "clock",
                "economic_superiority",
                "prospective",
                "evidence",
            ]
        }
        | {"details": f"METHODOLOGY_MAP.json#/{j}"}
        for j, r in enumerate(maps)
    ],
)
