# QFOS v4.1 research memory intake (registration only)

- Base: 9fd7e43157aaa8c0a3a5b39a2a676abfd2f54d72. Registry source commit: 12400f06e1a9c03e0a41f87f52c33813c662490c.
- 7 retrospective PR #114 candidates; 12 v4.0 historical lifecycle families; 5 user-provided GEX/flow hypotheses; 1 independent method audit record. No raw price/return series or credentials published. Owner approved public disclosure of alpha names, statistics, weighted expressions and pinned provenance on 2026-12-19 KST.
- PR #114 remains open and unmerged; its original candidate data are from historical simulations, not Binance order-rule execution; ~360,000 configurations screened, no untouched holdout. The seven are not seven proven independent factors. No daily aligned alpha return or positions; portfolio incremental performance NOT_COMPUTABLE_WITH_AGGREGATES, portfolio weight null. No new trial or queue change is authorized by this publication.
- QFOS v4.0 report's published MDD is additive; recomputed compound NAV MDD and outstanding ledger issues are in V40_AUDIT_REVIEW.json. Source report remains sealed/unchanged.
- GEX examples are unverified user-supplied educational hypotheses, not executed trades. Do not infer dealer position from public OI or MBO from MBP. Deribit 2026-11-10 publication lag must be checked.
- Research catalog registration does not change the authoritative Quant registry, 5-asset monitoring, T28/Q37 freeze, account, orders, deployment, Testnet, or official alpha promotions. Authority=0.

## Local lookup (in approved research environment after checkout)

```text
python -B qfos_memory.py start "portfolio EARLY_M_1"
python -B qfos_memory.py update
python -B qfos_memory.py verify
python -B qfos_memory.py audit-git
python -B qfos_memory.py events
python -B qfos_memory.py portfolio EARLY_M_1
python -B qfos_memory.py method V40_COMPOUND_MDD_CORRECTION
python -B qfos_memory.py mechanism GEXFLOW_H01
```

The local .qfos_memory cache is intentionally not committed. A CURRENT cache is not evidence of alpha validation. The registration descriptors are hash-pinned to the first registration commit; original external refs are independently preserved per row. No performance trial has been run by the intake.
