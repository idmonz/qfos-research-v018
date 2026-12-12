# QFOS Research v0.11-R1

Research-only. Authority=0. Start with `reports/41_v0.11_R1_Full_Evidence_and_Independent_Validation.md` and `experiments/C7_R1/actual_evidence.json`. All 168 parent files listed in the original `PACKAGE_SHA256.json` are unchanged. `PACKAGE_SHA256_v011.json` covers the full new package (excluding itself). The original README remains as historical evidence.

## Actual work and local boundary

260 C7 daily return cells independently reproduced from saved Binance connector records in the ChatGPT execution environment. Long raw records are stored in private pages, not bundled into this ZIP. The local NumPy C7 port is separately implemented and tested on synthetic data. Do not claim full actual local Python replay before it runs. All original reports, registries and experiment files are preserved. See page receipts in `actual_evidence.json`.

## Offline replay

1. Open [Raw Evidence Vault](https://chatgpt.com/space/page_7f1d5805e0c081919da7068c2c4c7802) and export the 8 raw JSON payloads (or save HTML source with embedded raw JSON, or copy the original linked page JSON blocks to per-asset Markdown). The browser export button was authored, not interactively verified. Do not use the preview table as raw input.
2. Save one file per asset to `exports/`. Do not reformat/reorder raw record keys or convert string numeric values to numbers. Verify the manifest identities. The importer verifies connector array SHA and FNV, retains exact input file bytes, canonicalizes, and fails closed for evaluation funding mark gaps.

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python code/dataset_v11.py exports datasets/C7
python code/run_c7_v11.py datasets/C7 results/C7_frozen
python code/run_v11.py datasets/C7 results/v010_long --loo
```

C7 runner is the frozen 52-model/variant × 5 case definition (sample covariance). v0.10 runner is preserved original source semantics (41-model panel), not interchangeable. Both save full per-run ledgers with identities, hashes and resumable outputs. `run_v11.py` also audits T30 ddof 0 vs 1 and rolling attribution. Bootstrap uses a different RNG from the archived JS implementation. `registry_v11.py` builds source-lineage inventory, not a complete global independent trial count. Carry delay primitive is a unit-tested isolated ledger, not exchange liquidation parity. No live trading or API credentials.
