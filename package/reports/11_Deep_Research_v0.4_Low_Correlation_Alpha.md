# QFOS v0.4 심층 연구 — 저상관 독립 수익원 발굴과 기존 알파의 재설계

Role: 퀀트 연구 총괄 · Alpha Research System Architect

## 현재 연구 상태와 v0.3 감사

이번 연구에서 첨부된 `QFOS_Research_v0.3(1).zip`은 현재 런타임에서 실제로 열어 확인했다. ZIP에는 `REPORT_KO.md`, `ROOT_CAUSE_AND_RESEARCH_CONTRACT_KO.md`, `archive/DEEP_RESEARCH_V03.md`, 기존 v0.2 원본 ZIP, `replay_hedge.py`, 두 개의 실험 CSV, `model_delta.json`, `run_manifest.json` 등을 포함한 11개 항목이 들어 있었다. v0.3 실행 manifest는 상태를 `EXECUTED_EXPLORATORY_EVIDENCE_INCOMPLETE`로 기록하고 있으며, 2025-01-01부터 2026-12-01 직전까지 BTC·ETH·SOL·BNB Binance USD-M perpetual을 대상으로 48개 allocator/hedge 셀을 실행했지만 `raw_data_hash=null`, `full_ledger=null`, 실제 유지증거금·ADL·order-book 모델 미구현, 실제 데이터 Python 독립 replay 미실행, promotion denied로 명시한다. 이 구분은 Evidence-First 계약의 방향과 일치하며, 기존의 “프로세스 종료 = 연구 완료” 문제를 반복하지 않는 중요한 개선이다. 기존 심층보고서도 QFOS에서 실행 상태와 경제성·검증·배포 상태를 분리해야 한다는 원칙을 강조했다. fileciteturn0file0

현재 핵심 전략들은 여전히 **검증된 알파가 아니라 탐색적 양성 후보**다. v0.3 내부에서도 X01은 `EXPLORATORY_EXTERNAL_CONTRADICTION_PENDING`, FUND는 `REGIME_DEPENDENT`, SHOCK는 `EXPLORATORY_TIMING_FRAGILE`, ABSTAIN 계열은 `ECONOMIC_NEGATIVE`로 관리된다. 이는 매우 적절하다. 기존 2024~2026 앙상블 연구에서도 추세와 상대강도는 좋은 기간이 있었지만 2026년에 거의 정체되었고, 반대로 이전에는 약했던 FUND가 강해지는 현상이 관찰됐다. fileciteturn0file10

이번 자료조사에서 가장 중요한 외부 반증은 횡단면 상대강도 X01이다. 2026년 발표된 암호화폐 모멘텀 연구는 실제 거래비용·일별 mark-to-market·청산 위험을 반영하면 cross-sectional momentum의 증거가 크게 약해지는 반면 time-series momentum은 상대적으로 더 강하다고 보고한다. 따라서 X01의 과거 양수 결과가 틀렸다는 뜻은 아니지만, **X01이 실제로 독립적인 횡단면 알파인지, 아니면 특정 샘플·생존자 유니버스·funding·tail path의 산물인지**를 재검증해야 한다. fileciteturn0file0

또 하나의 중요한 외부 업데이트는 perpetual factor 구조다. 최근 *Anatomy of Cryptocurrency Perpetual Futures Returns*는 170개 predictor 중 63개의 유의한 전략이 결국 log-basis와 price-volume 성격의 두 공통요인으로 상당 부분 설명된다고 보고한다. 즉 수십 개 전략 이름을 보유해도 실제로는 같은 경제 메커니즘을 반복 보유할 수 있다. citeturn547606search3 같은 방향에서 2026년 *Crypto Factor Zoo* 계열 연구도 다수 팩터가 소수의 공통요인으로 압축될 수 있음을 보여준다. 따라서 v0.4에서는 “전략 개수”가 아니라 **경제적 수익원 family의 개수**를 핵심 KPI로 삼아야 한다. fileciteturn0file0

현재 가장 중요한 결론은 다음과 같다.

> QFOS의 다음 돌파구는 기존 T/X 전략의 파라미터를 더 미세하게 조정하는 데서 나올 가능성보다, **옵션 변동성 위험 프리미엄·perp basis/funding 구조·market making/liquidity provision·event-driven supply shock·microstructure/event-time reversal**처럼 현재 CORE와 경제적 원인이 다른 전략군을 실제 비용 후 검증하는 데서 나올 가능성이 더 높다.

낮은 상관관계는 아직 **가설**이다. 어떤 후보도 같은 비용 차감 일별 원장에서 CORE·T·X·FUND와 비교하기 전에는 “저상관 알파”라고 부르지 않는다.

## 저상관 신규 알파 후보의 우선순위

외부 논문, 거래소 규칙, 공개 코드, 실무 연구를 종합하면 v0.4에서 우선 검증할 후보는 아래와 같다. 우선순위는 기대수익률 예측이 아니라 **경제적 메커니즘의 독립성 × 데이터 접근성 × 비용 후 검증 가능성 × 기존 전략과의 예상 중복도** 기준이다.

| 우선순위 | 신규 family | 핵심 payer / 경제적 원리 | CORE 대비 예상 독립성 | 현재 증거 |
|---|---|---|---|---|
| A+ | Options VRP / skew / term structure | tail insurance 수요 | 매우 높음 | 강한 외부 근거, QFOS 미실증 |
| A+ | Cross-venue funding/basis | venue fragmentation·funding demand | 높음 | 최근 논문에서 유망, 실행위험 큼 |
| A | PERP3 basis–funding–spot valuation | perp 특유 가격구조 | 높음 | peer-reviewed 최신 연구 |
| A | Liquidity provision / market making | spread·inventory risk premium | 매우 높음 | 메커니즘 강함, LOB 필수 |
| A | Token unlock / scheduled supply shock | 예정된 공급 증가 | 높음 | 이벤트 연구 근거, 데이터 품질 중요 |
| A− | SHOCK event-time / liquidity void | 강제 flow 후 reversion/continuation | 중간~높음 | 기존 SHOCK 개선 가능 |
| B+ | Volatility compression breakout | 변동성 regime 전환 | 중간 | T와 일부 중복 가능 |
| B+ | Intraday macro/session risk | 시간대·예정 이벤트 위험 프리미엄 | 높음 | 방향 예측보다 risk-state에 강점 |
| B | Cross-asset / spot-perp lead-lag | 정보 전파 지연 | 중간~높음 | horizon 짧고 구조 변화 위험 |
| B | On-chain / exchange flow | chain→exchange supply/demand | 높음 | 데이터 비용·timestamp 난이도 |
| C | Pure calendar anomaly | 반복적 seasonality | 높음 | 최근 연구 간 결과 불일치 |

옵션 영역이 가장 강력한 독립 family 후보다. 2026년 BTC 옵션 연구들은 Deribit 옵션에서 variance risk premium, volatility-of-volatility, option-implied risk premia가 측정 가능하고 regime에 따라 변한다는 증거를 보고한다. citeturn264130search0turn264130search2 다만 이는 “항상 옵션 매도”의 근거가 아니다. 다른 2026년 연구는 variance risk premium을 단순 harvestable carry가 아니라 crash-conditional downside premium으로 해석하며, 옵션 매도는 tail에서 장기간의 수익을 한 번에 반납할 수 있다. citeturn264130search19 따라서 QFOS에서 첫 옵션 실험은 naked short-vol이 아니라 **defined-risk 또는 delta-hedged VRP measurement**가 되어야 한다.

옵션 데이터 접근성도 현실적이다. Deribit은 공개 API와 역사 trade/instrument endpoint를 제공하며 과거 데이터 연구를 지원하지만, 2026년 12월 10일부터 `history.deribit.com`의 private API는 중단됐고 public endpoint도 현재 마지막 2년만 유지되며 향후 종료 예정이라고 공지했다. 따라서 v0.4가 옵션 연구를 실제 자산으로 만들려면 지금부터 public historical data를 immutable raw archive로 저장해야 한다. citeturn497571search4turn497571search5turn497571search11

두 번째 우선 family는 **cross-venue perpetual funding/basis**다. 단일 Binance 내부 FUND와 달리, 최근 연구는 Hyperliquid와 Binance/Bybit 같은 거래소 사이에서 구조적인 funding 차이가 존재할 수 있으며 static cross-venue spread가 비용 이후에도 유지될 가능성을 보고한다. 다만 이 결과는 아직 QFOS 재현 결과가 아니며, 거래소·counterparty·withdrawal·margin·basis divergence 위험을 가진다. citeturn547606search21 별도의 2026 Digital Finance 연구도 CEX–DEX funding arbitrage를 사실상 basis trade로 취급하며 leverage limits와 venue uncertainty를 핵심 위험으로 모델링한다. citeturn547606search11turn547606search26 즉 “높은 funding을 short하고 낮은 funding을 long”만으로는 충분하지 않고, **funding persistence + cross-venue basis path + cost + collateral + venue failure**를 하나의 P&L 원장으로 합쳐야 한다.

세 번째는 perpetual 자체의 factor 구조다. 2026년 *PERP3*는 perpetual expected return을 common funding anchor, perpetual–spot basis, spot valuation의 세 상태로 설명하고, 고정 설계 OOS에서 basis가 강한 negative pricing characteristic, spot valuation이 강한 positive characteristic이라고 보고한다. citeturn497571search7turn547606search31 이전 2023 futures 연구도 basis가 momentum보다 강한 cross-sectional predictor였다고 보고한다. citeturn547606search2 QFOS의 기존 A02가 실패했다고 “basis는 안 된다”고 결론 낼 수 없는 이유다. 기존 A02는 단순 rank이므로, v0.4에서는 **basis 수준·변화·funding anchor·spot valuation을 분리한 factor model**을 재검증해야 한다.

네 번째는 liquidity provision이다. 이 family는 방향성 추세와 가장 다른 수익원 중 하나다. `hftbacktest`는 실제 crypto L2/L3, queue position, latency, limit-order fill을 반영하는 공개 backtester를 제공한다. citeturn264130search6 공개 market-making 연구 저장소 중에는 Binance order-book 데이터로 queue-position fill, latency, Avellaneda–Stoikov/GLFT quoting, order-book imbalance, spread capture·adverse selection·inventory·fee attribution까지 분리하는 구현도 확인된다. citeturn264130search9 실전 연구에서도 maker/taker 선택과 queue position이 결과를 크게 좌우한다는 증거가 있다. citeturn264130academia60 따라서 bar OHLC 백테스트로 MM을 테스트하는 것은 금지해야 한다.

다섯 번째는 token unlock 및 supply shock다. 2026년 52개 Binance-listed unlock event를 분석한 preliminary paper는 52개 중 46개 이벤트에서 72시간 수익이 음수였다고 보고하지만, 표본이 작고 일부 후속 패턴은 사후 발견이며 저자도 prospective replication이 필요하다고 명시한다. citeturn497571search10 따라서 이것은 강력한 “확정 숏 전략”이 아니라 **사전 공개된 이벤트 날짜를 이용해 point-in-time event study를 만들 수 있는 유망 후보**다. BTC beta hedge와 borrow/funding availability를 반영한 상대수익 연구가 적절하다.

## 기존 전략의 개선 방향

### X01 — 상대강도는 “수익률”보다 위험 분해부터

X01의 다음 단계는 더 많은 lookback mutation이 아니다. v0.3에서 60/120일 BTC overlay hedge가 전체적으로 제한적인 효과만 보였고, 원본 X01의 실현 BTC beta 자체가 크지 않았다는 결과가 이미 있다. 따라서 개선 방향은 “beta를 더 정확히 제거”가 아니라 **X01 P&L이 실제 무엇에서 나왔는지를 분해하는 것**이다. 기존 보고서도 X01을 가격 P&L, funding, beta, idiosyncratic residual, 자산별 contribution, 월별 concentration, liquidation path로 나누는 `R-X01-DECOMP`를 우선 실험으로 제안했다. fileciteturn1file7

v0.4에서 X01은 최소 다음 네 가지 진단을 통과해야 한다. 첫째, point-in-time universe로 신규 상장·상장폐지를 포함해 survivorship bias를 제거한다. 둘째, mark-price 기준 유지증거금과 liquidation path를 시뮬레이션한다. Binance는 liquidation을 Last Price가 아니라 Mark Price와 maintenance-margin tier로 판단하며, position size가 커지면 요구 유지증거금과 허용 leverage가 달라진다. citeturn497571search1turn497571search2 셋째, 수익을 long leg, short leg, funding, cross-sectional spread, market beta로 분해한다. 넷째, 최고 5개월 제거 같은 사후 stress뿐 아니라 **monthly block bootstrap과 leave-one-asset-out**을 적용한다.

외부 연구가 CSMOM의 약화를 지적하므로, X01 승격 기준은 단순 양수 CAGR이 아니다. 동일 위험의 TSMOM/CORE 대비 **idiosyncratic residual return > 0**, 20bp 비용 스트레스 양수, tail에서 liquidation 없음, 자산 한 개 제거 후에도 경제성 유지, prospective period에서 재현이 필요하다.

### SHOCK — 일봉 반전에서 event-time classification으로

기존 SHOCK-LONG/ALIGN에서 가장 중요한 발견은 높은 수익률이 아니라 **하루 지연 시 성과가 거의 사라질 정도로 timing-sensitive했다는 것**이다. 이 결과는 SHOCK를 일봉 전략이 아니라 intraday event study로 다시 정의해야 함을 의미한다. fileciteturn0file1

최근 연구는 order-flow imbalance와 crypto short-horizon returns 사이에 예측 관계가 있음을 보여주지만, 연구자가 반복적인 robustness 문제를 발견한 사례도 있다. citeturn547606search23turn547606search34 또 liquidity void가 언제 mean reversion으로 이어지는지를 직접 연구하는 2026 paper도 등장했다. citeturn547606search35 반면 liquidation cascade 연구는 모든 event에서 동일한 선행 패턴이 나타나지 않으며, 일부 taker-flow variance compression 같은 특성만 여러 사건에 공통적으로 남았다고 보고한다. citeturn264130academia61

따라서 v0.4 SHOCK의 핵심은 다음 binary decision이 아니다.

\[
\text{large move} \Rightarrow \text{fade}
\]

대신 사건을 다음과 같이 분류한다.

\[
E_t =
f(
r,\,
RV,\,
OI,\,
\Delta OI,\,
OFI,\,
CVD,\,
taker\ imbalance,\,
liquidation,\,
spread,\,
depth,\,
funding,\,
basis
)
\]

그 후 `continuation`, `reversal`, `no-trade`의 조건부 기대값을 1m/5m/15m/1h horizon에서 따로 측정한다. 이 단계에서는 ML을 먼저 쓰지 않는다. 가장 단순한 event bins와 logistic/ridge model부터 시작한다.

### FUND — 펀딩 전략이 아니라 basis–funding relative value family로 재분류

기존 연구에서 FUND의 2026 수익 상당 부분이 funding 수취 자체보다 상대가격 움직임에서 나왔다. 따라서 FUND라는 이름은 경제적 메커니즘을 잘못 설명한다. v0.4에서는 이를 `PERP-RV` family로 재분류해야 한다.

Binance funding은 `Nominal Value × Funding Rate`로 계산되고 기본 8시간 주기를 사용하지만, 극단적 시장에서 funding interval이 바뀔 수 있으며 실제 fee 발생 시각에도 약간의 deviation이 있을 수 있다. funding이 position margin에서 빠지면 liquidation price 자체가 나빠질 수도 있다. citeturn497571search0 따라서 8시간을 하드코딩하거나 funding을 NAV 외부의 단순 cashflow로 처리하는 백테스트는 금지해야 한다.

v0.4에서는 세 개의 distinct sleeve로 나눠야 한다.

\[
\text{FUND-PERSIST}:
E[F_{t+H}] - C > 0
\]

\[
\text{BASIS-RV}:
E[\Delta basis_{t:t+H}] + E[F] - C > 0
\]

\[
\text{PERP3-CS}:
Score =
a\cdot fundingAnchor
+b\cdot basis
+c\cdot spotValuation
\]

세 모델을 분리해야 funding 자체의 edge와 relative-price edge를 혼동하지 않는다.

### T30 / CORE — 압축 돌파는 mutation이 아니라 독립 대조군으로

Volatility Compression Breakout은 T30의 단순 필터로 붙이면 안 된다. 변동성 압축 후 expansion을 거래하는 모델은 추세와 일부 상관될 수 있지만 발생 조건이 다르므로 독립 sleeve로 먼저 평가해야 한다. 외부 공개 연구에서 Donchian/ATR 기반 breakout 실험들이 계속 연구되고 있으나, 특정 성과를 QFOS 결과로 가져와서는 안 된다. citeturn547606search30

사전등록 기본형은 다음 정도로 단순화하는 것이 좋다.

\[
Compression_t =
\frac{RV_{10,t}}{RV_{60,t}} < q
\]

\[
Long:
Compression_{t-1}=1
\land C_{t-1}>HH_{20,t-2}
\]

\[
Short:
Compression_{t-1}=1
\land C_{t-1}<LL_{20,t-2}
\]

q는 training period에서 사전 고정하고, validation에서 재튜닝하지 않는다. baseline은 compression 없이 동일 Donchian breakout이다. 목적은 “수익이 좋은가”보다 **compression 조건이 breakout의 비용 차감 기대값을 실제로 개선하는가**다.

### HMOE — Hard Gate를 버리고 confidence-weighted sizing으로

ABSTAIN은 너무 보수적이어서 실제 gross exposure가 거의 없어졌고 경제적으로 실패했다. 이 실패는 중요한 정보다. “통계적 확신이 낮으면 전략을 0으로 만든다”는 규칙이 잘못됐을 가능성이 크다.

Soft Gate는 다음처럼 단순하게 정의할 수 있다.

\[
z_{k,t}
=
\frac{\hat{\mu}_{k,t}}
{\widehat{SE}_{k,t}}
\]

\[
g(z)=
\operatorname{clip}
\left(
\frac{z-z_0}{z_1-z_0},
0,1
\right)
\]

\[
w_{k,t}
=
w^{base}_{k,t}\cdot g(z_{k,t})
\]

즉 신뢰도가 낮을수록 0/1 gate가 아니라 연속적으로 노출을 축소한다. 그러나 이 모델 역시 CORE, equal-weight, inverse-vol, risk parity보다 복잡하므로 **단순 대조군을 risk-match한 뒤** 경제성을 비교해야 한다.

## “낮은 상관관계”를 검증하는 계약

QFOS v0.4에서는 앞으로 신규 전략을 단순 Pearson 상관 하나로 평가하지 않는다. 기존 연구에서 T와 X의 correlation 0.168 같은 숫자는 유용하지만, 시장 붕괴 때 동시에 손실이 난다면 평균 상관이 낮다는 사실은 포트폴리오 보호에 충분하지 않다. fileciteturn0file10

모든 전략은 동일한 **비용 차감 일별 P&L ledger**로 정렬한 뒤 다음을 계산해야 한다.

\[
\rho^{P}_{ij}
=
Corr(r_i,r_j)
\]

\[
\rho^{S}_{ij}
=
Corr(rank(r_i),rank(r_j))
\]

그리고 rolling 30/90/180일 Pearson·Spearman을 모두 기록한다. 상관 분포의 평균만이 아니라 95백분위와 최악 구간을 본다.

tail dependence는 다음처럼 정의한다.

\[
\lambda_L(q)
=
P(r_i<Q_i(q)\mid r_j<Q_j(q))
\]

특히 \(q=5\%\), \(10\%\)에 대해 CORE가 하위 tail에 있을 때 신규 sleeve도 동시에 손실인지 측정한다.

drawdown overlap은

\[
DO_{ij}
=
\frac{
\#\{t:DD_{i,t}>d_i,\ DD_{j,t}>d_j\}
}{
\#\{t:DD_{i,t}>d_i\ \lor\ DD_{j,t}>d_j\}
}
\]

로 기록한다.

factor residual correlation은 BTC/market return, volatility, basis, funding, liquidity 공통요인을 제거한 잔차 사이에서 다시 계산한다.

\[
r_{k,t}
=
\alpha_k+\beta_k^\top F_t+\epsilon_{k,t}
\]

\[
\rho^{res}_{ij}
=
Corr(\epsilon_i,\epsilon_j)
\]

포트폴리오에서 진짜 중요한 것은 correlation보다 **marginal utility**다.

\[
\Delta CVaR_i
=
CVaR(P+w_i)
-
CVaR(P)
\]

\[
\Delta U_i
=
E[r_{P+i}]
-\frac{\lambda}{2}Var(r_{P+i})
-\gamma CVaR_{95}(P+i)
-C_i
-
U_i^{estimation}
\]

신규 알파는 단독 Sharpe가 약간 높다는 이유가 아니라, **기존 CORE에 추가했을 때 동일 ex-ante 위험에서 OOS utility를 개선하는지**로 승격한다.

v0.4의 저상관 승격 기준은 다음처럼 고정하는 것이 좋다.

- 비용 후 독립 기대수익이 양수여야 한다.
- risk-matched CORE 대비 portfolio Sharpe 또는 utility 개선이 있어야 한다.
- 하락장/급반등/tail에서 correlation이 폭증하여 분산효과가 사라지지 않아야 한다.
- 평균 상관이 낮더라도 두 전략의 손실시점이 겹치면 승격 금지.
- correlation 개선을 위해 수익을 크게 희생한 X01-BETA와 같은 변형은 탈락.
- OOS에서 incremental MDD 또는 CVaR을 악화시키면서 CAGR만 올리는 후보는 레버리지 승격 금지.

## v0.4 실행 실험군

이번 자료조사 단계에서는 신규 시장 백테스트 수익률을 생성하지 않았다. 현재 2022~2026 데이터는 이미 반복적으로 관찰된 구간이므로, 여기서 계속 파라미터를 바꾸고 “OOS”라고 부르는 것은 연구 품질을 악화시킨다. 실제 v0.4 경제성 실험은 아래 사전등록을 고정한 뒤 실행해야 한다. 따라서 이번 pass의 `economic_execution_status`는 **EXECUTION_INCOMPLETE**, `research_status`는 **SOURCE_RESEARCH_COMPLETE / SPEC_READY**로 구분한다.

가장 먼저 실행할 여섯 실험은 다음과 같다.

1. **R-X01-DECOMP**  
   기존 X01을 그대로 고정하고 price, funding, asset contribution, beta, idiosyncratic residual, turnover, liquidation/margin path를 분해한다. 신규 lookback mutation은 금지한다. 비교군은 T30과 Cash다.

2. **R-VOLBREAK-REP**  
   volatility compression breakout 원형을 하나만 고정한다. BTC/ETH → 동일 spec SOL/BNB 순으로 교차 적용하며, compression 없는 breakout을 paired control로 둔다. 10/20/40bp 비용 스트레스와 1-bar delay를 필수로 한다.

3. **R-SHOCK-EVENT**  
   1m/5m 데이터를 이용해 대형 return shock을 event timestamp로 고정하고, OI·taker imbalance·CVD·liquidation·spread/depth를 **신호 직전 정보만** 사용하여 event type을 분류한다. 진입 horizon은 1/5/15/60분으로 사전 제한한다. 동일 event를 여러 parameter grid로 재사용할 경우 하나의 trial family로 DSR accounting한다.

4. **R-PERP3**  
   funding anchor, basis, spot valuation 세 feature를 명시적으로 분리한다. raw FUND, raw basis, PERP3 composite를 같은 point-in-time universe에서 비교한다. 실제 funding interval과 mark price를 사용하고, Binance margin tier를 적용한다. Binance 공식 문서상 funding interval과 maintenance rules는 contract별·시장상황별로 변할 수 있으므로 데이터 시점별 parameter snapshot이 필요하다. citeturn497571search0turn497571search2

5. **R-VRP-01**  
   Deribit BTC 옵션에서 7–30일 maturity를 대상으로 option-implied variance와 이후 realized variance 차이를 측정한다. 첫 단계에서는 trade하지 않고 VRP의 sign·persistence·regime dependence만 측정한다. 두 번째 단계에서 delta-hedged defined-risk spread를 테스트한다. naked short strangle은 baseline조차 금지한다. 옵션 연구들은 crypto의 heavy tails와 skew가 단순 diffusion-based 옵션 매도 가정을 훼손할 수 있음을 지적한다. citeturn264130search23

6. **R-MM-01**  
   Binance BTCUSDT 한 종목만 사용하여 L2/L3 replay에서 passive symmetric MM, inventory-aware GLFT/Avellaneda–Stoikov, imbalance-aware quote 세 모델을 비교한다. spread capture, adverse selection, inventory P&L, fee/rebate를 완전히 분해한다. bar backtest 금지. `hftbacktest`의 queue/latency model을 독립 엔진 후보로 사용할 수 있다. citeturn264130search6turn264130search9

이 여섯 실험 외의 token unlock, cross-venue basis, on-chain flow, calendar/session은 **다음 wave**로 둔다. 특히 calendar effect는 연구 결과가 서로 엇갈린다. 2024 연구는 robust return seasonality를 거의 찾지 못했지만, 2026 hourly 연구는 일부 요일의 제한된 시간대에서 abnormal returns를 보고한다. citeturn547606search5turn547606search1 따라서 calendar는 standalone alpha보다 execution/risk overlay로 먼저 다루는 것이 보수적이다.

반면 scheduled macro event는 방향성보다 변동성 상태 예측에 쓸 근거가 있다. 2021~2026 FOMC 발표를 분석한 연구는 발표 직후 한 시간의 BTC/ETH 절대수익률과 거래량이 평상시보다 크게 증가했다고 보고한다. citeturn547606search7 따라서 “FOMC 때 long/short”보다 **FOMC 전후 leverage budget 감소, breakout/MM quote widening** 같은 risk-state 변수로 먼저 활용하는 편이 적절하다.

lead-lag도 유사하다. 최근 연구는 BTC·ETH spot/perpetual의 volatility leadership가 horizon·exchange에 따라 달라지고, Binance가 다른 venue와 다른 역할을 보일 수 있음을 보고한다. citeturn497571search8 이는 고정된 “perp가 spot보다 먼저 움직인다” 규칙을 위험하게 만든다. QFOS에서는 state-dependent lead-lag를 실행 개선 feature로 우선 사용하고, 독립 알파로 승격하려면 OOS latency와 비용 후 효과가 필요하다.

## 최종 v0.4 연구 판정

지금까지 QFOS는 중요한 단계에 도달했다. 과거에는 “모델을 많이 만든다”가 연구의 중심이었다면, 이제는 **서로 다른 payer와 경제 메커니즘을 가진 몇 개의 알파 family를 실제 비용 후 독립적으로 검증하는 단계**로 넘어가야 한다.

현재 가장 강한 연구 우선순위는 다음 순서다.

**첫째, X01·T·CORE의 진짜 수익원을 해부한다.** 기존 성과를 전제로 두지 않는다.

**둘째, 옵션 VRP와 market making을 새 독립 축으로 연다.** 두 전략군은 현재 QFOS의 방향성·횡단면 price alpha와 경제적으로 가장 멀리 떨어져 있다. 옵션 연구는 tail-risk premium을, MM은 liquidity provision premium을 거래한다. citeturn264130search0turn264130search6

**셋째, FUND를 PERP3형 basis–funding–spot valuation family로 재설계한다.** 최신 perpetual asset-pricing 연구는 basis가 구조적으로 중요한 특성임을 반복해서 보여준다. citeturn497571search7turn547606search2

**넷째, SHOCK를 일봉 반전에서 event-time microstructure 모델로 바꾼다.** 기존의 하루 지연 취약성은 실패가 아니라, 전략 horizon이 잘못 정의되었다는 정보다. fileciteturn0file1

**다섯째, HMOE의 목적은 가장 수익이 좋은 전략을 찾아 갈아타는 것이 아니라, 각 family의 조건부 기대수익과 tail dependence를 감안하여 위험 예산을 바꾸는 것이다.** Hard ABSTAIN은 실패했으므로 Soft Gate는 반드시 CORE·equal-weight·risk parity와 동일 위험으로 비교한다.

이번 조사에서 **새로 검증 완료된 실거래 알파 수는 여전히 0개**다. 하지만 다음 연구 공간은 이전보다 훨씬 명확해졌다. 지금 가장 가치 있는 후보는 단순히 또 다른 momentum indicator가 아니라 **옵션 위험보험, perp basis/funding 구조, liquidity provision, scheduled supply shock, event-time market microstructure**다. 이들은 기존 CORE의 수익 메커니즘과 실제로 다른 이유가 있으며, 그래서 저상관 후보가 될 **경제적 근거**는 존재한다. 다만 같은 일별 순손익 원장에서 tail dependence와 marginal CVaR까지 검증하기 전에는 저상관 알파로 승격하지 않는다.

이번 v0.4 자료조사에서 확인하지 못한 것은 신규 경제성 백테스트, raw market data hash, full trade ledger, live exchange margin replay, 실제 옵션/LOB replay다. 따라서 그 항목들은 숫자를 만들어 채우지 않았으며 모두 `EXECUTION_INCOMPLETE`로 남겨야 한다. 이 구분 자체가 Evidence-First Research Contract의 핵심이다.