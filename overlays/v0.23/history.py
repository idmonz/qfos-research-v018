"""Rebuild the text-to-artifact concordance from the archived, unmodified Q18."""

from refresh import *
import csv, collections, ast

P = W / "QFOS_Research_v0.18"


def main():
    rep = P / "reports"
    manifest = read(rep / "SOURCE_MANIFEST.json")
    indexes = [rep / "00_REPORT_INDEX.md", rep / "00_REPORT_INDEX_v018.md"]
    for x in indexes:
        assert "01" in x.read_text(encoding="utf-8-sig")
    docs = {
        int(x.name[:2]): x
        for x in rep.glob("[0-9][0-9]_*")
        if not x.name.startswith("00")
    }
    docs[44] = P / "P0P1_REPRODUCIBILITY_REPORT_KO.md"
    assert sorted(docs) == list(range(1, 49))
    roots = [
        (
            24,
            "legacy_v07/code/research_core.mjs",
            "legacy_v07/registry/legacy_v06/cumulative_registry_v06.json",
            "legacy_v07/experiments/legacy_v06_actual_pilot/actual_projection.json",
        ),
        (
            28,
            "legacy_v07/code/run_research.mjs",
            "legacy_v07/specs/C3_research_spec.json",
            "legacy_v07/experiments/C3_48_cells.csv",
        ),
        (
            32,
            "code/run_v08.py",
            "specs/C4_reconstruction_spec.json",
            "experiments/C4_connector/C4_70_cells.csv",
        ),
        (
            36,
            "code/economic_replay.py",
            "registry/C5_candidate_catalog.csv",
            "experiments/C5_connector/main_42_cells.csv",
        ),
        (
            40,
            "code/replay_v10.py",
            "specs/C6_v10_spec.json",
            "experiments/C6_connector/main_74_cells.csv",
        ),
        (
            41,
            "code/c7_replay_v11.py",
            "specs/C7_R1_spec.json",
            "experiments/C7_R1/actual_primary_metrics.csv",
        ),
        (
            42,
            "code/run_v12.py",
            "registry/C8_integrated_trial_index.json",
            "experiments/C8_v12/loao_selected_cagr.csv",
        ),
        (
            43,
            "code/portfolio_v13.py",
            "registry/C9_trial_delta.csv",
            "experiments/C9_v13/actual_summary.csv",
        ),
        (
            44,
            "code/audit_v14.py",
            "P0P1_ACCEPTANCE.json",
            "results/C7_full/manifest.json",
        ),
        (
            45,
            "code/c10_attribution.py",
            "registry/C10_trial_registry.csv",
            "results/C10_attribution/attribution.csv",
        ),
        (
            46,
            "code/feature_preflight.py",
            "registry/C11_candidate_registry.csv",
            "experiments/C11_v16/feature_preflight_receipt.json",
        ),
        (
            47,
            "code/c12_portfolio.py",
            "specs/C12_design.json",
            "results/C12_portfolio/metrics.csv",
        ),
        (
            48,
            "code/c12b_execution.py",
            "specs/C12B_design.json",
            "results/C12B_execution/execution_band.csv",
        ),
    ]
    index = {}
    refs = {}

    def touch(n):
        if n in refs:
            return
        path = P / n
        v = path.read_text(encoding="utf-8-sig")
        item = dict(sha256=sha(path), lines=len(v.splitlines()))
        if n.endswith(".csv"):
            rows = list(csv.DictReader(v.splitlines()))
            item.update(rows=len(rows), columns=list(rows[0])[:12] if rows else [])
        if n.endswith(".json"):
            val = json.loads(v)
            item["top_level"] = len(val)
        if n.endswith(".py"):
            item["functions"] = [
                node.name
                for node in ast.parse(v).body
                if isinstance(node, ast.FunctionDef)
            ]
        refs[n] = item

    for n, p in sorted(docs.items()):
        txt = p.read_text(encoding="utf-8-sig")
        if n <= 40:
            assert sha(p) == manifest[p.name]["sha256"]
        assert p.name in indexes[1].read_text(
            encoding="utf-8-sig"
        ) or p.name in indexes[0].read_text(encoding="utf-8-sig"), n
        _, *paths = next(x for x in roots if n <= x[0])
        for path in paths:
            touch(path)
        tags = {}
        for tag, pat in [
            ("slow_trend", "T01|T30|slow trend|장기 추세"),
            ("relative", "X01|횡단면|cross.section"),
            ("complexity", "HMM|ridge|abstention|ERC"),
            ("capital", "gross|담보|margin"),
            ("cost", "비용|펀딩|funding|turnover"),
            ("negative", "기각|불충분|반증|실패|reject|block"),
            ("portfolio", "EQ.TOP2|EQTOP2|EQ1|EQ2|Shapley|netting"),
            ("validation", "독립|replay|verification|parity"),
        ]:
            ids = [
                i for i, s in enumerate(txt.splitlines(), 1) if re.search(pat, s, re.I)
            ]
            if ids:
                tags[tag] = dict(count=len(ids), first=ids[:4])
        mentions = [
            x
            for x in set(re.findall(r"[\w.-]+\.(?:csv|json|py|mjs)", txt))
            if x and any((P / k / x).is_file() for k in ["code", "registry", "specs"])
        ]
        index[str(n).zfill(2)] = dict(
            path=p.relative_to(P).as_posix(),
            sha256=sha(p),
            lines=len(txt.splitlines()),
            topic_lines=tags,
            explicit_files=sorted(mentions),
            cluster=paths,
            link="later method or partial pilot only, no original daily proof"
            if n <= 24
            else "stage artifact, not evidence that every proposal ran",
        )
    for folder in ["code", "registry", "specs"]:
        for p in (P / folder).glob("*"):
            if p.suffix in (".json", ".py", ".csv"):
                touch(p.relative_to(P).as_posix())
    for p in (P / "logs").glob("*"):
        if p.is_file() and p.suffix in [".stdout", ".stderr", ".log"]:
            refs["logs/" + p.name] = dict(
                sha256=sha(p),
                bytes=p.stat().st_size,
                errors=sum(
                    "error" in r.lower()
                    for r in p.read_text(errors="replace").splitlines()
                ),
            )
    save(
        D / "HISTORICAL_CONCORDANCE.json",
        dict(
            reports=index,
            files=refs,
            indexes={n.name: sha(n) for n in [*indexes, rep / "SOURCE_MANIFEST.json"]},
            method="full-text topic/line scan plus selected passage, implementation and result inspection. Cluster links are not direct reproduction claims.",
        ),
    )
    models = read(P / "legacy_v07/registry/legacy_v06/cumulative_registry_v06.json")
    lineage = [
        dict(
            id=x["id"],
            parent=x.get("parent_original"),
            family=x.get("family_original"),
            decision=x.get("historical_state"),
            source=x.get("source_registry_sha256"),
            version=x.get("source_version"),
        )
        for x in models
    ]
    for name, parents, role, outcome in [
        ("QF-T01", [], "directional beta", "historical spot only"),
        ("QF-X01", [], "relative risk", "early historical only"),
        ("LSC", ["QF-T01"], "directional long short cash", "universe-sensitive"),
        ("EQ-TOP2", ["QF-X01", "LSC"], "relative", "historical successor family only"),
        ("EQ1", ["EQ-TOP2", "C7"], "baseline top1", "frozen"),
        ("EQ2", ["EQ-TOP2", "C7"], "baseline top2", "frozen"),
        ("U08V", ["EQ1"], "risk overlay", "Q22 fail"),
        (
            "A",
            ["R03", "downside risk diagnostics"],
            "alternative risk premium",
            "negative",
        ),
        ("L", ["R03", "maximum return"], "lottery risk", "low power"),
    ]:
        lineage.append(
            dict(
                id=name,
                parent=parents,
                family=role,
                decision=outcome,
                source="methodological lineage, not exact equivalence",
            )
        )
    for n, x in read(D / "Q23_STATS.json").items():
        if "_" in n:
            lineage.append(
                dict(
                    id=n,
                    parent=[x["base"], n[-1]],
                    family="portfolio",
                    decision="FAIL" if not x["screen"] else "REVIEW",
                )
            )
    save(D / "ECONOMIC_MECHANISM_LINEAGE.json", lineage)
    print(len(index), len(refs), len(lineage))


if __name__ == "__main__":
    main()
