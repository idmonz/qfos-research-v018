# QFOS v0.12-R1 — Evidence Governance & Robustness Research

Research only. `authority=0`. This is a partial release, not a live approval or completion of P0–P6. Start with `reports/42_v0.12_R1_Evidence_Governance_and_Robustness.md`, `experiments/C8_v12/evidence.json`, and `registry/C8_integrated_trial_index.json`. The previous 190 package files are preserved byte-for-byte.

## Offline use (full source not bundled)

1. Export the original JSON blocks from the 8 perpetual pages in `specs/C8_vault_spec.json` and the BTC/ETH spot/mark pages, saving the 10 exports in `exports/`. Exact numeric strings, field ordering, offsets and timestamps must remain unchanged. The old HTML inspector can be used for the 8 perp exports; interactive download was not verified. For spot/mark, copy the original JSON fenced blocks, not the displayed summary. See the source page IDs in the spec. Use only authorized exports. The container cannot directly retrieve these private pages or resolve Binance REST DNS.
2. Execute:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python code/lake_v12.py import datasets/C8 --exports exports
python code/lake_v12.py verify datasets/C8
python code/run_v12.py datasets/C8 results/C8_loao
python code/run_v11.py datasets/C8/perp results/v010_long --loo
```

For optional Parquet and independent SPA reference:

```bash
python -m pip install -r requirements_v12_optional.txt
python code/lake_v12.py parquet datasets/C8
```

The Parquet view and `arch` comparison were not executed in the development container. The new local long runner has not been run on the full actual source, because the full exports are not locally available. C7 remote LOAO actually ran; the original v0.10 is a separate engine. The offline runner persists full ledgers by exclusion, revalidates checkpoint hashes, and computes limited governance. Bootstrap RNG differs from remote JS, so exact p-value parity is not expected.

## New modules

- `lake_v12.py`: immutable-by-convention content-addressed export storage, SHA/count/schema checks, normalized perp projection, optional derived Parquet. Single writer. No OS-level WORM claim.
- `run_v12.py`: offline C7 LOAO and aligned governance; independent original v0.10 runner retained.
- `governance_v12.py`: IID DSR sensitivity, CSCV, Hansen-style stationary bootstrap SPA, optional external reference.
- `registry_v12.py`: historical evidence index; 1,447 provenance records, not unique independent trials.
- `relative_v12.py`: BTC/ETH pair replay, dated margin bracket lookup, PCA target, dated futures basis. Not a complete liquidation or spread engine.
- `conditional_v12.py`: causal sleeve allocation with shrinkage and additional turnover fees, not an instrument-level netted portfolio.
- `microstructure_v12.py`: USD-M snapshot/diff continuity and order filter validation; no actual queue/fill calibration.
- `alternative_v12.py`: matched-horizon ex-post VRP and executable straddle quote validation; not full option backtest.

No exchange orders, credentials, production deployment, or approval. Full raw source, historical margin tiers, continuous L2 and historical option surfaces remain blockers. Do not substitute current rules or synthetic fills for actual historical evidence.
