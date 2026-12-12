# QFOS Research v0.13-R1 — Exposure, Netting & Residual Falsification

Research only, `authority=0`. Parent v0.12-R1 preserved byte-for-byte. This release contains 33 actual historical cell summaries calculated in a connector JavaScript runtime, a 20-array SHA audit, and a new local Python implementation. The full 44,248 source rows and remote daily ledgers are **not** embedded. Local long actual replay remains blocked. No strategy is live-approved.

## Start here

- `reports/43_v0.13_R1_Exposure_Netting_and_Residual_Falsification.md` — Korean research report.
- `experiments/C9_v13/actual_summary.csv`, `actual_hac.csv`, `actual_receipt.json`, `vault_receipt.json` — actual tool-output summary and source checks. The CSV is transcribed, not a raw ledger.
- `experiments/C9_v13/source_inventory.json` — top-level report/code and nested archive inventory; no claim of full historical line-by-line code review.
- `registry/C9_trial_delta.csv` — 33 scoped evidence cells, not independent trial counts.
- `code/portfolio_v13.py`, `run_v13.py`, `stage_v13.py`, `forward_v13.py`, `verify_c9_v13.py` — local code.
- `specs/C9_forward_draft.json` — digest-bound research proposal, not externally timestamped or completed OOS.

## Local reproducibility (no credentials, no trades)

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Download each of the 10 private Vault page exports as JSON, HTML with the `qfos-raw` script, or Markdown with original fenced JSON blocks. Exact page IDs and array hashes are in `specs/C8_vault_spec.json`. Preserve original text and JSON key order; do not edit decimal strings. The BTC and ETH spot/mark pages are separate from the perp/funding pages. Source page files can arrive one at a time. The new staging command is idempotent for identical arrays and reports what is missing. Any rejected input must be investigated before acceptance.

```bash
python code/stage_v13.py stage datasets/C9_stage --exports exports
python code/stage_v13.py finalize datasets/C9_stage --lake datasets/C8
python code/lake_v12.py verify datasets/C8
python code/run_v13.py datasets/C8 results/C9_local
python code/verify_c9_v13.py results/C9_local
python code/run_v11.py datasets/C8/perp results/v010_long --loo
```

Stage preserves original export bytes; finalize normalizes one export per symbol to avoid duplicate array envelopes. Keep `datasets/C9_stage` with its receipt for original-byte lineage. A valid local `verify_c9_v13` is summary parity only, not a comparison with every remote daily quantity. Local `run_v13` additionally runs a new simple-state instrument-netting variant; this was exercised on synthetic data, not the remote historical series. Use fresh output directories; incomplete run manifests must be retained. C7 and original v0.10 definitions are different. Do not silently substitute either.

Optional `pyarrow` and `arch` were unavailable here. Historical margin, PIT membership completeness, actual execution, L2 sequence, options history, and prospective data remain separate blockers. The full prior package and its exact hashes remain untouched; see `PACKAGE_SHA256_v013.json` for new release inventory.
