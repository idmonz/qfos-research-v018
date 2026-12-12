# QFOS P0–P7 딥리서치 — 누적 알파 보존, 데이터 인프라 감사, Pre-Live 완성 로드맵

## 누적 전략을 다시 보면, 수익 난 방향성 후보는 분명 여러 개였다

먼저 사용자의 지적이 맞다. 최근 v0.4에서 CORE와 FUND를 중심으로 정리하면서 **과거에 비용 차감 후 양수였던 방향성·조건부 전략들을 지나치게 뒤로 밀어 놓았다.** 누적 연구에서 확인되는 후보는 T01/X01 두 개만이 아니다. 다만 서로 다른 기간·상품·비용·계좌회계에서 나온 수치를 하나의 동일 성과표처럼 취급하면 안 된다. 과거 보고서 자체도 T01, X01의 높은 CAGR이 통합 일별 원장이나 독립 검증을 거친 실거래 알파가 아님을 명시했다. fileciteturn0file0

핵심 누적 inventory를 다시 복원하면 다음처럼 보는 것이 맞다.

| Family / 모델 | 과거 관찰 | 현재 판정 |
|---|---:|---|
| **QF‑T01 30d Long/Cash** | 2022–25 CAGR 약 **45.54%** | 최우선 방향성 후보, 독립 재현 필요 |
| **QF‑X01 14d Cross-Sectional L/S** | 2022–25 CAGR 약 **27.57%** | 양수 후보지만 외부 반증 강함 |
| **QF‑P01 T/X 50:50 annual sleeve** | 2022–25 CAGR 약 **38.76%** | 통합 일별 포트폴리오 결과 아님 |
| **2024–25 T30 Long/Cash** | +46.99%, +26.93% 재구성 결과 | 강한 후보, spot 원형과 perp 변형 분리 필요 |
| **20d Breakout** | 2024 +33.71%, 2025 +1.78% | 조건부 방향성 후보 |
| **Long/Short/Cash 1x** | 2024 -4.73~-4.78%, 2025 +37.4%대 | regime satellite 후보 |
| **Long/Short/Cash 2x** | 2024 큰 손실, 2025 +50%대 | 레버리지 효과와 알파 분리 필요 |
| **Volatility sizing** | 2024 +11.08%, 2025 +24.20% 기록 | 독립 전략보다 risk overlay 후보 |
| **MR20 Z-score** | 2023–25 BTC 연도별 양수, 2025 네 자산 양수 | 2022 포함 4년 포트폴리오는 음수 |
| **Compression breakout** | 일부 자산·기간 양수 | 독립 breakout family로 재검증 |
| **Volume Shock** | Group A +4.32/+11.92%, Group B -38.96/+20.87% | 강한 regime·universe 의존 |
| **SHOCK-LONG / ALIGN** | 원형보다 tail risk 개선 관찰 | timing-fragile satellite |
| **Funding Cross-Section / FUND** | 2024 +19%대, 2025 음수; v0.4 A/B CAGR +9.27/+11.24% | 중요한 저상관 후보 |
| **Spot/Perp Carry** | 낮은 양의 수익, 저평가 변동성 | yield sleeve, 담보/청산 재검증 필수 |
| **Residual Momentum** | 2024 양수, 2025 약한 음수 | 상대가치 후보 |
| **Basis CS** | 일부 초기 양수 후 -40%대 손실 | 현 원형은 경제성 반증 |
| **Price/Funding Shock, Low Range** | 기간별 성과 뒤집힘 | standalone 탈락, 조건부 feature 후보 |

이 표가 중요한 이유는 **“양수 관찰”, “조건부 후보”, “경제성 반증”, “독립 재현”, “prospective 검증”, “실거래 승인”을 완전히 다른 상태로 관리해야 하기 때문**이다. v0.2에서도 119개 모델·변형을 기록하면서 독립 실거래 검증 완료 알파는 0개라고 구분했고, v0.1 통합 연구에서는 추세, 상대강도, 돌파, 평균회귀, Volume Shock, Funding CS, L/S/C 등 여러 family가 실제로 양의 구간을 보였다. fileciteturn0file5 fileciteturn0file14

특히 `T30 spot 원형`과 `T-PERP/v0.4`를 같은 모델로 합치면 안 된다. spot Long/Cash는 펀딩·청산이 없는 현물 계정이고, perp 변형은 funding, mark price, margin, liquidation path를 가진다. 마찬가지로 연도별 독립 sleeve reset 결과와 하나의 daily-netted account 결과도 별개 실험 계약이다. 과거 보고서에서 이 차이 때문에 같은 “추세” 이름 아래 숫자가 달라졌으며, v0.2도 CORE v0.1과 perp 기반 CORE가 동일하지 않다고 기록했다. fileciteturn0file5

외부 연구도 이 분리를 지지한다. 2026년 *Review of Asset Pricing Studies* 논문은 현실적 mark-to-market과 청산 위험을 넣으면 암호화폐 cross-sectional momentum의 증거가 크게 약해지는 반면 time-series momentum은 상대적으로 강하다고 보고했다. 따라서 X01은 버릴 이유는 없지만 T01과 같은 증거 등급을 줘서도 안 된다. citeturn137828search1

또 최신 perpetual-futures 연구는 170개 predictor 중 63개의 유의 전략이 결국 log-basis와 price-volume 계열 두 요인으로 상당 부분 설명된다고 보고한다. 즉 QFOS가 모델을 100개 보유해도 사실상 같은 위험 premium을 반복 보유할 수 있다. citeturn137828search0 2026년 *Crypto Factor Zoo*도 36개 crypto factor가 2~3개 추가 요인으로 크게 압축되고, 특히 liquidity 관련 변수가 반복적으로 선택된다고 보고한다. citeturn137828search2

따라서 향후 registry의 기본 단위는 **전략 이름이 아니라 economic family**여야 한다.

\[
\text{Model}
\rightarrow
\text{Economic Family}
\rightarrow
\text{Risk Driver}
\rightarrow
\text{Implementation Variant}
\rightarrow
\text{Evidence State}
\]

이 연구는 투자자문이 아니며, 여기서 언급한 과거 수익률은 미래 기대수익률이나 실거래 배분 권고가 아니다.

## 데이터 인프라 감사 — AWS·R2는 “있다”와 “여기서 읽었다”를 분리해야 한다

현재 ChatGPT 세션에서 사용자의 네 GitHub 저장소 `idmonz/quant_alpha_local_bootstrap`, `qfos_alpha_research_lab`, `qfos_research_evidence`, `btc_deterministic_trader`의 URL을 직접 열어 최신 HEAD를 확인하려 했으나 모두 이 웹 도구에서는 접근 실패했다. 따라서 **현재 commit SHA, AWS bucket 이름, R2 bucket 이름, object prefix, IAM policy, collector 최신 상태를 이번 세션에서 독립 확인했다고 주장할 수 없다.** citeturn919712view0turn919712view1turn919712view2turn919712view3

과거 QFOS 문서에는 Data Factory, Parquet/DuckDB, collector, evidence registry, paper execution, kill-switch 등의 구조가 이미 설계돼 있고, 이전 감사 기록에는 `planned / executed / validated` 상태 분리가 필요하다고 명시돼 있다. fileciteturn1file1 fileciteturn1file6 그러나 이것은 **객체 스토리지에 실제 데이터가 현재 존재하고 이 대화가 그것을 읽을 수 있다는 증거는 아니다.**

Cloudflare R2는 S3 호환 API를 제공하며, 표준 S3 SDK/CLI로 `ListObjectsV2`·`GetObject` 계열 읽기 작업을 할 수 있다. 접근에는 R2 자격증명이나 Cloudflare 인증이 필요하고, 최근 R2는 bucket/path에 scope를 제한할 수 있는 short-lived temporary credentials도 제공한다. citeturn911930search1turn911930search9 AWS S3 역시 `ListObjectsV2`에는 `s3:ListBucket`, object read에는 `s3:GetObject` 권한이 필요하다. citeturn861357search0

따라서 P0에서 **대규모 원자료를 ChatGPT로 복사할 필요는 없다.** 가장 안전하고 효율적인 접근은 기존 AWS/R2를 source of truth로 그대로 유지하고, 로컬/CI worker가 다음과 같은 작은 검증 산출물만 생성하도록 하는 것이다.

```text
data_manifest.json
dataset_catalog.parquet
coverage_report.json
hash_sample.json
schema.json
object_inventory_redacted.csv
replay_fixture.parquet
```

`data_manifest.json`에는 최소한 `provider`, `bucket_alias`, `prefix_alias`, dataset family, symbol, venue, instrument, first_ts, last_ts, rows, bytes, schema_version, object_count, sha256/Merkle root, collector commit을 넣는다. 실제 bucket 이름이나 private endpoint가 민감하면 alias로 바꿔도 된다.

AWS 쪽은 읽기만 필요하다면 `ListBucket`을 특정 prefix에 제한하고, 해당 prefix의 `GetObject`만 허용하는 최소권한 정책이면 충분하다. AWS 공식 문서는 S3 접근을 IAM policy의 principal/action/resource 조건으로 제한할 수 있음을 명시한다. citeturn861357search0turn861357search11 단일 manifest나 작은 replay fixture만 전달한다면 presigned GET URL이 더 적절할 수 있으며, S3 presigned URL은 bucket policy를 공개로 바꾸지 않고 시간 제한된 객체 접근을 제공한다. citeturn861357search2

R2도 같은 원칙을 적용할 수 있다. R2 공식 문서는 short-lived credentials를 특정 bucket·prefix 또는 특정 object path에 제한할 수 있다고 설명한다. citeturn911930search9 **Access key, secret, session token, presigned URL 자체는 보고서·GitHub·대화 기록에 영구 저장하면 안 된다.** 만약 이 ChatGPT 세션에 승인된 read-only connector가 없다면 Codex/로컬 worker가 manifest를 생성하고 그 manifest만 연구 증거로 전달하는 방식이 가장 안전하다.

P0의 핵심은 “전체 raw bytes를 이 채팅이 직접 다운로드했는가”가 아니다. 핵심은 **동일한 dataset identity를 다른 엔진이 독립적으로 재현할 수 있는가**다.

\[
DatasetID =
H(
\text{object hashes},
\text{schema},
\text{coverage},
\text{collector commit}
)
\]

v0.4의 13시점 pilot과 9/9 테스트는 좋은 시작이지만 전체 전략 원장의 독립 재현은 아니다. 따라서 `P0 complete`라고 선언하려면 적어도 T01, X01, FUND, MR20, Breakout, SHOCK를 대표하는 전체 기간의 원자료 identity와 position/order/funding/fee/NAV ledger가 다시 생성되어야 한다. 기존 문서도 전체 raw data와 full ledger가 빠져 있음을 명시했다. fileciteturn1file0

## P0–P2 — 경제성 검증을 다시 설계한다

P0은 전략을 고르는 단계가 아니라 **증거의 동일성을 보장하는 단계**다. 각각의 experiment는 다음 hash를 가져야 한다.

\[
ResultID =
SHA256(
DatasetID
\Vert
StrategySpec
\Vert
EconomicConfig
\Vert
CodeCommit
)
\]

실행 시간, hostname, retry count는 별도 `RunInstanceID`로 분리한다. 과거 QFOS 연구에서도 timestamp 같은 실행 metadata를 결과 hash와 섞지 말아야 하고, 데이터 0행·실험 0개·validator 미실행이면 `CLOSED`가 될 수 없도록 하는 contract가 이미 제안됐다. fileciteturn1file6

P1에서는 **CORE/FUND만 검증하지 않는다. 누적 candidate set 전체를 frozen spec으로 같은 accounting engine에 재실행**한다. 핵심 family는 T01, X01, MR20, BR20/Compression Breakout, L/S/C, FUND, Carry, SHOCK-LONG/ALIGN, Residual Momentum이며, Basis CS 원형과 Low Range 등은 negative control로 함께 둔다. 이때 2024~2026은 이미 반복적으로 연구에 노출된 구간이므로 “OOS”라는 이름을 붙이면 안 된다. fileciteturn0file14

각 후보의 P1 실험 계약은 동일해야 한다.

| 검증 축 | 고정 규칙 |
|---|---|
| Signal timing | 확정 시점 이후 주문, 추가 1-bar delay stress |
| Costs | 10/20/40bp + 실제 funding + 별도 slippage model |
| Universe | PIT eligible universe + 현재 A/B groups 별도 |
| Accounting | daily mark, exact instrument, collateral 분리 |
| Robustness | year, asset group, LOAO, regime, cost, lag |
| Concentration | top month/trade/asset contribution |
| Dependence | Pearson, rank, downside, tail co-loss |
| Multiple testing | global trial ledger → DSR/PBO |
| Failure gate | 비용·lag·universe 하나에만 의존하면 satellite 이하 |
| Promotion | replay hash + independent engine + frozen spec 필요 |

특히 X01은 외부 문헌에서 cross-sectional momentum이 liquidation과 fat tails에 매우 취약하다는 강한 반증이 있으므로, 단순 CAGR 재현만으로 P1을 통과시키면 안 된다. citeturn137828search1 `daily mark-to-market → maintenance margin → liquidation → funding → fee → NAV`의 path를 포함해야 한다.

FUND 역시 “funding 받는 전략”이라고 부르면 안 된다. 기존 연구에서 FUND 손익의 상당 부분은 상대가격 이동에서 나왔고, 2025와 2026의 성과 방향도 달랐다. 따라서 P1에서는

\[
R^{FUND}
=
R^{price\ spread}
+
R^{funding}
-
C^{trade}
-
C^{slippage}
-
C^{margin}
\]

으로 손익을 분리하고, funding rate signal이 실제 미래 spread convergence를 예측하는지 따로 검증해야 한다. 기존 보고서도 FUND를 순수 carry가 아니라 relative-value 전략으로 재분류하는 것이 맞다고 기록했다. fileciteturn0file14

P2에서는 기존 family와 경제적 payer가 다른 영역을 우선한다. 가장 연구 가치가 높은 것은 **옵션 VRP/skew/term structure, cross-venue funding/basis, dated-futures carry, OI/CVD/liquidation crowding, token unlock, liquidity provision, cross-asset spillover, on-chain exchange flow**다. 최근 BTC 옵션 연구는 Deribit option prices에서 VRP와 volatility-of-volatility 등 option-implied premium이 관찰되고 higher-order risk-neutral moments가 BTC 위험보상 정보에 기여한다고 보고한다. 이는 QFOS의 현 price/funding family와 경제적 발생원이 다를 가능성이 높다. citeturn137828search3turn137828search5

다만 첫 옵션 연구는 naked short-vol이어서는 안 된다. 먼저 **delta-hedged VRP measurement 또는 defined-risk spread**로 premium의 존재, hedge 비용, tail loss를 분해해야 한다. 옵션 데이터 수집 비용이 높거나 전체 chain history가 없으면 P2는 `NOT_EXECUTED_DATA_BLOCKED`로 기록해야지 백테스트가 된 것처럼 표현하면 안 된다.

Perpetual factor 쪽에서는 최신 연구가 basis와 price-volume 두 공통 요인의 중요성을 보여주므로, QFOS의 FUND·basis·taker-volume·liquidity factor가 서로 같은 원인을 중복 보유하는지 spanning test를 해야 한다. citeturn137828search0 factor zoo 연구에서 liquidity proxies가 반복적으로 살아남았다는 결과도 P2에서 bid-ask spread, turnover volatility, depth, flow 계열을 독립 family로 우선할 이유가 된다. citeturn137828search2

## P3–P5 — 포트폴리오와 Shadow를 연구 코드와 분리한다

P3는 “수익률 높은 전략 몇 개를 평균”하는 단계가 아니라 **모든 virtual strategy position을 하나의 executable portfolio로 변환하는 계층**이다. 동일 경제 family를 과도하게 중복 배분하면 T30, Donchian, compression breakout, SuperTrend가 사실상 하나의 trend bet가 될 수 있다. 최신 factor 연구들이 crypto alpha의 차원이 생각보다 작다는 점을 보여준 만큼, 전략별 cap뿐 아니라 family-level risk budget이 필요하다. citeturn137828search0turn137828search2

권장 구조는 다음과 같다.

\[
\max_{\mathbf w_t}
\mathbf w_t^\top\hat{\mu}_t
-\frac{\lambda}{2}\mathbf w_t^\top\hat{\Sigma}_t\mathbf w_t
-\gamma CVaR_{95,t}
-\eta\,Turnover_t
-\kappa\,Uncertainty_t
\]

하지만 복잡한 optimizer가 baseline보다 우월하다는 증거가 나오기 전에는 운영 기본값으로 사용하면 안 된다. 비교군은 반드시 `cash`, `equal family risk`, `inverse vol`, `fixed core`, `risk parity`, `soft-gate`까지 포함해야 한다. 과거 ABSTAIN hard gate는 exposure를 지나치게 줄여 경제적으로 실패했고, 기존 연구도 hard 0/1 gate 대신 confidence-weighted soft sizing을 후속 가설로 제안했다. fileciteturn1file7

`netting`은 오직 **동일 venue + 동일 account + 동일 instrument + 동일 contract + 동일 margin mode**에서만 executable netting으로 인정해야 한다. spot long과 perpetual short는 경제적 delta hedge일 수는 있어도 거래 자체가 상쇄되는 것은 아니다. 기존 model registry 감사에서도 이 점을 명시적으로 수정했다. fileciteturn0file6

P3 acceptance는 수익률보다 회계 일관성으로 잡는 것이 좋다. 모든 전략 position의 합과 portfolio target, order delta, fee, funding, spot inventory, perp margin, collateral reserve, realized/unrealized PnL이 매 시점 항등식으로 맞아야 한다. 12% vol target, 1.5x cap, 40:40:20, compression 0.7 같은 이전 값들은 **연구자가 임의 설정한 탐색값**이며 운영 정책으로 승격하면 안 된다.

P4는 기존 BTCUSDT 중심 shadow trader와 별개의 **multi-asset shadow portfolio**가 필요하다. 기존 문서의 execution layer는 paper trader, broker adapter, kill switch를 분리하도록 설계돼 있지만, 다자산 전략은 cross-position collateral, net/gross exposure, symbol-level order intents, funding events를 다뤄야 한다. fileciteturn1file3

Shadow에서 반드시 기록해야 할 것은 `signal_ts`, `decision_ts`, `order_intent_ts`, `market_snapshot_ts`, `sim_fill_ts`, expected/realized slippage, reject reason, duplicate suppression key, account-equity shadow, margin reserve, funding cashflow다. **Shadow에서는 실제 주문 제출 endpoint를 호출하면 안 된다.**

P5는 장애·운영 검증이다. 최소한 다음 상태를 재현해야 한다: exchange timeout, partial response, duplicate job, stale market data, reconnect, process restart, partial fill simulation, funding settlement during restart, corrupted manifest, clock drift, margin spike, liquidation proximity, repeated order intent. 기존 QFOS 설계는 daily/weekly loss, MDD breach, API error, spread widening, liquidity collapse, funding spike, abnormal slippage, regime shock 등을 kill-switch 조건으로 제안했다. fileciteturn1file3

여기서 중요한 운영 원칙은 **기존 single scheduled wake owner를 유지하고 두 번째 scheduler를 만들지 않는 것**이다. 새 research worker나 shadow worker는 현재 wake/control-plane에서 child job으로 실행돼야 한다. 동일 작업에는 deterministic idempotency key를 부여해 재시도 시 주문·artifact·trial이 중복 생성되지 않도록 해야 한다.

## P6–P7 — 진짜 OOS는 이제부터 시작된다

2022~2026 데이터는 이미 반복적으로 전략 설계, 파라미터 결정, 모델 선택에 사용됐다. 특히 2024~2026은 CORE/FUND/ADAPT/SHOCK/lag/ensemble 연구에서 여러 번 노출됐기 때문에 **향후 모델 선택 검증에 쓰더라도 진정한 holdout이라고 부를 수 없다.** 이 점은 기존 연구가 이미 명확히 인정했다. fileciteturn0file14

P6에서는 하나의 frozen candidate portfolio를 만든 뒤 code/spec/hash를 고정한다.

```text
freeze_manifest:
  model_specs
  family_caps
  risk_rules
  execution_rules
  universe_rules
  cost_model
  code_commit
  data_schema_version
  freeze_timestamp
```

그 이후에는 prospective shadow 결과를 변경 없이 누적한다. tuning이 필요하면 기존 candidate의 결과를 수정하는 대신 새로운 version ID를 생성하고 prospective clock을 다시 시작한다. 이 단계에서 관측해야 할 것은 수익률 하나가 아니라 expected-vs-realized turnover, slippage, funding, drawdown, tail correlation, strategy activation rate, data gaps, shadow reconciliation이다.

P7은 독립 검토다. Pre-Live Review에서 필요한 것은 “백테스트 CAGR이 몇 %였나”가 아니라 **증거 체인이 끊기지 않았는가**다.

Shadow-ready는 다음 수준이다.

\[
\text{Reproducible}
\land
\text{Costed}
\land
\text{Risk Engine Pass}
\land
\text{No Live Order Capability}
\]

Live-ready는 훨씬 더 높다.

\[
\text{Shadow-ready}
\land
\text{Prospective Evidence}
\land
\text{Margin/Liquidation Validation}
\land
\text{Operational Resilience}
\land
\text{Independent Review}
\land
\text{Explicit User Approval}
\]

현재 QFOS는 **Shadow-ready도 부분 완료 상태이며 Live-ready는 아니다.** 승인된 실거래 알파는 여전히 0개다. 이 상태를 낮게 평가할 필요는 없지만, `research-positive`를 `live-approved`로 바꾸는 순간부터 증거 기준이 완전히 달라져야 한다.

## Codex용 dependency DAG와 재현 계약

Codex에 한 번에 넘길 작업은 새 거대 시스템을 만드는 것이 아니라 다음 DAG를 따라 기존 repo에 최소 변경으로 통합하는 형태가 적절하다.

```text
P0-A Storage Audit
    ↓
P0-B Manifest + Schema + Hash Identity
    ↓
P0-C Independent Replay Contract
    ↓
P1-A Cumulative Candidate Registry Freeze
    ↓
P1-B Common Accounting Replay
    ├─ T01
    ├─ X01
    ├─ MR20
    ├─ Breakout / Compression
    ├─ L/S/C
    ├─ FUND
    ├─ Carry
    └─ SHOCK
    ↓
P1-C Robustness / DSR / PBO / LOAO / Lag / Cost
    ↓
P2 New Family Research
    ↓
P3 Multi-Asset Portfolio Engine
    ↓
P4 Multi-Asset Shadow
    ↓
P5 Failure / Reconnect / Reconciliation
    ↓
P6 Frozen Prospective Shadow
    ↓
P7 Independent Pre-Live Review
```

재현 계약은 단순하다. `data_manifest + strategy_spec + economic_config + code_commit`가 같으면 **daily position, order intent, fee, funding, NAV, metrics hash가 같아야 한다.** 다르면 `REPRODUCIBILITY_FAIL`이다. validator를 실행하지 않았으면 `VALIDATED`가 될 수 없고, 데이터가 0행이면 즉시 `FAILED_INFRA`다. 음의 순손익은 정상적인 `CLOSED + ECONOMIC_FAIL`이어야 한다. 이 상태 분리는 기존 QFOS 실행 계약 연구에서도 이미 제안된 방식이다. fileciteturn1file6

AWS/R2 데이터가 실제로 이미 축적되어 있다면 Codex의 첫 작업은 재수집기가 아니라 **기존 catalog/manifest를 찾고 reuse하는 것**이어야 한다. GitHub 코드에서 bucket/prefix를 확인할 수 있다면 먼저 read-only inventory만 수행하고, object content가 필요할 때는 로컬/CI worker가 hash/coverage를 산출하도록 한다. R2는 S3-compatible client를 사용할 수 있고, AWS와 R2 모두 최소권한 read access나 단기 access 방식이 가능하다. citeturn911930search1turn911930search9turn861357search2

이번 세션에서는 해당 GitHub 저장소와 AWS/R2 object를 실제로 열지 못했으므로 **최신 commit, bucket, key convention, coverage, hash 상태는 아직 미확인**이다. 이 blocker를 숨기면 안 된다. 반대로 전체 raw data가 이 채팅에 직접 들어오지 않더라도, 로컬/CI worker가 위 재현 계약에 맞는 sanitized evidence를 생성한다면 P0는 충분히 진행할 수 있다.

## 최종 연구 판단

현재 QFOS의 방향을 `CORE + FUND` 두 개로 좁히는 것은 너무 이르다. 지금까지의 누적 증거를 기준으로 보면 연구해야 할 핵심 pool은 **T01 time-series trend, X01 relative momentum, FUND relative value, MR20 low-frequency mean reversion, Breakout/Compression, conditional L/S/C, SHOCK variants, Carry**까지 유지하는 것이 합리적이다. 다만 이들 중 Basis CS 원형처럼 명백하게 나쁜 결과가 반복된 모델은 benchmark/negative-control 역할만 유지해야 한다. fileciteturn0file14

동시에 전략 수를 늘리는 것 자체가 목적이 되어서는 안 된다. 최신 perpetual 및 crypto factor 연구는 많은 전략이 소수의 basis·price-volume·liquidity 요인으로 압축된다는 증거를 보여주므로, **QFOS의 성과 목표는 “100개 전략”이 아니라 “서로 다른 payer를 가진 몇 개의 재현 가능한 economic family”**가 되어야 한다. citeturn137828search0turn137828search2

따라서 가장 현실적인 Pre-Live 목표는 높은 백테스트 CAGR 하나를 찾는 것이 아니라, **방향성 trend + relative value funding + selective mean-reversion/event + defensive carry + 새 독립 family 하나 이상**을 동일 원장과 동일 위험 기준에서 검증하고, 실패한 시기에는 Cash가 정상적인 상태가 되도록 만드는 것이다.

현재 상태를 한 줄로 표현하면 다음과 같다.

\[
\boxed{
\text{다수의 수익 후보 존재}
\;\neq\;
\text{실거래 승인 알파 존재}
}
\]

하지만 이전과 달리 무엇을 검증해야 하는지는 상당히 명확해졌다. 가장 중요한 다음 진전은 추가 모델 아이디어가 아니라 **기존 AWS/R2 증거를 P0 재현 계약에 연결하고, 누적 후보 전체를 하나의 deterministic accounting engine에서 다시 돌리는 것**이다. 그 결과가 나오면 P3 이후의 portfolio/shadow 계층은 훨씬 덜 추측적으로 설계할 수 있다.