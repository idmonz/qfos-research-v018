# QFOS 조건부 멀티전략 포트폴리오 딥리서치

**Role: 퀀트 멀티전략 포트폴리오 연구 책임자 · 실거래 직전 검증 설계자**

본 연구의 결론부터 말하면, 다음 QFOS 개발의 중심은 **“시장 국면을 맞히는 모델”이 아니라 `시장 공통 상태 × 자산 고유 상태 × 전략 메커니즘`으로 각 전략의 조건부 비용차감 기대수익을 추정하고, 불확실성이 큰 경우 Cash로 남으며, 동일 경제요인의 중복 노출을 억제하는 포트폴리오 엔진**이어야 한다.

현재 기록에서 LSC·LSC-VOL의 Group A 고수익, FUND의 두 그룹 양수, SHOCK-LONG의 낮은 평균 상관과 비용 스트레스 생존, 2-Day Reversal의 높은 탐색적 성과는 모두 연구할 가치가 있다. 그러나 동일한 기록 안에서 LSC의 Group B 붕괴, T30의 Group B 손실, 평균회귀의 A/B 반전, 2-Day Reversal의 하루 신호 이동에 대한 급격한 성과 악화도 확인된다. 따라서 가장 중요한 관찰은 “좋은 전략을 여러 개 찾았다”가 아니라 **각 전략의 기대수익 부호가 자산과 시장 상태에 따라 바뀐다는 것**이다.

첨부한 `QFOS_Research_v0.5(1).zip`을 직접 풀어 `common_replay.py`, `summary_176_cells.csv`, `run_manifest.json`, `storage_audit.json`, registry 및 Shadow 코드를 감사했다. 현재 엔진은 176개 탐색 셀의 원자료 응답과 전체 원장을 보존하지 않았고, 실제 전체 데이터에 대한 Python 독립 재생도 끝나지 않았으며, PIT universe·실제 증거금·청산 엔진도 없다. `common_replay.py` 자체도 이를 명시적으로 “margin/liquidation engine이 아닌 탐색 재현 구현”으로 선언한다. 따라서 **이번 설계는 기존 CAGR을 진실값으로 최적화하는 것이 아니라, 먼저 그 결과를 동일 원장으로 재현한 뒤 조건부 포트폴리오를 비교하도록 구성해야 한다.**

금융투자 자문이 아니라 연구 설계이며, 아래의 레버리지·비중·위험한도는 실거래 권고나 자본 승인이 아니다. 실거래 권한은 계속 0으로 유지한다.

## 현재 증거가 말하는 핵심 방향

가장 중요한 외부 반증은 2026년 *Review of Asset Pricing Studies*의 암호화폐 모멘텀 연구다. 현실적인 일일 mark-to-market과 청산 위험을 적용하면 cross-sectional momentum의 수익성 증거가 거의 사라지는 반면 time-series momentum은 훨씬 강하게 남았다고 보고한다. 이는 현재 QFOS의 T01/LSC 계열을 X01보다 우선적으로 검증해야 한다는 근거는 되지만, QFOS 자체의 수익성을 입증하는 것은 아니다. citeturn731926search0

반대로 방향성 전략에는 특정한 tail regime 위험이 있다. Daniel–Moskowitz의 momentum-crash 연구는 큰 하락과 높은 변동성 뒤 급반등이 발생하는 “panic” 상태에서 momentum short leg의 손실이 집중될 수 있음을 보여준다. 따라서 QFOS의 LSC가 Group A에서는 매우 좋고 다른 universe에서는 붕괴한 현상은 단순 “코인 선택 실패”뿐 아니라 **trend persistence와 squeeze/rebound asymmetry가 자산마다 다르다**는 가설로 검증해야 한다. citeturn731926search3

Volatility sizing은 유력한 risk overlay지만 알파와 동일시하면 안 된다. Moreira–Muir는 여러 전통 factor에서 변동성이 높을 때 노출을 줄이는 방식이 Sharpe를 개선할 수 있음을 보고했지만, 이는 특정 자산의 기대수익 조건이 아니라 위험조절 메커니즘이다. 따라서 LSC-VOL이 LSC보다 견고해 보이는 이유를 “새 알파”로 기록하지 말고 **signal alpha와 risk scaling contribution을 분리**해야 한다. citeturn107575search0turn107575search1

QFOS의 FUND·X01·ILLIQ·volume 계열은 서로 이름이 달라도 동일한 경제요인을 반복 보유할 가능성이 있다. 2026년 perpetual-futures 연구는 basis·momentum·liquidity·size·volatility 등 170개 predictor를 평가했지만 유의한 전략군을 log-basis와 price-volume 관련 두 요인이 상당 부분 설명했다고 보고한다. 또 2026년 *Crypto Factor Zoo*는 36개 crypto factor를 검사해 시장요인 외 두세 개 factor만으로 많은 alpha가 소멸하며 liquidity proxy가 반복 선택되었고, 선택되는 구체적 factor는 시기에 따라 상당히 바뀐다고 보고한다. 따라서 **모델 개수보다 economic family와 residual alpha가 핵심**이다. citeturn731926search1turn731926search2

FUND도 “funding을 받으면 돈을 번다”는 단순 carry로 보면 안 된다. 2026년 최신 연구는 Binance perpetual에서 price return과 funding cashflow를 분리하고 시간별 isolated-margin liquidation을 적용했을 때 funding이 특정 factor의 long/short 수익을 상당히 바꿀 수 있다고 보고하며, 가장 음의 funding을 가진 계약이 이후 가격에서 반드시 하락한다는 증거도 찾지 못했다. 커뮤니티의 사전등록 funding-carry falsification에서도 일부 SOL 구간은 funding 수입 자체가 거래비용을 넘었지만 basis risk 때문에 전체 전략은 실패했다. 즉 QFOS FUND의 검증 대상은 funding income이 아니라 **funding signal이 향후 relative-price PnL까지 포함한 순기대수익을 예측하는가**다. citeturn731926search4turn828510reddit49

단기 반전 역시 매우 조심해야 한다. 현재 QFOS의 2-Day Reversal은 하루 더 이전 신호를 쓰면 성과가 크게 무너진 기록이 있으므로, “2일 반전 factor”라기보다는 **매우 짧은 decay를 가진 잠재적 alpha**일 가능성이 먼저 검증되어야 한다. 최신 factor-zoo 결과도 crypto factor의 temporal persistence가 제한적이라고 보고한다. citeturn731926search2

이를 바탕으로 현재 candidate family를 다음처럼 재분류하는 것이 적절하다.

| 경제 Family | 현재 대표 모델 | 우선 가설 | 현재 가장 큰 위험 |
|---|---|---|---|
| Time-series trend | T01, T-PERP, LSC, LSC-VOL | persistence가 높은 자산·상태에서 양의 순기대수익 | 급반등 short squeeze, universe dependence |
| Cross-sectional momentum | X01, residual momentum | dispersion이 크고 안정적인 구간에서 상대가격 추세 | 현실적 liquidation, factor crowding |
| Short-horizon reversal | 2-Day CS Reversal | 과도한 상대가격 이동 후 빠른 반전 | 극단적으로 빠른 decay, turnover |
| Funding relative value | FUND | funding dispersion이 상대가격 왜곡을 표시 | basis divergence, liquidation, funding timing |
| Event reversion | SHOCK-LONG, ALIGN | forced negative shock 후 liquidity recovery | 희소표본, event clustering |
| Mean reversion | MR20, MR-GATE | 저효율·저추세 자산의 temporary deviation | trend state에서 계속 물림 |
| Breakout | BR20, compression | high persistence의 expansion transition | false breakout, high turnover |
| Liquidity/microstructure | OFI, queue imbalance, spread, impact | 기존 daily family와 다른 단기 정보 | latency·fill·adverse selection |
| Yield/Carry | Spot-perp carry | idle collateral의 제한적 yield | collateral/margin/basis risk |
| Future orthogonal | options VRP/skew, dated basis | 가격 방향과 다른 risk premium | 데이터·hedging·tail cost |

이 표의 “우선 가설”은 과거 수익률을 보고 정한 승자 목록이 아니라 다음 frozen test에서 반증해야 할 가설이다.

## 조사된 외부 증거와 코드 생태계

이번 조사는 논문, working paper, 거래소 공식 문서, 실행/백테스트 오픈소스, 실무 연구, 커뮤니티 실패 사례를 교차 확인했다. 전 인터넷을 전수 탐색했다고 주장하지 않는다. 특히 사용자의 `idmonz/*` 저장소들은 공개 검색 인덱스에서 최신 HEAD를 안정적으로 다시 확인할 수 없었기 때문에, **첨부 v0.5의 역사적 storage audit를 최신 운영 상태의 증거로 승격하지 않았다.** R2 원본 객체 역시 이 세션에서 직접 읽지 못했다.

외부 증거의 우선순위는 학술 peer-reviewed/공식 사양을 A, 상세 working paper를 B, 실제 코드·실무 문서를 C, 커뮤니티 측정을 D로 나눴다.

| 근거 | 등급 | 핵심 결과 | QFOS 적용 |
|---|---:|---|---|
| RAPS crypto momentum, 2026 | A | 현실적 청산을 넣으면 CSMOM 거의 소멸, TSMOM은 상대적으로 견고 | X01보다 T01/LSC의 현실 청산 검증 우선 citeturn731926search0 |
| Crypto Factor Zoo, 2026 | A | 2~3개 추가 factor로 많은 alpha 설명, liquidity 중요, 시간 안정성 제한 | family dedup, liquidity state 필수 citeturn731926search2 |
| Momentum Crashes | A | 고변동·급락 뒤 rebound에서 momentum crash 집중 | LSC short squeeze state 모델 citeturn731926search3 |
| Volatility-Managed Portfolios | A | 변동성 변화가 기대수익과 1:1이 아니면 risk scaling 유용 | LSC-VOL을 alpha 아닌 overlay로 분리 citeturn107575search1 |
| Perpetual Anatomy, 2026 | B | 170 predictor 중 유의 전략 다수가 basis + price-volume factor로 설명 | FUND/X01/liquidity 중복 factor 회귀 citeturn731926search1 |
| Funding and factor returns, 2026 | B | mark-price funding·liquidation이 factor PnL을 크게 바꿈 | actual funding ownership + liquidation 필수 citeturn731926search4 |
| Perpetual basis study, 2026 | B | basis가 일부 코인의 미래 vol을 예측하지만 HAR-RV를 항상 이기지는 못함 | basis를 방향성 alpha보다 risk-state feature로 먼저 사용 citeturn731926search5 |
| Crypto backtest-overfit audit, 2026 | B | 엄격한 walk-forward·cost·DSR 적용 시 naïve Sharpe가 크게 축소 | 176셀 이후 trial inflation 보정 필요 citeturn731926search7 |
| PBO / DSR | A/B | trial 수와 non-normality를 고려하지 않으면 backtest 선택편향 증가 | registry 전체 trial count 유지 citeturn191697search0turn191697search1 |
| Robot Wealth | C | alpha 강도·decay를 먼저 측정하고 optimizer는 alpha가 아님을 강조 | 2-Day Reversal decay / optimizer separation citeturn828510search24turn828510search25 |
| Freqtrade lookahead analysis | C | 전체 dataframe 계산 시 전략 자체가 future leakage를 만들 수 있음 | QFOS replay에 slice-invariance test 추가 citeturn828510search0turn828510search8 |
| hftbacktest | C | L2/L3, queue position, feed/order latency를 명시적으로 모델링 | M3 executable microstructure 연구 후보, MIT citeturn120445search0turn120445search13 |
| NautilusTrader | C | deterministic event-driven engine, recovery/reconciliation 및 sequence-gap 처리 | P4/P5 Shadow 설계 참조, LGPL-3 citeturn406490search1turn120445search8turn120445search15 |
| cvxportfolio | C | transaction/holding cost를 포함한 portfolio optimization/backtest | 후속 robust optimizer 비교군, GPL-3 citeturn120445search3turn406490search3 |
| skfolio | C | portfolio/risk 최적화와 distributionally robust CVaR 지원 | 연구용 robust alternative, BSD-3 citeturn120445search10turn406490search2 |
| River / ruptures / hmmlearn | C | online learning·drift, offline change point, HMM inference 제공 | 단순 conditional model을 이긴 후 보조 연구 citeturn526522search0turn526522search5turn526522search7 |
| Qlib / RD-Agent | C | factor mining·model joint evolution 자동화 가능 | hypothesis generation에만 사용, trial budget 통제 citeturn526522search3turn526522search35turn406490search0 |
| Reddit funding falsification | D | funding income이 cost를 넘겨도 basis risk로 전체 전략 실패 가능 | FUND attribution negative control citeturn828510reddit49 |
| QuantConnect crypto scalper review | D/C | 짧은 horizon은 fee가 작은 gross edge를 압도할 수 있음 | 1m/5m 연구의 cost floor를 signal보다 먼저 계산 citeturn828510search12 |

이 조사에서 특히 중요한 negative result는 **더 복잡한 state model이나 optimizer가 자동으로 나아진다는 증거가 없다는 것**이다. `ruptures`, HMM, online ML, RD-Agent, robust optimization 라이브러리는 모두 구현 가능한 도구일 뿐 알파가 아니다. Robot Wealth 역시 convex optimisation 자체는 alpha source가 아니라고 명시한다. citeturn828510search24turn828510search28

따라서 v0.6에서 HMM/HSMM, contextual bandit, dynamic model averaging, Bayesian allocation을 한꺼번에 운영 기본값으로 넣는 것은 부적절하다. **먼저 단순한 조건부 모델이 static/equal-risk baseline을 이기는지 확인한 뒤 복잡도를 한 단계씩 추가하는 방식**이 연구 효율과 과최적화 통제 모두에 낫다.

## 조건부 멀티전략 포트폴리오 설계

v0.5의 가장 큰 구조적 결함은 `BULL/BEAR/CHOP/STRESS`라는 **시장 공통 hard state 하나**가 모든 자산과 전략에 동일하게 적용된다는 것이다. 첨부 코드의 BROAD-REGIME은 시장 평균수익의 30일 합과 `RV10/RV60`만으로 네 상태를 만들고, 각 상태에 사전에 고정된 전략 비중을 준다. 이 방식은 Group A/B 차이를 설명하지 못한다.

v0.6의 기본 구조는 다음과 같이 분리해야 한다.

```text
Immutable Market Data
        │
        ├── Market-common state M_t
        │      trend / vol / vol-of-vol / dispersion
        │      breadth / correlation / funding dispersion
        │
        ├── Asset state A_i,t
        │      persistence / reversal / liquidity / spread
        │      funding / basis / drawdown / listing age
        │
        └── Event state E_i,t
               shock / liquidation / OFI / book recovery
                       │
                       ▼
              Frozen Strategy Shadows
      T01 · LSC · X01 · FUND · REV2 · SHOCK · MR · BR
                       │
                       ▼
       Conditional Net-Return Estimator
          E[r_strategy | M_t, A_i,t, E_i,t]
                       │
                       ▼
       Family Dedup + Risk/Uncertainty Model
                       │
                       ▼
       Conditional Family Risk Allocation
                       │
                Cash is valid
                       ▼
      Instrument-level Target Aggregation
                       │
      Same executable instrument only netted
                       ▼
        Margin / Liquidity / Turnover Gate
                       │
                       ▼
        Multi-Asset Shadow Intent Engine
                       │
                       ▼
       Immutable Ledger / Prospective Evidence
```

### 시장 상태와 자산 상태를 분리하는 최소 feature set

첫 구현은 feature 수를 일부러 작게 제한한다. Hurst 하나로 trendiness를 결정하는 방식은 표본오차가 크고 window 의존적이므로 Hurst는 진단용으로만 남기고, 실제 조건부 모델에는 직접적인 persistence·dispersion·liquidity 지표를 쓴다.

시장 공통 feature는 `M_t = {market trend, RV10/RV60, vol-of-vol, cross-sectional dispersion, median correlation, breadth, funding dispersion}`로 고정한다. 자산 상태는 `A_i,t = {30d vol-adjusted trend, efficiency ratio, 5d autocorrelation/variance-ratio proxy, RV20, vol-of-vol, drawdown, dollar-volume percentile, funding z-score, basis z-score}`로 한다. M3/F2가 가능한 BTC에는 여기에 spread·OFI·queue imbalance·microprice deviation을 별도 intraday execution feature로 추가한다.

시장 common state와 asset state를 동시에 넣어야 하는 이유는 Group A/B처럼 동일 전략이 universe별로 반대 결과를 보일 수 있기 때문이다. 이것은 **“오늘은 bull이므로 trend”**보다 **“현재 시장은 trend-friendly이며 이 자산도 persistence와 거래가능성을 갖는가”**가 더 직접적인 가설이다.

### 전략별 조건부 순기대수익

각 전략 \(s\), 자산 \(i\), 시점 \(t\)의 연구 대상은 가격수익이 아니라 다음과 같은 **전략 단위 순손익**이다.

\[
y_{s,i,t+h}
=
r^{price}_{s,i,t+h}
+r^{funding}_{s,i,t+h}
+r^{cash}_{t+h}
-c^{fee}_{s,i,t+h}
-c^{spread}_{s,i,t+h}
-c^{slippage}_{s,i,t+h}
-c^{impact}_{s,i,t+h}
-c^{borrow/margin}_{s,i,t+h}.
\]

동일한 feature가 전략마다 반대 효과를 가질 수 있으므로 “좋은 자산 점수” 하나를 모든 전략에 공유하지 않는다.

최소 구현 `QF-COND-MIN`은 family별 pooled ridge를 사용한다.

\[
\hat{\mu}_{s,i,t}
=
\beta_{s,0}
+\beta_s^{M\top}M_t
+\beta_s^{A\top}A_{i,t}
+\alpha_{s,i},
\]

여기서 asset intercept \(\alpha_{s,i}\)에도 강한 ridge penalty를 주어 A/B에서 잘 된 특정 코인을 그대로 암기하지 못하게 한다. 모든 feature는 **훈련 구간 내부에서만** median/MAD 또는 mean/std로 표준화한다.

복잡한 interaction을 처음부터 넣지 않는다. 첫 단계에서는 다음 네 interaction만 사전등록한다.

\[
\text{trend}\times\text{efficiency},\quad
\text{stress}\times\text{short exposure},\quad
\text{funding}\times\text{basis},\quad
\text{shock}\times\text{liquidity recovery}.
\]

예측 불확실성은 block bootstrap 또는 HAC residual로 \(\widehat{SE}_{s,i,t}\)를 구한다. 과거 ABSTAIN처럼 “신뢰구간 하한이 0 이하면 전부 0”으로 만들지 않고 연속적인 evidence weight를 쓴다.

\[
p_{s,i,t}
=
\Phi
\left(
\frac{\hat\mu_{s,i,t}}
{\widehat{SE}_{s,i,t}+\epsilon}
\right),
\]

\[
g_{s,i,t}
=
\max(0,\,2p_{s,i,t}-1).
\]

\(p=0.5\)이면 배분 0, \(p=0.75\)이면 기본위험의 절반, 강한 증거에서만 1에 가까워진다. **수익률을 높이려고 leverage하는 공식은 아니다.** 이 gate는 “얼마나 확신하는가”만 조절한다.

### family 중복과 residual alpha

전략 이름이 다르다고 독립 alpha로 세지 않는다. 각 family의 shadow return을 다음 공통 factor에 회귀한다.

\[
r^s_t
=
\alpha_s+
\beta_{mkt}r^{mkt}_t+
\beta_{trend}F^{trend}_t+
\beta_{basis}F^{basis}_t+
\beta_{liq}F^{liq}_t+
\beta_{fund}F^{fund}_t+
\varepsilon^s_t.
\]

낮은 Pearson correlation만으로 독립성을 선언하지 않고 다음을 함께 기록한다.

\[
\{
Corr,\;
DownsideCorr,\;
TailDependence,\;
DrawdownOverlap,\;
ConditionalBeta,\;
ResidualAlpha,\;
FundingExposure,\;
ShortExposure
\}.
\]

Perpetual 연구와 factor-zoo 연구가 적은 수의 공통 요인이 여러 전략을 설명할 수 있음을 보여주는 만큼, 이 spanning test는 model count inflation을 막는 핵심이다. citeturn731926search1turn731926search2

### 기본 allocator

첫 v0.6 운영 후보는 mean-variance optimizer보다 **Conditional Family Risk Budgeting**이 적합하다.

가족 \(f\)의 기본 risk weight를 shrinkage covariance 기반 equal-risk contribution으로 구한다.

\[
RC_f =
\frac{w_f(\Sigma w)_f}
{\sqrt{w^\top\Sigma w}}.
\]

그 다음 해당 family 안의 strategy×asset evidence gate를 곱한다.

\[
\tilde{w}_{s,i,t}
=
w^{ERC}_{f(s),t}
\cdot
g_{s,i,t}
\cdot
q^{signal}_{s,i,t}.
\]

최종 portfolio는 instrument 단위로만 순포지션을 합친다.

\[
Q^{target}_{j,t}
=
\sum_{s,i:\ instrument(i)=j}
\tilde Q_{s,i,t}.
\]

현물 BTC와 BTC perpetual은 경제적 delta를 상쇄할 수 있지만 **주문·fee·funding·margin 회계에서는 별도 instrument**로 유지한다.

포트폴리오 변동성 확대는 alpha selection이 끝난 뒤 별도 risk layer에서만 한다.

\[
L_t=
\min
\left(
L_{\max},
\frac{\sigma^*}{\hat\sigma^{portfolio}_t}
\right),
\]

단 초기 research baseline에서는 \(L_{\max}=1\)로 둔다. 1.5x·2x는 실제 유지증거금 tier·mark path·funding·gap liquidation이 구현된 뒤의 stress test일 뿐 기본 포트폴리오가 아니다.

### optimizer 대안

단순 conditional-risk 모델이 baseline을 통과한 뒤에만 다음 robust 목적함수를 challenger로 둔다.

\[
\max_w
w^\top\hat\mu
-\frac{\lambda}{2}w^\top\hat\Sigma w
-\gamma CVaR_{95}(w)
-\eta\|w-w_{prev}\|_1
-\kappa w^\top U w.
\]

제약은

\[
\sum|w|\le G_{max},
\qquad
|w_{asset}|\le A_{max},
\qquad
\sum_{s\in f}|w_s|\le F_{max},
\]

\[
|\beta_{BTC}|\le B_{max},
\qquad
MarginUsed\le M_{max},
\qquad
TradeNotional\le \rho ADV,
\]

이며 최적화 infeasible이면 마지막 feasible target을 유지하지 않고 **Cash 방향으로 projection**하는 fail-safe를 쓴다.

`cvxportfolio`는 transaction/holding cost를 최적화 목적에 포함할 수 있고, `skfolio`는 distributionally robust CVaR 같은 연구용 대안을 제공한다. 그러나 두 라이브러리의 존재는 optimizer의 경제적 우월성을 의미하지 않으므로 static/equal-risk baseline을 반드시 같이 둔다. citeturn120445search3turn120445search10

## 핵심 전략별 다음 실증 연구

### 방향성 계열

LSC와 LSC-VOL의 A/B 차이를 가장 먼저 분해해야 한다. 단순히 Group A 자산만 “trend asset”으로 분류하면 사후선택이므로 금지한다.

검증 대상은 다음 조건부 관계다.

\[
E[r^{LSC}_{i,t+1}]
=
f(
Persistence_{i,t},
MarketTrend_t,
Vol_t,
VolOfVol_t,
Funding_{i,t},
Liquidity_{i,t},
ShortSqueezeState_t
).
\]

세 가지 손익을 별도 기록한다.

\[
PnL^{LSC}
=
PnL^{Long}
+
PnL^{Short}
+
PnL^{Cash}.
\]

그리고 directional market beta와 idiosyncratic trend를 분리하기 위해

\[
r_{i,t}
=
\beta_{i,t}r_{m,t}+\epsilon_{i,t}
\]

후 raw trend와 residual trend를 각각 계산한다.

필수 반증은 “Group A가 단순히 ETH의 강한 추세 때문에 좋았는가”, “short leg가 panic rebound에서 손실을 냈는가”, “vol sizing이 실제 signal quality가 아니라 gross exposure만 낮춘 것인가”, “현재 universe에 살아남은 자산만 포함해 persistence가 과대평가됐는가”다. Momentum crash 문헌과 최신 crypto momentum 연구 모두 short 및 liquidation path를 무시해서는 안 된다는 방향을 지지한다. citeturn731926search0turn731926search3

첫 parameter grid는 작은 상태로 고정한다.

| 변수 | 사전등록 값 |
|---|---|
| Trend horizon | 15 / 30 / 60일 |
| Entry threshold | 0 / ±2% |
| Vol scale | none / 20일 realized-vol |
| Hysteresis | none / ±0.5σ band |
| Short cap | 0.5 / 1.0 of long risk |
| Rebalance | daily |
| Cost | 10 / 20 / 40bp |
| Extra execution delay | 0 / 1 day |
| Universe | PIT eligible only |

단 3×2×2×2×2 전체 factorial을 무작정 돌리지 않는다. 하나의 base spec과 한 번에 한 축만 바꾸는 ablation으로 trial 수를 제한한다.

### X01과 상대강도

X01은 top1/bottom1의 개별 leg를 임의로 제거하는 방식보다 **공동 portfolio constraint**로 개선한다.

\[
\max_w s^\top w
-\lambda w^\top \Sigma w
\]

subject to

\[
\sum_i w_i=0,\quad
\|w\|_1\le1,\quad
|\beta^\top w|\le\beta_{cap},\quad
|w_i|\le w_{max}.
\]

top-k는 \(k=1,2,3\)만 사전등록하고, beta hedge는 원래 rank sleeve를 변형하지 않고 별도 overlay로 적용한다. 기존 BUFFER의 실패를 반복하지 않기 위해 turnover 감소가 순수익을 줄이는지를 반드시 attribution한다.

하지만 최신 peer-reviewed 결과가 현실적인 crypto CSMOM에 상당히 부정적이므로, X01은 **core가 아니라 challenger**로 등급을 낮추는 것이 현재 증거에는 더 맞는다. citeturn731926search0

### SHOCK-LONG

SHOCK-LONG은 평균 gross exposure가 작아서 Sharpe와 MDD가 좋아 보일 수 있으므로 “낮은 노출 → 레버리지 확대” 논리는 금지한다.

이벤트 정의를 market residual shock로 개선한다.

\[
\epsilon_{i,t}
=
r_{i,t}-\hat\beta_{i,t}r_{m,t}
\]

\[
Z^{shock}_{i,t}
=
\frac{\epsilon_{i,t}}
{\hat\sigma_{\epsilon,i,t-1}}.
\]

조건은 `negative residual shock`, `abnormal volume`, `liquidity state`, 가능하면 `liquidation/OI confirmation`으로 나누고, 방향성 continuation과 reversal을 모두 실험한다.

시간축은 1h·4h·1d·2d·5d를 고정하고 진입 지연은 0·5m·15m·1h를 별도 평가한다. 각 이벤트는 hit rate보다 다음을 기록한다.

\[
EV_h,\;
ES_{5\%},\;
P(loss>2\sigma),\;
CapitalDays,\;
PnL/Event,\;
PnL/CapitalDay.
\]

largest 1·3·5 events 제거와 event-cluster block bootstrap을 필수로 한다. 이것이 통과하지 않으면 “8조건 양수”는 몇 개 큰 이벤트의 우연일 수 있다.

### FUND

FUND의 target은 다음처럼 분해한다.

\[
R^{FUND}
=
R^{relative\ price}
+
R^{funding\ cashflow}
-
Cost.
\]

funding signal은 반드시 당시 실제 이용 가능했던 **직전 정산까지의 정보만** 사용한다.

\[
S_{i,t}
=
z(FundingHistory_{i,\le t^-})
\]

또한 settlement interval 변경, rate cap/floor, mark price, 실제 ownership 시점을 원자료로 기록한다. 최신 perpetual 연구가 funding cashflow와 liquidation을 factor 평가에 직접 포함해야 한다고 보여주는 만큼 이 부분은 optional이 아니다. citeturn731926search4

Ablation은 `funding only`, `basis only`, `funding+basis`, `funding+price residual`, `funding+liquidity filter`의 다섯 개로 제한한다. funding-only가 약하고 funding+price가 강하면 이 전략을 carry가 아닌 **relative-value predictor**로 분류한다.

### 단기 횡단면 반전

2-Day Reversal은 가장 먼저 **decay curve**를 작성한다.

\[
IC(h)=Corr(S_t,r_{t\rightarrow t+h}),\quad
h=\{1h,4h,12h,1d,2d,3d,5d\}.
\]

경제성은

\[
NetEdge(h)
=
GrossEdge(h)-Turnover(h)\cdot Cost.
\]

하루 lag에서 A가 음수로 뒤집혔다는 기존 기록 때문에 현재 우선순위는 CAGR 재측정보다 **edge half-life 측정**이다.

추가로 market/sector residual reversal을 비교한다.

\[
\tilde r_{i,t}
=
r_{i,t}-\beta_i r_{m,t}-\gamma_i r_{sector,t}.
\]

이렇게 해야 단순한 crypto-market bounce를 cross-sectional alpha로 잘못 세지 않는다.

### T01 원형

과거 현물 T01과 현재 perpetual T를 절대 하나의 model ID로 합치지 않는다.

`T01-SPOT-ORIG`와 `T30-PERP-V05`를 분리하고, signal semantics·position sizing·funding·liquidation·cash yield까지 모두 별도 lineage로 둔다. 이 작업이 끝난 뒤에만 “T01이 현재 포트폴리오에서 얼마를 번다”는 질문에 답할 수 있다.

## M3·F2 미시구조 연구와 실행 현실성

M3는 현재 package catalog상 BTCUSDT depth/trade history를 보유한 것으로 기록돼 있지만, 마지막 기록 시점 이후의 freshness와 R2 원본 접근은 이 세션에서 검증되지 않았다. 따라서 M3는 `CATALOG_PRESENT_RAW_UNVERIFIED` 상태가 맞다.

그 데이터가 실제 self-hosted runner에서 읽히면 첫 단계는 **PnL 백테스트가 아니라 book reconstruction과 markout validation**이어야 한다.

OFI는 짧은 구간 가격변화와 order-flow imbalance 사이의 관계를 측정하는 전통적인 미시구조 방법이며, multi-level OFI는 여러 호가 레벨의 정보를 결합한다. QFOS에서는 이것을 바로 standalone trading strategy로 간주하지 말고 markout과 execution decision으로 먼저 검증해야 한다. hftbacktest 같은 엔진도 L2/L3, queue position, feed/order latency를 명시적으로 다루는 이유가 여기에 있다. citeturn120445search0turn120445search1

최소 데이터 schema는 다음과 같이 고정한다.

```text
venue
symbol
instrument
exchange_ts
receive_ts
sequence_id
prev_sequence_id
event_type          # snapshot / depth_delta / trade
side
price
qty
trade_id
is_buyer_maker
snapshot_id
collector_version
object_sha256
```

book-level feature는

\[
OFI^{(k)}_t,\quad
QueueImbalance_t,\quad
Microprice_t-Mid_t,\quad
Spread_t,\quad
Depth^{bid/ask}_t
\]

로 제한한다.

예측 label은 가격 방향이 아니라 실제 executable markout이다.

\[
Markout_h
=
Side\cdot
\frac{Mid_{t+h}-FillPrice_t}{Mid_t}
-Fee.
\]

maker 전략이라면 fill probability와 adverse selection을 함께 봐야 한다.

\[
E[PnL]
=
P(fill)\cdot
(E[spread\ capture|fill]-E[adverse\ move|fill])
-Cost.
\]

Binance는 depth·aggTrade WebSocket을 제공하고, 매우 변동성이 큰 시기에는 REST 상태 조회보다 user-data WebSocket을 사용하는 것을 권고한다. 실제 Shadow/Pre-Live에서는 snapshot/delta continuity, position/order reconciliation, reconnect 뒤 authoritative state recovery를 별도 검증해야 한다. citeturn415352search3turn415352search4turn415352search7

NautilusTrader의 최근 개발도 sequence-gap recovery와 startup reconciliation을 명시적으로 다루고 있다. 이는 QFOS의 P5 장애 테스트 설계에 직접 참고할 가치가 있다. citeturn120445search8turn120445search15

M3를 이용한 첫 연구 순서는 다음으로 고정하는 편이 좋다.

| 단계 | 질문 | 승격 기준 |
|---|---|---|
| M3-A | sequence gap 없이 book이 재구성되는가 | snapshot→delta hash parity |
| M3-B | OFI/imbalance가 미래 mid markout을 예측하는가 | blocked OOS IC/markout |
| M3-C | signal decay는 얼마인가 | 100ms~60s decay curve |
| M3-D | realistic queue/latency 뒤 남는가 | maker/taker net PnL |
| M3-E | 기존 daily alpha의 entry execution을 개선하는가 | 동일 signal의 incremental net PnL |
| M3-F | standalone family로 독립적인가 | residual alpha + capacity pass |

현재 QFOS horizon을 고려하면 **M3의 가장 현실적인 첫 활용은 별도 OFI 방향성 알파보다 T01/FUND/SHOCK의 주문 타이밍과 passive/aggressive execution 선택 개선**이다.

## 재현·과최적화·전향 검증 프로토콜

현재 가장 큰 문제는 176셀 결과가 모두 이미 연구에 노출됐다는 것이다. 여기에 v0.2~v0.5의 여러 후보를 합치면 실제 trial count는 표에 나온 176보다 훨씬 크다. DSR은 선택편향과 비정규성을 보정하고, PBO/CSCV는 반복적인 backtest selection이 OOS 성과를 얼마나 과대평가할 수 있는지 측정하기 위해 개발됐다. citeturn191697search0turn191697search1

따라서 v0.6에서는 historical 데이터를 “train/OOS”라고 다시 이름 붙여 신선하게 만들지 않는다. **2026-12-11 이전 데이터는 모두 research-exposed history**로 기록한다.

### 먼저 해결해야 할 코드 감사 항목

첨부 `common_replay.py`를 직접 읽은 결과 다음 항목은 tuning 전에 고쳐지거나 최소한 명시적 acceptance test가 필요하다.

| 감사 항목 | 현재 구현 | 필요한 v0.6 계약 |
|---|---|---|
| Lag stress | `lag=1`은 prior-day signal shift, 첫날은 clamp | 실제 fill delay와 구분; 첫날도 동일 semantics |
| Funding boundary | ±60초를 이용해 event를 daily bucket에 배정 | exact timestamp ownership test |
| Funding signal | 최근 event rate 합을 이용 | 정보 availability timestamp 별도 기록 |
| Price accounting | open-to-open, old quantity | daily engine spec으로 동결 |
| Cash | yield 0 | 0% baseline과 실제 cash yield sensitivity 둘 다 보고 |
| Margin | 없음 | isolated/cross margin 별도 엔진 |
| Liquidation | 없음 | mark-price intraday path 필수 |
| Universe | A/B 고정 | PIT listing/delisting/liquidity eligibility |
| BROAD regime | common hard market state | market + asset conditional state로 교체 |
| CAL_REV | 이름은 calendar, 실제는 2-day reversal | ID rename, lineage 유지 |
| Cost | fee만 deterministic bp | spread/slippage/impact 분리 |
| Full ledger | 탐색 run에서 미보존 | 모든 promoted run 필수 |
| Raw response | 미보존 | DatasetID/hash mandatory |

Freqtrade도 lookahead 분석 기능을 제공하지만 실제 issue에는 future-data 사용 전략이 자동 검사에서 빠져나간 사례가 보고되어 있다. 따라서 “lookahead checker 통과”만으로 충분하지 않고 **과거 prefix를 잘라 다시 실행했을 때 이전 시점의 signal·position·NAV가 하나도 변하지 않는 prefix-invariance test**를 QFOS 자체에 넣어야 한다. citeturn828510search0turn828510search8

### 데이터 식별 계약

\[
DatasetID=
SHA256(
ObjectHashes
\Vert SchemaVersion
\Vert Coverage
\Vert CollectorCommit
).
\]

\[
ExperimentID=
SHA256(
DatasetID
\Vert StrategySpec
\Vert PortfolioSpec
\Vert CostSpec
\Vert CodeCommit
).
\]

같은 `ExperimentID`는 daily signal, target position, order delta, price PnL, funding PnL, fee, NAV, margin state까지 byte-identical해야 한다.

전체 ledger schema는 최소 다음을 가진다.

```text
experiment_id
dataset_id
model_id
parent_model_id
family_id
decision_ts
signal_cutoff_ts
order_intent_ts
instrument
strategy_virtual_qty
portfolio_target_qty
net_order_qty
open_or_fill_price
price_pnl
funding_pnl
fee
spread_cost
slippage_cost
impact_cost
cash_yield
margin_used
maintenance_margin
liquidation_buffer
gross_exposure
net_exposure
btc_beta
nav_before
nav_after
data_hash
code_hash
```

### 시계열 검증

첫 history replay 이후에는 expanding nested walk-forward를 사용한다.

```text
Outer train      → conditional model 학습
Outer validation → hyperparameter family 선택
Embargo
Outer test       → 한 번만 scoring
```

overlapping holding-period label은 purge하며, strategy selection layer 전체에 PBO/DSR을 적용한다. CPCV가 금융 시계열의 overfit 검출에 유리할 수 있다는 연구가 있지만, 그것 역시 만능은 아니므로 chronological walk-forward와 함께 보고한다. citeturn191697search3

실험 횟수가 많아지면 best Sharpe만 DSR 처리하는 데 그치지 않고 가능한 family set에 대해 SPA/Reality-Check 성격의 benchmark superiority 검정도 추가한다. 단, 통계적 유의성이 경제적 가치보다 앞서서는 안 된다.

### 반드시 존재해야 하는 negative controls

`randomized signal`, `one-day future corruption test`, `asset-label permutation`, `funding sign flip`, `random rank`, `cost-free oracle`, `ex-post best strategy oracle`을 넣는다.

Oracle은 **진단용 상한선일 뿐 어떤 경제적 결과에도 포함하지 않는다.**

### prospective freeze

2026-12-11 이후부터 진짜 새로운 evidence가 생긴다.

동결 시점에

```text
strategy specs
conditional features
training window
model coefficients
risk budgets
cost assumptions
universe rule
portfolio constraints
code hash
```

를 freeze한다.

Shadow 중 성과를 보고 수정하면 기존 prospective run은 종료하고 새 `FreezeID`로 다시 시작한다. 이렇게 해야 “계속 개선하면서도 테스트셋을 계속 재사용하는 문제”를 피할 수 있다.

## 직접 구현할 최소 연구 배치와 Codex 인수 명세

다음 개발에서 가장 효율적인 것은 모든 아이디어를 구현하는 것이 아니라 **한 번에 경제적 질문 하나씩 죽일 수 있는 작은 배치**다.

우선 실행 배치는 다음과 같이 제안한다.

| ID | Parent | 질문 | 데이터 | 주요 baseline | Falsification |
|---|---|---|---|---|---|
| V06-R0 | v0.5 replay | 176셀이 정확히 재현되는가 | 기존 raw/R2 또는 재수집 | published CSV | row/hash mismatch면 전부 중단 |
| V06-T1 | LSC | persistence 조건이 A/B 차이를 설명하는가 | PIT daily perp | LSC fixed, LSC-VOL | LOAO/asset-state에서 효과 소멸 |
| V06-F1 | FUND | funding 자체인가 relative-price인가 | perp funding+mark+basis | cash, funding-only | price component 제거 시 edge 붕괴 |
| V06-S1 | SHOCK-LONG | 희소-event edge가 큰 몇 이벤트인가 | 1h/4h/1d | no-event, random event | top5 event 제거 후 음수 |
| V06-R1 | 2-Day reversal | alpha half-life는 얼마인가 | 1h/4h/daily | random rank, 1d delay | 10bp cost 이전에도 decay 너무 빠름 |
| V06-X1 | X01 | 현실 청산·PIT에서 residual alpha가 남는가 | PIT perp | equal weight, beta hedge | liquidation 포함 시 음수 |
| V06-C0 | portfolio | conditional allocation이 static보다 낫나 | 전략 shadow ledger | cash/equal/static/ERC | risk-matched improvement 없음 |
| V06-C1 | portfolio | hierarchical pooling이 단순 gate보다 낫나 | same | C0 | nested OOS improvement 없음 |
| V06-M1 | M3 | OFI가 executable markout을 예측하나 | R2 M3 | random OFI | latency/cost 후 0 |
| V06-M2 | M3 | execution overlay가 daily alpha 비용을 줄이나 | daily signal + L2 | fixed taker | incremental PnL 없음 |

**최소 first experiment는 V06-R0 → V06-T1 → V06-C0이다.** 이 세 개가 실패하면 HMM, bandit, options, market making을 개발할 이유가 없다.

`QF-COND-MIN`의 실행 pseudocode는 다음과 같이 동결할 수 있다.

```python
for decision_ts in schedule:

    universe = point_in_time_eligible_assets(decision_ts)

    market_state = market_features(data <= decision_ts)
    asset_state = {
        a: asset_features(a, data <= decision_ts)
        for a in universe
    }

    virtual_targets = {}
    expected_net = {}

    for strategy in frozen_strategies:
        for asset in eligible(strategy, universe):

            q_virtual = strategy.signal(
                asset=asset,
                data=data.before(decision_ts)
            )

            mu, se = conditional_model[strategy.family].predict(
                market_state,
                asset_state[asset]
            )

            p_positive = normal_cdf(mu / max(se, eps))
            evidence = max(0.0, 2.0 * p_positive - 1.0)

            virtual_targets[strategy, asset] = q_virtual
            expected_net[strategy, asset] = mu
            evidence_weight[strategy, asset] = evidence

    family_weights = shrinkage_equal_risk(
        past_shadow_returns.before(decision_ts)
    )

    strategy_targets = apply_family_budget(
        virtual_targets,
        evidence_weight,
        family_weights
    )

    instrument_targets = executable_netting(strategy_targets)

    instrument_targets = apply_constraints(
        instrument_targets,
        gross_limit,
        net_limit,
        beta_limit,
        family_limit,
        asset_limit,
        liquidity_limit,
        margin_limit,
        turnover_limit
    )

    orders = instrument_targets - previous_positions

    shadow_execute_only(
        orders,
        no_live_authority=True
    )

    append_immutable_ledger(...)
```

### Baseline matrix

모든 adaptive 모델은 반드시 다음을 동시에 이겨야 한다.

| Baseline | 의미 |
|---|---|
| CASH | 거래 자체의 가치 |
| BTC BH | 방향성 beta benchmark |
| T01 original | 오래된 core 후보 |
| X01 original | 기존 relative-strength 후보 |
| CORE | 현재 core |
| CORE + CASH | 단순 risk reduction |
| Equal family | 어떤 조건부 예측도 없는 분산 |
| Inverse vol | 단순 risk scaling |
| ERC | 평균수익 추정 없는 risk allocation |
| BROAD-STATIC | 기존 broad portfolio |
| BROAD-REGIME | 기존 hard regime |
| Simple asset eligibility | 복잡 ML 없이 유동성/상장기간만 filter |
| QF-COND-MIN | 연속 conditional model |
| HIER-MOE challenger | hierarchical mixture |
| HMM challenger | filtered HMM probabilities |
| Oracle | 비거래 진단용 |

adaptive model이 static benchmark보다 CAGR만 높고 MDD·turnover·uncertainty가 커진다면 통과가 아니다.

risk-matched 비교는

\[
\Delta CE
=
\Delta E[R]
-\frac{\gamma}{2}\Delta Var(R)
-\Delta Cost
\]

또는 같은 realized-vol 수준에서 CAGR·Sharpe·MDD·CVaR를 비교한다.

경제성 보고서는 반드시 `total return, CAGR, vol, Sharpe, Sortino, Calmar, MDD, CVaR, turnover, gross, net, beta, margin usage, price/funding/fee/slippage attribution`을 포함하며 year·regime·asset·family별로 동일 지표를 분해한다.

### 승격 기준

Research-positive는 다음을 모두 만족해야 한다.

\[
NetEdge>0
\]

\[
NetEdge_{20bp}>0
\]

\[
NoSingleAssetDominance
\]

\[
NoSinglePeriodDominance
\]

\[
NoCriticalLagFailure
\]

\[
RiskMatchedImprovement>0
\]

\[
IndependentReplay=PASS.
\]

Conditional portfolio는 추가로 static/ERC baseline 대비 nested OOS에서 경제적으로 유의한 개선이 있어야 한다.

Shadow-ready는

\[
Reproducible
\land PIT
\land Costed
\land MarginValidated
\land FullLedger
\land NoLiveAuthority.
\]

Pre-Live-ready는 여기에

\[
ProspectiveEvidence
\land LiquidationValidated
\land ExecutionReconciliation
\land OperationalFailureTests
\land IndependentReview
\land ExplicitUserApproval
\]

가 더 필요하다.

현재 QFOS는 이 기준으로 **아직 Shadow-ready도 완전 통과하지 않았다.**

### Codex one-shot 작업 계약

Codex에는 새 시스템을 처음부터 만드는 명령이 아니라 다음 순서로 기존 repo에 최소 변경을 요구하는 것이 적절하다.

```text
READ ONLY AUDIT
    ↓
locate existing data/storage/replay/portfolio/shadow modules
    ↓
do not add a second scheduler
    ↓
P0 dataset identity + R2 read-only probe
    ↓
reproduce v0.5 176 cells from immutable data
    ↓
row-level ledger parity
    ↓
freeze cumulative registry
    ↓
implement market_state.py / asset_state.py
    ↓
implement conditional_expectation.py
    ↓
implement family_risk_allocator.py
    ↓
implement executable_portfolio.py
    ↓
add V06-T1/F1/S1/R1/X1/C0 experiment specs
    ↓
run baselines + ablations
    ↓
generate evidence package
    ↓
shadow only
```

Acceptance test는 최소 다음 계약을 가져야 한다.

```text
test_prefix_invariance
test_no_future_feature_access
test_funding_boundary_exact_ownership
test_first_lag_is_true_lag
test_pit_universe
test_delisted_asset_remains_in_history
test_same_instrument_netting_only
test_spot_perp_not_execution_netted
test_price_funding_fee_identity
test_cash_yield_identity
test_margin_reservation
test_maintenance_tier
test_intraday_liquidation
test_missing_data_forces_safe_state
test_strategy_shadow_vs_portfolio_marginal_pnl
test_family_budget
test_turnover_penalty
test_optimizer_infeasible_falls_to_cash
test_duplicate_order_intent
test_restart_reconciliation
test_dataset_hash_identity
test_independent_replay_hash
test_no_live_order_capability
```

`hftbacktest`는 M3 execution simulation에, NautilusTrader는 event/reconciliation 설계 참고에, `skfolio` 또는 `cvxportfolio`는 challenger optimizer 연구에 쓸 가치가 있다. 자동 factor discovery용 Qlib/RD-Agent는 **v0.6 core portfolio가 재현된 이후**에만 연구 queue 생성기로 연결해야 한다. 자동 탐색을 먼저 켜면 trial count를 폭발시켜 DSR/PBO를 악화시킬 가능성이 높다. citeturn120445search0turn406490search1turn120445search10turn526522search35turn191697search1

## 최종 연구 판단

현재 확보한 증거에서 가장 설득력 있는 다음 단계는 HMM도, 새로운 LLM agent도, 거대한 optimizer도 아니다.

**첫 번째 핵심은 “전략 선택”을 “조건부 전략 기대수익 추정”으로 바꾸는 것이다.**

현재 QFOS의 결과는 이미 이것을 강하게 암시한다. 같은 LSC가 한 universe에서는 매우 강하고 다른 universe에서는 크게 약해진다. 평균회귀는 반대 패턴을 보인다. FUND와 SHOCK-LONG은 방향성 core와 다른 패턴을 보이고, 2-Day Reversal은 매우 빠른 signal decay를 보인다. 즉 하나의 `BULL/BEAR/CHOP/STRESS → 전략표`로 충분하지 않다.

**두 번째 핵심은 model 이름보다 economic family를 관리하는 것이다.** 최신 perpetual 및 crypto-factor 연구도 많은 signal이 소수 공통요인으로 압축될 수 있음을 보여준다. 따라서 194개 registry record가 194개 alpha가 아니라는 현재 원칙을 더 강화해, family exposure·residual alpha·tail dependence를 중심으로 portfolio를 구성해야 한다. citeturn731926search1turn731926search2

**세 번째 핵심은 TSMOM/LSC를 방향성 core 후보로 남기되 숏을 무조건 허용하지 않는 것이다.** crypto-specific 현실 청산 연구와 전통 momentum-crash 문헌은 short leg의 tail path가 평균 CAGR보다 더 중요할 수 있음을 보여준다. citeturn731926search0turn731926search3

**네 번째 핵심은 FUND, SHOCK-LONG, 2-Day Reversal을 “상관이 낮다”는 이유만으로 편입하지 않는 것이다.** funding·basis·price-volume·liquidity가 공통 factor인지, SHOCK가 큰 몇 번의 사건에 의존하는지, reversal이 실제 execution delay 뒤에도 남는지를 먼저 검증해야 한다. citeturn731926search1turn731926search4

**다섯 번째 핵심은 M3/F2를 별개의 HFT 프로젝트로 키우지 않는 것이다.** 먼저 기존 전략의 실행비용과 markout을 개선하는 execution layer로 활용하고, 실제 queue/latency/adverse-selection 뒤에도 독립 수익이 남을 때만 별도 microstructure family로 승격한다. 현재 공개 실행엔진들도 queue position과 latency, recovery/reconciliation을 명시적으로 다룬다. citeturn120445search0turn120445search15

따라서 다음 직접 개발의 가장 작은 완성형은 다음이다.

\[
\boxed{
\text{PIT Data}
\rightarrow
\text{Frozen Strategy Shadows}
\rightarrow
\text{Market + Asset Conditional Net Edge}
\rightarrow
\text{Family Risk Budget}
\rightarrow
\text{Cash / Long / Short}
\rightarrow
\text{Instrument Netting}
\rightarrow
\text{Margin/Liquidity Gate}
\rightarrow
\text{Shadow}
}
\]

그리고 연구 순서는

\[
\boxed{
V06\text{-}R0
\rightarrow
V06\text{-}T1/F1/S1/R1/X1
\rightarrow
V06\text{-}C0
\rightarrow
V06\text{-}C1
\rightarrow
M3
\rightarrow
Prospective\ Freeze
}
\]

가 가장 적절하다.

현재 시점에서 기대수익률이나 “실거래하면 연 몇 %”라는 숫자를 새로 만들어내는 것은 근거가 없다. **실제 돌파구는 이미 발견된 후보들의 CAGR을 더 높이는 것이 아니라, 어떤 시장·어떤 자산에서 어떤 전략의 순기대수익 부호가 양수가 되는지를 사전에 판별하는 능력을 검증하는 것**이다. 이것이 성공하면 QFOS는 단순 전략 묶음에서 실제 **시장 국면 × 자산 특성 × 전략 메커니즘 기반 멀티전략 포트폴리오**로 넘어간다.