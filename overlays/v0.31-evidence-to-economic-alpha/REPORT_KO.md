# QFOS v4.0 최종 연구 보고서 (`overlays/v0.31-evidence-to-economic-alpha/`)

- **작성일**: 2026-12-18 KST
- **기준 저장소 / 커밋**: `https://github.com/idmonz/qfos-research-v018` @ `e1ab131ff8b1e01e0a6ea9d797cc31217d77e4ec` (`v3.9 overlays/v0.30-executable-strategy-lab/`)
- **연구 오버레이 / 게시 경로**: `overlays/v0.31-evidence-to-economic-alpha/` (사용자 승인 후 `main` add-only 연구 게시, 기존 `v0.19~v0.30` 미변경)
- **권한 및 거버넌스 상태**: `authority = 0`, 공식 알파 승격 **0건**, 실거래/Testnet/5-asset 감시/dot 일정 미변경, `Q37-T28-TRI-GROUP-P0` 상태 **`PREPARED_NOT_ACTIVATED`** (`T0=null`, `eligible_days=0`, 동결 예정 `2026-12-27T11:00:00Z`, 최초 가능 `2026-12-28T00:00:00Z`, 종료 `2027-06-28T00:00:00Z` 불변)
- **표본 위생 원칙**: 2025년 및 2026년 전체 실측 구간은 모두 **`CONSUMED_HISTORICAL` 진단 표본**이며 미개봉 OOS로 간주하지 않는다. `binance_fast_bot_lab/research/REGIME_ENGINE_V1_FREEZE.json` 잠긴 OOS, `.env`, 비밀키, `R6`/봉인 경로는 일절 개봉하지 않았다.

---

## 0. 핵심 결론 (Executive Summary)

1. **v3.9 P0 인과·어댑터·원자료 재현 결함 완전 해소 (`22 passed, 0 failed`)**:
   - `v0.30/factory.mjs`에 존재하던 3대 캘린더·시각·DST 결함(NY 21:00 일봉 1h 조기 절단, 3월/11월 DST 경계 시프트, `de40` 일요일 조기/누락 바)을 실제 반증 테스트(`TEST_P0_ADVERSARIAL.mjs`)로 먼저 재현한 뒤 `factory_v2.mjs`에서 차단했고, `REPLAY.mjs`에 150개 원자료 페이지 SHA-256 preflight(148개 원문 일치, REST 2일 보관 만료 2개 `aggTrades` 블록은 `data.binance.vision`으로 정확히 `13,319`/`8,082`건 완전 복구)와 `v0.30` 산출물 대비 0.0~`7.105e-15` 동등성을 검증했다.
   - `session_v2.mjs`와 `ibs_transfer_v2.mjs`에서 진입/청산 양쪽 8시간 펀딩 경계(`entryBoundaries=90/88`, `exitBoundaries=25/24`) 스트레스와 엄격한 `markPrice` fail-closed 모드를 구현했다.

2. **실제 호가(M3/M2/M0) 및 5-요소 비이중계상 거래비용 실측**:
   - 로컬 검증된 Q21 동결 `BTCUSDT` M3 아카이브(2,964 배치, `2026-08-16~2026-12-12`)와 신규 90초 `BTCUSDT`/`ETHUSDT` 동시 라이브 M3 웹소켓 캡처(`SYNCED`, `rx-event p50 = 1906ms`) 및 66일치 `data.binance.vision` `bookDepth` M2(자산별 2,011,778행)를 결합해 호가·슬리피지·수수료·용량을 실측했다.
   - `BTCUSDT` NY 세션(2026년 9~11월 44영업일 전수) 인과적 M3 BBO 스프레드는 평균 **`0.0133~0.0145 bp`**, Top-1 양방향 최소 잔량은 **`$295k~$402k`** 였으며, `bar_open_proxy`를 실측 M3 BBO 체결로 교체해도 5bp 수수료 기준 누적 수익률 차이는 **`-0.049 pp ~ +0.017 pp`** 에 불과했다.
   - 반대로 M3 5초 OFI는 M0 체결흐름 대비 중기 예측력($R^2$)이 약 80배(`0.00251` vs `0.000030`) 높았으나 **0bp 기준 +0.1043 bp/trade, 1bp/side 수수료 반영 시 -1.8957 bp/trade, 5bp/side 시 -9.8957 bp/trade** 로 taker 수수료 구조에서는 거래 불가였다. 1초 수동형 Avellaneda-Stoikov MM은 `M3` 기준 역선택으로 `0bp -$100,614` / `2bp maker -$240,236` 손실을 기록했다.
   - `M2` `±0.2%` 최소측 호가 잔량은 중앙값 기준 `BTC $39.70M` / `ETH $18.23M` (1bp 충격 용량 `$1.98M` / `$0.91M`)이지만 5분위(`p05`) 희박 국면에서는 `BTC $721.6k` / `ETH $237.0k` (**약 55~77배 급감**)까지 얇아져 1bp 충격 용량이 `ETH $11,850` / `BTC $36,079` 로 축소됨을 실증했다.

3. **21개 Pine 인디케이터, `FS01~FS16`, 신규 경제적 가설 (`N1~N3`) 정직한 실증 결과**:
   - **21개 Pine**: 전부 `indicator()`이며 `01`은 수학적으로 단일 `EMA(α=0.1552)`(`max_rel_diff = 8.63e-16`) + 이력현상(`±1.6*EMA(|p-m|,34)`)에 불과하고, `02`는 kNN 가중치 합이 `1`이 아닌 `(k-1)`인 정규화 버그가 있으며, `08/14`는 `ta.pivothigh/low` 후행 확정 지연, `16`은 명시적 `lookahead = barmerge.lookahead_on` + 캔들 방향 거래량 대용, `21`은 가격 방향 부호화 OI 대용을 사용한다. 2025~2026 연속 1h 인과 ablation 결과 5bp/side 비용 하에서 어떤 Pine 추세·역추세 1h 변형도 플러스 순수익을 내지 못했다(표본 66일 4h 흐름 실험에서는 `ETHUSDT CANDLE_CVD_PROXY`만 `5bp/side` `+23.22 bp/trade`였으나 2025 `+38.00 bp`→2026 `+5.70 bp`로 6.7배 급감했고 `16.ps`에 `lookahead_on` 한계가 있음).
   - **`FS01~FS16`**: Dukascopy 원자료 CFD/FX 틱은 HTTP 503/타임아웃으로 **`DATA_BLOCKED`** 확정. 선물 대용(`NQ1!/ES1!/GC1!/SI1!/CL1!`)과 바이낸스 암호화폐(`FS04/FS08`) 검증 결과 `FS10(GC/SI)`은 총수익조차 `-9.04%`(2bp `-29.97%`)로 기각, `FS03(NQ 5m)`은 장중 모멘텀(`-0.37%`)이 아니라 야간 갭(`+2.81%`)에 의존, `FS04(1h)` `-55.23%`, `FS08(4h 압축돌파)`는 `0bp +6.26%` vs `5bp -2.39%`로 비용에 의해 소멸됐다.
   - **`N1` (Idiosyncratic Single-Asset Volume & Funding-Relative)**: `NY10_IDIO_SINGLE_1_25` (2023~2024 동결)는 2025~2026 순수익 `-0.19%` (`2025 -8.36%`, `2026 +8.18%`)로 비게이트 `NY10_UNGATED_MOM` (`-30.52%`)을 `+30.33 pp` 앞섰으나, 분해 결과 방향성 알파(`-11.37 pp`)가 아닌 **턴오버 수수료 절감(`+41.70 pp`)** 이 본질이며 7일 블록 부트스트랩 95% 신뢰구간(`[-22.19, +80.57] pp`)은 0을 포함했다. 8h 펀딩 직후 역방향 되돌림(`FUND_REL_POST_UNWIND_2H`, 2025~2026 `+3.54%` @5bp)은 펀딩 수취형(`-15.93%`)이 정산 직전 역선택에 잠식됨을 대조 검증했다.
   - **`N2` (BIS WP 1087 제약형 Spot+Perp 캐리)**: 2/3 현물 + 1/3 선물(2배 증거금 완충) 구조는 `2023~2026` 전 구간 시간봉 `markPrice high` 기준 최소 증거금 비율 **`0.2770` (BTC) / `0.2761` (ETH)**, **강제청산 0건**을 달성했다. 그러나 2025~2026 펀딩 압축으로 `N2_HURDLE_REALISTIC_10_5_CASH` (`+1.50%`, 연 ~0.75%)와 `STATIC_ALWAYS_10_5` (`+3.91%`, 연 ~1.9%) 모두 동일 기간 **미 재무부 3개월물 무위험 수익률(`+8.28%`, 연 ~4.1%)을 하회**했다 (`excess_sharpe = -22.3` / `-14.2`).
   - **`N3` (Deribit DVOL + RV 릿지 로지스틱 레짐 게이트)**: 2023~2024 학습 후 2025~2026 검증에서 5-특성 ML 게이트(복리 `+1.69%` / 고정 `+2.52%`, Sharpe `0.14`)가 단순 1-변수 `RV24 <= p75` 게이트(복리 `+4.20%` / 고정 `+4.98%`, Sharpe `0.27`)보다 못하므로 **복잡한 ML을 채택하지 않고 기각**했다.

4. **2025 & 2026 `EQ1`/`EQ2` 포트폴리오 증분 검증 (총 98개 누적 시행, `DSR = 0.000`)**:
   - **자본 대체형 (`75% Core + 25% Sleeve`)**: Panel A(`v0.29 STACK`, 514일 `2025-02-01~2026-06-29`) 및 Panel B(`v0.24 portfolio.npz`, 1,065일 `2024-01-01~2026-11-30`) 모두에서 어떤 25% 신규 슬리브도 **`75% Core + 25% 미 재무부 3M T-Bill`** (Panel A `EQ1 514d +7.89%`, Panel B `699d EQ1 +9.33% / EQ2 +8.63%`)을 안정적으로 이기지 못했다 (`paired 7d CI` vs T-Bill 음수 또는 0 포함). 98개 전역 시행수를 반영한 **Deflated Sharpe Ratio(DSR)는 모든 조합에서 `0.000`** 이다.
   - **미사용 유휴현금 오버레이(`100% Core + Free-Cash Carry`, Panel B)**: `EQ1`/`EQ2`는 일별 유휴 증거금(`col 22`)이 약 65% 남지만, 이 유휴현금의 25% NAV(여유현금의 50% 초과 버퍼 유지)를 캐리에 투입해도 `EQ2 699d` 기준 `+9.13%`(Hurdle) / `+9.77%`(Static)로 0% 현금 대기(`+8.73%`) 대비는 개선되나 **역외 무위험 T-Bill(`+10.86%`) 대비 열위**였다.
   - **동시각(`00:00 UTC`) 계약 수준 네팅**: `S4_PINE_00UTC_DAILY_5BP`에 `EQ1`/`EQ2` 원장(`cols 9:10`)을 정확히 상계한 결과 699일간 `EQ1 +26.06 bp`, `EQ2 +19.82 bp`의 수수료 절감을 정량화했으나 슬리브 자체의 방향 손실(`-1.89%` ~ `-1.20%` 혼합)을 메우지 못했다.
   - **솔직한 최종 판단**: v4.0에서 공식 알파 승격이 가능한 신규 전략은 발견되지 않았으며(`official_promotions = 0`), 그 경제적 원인과 다음 연구 가설을 명확히 정리한다.

---

## 1. 기준선 인수 및 v3.9 P0 결함 재현·수정 ([`TEST_P0_ADVERSARIAL.mjs`](./TEST_P0_ADVERSARIAL.mjs))

| 검증 항목 | v3.9 (`v0.30`) 결함 및 검증 내용 | v4.0 (`v0.31`) 수정 및 결과 | 근거 파일 |
| --- | --- | --- | --- |
| `factory.mjs` 일봉 UTC 자정 절단 | NY 21:00 바를 `d`가 아닌 다음날 `d+1`으로 오배정 (1h 조기 절단) | `factory_v2.mjs` NY `15:59:59` 캘린더 고정, **재현 + 차단 통과** | [`factory_v2.mjs`](./factory_v2.mjs) |
| `factory.mjs` Berlin/NYSE DST | `offsetMinFromHour()`가 US/EU 춘계·추계 DST 주간에 오작동 | `Intl.DateTimeFormat` IANA 기반 변환 및 `de40` 일요일/누락바 차단 | [`preflight.mjs`](./preflight.mjs) |
| `REPLAY.mjs` 원자료 재현성 | 원자료 캐시 해시 대조 및 stale/truncated 차단 부재 | 150페이지 preflight(148 해시 일치, 2 Vision 복구), 0.0~`7.1e-15` 재현 | [`V030_RAW_REPLAY_RECONCILIATION.json`](./V030_RAW_REPLAY_RECONCILIATION.json) |
| `session.mjs` 펀딩 경계 | `entryBoundaries=90/88`, `exitBoundaries=25/24` 정확히 정산 경계 검증 누락 | `session_v2.mjs`, `ibs_transfer_v2.mjs` 경계 스트레스 + 엄격 `markPrice` | [`session_v2.mjs`](./session_v2.mjs) |
| `micro.mjs` edge gap / 능력 등급 | 경계 gap 누락 가능성 및 M0 vs M3 능력 명시 미흡 | `micro_v2.mjs` 연속성 검증 및 22/22 적대적 단위테스트 통과 | [`micro_v2.mjs`](./micro_v2.mjs) |

---

## 2. 원자료 무결성, 호가 능력 등급(M0~M3) 및 5-요소 거래비용 ([`EXECUTION_COST_AND_CAPACITY.json`](./EXECUTION_COST_AND_CAPACITY.json))

### 2.1 원자료 감사 요약 ([`DATA_QUALITY_AND_CAPABILITY_RECEIPT.json`](./DATA_QUALITY_AND_CAPABILITY_RECEIPT.json))
- **M3 (`M3_INCREMENTAL_MBP_EVENTS`)**:
  1. **Q21 동결 `BTCUSDT` 아카이브**: 2,964 배치(`68.21 GB`, `pin_sha256: c53e856f...`, `2026-08-16~2026-12-12`), 1초 인과 `received_at_ms` grid 재생.
  2. **v0.31 신규 90초 `BTCUSDT`+`ETHUSDT` 동시 라이브 캡처**: REST 스냅샷 + WS 증분(`U <= lastUpdateId+1 <= u`, `pu == prev_u`) `SYNCED`. BTC 863 depth/30,521 bookTicker (평균 스프레드 `0.0226 bp`, Top-1 `$154.9k/$148.6k`), ETH 856 depth/21,383 bookTicker (`0.0699 bp`, Top-1 `$109.4k/$138.5k`). `$100k` 20호가 체결 시 top 대비 추가 슬리피지는 BTC `0.011~0.016 bp`, ETH `0.085~0.171 bp`.
- **M2 (`M2_MULTI_LEVEL_SNAPSHOTS`)**: 2025~2026 표본 66일 `bookDepth`(자산별 2,011,778행)에서 2026년 `±0.2%` 최소측 호가 잔량은 `BTC p50 $39.70M / p05 $721.6k`, `ETH p50 $18.23M / p05 $237.0k`로 5분위 스트레스 시 유동성이 **55~77배** 얇아짐.
- **M0 (`M0_TRADES_BARS`)**: `BTCUSDT`/`ETHUSDT` 2023~2026 1h(`perp 34,728`, `spot 34,727`—2023 점검 1시간 결측만 존재), 15m(`138,912`, 결측 0), 8h funding(`4,341`, 결측 0, 최대 시계 편차 29ms), Deribit DVOL(`34,728`, 결측 1), 66일 `metrics 5m`(자산별 19,008행).
- **`DATA_BLOCKED`**: `data.binance.vision` `bookTicker` 일별 아카이브 2023년 5월 이후 중단(2025~2026 HTTP 404); Dukascopy `.bi5`(`USDJPY`, `USATECHIDXUSD`, `DEUIDXEUR`) 단일 프로브 Timeout/HTTP 503.

### 2.2 Q21 M3 인과 BBO 실행 vs Bar-Open & OFI 손익분기 ([`M3_Q21_EXECUTION_AND_OFI_RESULTS.json`](./M3_Q21_EXECUTION_AND_OFI_RESULTS.json))
- **B1 (44일 NY 세션 `10:00~12:00`, `bar_open` vs 실제 M3 BBO 체결)**: 예) `perp 10:00 hold2h` (`n=18`) bar `+4.104%` vs M3 BBO `+4.121%` (`+0.0165 pp`); `perp 12:00 exit13` bar `+1.270%` vs M3 BBO `+1.225%` (`-0.0449 pp`). 즉 반스프레드를 5bp taker 위에 이중 가산할 필요가 없으며 거래소 taker 수수료(`5~10 bp/side`)가 실질 병목이다.
- **B2 (`2026-10-16~12-11` 484,458개 비중복 5초 구간)**: `ofi_l1` 중기 $R^2=0.00251$ (`m0_signed_trade` $0.000030$), `0bp BBO`(5초 창 종료 직후 반응지연 0ms 상한 체결) `+0.1043 bp/trade` (`50,542 bp` 총합)이지만 **손익분기 편도 수수료가 0.052 bp**에 불과해 `1bp/side`에서 `-1.8957 bp/trade`, `5bp/side`에서 `-9.8957 bp/trade`로 완전 적자다. `FS09` 유동성 회복(`n=4`)은 `0bp +3.13 bp` vs `2bp RT -0.87 bp`.

---

## 3. 21개 Pine 인디케이터 인과 감사 및 Ablation ([`PINE_ABLATION_RESULTS.json`](./PINE_ABLATION_RESULTS.json))

| 실험군 / 전략 (`50/50 BTC+ETH` 1h Open-to-Open + 8h Funding) | `2023-24` 0bp | `2023-24` 5bp | `2025-26` 0bp | `2025-26` 5bp | `2025-26` Sharpe (5bp) | BTC 턴오버 (4년) |
| --- | --- | --- | --- | --- | --- | --- |
| **P3 STEP0**: `EMA(alpha=0.1552)` LS | -8.39% | -329.74% | +114.82% | **-181.23%** | -1.78 | 12,371 |
| **P3 STEP1**: `+01 Price Memory Hysteresis` LS | +26.40% | -25.15% | +40.48% | **-6.72%** | -0.07 | 1,957 (6.3배 감소) |
| **P3 STEP0**: `EMA(alpha=0.1552)` LF | +64.97% | -95.73% | +30.07% | **-117.96%** | -1.63 | 6,186 |
| **P3 STEP1**: `+01 Price Memory Hysteresis` LF | +82.36% | +56.56% | -7.10% | **-30.70%** | -0.45 | 979 |
| **P3 STEP2**: `+20 Causal NW Kernel` LF | +79.16% | +12.81% | +1.42% | **-55.88%** | -0.91 | 2,481 (악화) |
| **P3 STEP3**: `+07 Vol-Adjusted Trail` LF | +73.40% | +43.40% | -7.60% | **-35.95%** | -0.54 | 1,161 (악화) |
| **P1**: `19.ps` 역추세 (`streak >= 2*avg`) | -17.81% | -63.21% | -13.01% | **-57.21%** | -0.83 | 1,745 |
| **P1**: `19.ps` Safe Trend (`avg < streak < 1.5*avg`) | -0.73% | -45.23% | +5.81% | **-35.39%** | -1.09 | 1,700 |
| **P1 대조군**: `Simple Z-Score (|Z|>2)` | -52.54% | -87.74% | -36.35% | **-70.53%** | -0.93 | 1,398 |
| **공통 매수보유 대조군 (`ALWAYS_LONG`)** | +138.33% | +138.28% | -54.68% | **-54.68%** | -0.51 | 1 |

- **P2 (표본 66일 4h 보유: 2025 보정 -> 2026 검증)**:
  - `BTCUSDT` 2026년: `CANDLE_CVD_PROXY` `+3.57 bp/trade` (`0bp`) / `-6.43 bp` (`5bp`, n=90), `REAL_TAKER_OI` `+1.90 bp` / `-8.10 bp` (n=141), `REAL_TAKER_OI_M2_GATED` **`+6.34 bp` (`0bp`) / `+2.34 bp` (`2bp`) / `-3.66 bp` (`5bp`, n=88)**.
  - `ETHUSDT` 2026년: `CANDLE_CVD_PROXY`는 `2025_cal` `+38.00 bp/trade` (`5bp`, n=115)에서 `2026_test` **`+5.70 bp/trade` (`5bp`, sum `+5.53%`, n=97; 전체 66일 `+23.22 bp`, n=212)** 로 6.7배 급감했고 `16.ps`에 `lookahead_on` 및 캔들방향 대용 한계가 있다. 실제 호가 기반 `REAL_TAKER_OI`는 `+1.45 bp` / `-8.55 bp` (n=185) -> `REAL_TAKER_OI_M2_GATED` **`+8.60 bp` (`0bp`) / `+4.60 bp` (`2bp`) / `-1.40 bp` (`5bp`, n=140)** 였다.
  - 즉 실제 거래소 Taker+OI에 M2 `bookDepth` 게이트를 결합하면 2026년 순수 신호 품질이 크게 개선되지만(`+6.3~+8.6 bp`), **taker 5bp/side(`10bp RT`)에서는 여전히 마이너스이며 2bp 이하 maker 체결일 때만 손익분기를 넘는다**.

---

## 4. `FS01~FS16` 선물 대용 및 암호화폐 검증 ([`FS_FUTURES_PROXY_RESULTS.json`](./FS_FUTURES_PROXY_RESULTS.json), [`FS_CRYPTO_RESULTS.json`](./FS_CRYPTO_RESULTS.json))

- **원자료 차단 (`DATA_BLOCKED`)**: `FS14`(DE40), `FS15`(USDJPY), `FS13/16` 원본 CFD(`USATECHIDXUSD`) Dukascopy 미가용; `FS12` PoT EIA 컨센서스 부재.
- **`FS10 (COMEX GC1!/SI1! 60m 페어트레이딩, 2024-2026 n=523)`**: `0bp -9.04%` (`-1.73 bp/trade`), `2bp/side -29.97%` (2024 `+1.22%`, 2025 `-3.89%`, 2026 `-6.37%` 총수익 지속 악화 -> **기각**).
- **`FS01~06` (`NQ1!/ES1! 5m`, 2026-05~07 34거래일 소표본)**: `FS01 ORB` `-7.67%` @2bp(NQ); `FS02 Failed-ORB` `+2.98%` @2bp(NQ n=19) vs `-0.91%`(ES n=20); **`FS03 Gao 30m` NQ `+2.00%` @2bp는 전적으로 야간 갭(`+2.81%` 0bp) 덕분이며 장중 `09:30-10:00` 분해 시 `-0.37%` 0bp / `-1.73%` 2bp로 역전**; `FS13 Daily NQ` `2024 +10.80% (n=17)` / `2025 -1.51% (n=7)` / `2026 +5.07% (n=7)`.
- **`FS04` / `FS08` (바이낸스 2025-2026)**: `FS04(1h 충격 역추세)` `0bp -19.38%`, `5bp -55.23%`; `FS08(4h 변동성 압축 돌파)` **`0bp +6.26%` (Sharpe `0.87`)**, `2bp +2.80%`, `5bp -2.39%` (`2025 +2.41%` -> `2026 -4.79%` 감쇠).

---

## 5. 신규 경제적 수익원 연구 결과 (`N1~N3`, [`NOVEL_ALPHA_RESULTS.json`](./NOVEL_ALPHA_RESULTS.json))

### 5.1 N1: Idiosyncratic Volume NY 세션 vs Funding-Relative 세션 (`2023-2026`)
| 전략 (`5bp/side`, `BTC+ETH`) | `2023-24` 보정 순수익 | `2025` 순수익 | `2026` 순수익 | `2025-26` 순수익 | `2025-26` Sharpe | 활성일 / 총거래일 |
| --- | --- | --- | --- | --- | --- | --- |
| `NY10_UNGATED_MOM` | -60.66% | -30.70% | +0.18% | **-30.52%** | -0.80 | 512 / 512 |
| `NY10_DUAL_SURGE_1_0` | -6.06% | -13.31% | +4.01% | **-9.31%** | -0.34 | 205 / 512 |
| **`NY10_IDIO_SINGLE_1_25` (동결 채택)** | **-0.91%** | -8.36% | **+8.18%** | **-0.19%** | -0.01 | 95 / 512 |
| `NY10_IDIO_SINGLE_1_0` (민감도 대조) | -7.02% | +5.63% | +1.68% | **+7.30%** | +0.35 | 91 / 512 |
| `NY11_DUAL_SURGE_1_0` | +22.27% | -6.59% | -1.67% | -8.26% | -0.37 | 203 / 512 |
| `FUND_REL_POST_UNWIND_2H` | -12.64% | -0.89% | +4.43% | **+3.54%** | +0.48 | 66 leg events |
| `FUND_REL_RECEIVER_2H` (대조군) | -10.35% | -11.15% | -4.79% | **-15.93%** | -1.36 | 155 leg events |

- **분해 결과 (`NY10_IDIO_SINGLE_1_25 - NY10_UNGATED_MOM`, 2025-2026)**: 총 차이 `+30.33 pp` = **수수료 절감 `+41.70 pp`** + 방향성 총수익 차이 **`-11.37 pp`**, 7일 블록 95% CI **`[-22.19, +80.57] pp`** (대조 `DUAL_SURGE_1_0` 대비 `+9.12 pp`, 7d CI `[-26.66, +45.31] pp`). 즉 단일 자산 거래량 급증 가설의 효과는 2025~2026에서 거래 빈도 축소에 따른 비용 절감이 주원인이며 통계적으로 0과 유의하게 분리되지 않는다.

### 5.2 N2: BIS WP 1087 제약형 Spot+Perp 캐리 vs US Treasury 3M
| 전략 (`50/50 BTC+ETH` 계좌) | `2024` 복리 | `2025` 복리 | `2026` 복리 | `2025-26` 복리 | 연변동성 | MDD | `2025-26` 초과 Sharpe vs T-Bill |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `US_TREASURY_3M` (무위험 기준) | **+5.33%** | **+4.29%** | **+3.82%** | **+8.28%** | 0.01% | 0.00% | 0.00 |
| `N2_HURDLE_REALISTIC_10_5_CASH` (유휴=0%) | +7.79% | +1.34% | +0.16% | **+1.50%** | 0.15% | 0.11% | **-22.32** |
| `N2_HURDLE_REALISTIC_10_5_TBILL` (유휴=T-Bill) | +8.80% | +3.79% | +3.45% | **+7.37%** | 0.13% | 0.05% | **-3.28** |
| `N2_STATIC_ALWAYS_10_5` (상시보유) | +7.91% | +2.86% | +1.03% | **+3.91%** | 0.15% | 0.18% | **-14.18** |
| `N2_HURDLE_ZERO_0_0_CASH` (수수료0 상한) | +8.08% | +1.63% | +0.31% | **+1.94%** | 0.12% | 0.02% | -26.48 |

- 시간봉 `mark_1h high` 검사 결과 최소 증거금 비율 `0.2770`(BTC), `0.2761`(ETH), **강제청산 0건**. 2024년까지는 T-Bill(`+5.33%`)을 상회했으나(`+7.79%~+8.80%`), 2025~2026년 펀딩 압축과 2/3 현물 + 1/3 선물(무이자) 담보 비효율로 **무위험 T-Bill 대비 뚜렷한 열위**를 기록했다.

---

## 6. 2025 & 2026 `EQ1`/`EQ2` 공통 장부 포트폴리오 증분 ([`PORTFOLIO_COMMON_LEDGER_RESULTS.json`](./PORTFOLIO_COMMON_LEDGER_RESULTS.json))

- **Panel A vs Panel B 대조 (중복 514일 `2025-02-01~2026-06-29`)**: `EQ1` 상관계수 **`0.99873`** (`514일 합 +8.486% vs +8.453%`), `EQ2` **`0.99916`** (`+6.126% vs +6.216%`). 날짜/시각 시프트 없이 `v0.29 STACK`은 웜업 후 `$10k` 명목 기준, `v0.24 portfolio.npz`는 `2024-01-01` 연속 복리 NAV(`~$11.4k~$12.9k`)로 나눈 차이다.
- **Panel B (`2025-2026` 699일, `2025-01-01~2026-11-30`) 주요 결과 (`N_trials=98`, 전 조합 `DSR = 0.000`, 회계 오차 `0.0`)**:

| 포트폴리오 / 슬리브 (`EQ1` & `EQ2`) | `EQ1` 699d 복리 | `EQ1` Sharpe | `EQ1` MDD | `EQ2` 699d 복리 | `EQ2` Sharpe | `EQ2` MDD | 비고 / 7d CI vs `B75_TBill` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `100% Core` | +9.66% | 0.82 | 8.86% | +8.73% | 0.79 | 9.68% | 2026 YTD(`334d`) EQ1 `-2.78%`, EQ2 `-2.76%` |
| `75% Core + 25% Cash(0%)` | +7.23% | 0.82 | 6.65% | +6.54% | 0.79 | 7.26% | 순수 디레버리징 기준선 |
| **`75% Core + 25% US T-Bill 3M`** | **+9.33%** | **1.04** | **6.18%** | **+8.63%** | **1.03** | **6.78%** | 가장 엄격한 무위험 기회비용 기준선 |
| `75% Core + 25% S1A_CARRY_HURDLE` | +7.63% | 0.86 | 6.65% | +6.93% | 0.84 | 7.26% | T-Bill 대비 열위 (`[-1.73, -1.40] pp`) |
| `75% Core + 25% S1B_CARRY_STATIC` | +8.26% | 0.93 | 6.56% | +7.56% | 0.91 | 7.17% | T-Bill 대비 열위 (`[-1.15, -0.82] pp`) |
| `75% Core + 25% S2_IDIO_NY_FROZEN` | +6.94% | 0.68 | 7.00% | +6.24% | 0.64 | 7.66% | `CI_tb = [-9.55, +4.90] pp` (`2026 Sep-Nov` 75/25 `+2.44/+2.92%`, 단독 `+6.07%`) |
| `75% Core + 25% S3_FUND_REL_UNWIND` | +8.02% | 0.88 | 5.90% | +7.32% | 0.85 | 6.50% | `CI_tb = [-3.34, +1.36] pp` |
| `75% Core + 25% S4_PINE_00UTC` (네팅후) | -1.20% | -0.01 | 12.91% | -1.89% | -0.05 | 13.73% | `00UTC` 계약네팅 절감 `+26.06bp`(EQ1)/`+19.82bp`(EQ2) |
| `75% Core + 25% S5_NON_ML_RV_GATED` | +8.18% | 0.89 | 6.67% | +7.48% | 0.86 | 7.31% | `50% N2_HURDLE + 50% RV24-게이트 S2` (`ES05 0.50%/0.45%`) |
| **`100% Core + Free-Cash Carry(Static)`** | +10.71% | 0.90 | 8.78% | +9.77% | 0.88 | 9.59% | 유휴현금 25% 투입 (최소 잔여여유현금 버퍼 > 0) |
| **`100% Core + Free-Cash US T-Bill 3M`** | **+11.81%** | **0.98** | **8.39%** | **+10.86%** | **0.97** | **9.20%** | 유휴현금 T-Bill 예치가 2025-2026 Carry를 상회 |

- **유효 독립 전략 수 ($N_{\text{eff}}$)**: Panel A/B `2025-2026` 기준 Core 포함 8개 계열에서 $N_{\text{eff}} \approx 6.11\text{~}6.13$으로 분산도 자체는 존재하나, 비용 후 양의 기대수익이 T-Bill에 미달하므로 자본 배분 정당성이 성립하지 않았다.
- **알파 건강 감쇠 (`ALPHA_HEALTH_AND_PROSPECTIVE.json`)**: `N2 Carry`는 2024년 `+7.50%/+7.61%` -> 2025년 `+1.33%/+2.82%` -> 2026년 `+0.13%/+0.99%`로 펀딩 압축 감쇠가 뚜렷하고, `EQ1`/`EQ2` 역시 2024년(`+14.15%/+15.58%`) -> 2025년(`+12.26%/+11.37%`) -> 2026년 YTD(`-2.68%/-2.68%`)로 동반 약화됐다.

---

## 7. 알파 수명주기(`Alpha Health`), 94% 숏 집중 대조 및 최종 배치 판정 (`RESEARCH_BATCH_COMPLETE`)

1. **12개 전략군 명시적 수명주기 판정 및 8요인 분해 ([`ALPHA_HEALTH_AND_PROSPECTIVE.json`](./ALPHA_HEALTH_AND_PROSPECTIVE.json))**:
   - **`WATCH` (4종)**: `EQ1_NPZ_CORE`, `EQ2_NPZ_CORE` (2024~2025 호조 후 2026 YTD `-2.68%` 횡보 둔화), `N1_FUND_REL_POST_UNWIND` (2026 `+4.43%` @5bp 회복 조짐이나 19~47건 소표본), `PINE_P2_REAL_FLOW_M2_GATED` (Maker 2bp 기준 `+2.34/+4.60 bp`이나 M4 MBO 대기열 검증 대기).
   - **`DECAYING` (2종)**: `N2_SPOT_PERP_CARRY` (펀딩 압축으로 `2024 +7.79% -> 2025-26 +1.50%`, T-Bill `+8.28%` 하회), `FS04_FS08_CRYPTO` (`FS08` `2025 +2.41% -> 2026 -4.79%` @5bp).
   - **`NO_INCREMENTAL_EVIDENCE` (5종)**: `N1_IDIO_NY_SESSION` (비용절감 중심, CI 0 포함), `M3_5S_OFI_AND_NAIVE_MM` (1bp 이상 완전 적자), `PINE_21_CONTINUOUS_1H_TREND_REV`, `FS10_GC_SI_PAIRS`, `N3_ML_LOGIT_DVOL_GATE` (단순 1-변수 `RV24` 게이트 대비 열위).
   - **`DATA_BLOCKED` (1종)**: `FS12_FS14_FS15_CFD_FX_EIA` (Dukascopy ReadTimeout/503, Tardis ReadTimeout, CFTC `deafut2025.zip` HTTP 404, PIT EIA 컨센서스 부재).

2. **`ALWAYS_SHORT` 및 과거 94% 숏 집중 대조 (`50/50 BTC+ETH` 00:00 UTC + 펀딩)**:
   - `2024`: `ALWAYS_SHORT_100%` **`-54.88%`** / `STATIC_94%_SHORT(-0.88)` **`-49.50%`** vs `EQ1` `+14.97%` (평균 순노출 `+0.054`, 순숏 일수 `19.9%`) · `EQ2` `+16.64%` (`+0.059`, `19.1%`).
   - `2025`: `ALWAYS_SHORT` **`-17.95%`** / `94%_SHORT` **`-14.56%`** vs `EQ1` `+12.80%` · `EQ2` `+11.82%`.
   - `2026 YTD (334일)`: 하락장에서 `ALWAYS_SHORT` `+29.10%` / `94%_SHORT` `+26.84%` 반등 대비 `EQ1`/`EQ2`는 순노출 `+0.045/+0.047`(범위 `[-0.071, +0.192]`, 순숏 `29.6%`)로 `-2.78%/-2.76%` 방어. **2025-2026(699일) 통합 기준 `EQ1` (`+9.66%`, Sharpe `0.82`)과 `EQ2` (`+8.73%`, Sharpe `0.79`) 모두 `ALWAYS_SHORT`(`+5.92%`, SR `0.33`) 및 `94%_SHORT`(`+8.37%`, SR `0.33`)를 위험조정 성과에서 압도**하여 2026년 숏 편향 환상을 차단했다.

3. **로컬 데이터 레이크 & 최종 배치 판정 ([`CHECKPOINT.json`](./CHECKPOINT.json))**:
   - 로컬 검증 추가 확인: `C8 manifest` (`44,248`행, 8종목), `F0_BTC_SPOT_PERP_15M_V2` (`160,603`행, `available - open = 900,000ms`), `F2 tar` 표본 (`8`행 `BINANCE/BYBIT/OKX`, SHA-256 일치, 거래소 간 종가 스프레드 `0.791 bp`), `M3_CATALOG`(`1924/1905`) & `F2_FOUNDATION_READINESS`(`7048/6142/672`). R2 자격증명은 오프라인(`OFFLINE_ENV_NOT_CONFIGURED`)이므로 읽기 전용 Q21 아카이브를 사용했다.
   - **최종 배치 상태**: **`RESEARCH_BATCH_COMPLETE`**, **`live_trading_ready = false`**, `authority = 0`, 공식 승격 **0건**, `Q37-T28-TRI-GROUP-P0` 불변(`PREPARED_NOT_ACTIVATED`, `T0=null`, `eligible_days=0`). 미개봉 미래 OOS(`PROSPECTIVE_SHADOW`) 및 M4 MBO/TradingView 플랫폼 런타임 일치성은 설계상 미확인(`UNCONFIRMED_BY_DESIGN`)으로 명확히 분리했다.
