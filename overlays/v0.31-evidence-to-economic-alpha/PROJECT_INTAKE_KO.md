# QFOS v4.0 프로젝트 인수 및 현황 요약 (`overlays/v0.31-evidence-to-economic-alpha/`)

- **기준 일시**: 2026-12-18 KST
- **기준 저장소 / 커밋**: `https://github.com/idmonz/qfos-research-v018` @ `e1ab131ff8b1e01e0a6ea9d797cc31217d77e4ec` (v3.9 `overlays/v0.30-executable-strategy-lab/`)
- **연구 브랜치 / 게시 경로**: 격리 worktree `research/v031-evidence-to-economic-alpha` -> 사용자 승인 후 `main` add-only 연구 게시 (기존 `v0.19`~`v0.30` 및 5개 형제 저장소 변경 없음)
- **권한 상태**: `authority = 0` (`allocation=0, deploy=0, live=0, order=0, position=0, promotion=0, register=0, testnet=0`), 공식 승격 `0`, 실거래/Testnet/운영 감시/dot 일정 변경 금지.
- **기존 미래관측 계약**: `Q37-T28-TRI-GROUP-P0` 상태 `PREPARED_NOT_ACTIVATED` (`T0=null`, `eligible_days=0`, 동결 예정 `2026-12-27T11:00:00Z`, 최초 가능 `2026-12-28T00:00:00Z`, 종료 `2027-06-28T00:00:00Z` 불변).

## 1. 기준선 인수 검증 결과

1. `python -B qfos_memory.py verify`: `mode=CURRENT`, `catalog_state=CURRENT`, `frozen_engine=343 records / 220 modules / 209 branches`, `events=31`, `authority=0` 확인.
2. `node overlays/v0.30-executable-strategy-lab/VERIFY.mjs`: `45 exact matches; audit only, not a trading action` 확인.
3. 사용자 제공 21개 Pine 원본 ZIP(`SHA256: c0e42ae953db4a17f23baac97b70055c603a3da8a629c691894707154727023a`): 로컬 비추적 캐시(`.qfos_v031_cache/pine_handoff_21/`)에 압축 해제 후 `PINE_SOURCE_MANIFEST.json` 대비 **21/21 바이트/SHA-256 일치** 검증.
4. 계보 정합성:
   - `v3.6` (`31c47207`), `v3.7` (`d16e822c`), `v3.8` (`984117c4`), `v3.9` (`e1ab131f`), `Adaptive XVI` (`61d51008`), `Q26` (`86ae8a4f`, main 미병합 분기) 보존.
   - `overlays/v0.29-liquidity-intelligence/STACK_RETURN_MATRIX_PART1.csv + PART2.csv` (`SHA256: c3db53b6...`) 및 `overlays/v0.24/internal/portfolio.npz` (`SHA256: 98d3cf8f...`, `2024-01-01~2026-12-01` 1,065일, `EQ1` 12,608.03 / `EQ2` 12,682.91, 8자산 순서 `[BTC, ETH, SOL, BNB, XRP, ADA, DOGE, LINK]`) 확인.
   - 로컬 검증 완료 원자료 자산 추가 확인(읽기 전용):
     - `.qfos_v021_work/pin.json` (`SHA256: c53e856f...`): Q21 동결 `BTCUSDT` 무기한 M3 증분 호가·체결 적격 배치 **2,964개** (`68,210,345,804` bytes, `2026-08-16~2026-12-12`) 및 `state/NNNN.{json,grid,book}` 재생 상태.
     - `qfos_alpha_research_lab/automation/foundation/`: `F0_BTC_SPOT_PERP_15M_V2/foundation.csv.gz` (가용시각 정렬 현물·무기한 15분봉 160,603행) 및 `F1_BTC_DERIVATIVES_STATE_V1/` (마크·지수·프리미엄 15분봉 및 펀딩 정산).
     - `QFOS_Research_v0.18/datasets/C8/`, `data/qfos_f6_spot_vol_term_v1/`, `data/qfos_f7_spot_perp_vol_term_v1/`, `overlays/v0.25/internal/public/` (OKX/Deribit DVOL/미 재무부 금리), `overlays/v0.26/internal/public/`, `data/TV export/` CSV 56종 + 보조자료 22종 (`M0 LOCAL_TV_OHLCV_PROXY`). (동일 C8/F6/F7 중복 사본은 독립 표본으로 합산하지 않음).

## 2. 6개 저장소 핀 계약 확인

5개 형제 저장소의 고정 커밋 blob 및 SHA-256 전수 대조 일치 확인(`CROSS_REPO_CONTRACT_MAP.json` 기록):
- `quant_alpha_local_bootstrap@426b33b7`: `contracts/qfos_dual_artifact_contract_v2.json` (`blob 73eefa5c...`, `ECONOMIC_RESEARCH_TRUTH`, 주문 금지)
- `qfos_alpha_research_lab@3b0dde1f`: `research/MICROSTRUCTURE_OFI_DATA_PREFLIGHT_V1.json` (`blob 40ddd2d3...`, `DATA_ONLY_OUTCOME_BLIND_PREFLIGHT`, `L0->L1->L2->L3`)
- `btc_deterministic_trader@76fb507d`: `src/btc_trader/microstructure.py` (`blob c544c7c5...`, `M0..M4` 능력 등급 및 `MicrostructureAccumulator`)
- `binance_fast_bot_lab@d77b7375`: `research/REGIME_ENGINE_V1_FREEZE.json` (`blob 9417eaa1...`, `OOS=LOCKED`, 미개봉)
- `quant-product-foundry@19934b1e`: `governance/PROJECT_STATUS.md` (`blob 52471cd2...`, Pine 제품 거버넌스 및 gate 보존)

## 3. v3.9 미완료/결함 및 v4.0 실행 범위

1. **P0 결함 재현·수정**: `v0.30/REPLAY.mjs`의 raw preflight 부재 및 `factory.mjs`/`session.mjs`/`ibs_transfer.mjs`/`micro.mjs`의 캘린더·시각·호가 gap·exit funding boundary 결함을 `v0.31`에서 실제 반증 테스트로 재현·차단.
2. **원자료 및 호가 확보**: Binance `data.binance.vision` 장기 OHLCV/funding/metrics/`bookDepth` (M2), Binance USD-M WebSocket 120s 동시 M3/M1/M0 실측 캡처, Deribit DVOL 확보 및 Dukascopy CFD/FX 가용성 실측 프로브.
3. **전략·신규 알파·포트폴리오**: 21 Pine 전수 인과감사 + 3대 직교 패밀리 ablation, `FS01~FS16` 원형/대용 검증, Funding-relative·Idiosyncratic Volume Session·Constrained Spot-Perp Carry·DVOL Tail-Cost Gate 심층 연구, 2025~2026 `EQ1/EQ2` 공통 장부 증분 및 독립 감사 수행.
