from refresh import *
import csv


def make():
    r = read(D / "EXACT_SHA_CI_RECEIPT.json")
    solutions = []
    for v, text in zip(
        r["history"],
        [
            "Hosted Actions billing failure. Separate runner access from model correctness.",
            "Exact SHA offline CI. Match tree, versions and scope. Partial receipts do not prove hosted recovery.",
            "Ruff tool drift SIM102 RUF100 lint. Pin ruff==0.16.0 in pyproject.toml dev. Compare on same tree.",
            "Verify pinned CI Ubuntu 3.11 and Windows 3.14. Replay fee-aware controls.",
            "Ruff 0.17.7 drift recurred. Reuse #122 ruff==0.16.0. Check both hosted jobs AND foundation_units separately.",
            "Runner registration CRLF. Normalize line ending only, never log secret material.",
            "Isolated VPS publication runner, historical only.",
            "Wake routing, inspect schedule and target. Historical failure retained.",
            "Credential isolation after registration. Do not transfer to research worker.",
            "Hosted-independent validation binds publisher and component heads. Verify freshness separately.",
        ],
    ):
        solutions.append(v | dict(solution=text))
    solutions.extend(
        [
            dict(
                id="C8-clock",
                solution="Use C7 settlement right boundary on held qty, Q22 audit22.py and Q23 independent.py. Distinguish lag0 from lag1.",
            ),
            dict(
                id="Q20-capacity",
                solution="Q21 overlay capacity repair, do not change historical cash flows. See capacity_repair.csv.",
            ),
            dict(
                id="A-L-first-week",
                solution="Prime weekly state before first fill. Independent check initially omitted preceding Monday. Do not alter signal or endpoint.",
            ),
        ]
    )
    save(D / "HISTORICAL_SOLUTION_REGISTRY.json", solutions)
    items = [
        (
            "frequency",
            "02,03,07",
            "short horizon fee pressure",
            "slower multi-asset T01 and weekly X01, spot and perp separate",
            "conditional",
            "Different years and asset beta confound returns.",
        ),
        (
            "objective",
            "04,05,07",
            "combining annual CAGR",
            "daily NAV, same capital, shared net holdings",
            "repeated",
            "No proof of alpha from annual numbers.",
        ),
        (
            "universe",
            "09,10,12,13,17,18",
            "universe and directional concentration",
            "A and B windows plus LOAO",
            "repeated",
            "Different market states can explain reversal.",
        ),
        (
            "complexity",
            "22,23,26,27",
            "Ridge Gate and abstention collapse exposure",
            "compare against equal weights and match risk",
            "refuted_in_scope",
            "C3 adaptive budget 1.5395%. Low exposure alone can lower loss.",
        ),
        (
            "HMM",
            "27,38,43",
            "external HMM case or incomplete replay",
            "require incremental comparison against simple model",
            "unresolved",
            "not confirmed or falsified",
        ),
        (
            "ERC",
            "30,31,34,38,41",
            "inactive columns and unstable covariance",
            "active counts, safe caps and EW comparator",
            "conditional",
            "implementation improvement does not demonstrate return superiority",
        ),
        (
            "timing",
            "29,30,32,41,44",
            "missing marks and connector-only reconstructions",
            "keep as-of source, funding, exact replay and cash checks",
            "repeated",
            "C7 independent replay does not repair v010 history",
        ),
        (
            "netting",
            "41,42,43,45",
            "gross turnover misstates costs",
            "net quantity once, distinguish marginal Shapley from allocated ledger",
            "repeated",
            "counterfactual trading is not a second saving",
        ),
        (
            "execution",
            "46,47,48,Q19,Q21",
            "no received timestamps, maker queue or joint quotes",
            "keep blocked and inspect alternate eligible daily path",
            "missing_data",
            "no inference from theoretical spreads",
        ),
        (
            "implementation",
            "Q20,Q21",
            "capacity unit mismatch",
            "repair in isolated overlay, reconcile fees and PnL",
            "invalid_measure",
            "only capacity inference invalidated",
        ),
        (
            "multiplicity",
            "45,47,Q20,Q22,Q23",
            "post-selection and low power",
            "freeze family and adjusted tests, preserve consumed flag",
            "underpowered",
            "nominal historical gain is not independent",
        ),
        (
            "portfolio",
            "34,41,43,45,47,Q22,Q23",
            "novel sleeve can dilute incumbent",
            "full-book addition replacement controls risk hedge and cost scenarios",
            "repeated",
            "composition and net exposure change together",
        ),
    ]
    maprows = [
        dict(
            id=i,
            evidence=e,
            problem=p,
            intervention=h,
            classification=t,
            alternative=a,
            causal_identification=False,
            analysis="HISTORICAL_CONCORDANCE.json or pinned overlay",
        )
        for i, e, p, h, t, a in items
    ]
    save(D / "QFOS_BREAKTHROUGH_AND_FAILURE_MAP.json", maprows)
    save(
        D / "RESEARCH_METHODOLOGY_REGISTRY.json",
        [
            dict(
                id=x["id"],
                state=x["classification"],
                procedure=x["intervention"],
                evidence=x["evidence"],
                limit=x["alternative"],
            )
            for x in maprows
        ],
    )
    failures = [
        dict(
            id=x["id"],
            type=x["classification"],
            scope=x["evidence"],
            next=x["intervention"],
        )
        for x in maprows
    ]
    for n, why in [
        ("U03A.BTC", "historical loss vs prior matched"),
        ("U03A.ETH", "historical loss vs prior matched"),
        ("U05", "XRP concentration, Holm and low power"),
        ("U03B", "VWB low power and drawdown"),
        ("U08V", "risk reduction diluted income"),
    ]:
        failures.append(
            dict(
                id=n,
                type="Q22_REJECTED_IMPLEMENTATION",
                reason=why,
                next="preserve prior outcome, no retuning",
            )
        )
    for code, why, t in [
        (
            "AF3R",
            "three prior candidates failed replication",
            "REJECTED_IMPLEMENTATION",
        ),
        ("C11-12", "original receive-clock synchronization absent", "SOURCE_BLOCKED"),
        ("Q20", "MPC duplicate exposure contraction", "REJECTED_IMPLEMENTATION"),
        (
            "C12 LV",
            "negative net, no matched improvement",
            "REJECTED_MECHANISM_IN_TESTED_SCOPE",
        ),
        (
            "Grid MM Carry Options",
            "missing fills, transfer or terms",
            "VALIDATION_BLOCKED",
        ),
        ("U09 U10", "no independent pool or execution contract", "VALIDATION_BLOCKED"),
    ]:
        failures.append(
            dict(
                id=code,
                type=t,
                reason=why,
                next="no parameter rescue, require new identification or evidence",
            )
        )
    stats = read(D / "Q23_STATS.json")
    for k, v in stats.items():
        failures.append(
            dict(
                id=k,
                type="negative_gross_with_funding"
                if k == "A"
                else "underpowered"
                if v["annual_pp"] >= 0
                else "negative_increment",
                holm=v["holm"],
                next="no reselection. Distinct future evidence only",
            )
        )
    failures.append(
        dict(
            id="L_1k_5",
            type="capital_cost_negative",
            reason="monthly cost erases historical edge",
            next="hold capital and recurring costs fixed before comparison",
        )
    )
    save(D / "FAILURE_MEMORY.json", failures)
    books = []
    for name, folder in [("Q22", D.parent / "v0.22"), ("Q23", D)]:
        path = folder / (name + "_PORTFOLIO_COMPARISONS.csv")
        for row in csv.DictReader(path.open()):
            code = row.get("model", row.get("path"))
            alias = {"U00": "EQ1", "U01": "EQ2"}.get(code, code)
            books.append(
                dict(
                    id=alias,
                    version=name,
                    trial=code,
                    metrics=row,
                    source=sha(path),
                    consumed=True,
                    authority=0,
                )
            )
    save(D / "PORTFOLIO_RESEARCH_REGISTRY.json", books)


if __name__ == "__main__":
    make()
