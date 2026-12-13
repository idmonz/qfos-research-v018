from boot import *
from account import publish


def main():
    pre = load("Q22_PREREGISTRATION.json")
    check(
        sha("Q22_PREREGISTRATION.json")
        == "6a9637045d6daccdf773873929a10370bf97d11ef278a41f648cf36338489922",
        "registration",
    )
    stat = load("Q22_STATISTICAL_REVIEW.json")
    check(not stat["failed"] and len(stat["study"]) == 5, "incomplete comparison")
    comparison = list(csv.DictReader((D / "Q22_PORTFOLIO_COMPARISONS.csv").open()))
    stress = load("Q22_RISK_AND_COST_STRESS.json")
    reg = []
    lines = []

    def record(kind, ref, pointer, detail):
        d = dict(
            sequence=len(lines) + 1,
            prev=digest(lines[-1]) if lines else None,
            kind=kind,
            id=ref,
            evidence=pointer,
            source_sha256=sha(pointer),
            detail=detail,
            registration=sha("Q22_PREREGISTRATION.json"),
        )
        lines.append(canon(d))

    for a in pre["arms"]:
        u = a["hypothesis_id"]
        baseline = u in ["U00", "U01"]
        block = a["blocked"]
        tests = [k for k in stat["study"] if k.split(".")[0] == u]
        link = (
            "exact"
            if baseline or u in ["U03A", "U03B", "U05"]
            else ("no-exact-link" if u in ["U09", "U10"] else "thematic")
        )
        item = dict(
            id=u,
            canonical=a["candidate"],
            family=a["family_id"],
            baseline=a["baseline"],
            prior_strategy_link=link,
            comparisons=tests,
            status="BLOCKED" if block else "PASS",
            reason=block,
            acceptance=None if not tests else "FAIL",
            direct_EQ1_increment=(u == "U08V"),
            consumed=True,
            source="Q22_PREREGISTRATION.json#" + u,
        )
        reg.append(item)
        if block:
            record(
                "BLOCKED",
                u,
                "Q22_PREREGISTRATION.json",
                dict(reason=block, result=None),
            )
        if baseline:
            record("PARITY", u, "Q22_ACCOUNTING_PARITY.json", item)
        for k in tests:
            check(not stat["study"][k]["statistical_gate"], "check remaining gates")
            record(
                "NEW_POLICY" if u == "U08V" else "HISTORICAL_REVIEW",
                k,
                "Q22_STATISTICAL_REVIEW.json",
                item
                | dict(
                    annual_pp=stat["study"][k]["annual_paired_pp"],
                    holm=stat["study"][k]["holm"],
                    period=a["universe_and_terms"]["observed"],
                ),
            )
    for name in ["U05", "U03B"]:
        for k, v in load("INDEPENDENT_AUDIT.json")[name]["original"]["books"].items():
            record("NATIVE_REPRODUCTION", name + "." + k, "INDEPENDENT_AUDIT.json", v)
    for k, v in load("INDEPENDENT_AUDIT.json")["U03A"]["paths"].items():
        record("NATIVE_REPRODUCTION", "U03A." + k, "INDEPENDENT_AUDIT.json", v)
    for k in ["EQ1", "EQ2"]:
        record("LAG0_REFERENCE", k, "INDEPENDENT_AUDIT.json", dict(lag=0))
    for k, g in stress.items():
        for index, v in enumerate(g if isinstance(g, list) else g.values()):
            record(
                "SCENARIO_INCLUDES_PRIMARY",
                k + "." + str(index),
                "Q22_RISK_AND_COST_STRESS.json",
                dict(
                    pointer=str(index) if isinstance(g, list) else list(g)[index],
                    model={
                        a: v[a]
                        for a in [
                            "id",
                            "capital",
                            "rt_bp",
                            "monthly",
                            "fee_side",
                            "model",
                            "start",
                            "end",
                        ]
                        if a in v
                    },
                    hash=digest(canon(v)),
                ),
            )
    payload = b"\n".join(lines) + b"\n"
    publish(D / "Q22_LOCAL_TRIAL_LEDGER.jsonl", payload)
    once(
        "Q22_STRATEGY_REGISTRY.json",
        dict(
            arms=reg,
            raw_result_rows=len(comparison),
            new_policy=1,
            historical_spot_contrasts=4,
            independent_alpha=0,
            previous_crosswalk=3287,
            unrecovered=17,
            chain="SHA256 of previous canonical line without LF, immutable first segment; append new segments only",
            last=digest(lines[-1]),
            entries=len(lines),
            ledger_sha256=digest(payload),
            prior_status="unchanged. Exact refers to the inherited path only, not the new contrasts. No official registration.",
        ),
    )
    tasks = []
    for n, (state, why) in enumerate(
        [
            ("PASS", "intake and pinned access"),
            ("PASS", "offline accounting and conditional fixtures only"),
            ("PASS", "daily two-book parity"),
            ("PASS", "five endpoints frozen"),
            ("PASS", "five executed, no accepted improvement"),
            (
                "PASS",
                "inventory, paired calendar, native books and correction. pool U09 blocked",
            ),
            ("PASS", "local evidence and handoff"),
        ]
    ):
        tasks.append(
            dict(
                task="P" + str(n),
                depends=["P" + str(n - 1)] if n else [],
                status=state,
                reason=why,
            )
        )
    for a in reg:
        tasks.append(
            dict(
                task=a["id"],
                depends=["P2"]
                if a["id"] in ("U00", "U01")
                else ["P3"] + (["U09"] if a["id"] == "U10" else []),
                status=a["status"],
                reason=a["reason"]
                or (
                    "historical comparison executed"
                    if a["comparisons"]
                    else "reproduction"
                ),
            )
        )
    tasks.extend(
        dict(task=k, status="BLOCKED", depends=[], reason=v)
        for k, v in [
            ("Track O", "no VPS authority"),
            ("Grid/MM", "no queue and hedge proof"),
            ("Options", "no eligible historical surfaces or settlement receipt"),
        ]
    )
    save("Q22_TASK_DAG.json", tasks)
    status = dict(
        INTAKE="PASS",
        ACCOUNTING_PARITY="PASS",
        HISTORICAL_ECONOMIC_RESEARCH="PASS",
        INDEPENDENT_EVIDENCE="BLOCKED",
        DATA_READINESS="BLOCKED",
        EXECUTION_RESEARCH="BLOCKED",
        PRODUCTION="BLOCKED",
    )
    save(
        "Q22_ACCEPTANCE.json",
        dict(
            status=status,
            scope="Historical comparisons only. C8 and native spot historical ready. Independent computations passed, future evidence absent. No production inference.",
            registered_arms=len(reg),
            blocked_arms=sum(bool(a["reason"]) for a in reg),
            executed_comparisons=5,
            positive_after_Holm=0,
            failed_economic_gates=5,
            calculation_failures=0,
            baseline_parity=2,
            lag0_references=2,
            native_reproductions=21,
            new_risk_policy=1,
            authority=AUTH,
            official_ledger_updates=0,
            remote="R2 private research only",
            parent=q21,
        ),
    )
    print("arms", len(reg), "ledger", len(lines), digest(payload))


if __name__ == "__main__":
    main()
