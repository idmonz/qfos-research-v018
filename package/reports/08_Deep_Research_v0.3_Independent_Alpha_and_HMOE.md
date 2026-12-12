# QFOS v0.3 후속 심층 리서치 — 독립 수익원 발굴, 실패 진단, HMOE 재설계 및 재현 가능한 실험 명세

Role: 퀀트 연구 총괄 · Alpha Research System Architect

본 보고서는 **QFOS v0.2의 결과를 다시 포장하는 것이 아니라, v0.3에서 실제로 무엇을 버리고·무엇을 재검증하고·무엇을 새로 실행할지 결정하기 위한 연구 설계 문서**다. 투자자문이나 실거래 권고가 아니며, 이번 심층 리서치에서는 새로운 시장 백테스트 수익률을 만들어내지 않았다. 문헌·코드·커뮤니티에서 보고된 성과는 QFOS의 독립 재현 결과와 엄격히 구분한다.

## 연구 자료 감사와 v0.2에서 바로 수정해야 할 점

첨부된 QFOS v0.2 연구 패키지와 2026년 12월 10일 연구 기록을 검토했다. 패키지에는 119개의 모델·변형·후보·벤치마크·Pine 항목, 신규 96개 비교 셀, 8개 자산, 6,340개의 일봉 관측치, 약 19,000개의 펀딩 기록이 정리되어 있고, 독립 실거래 검증 완료 알파는 0개로 명시되어 있다. 패키지는 HMOE-Lite/HMOE-DYN을 **제안 상태**로 따로 분리하고 있으며, 실제 데이터 원본 전체와 일별 거래 원장, 실제 데이터에 대한 독립 Python replay, 유지증거금·청산·ADL 엔진, 글로벌 trial count를 이용한 DSR/PBO가 미완료라는 한계도 올바르게 기록하고 있다. fileciteturn0file0 fileciteturn1file9

Pine 21종 역시 “파일이 존재한다”와 “Python 구현이 동일하다”를 구분해야 한다. 기존 감사 기록에서 Volume Weighted Bands는 Pine v6, 기본값 `Trend Length=24`, `Extra Smoothing=14`, `ATR Length=14`, `Band Width=1 ATR`이며 `VWMA`와 `EMA`의 평균을 다시 EMA smoothing한 중심선과 ATR band를 사용한다. Dynamic Z-Score Deviation은 ALMA·ZLMA·price Z-score·RSI Z-score를 결합하며 Pine의 `na`, `ta.stdev`, ALMA 가중치와 초기 warm-up semantics까지 맞춰야 한다. CVD Profiles, Liquidity Structure & Order Flow, Open Interest Footprint처럼 lower-timeframe/multi-timeframe 요청이 있는 스크립트는 단순 수식 포팅이 아니라 **TradingView event semantics와 collector semantics의 parity**가 우선이다. fileciteturn1file4 fileciteturn1file2

v0.2의 외부 문헌 기록에는 하나의 중요한 버전 수정이 필요하다. *Anatomy of Cryptocurrency Perpetual Futures Returns*의 2024년 accepted/in-press 버전은 134개 predictor와 48개 유의 전략을 보고했지만, 2026년 3월 이후 공개된 최신 SSRN 버전은 **170개 predictor, 63개 통계적으로 유의한 total-return strategy**를 분석하고, log-basis와 price-volume 관련 두 요인으로 그 63개 전략을 설명한다고 보고한다. 따라서 v0.2의 “134 predictors”는 오류라기보다 **구버전 수치**이며, v0.3 source registry에는 `source_version`을 반드시 넣어야 한다. citeturn865226search2turn865226search6

더 근본적인 수정은 QF-X01의 증거 등급이다. QFOS의 14일 횡단면 상대강도는 2022~2025 연구에서 유망했지만, 2026년 *Review of Asset Pricing Studies*에 실린 Han·Kang·Ryu 연구는 거래비용과 일별 mark-to-market, 청산 위험을 고려하면 **cross-sectional momentum의 증거는 거의 사라지는 반면 time-series momentum은 상대적으로 강하다**고 보고한다. 특히 평균수익이 통계적으로 양수여도 청산과 fat-tail 때문에 실제 복리 P&L이 음수가 될 수 있다는 결과는 QF-X01의 다음 검증에서 maintenance margin과 liquidation path를 생략해서는 안 된다는 강한 반증 근거다. citeturn865226search0turn865226search1

QF-X01을 폐기할 근거는 아직 없다. 그러나 상태는 `PROMISING`보다 한 단계 낮춰 **`EXPLORATORY_POSITIVE / EXTERNAL_CONTRADICTION_PENDING`**으로 두는 것이 맞다. 반대로 T-PERP/QF-T01 계열은 외부 문헌과의 충돌이 더 약하지만, QFOS 내부에서도 2026년에 성과가 크게 약화됐으므로 역시 검증 완료 알파로 볼 수 없다. v0.2에서 X01-BETA와 X01-BUFFER가 오히려 악화된 결과는 매우 유용하다. 이는 “베타 중립”과 “낮은 turnover” 자체가 목적이 아니라 **비용 차감 순알파의 보존**이 목적이어야 함을 보여준다. fileciteturn0file0

## 외부 증거 매트릭스와 이번에 새로 얻은 결론

아래는 이번 v0.3 자료조사에서 특히 의사결정을 바꾸는 자료들이다. GitHub의 별 수나 README 수익 주장은 검증 증거로 보지 않았으며, 학술논문도 독립 재현이 없으면 “외부 증거”로만 취급한다.

| 출처 | 날짜·형태 | 핵심 증거 | 검증 수준과 한계 | QFOS 적용 |
|---|---|---|---|---|
| Han, Kang, Ryu, *Momentum in the Cryptocurrency Market* | RAPS, 2026-10-13, DOI `10.1093/rapstu/raag011` | TSMOM은 강하지만 CSMOM은 현실 비용·청산 후 거의 소멸 | peer-reviewed, crypto-specific | X01 청산/복리 재검증, T01 우선순위 유지 citeturn865226search0 |
| Cao et al., *Anatomy of Cryptocurrency Perpetual Futures Returns* | SSRN, 2026-03-07 | 170 predictor 중 63개 유의; basis + price-volume 두 공통요인 | working paper, 버전 변화 있음 | 모델 family dedup, basis/flow 독립 요인화 citeturn865226search2 |
| Liu, *What Funding Does to Crypto Factor Returns* | SSRN, 2026-12-01 | 30개 Binance perp, mark-price funding + hourly liquidation; funding이 factor P&L을 크게 재구성 | 최신 preprint | 모든 perp factor에 funding·liquidation mandatory citeturn865226search3 |
| Mercik et al., *Crypto Factor Zoo (.Zip)* | IRFA 113, 2026, DOI `10.1016/j.irfa.2026.105137` | 36개 factor가 2~3개 공통요인으로 압축; liquidity 변수 우세 | peer-reviewed | HMOE가 같은 경제 메커니즘을 여러 전문가로 중복 계산하지 않도록 family budget 도입 citeturn865226search4 |
| *An Empirical Investigation on Risk Factors in Cryptocurrency Futures* | Journal of Futures Markets 2023, DOI `10.1002/fut.22425` | futures cross-section에서 basis가 강한 predictor, momentum은 상대적으로 약함 | peer-reviewed, 2017–21 표본 | A02를 단순 basis rank가 아니라 구조화된 basis model로 재설계 citeturn969231search3turn969231search4 |
| PERP3 연구 | IREF, 2026, DOI `10.1016/j.iref.2026.105967` | funding anchor, perp-spot basis, spot valuation을 함께 설명; basis가 음의 pricing characteristic | peer-reviewed | `D-PERP3` 신규 family 후보 citeturn969231search1 |
| Crypto option ATM-IV/term-slope 연구 | Finance Research Letters, 2026-12, DOI `10.1016/j.frl.2026.110853` | ATM IV·term slope는 1/6/24h realized vol 예측 개선; return direction은 robust하지 않음 | Deribit 56k+ hourly snapshots | 옵션 데이터는 첫 단계에서 방향성 alpha보다 risk/vol state로 사용 citeturn931142search9 |
| Bitcoin volatility risk premium 연구 | SSRN, 2026 | VRP와 vol-of-vol의 가격화 가능성 | preprint, 옵션 execution 필요 | defined-risk VRP 별도 sleeve 후보 citeturn931142search0 |
| Cross-cryptocurrency return predictability | JEDC 2024, DOI `10.1016/j.jedc.2024.104863` | lagged cross-coin returns로 OOS predictability 보고 | 2019–21, top-30 universe construction 주의 | A07 재현 가치 있으나 point-in-time universe 필수 citeturn931142search4 |
| Makarov & Schoar | JFE 2020 | signed volume과 cross-exchange price dislocation의 강한 관계 | peer-reviewed, BTC 중심 | flow는 중주기 directional alpha보다 execution/dislocation state 후보 citeturn931142search5 |
| BOCPD order-flow/impact | Quantitative Finance 2024 | online change-point로 order-flow regime과 market impact 예측 개선 | 전통시장 연구 | HMOE regime detector를 HMM 하나에 고정하지 않고 BOCPD benchmark 추가 citeturn830160search6 |
| Robust crypto portfolio studies | Risks/FinTech/Computational Economics 2026 | point-estimate return maximization보다 GMV·risk-based·uncertainty-aware 방식이 OOS에서 더 안정적; 복잡한 DCC 최적화가 turnover만 늘릴 수 있음 | 자산배분 연구, alpha allocation과 동일하지 않음 | HMOE에 “복잡한 allocator가 static benchmark를 반드시 이겨야 함” gate 추가 citeturn830160search0turn830160search1turn830160search2 |
| DSR / PBO / CSCV | Bailey & López de Prado 계열 | trial 수·skew·kurtosis와 IS→OOS rank decay를 명시적으로 평가 | 일반 금융 검증 방법론 | global trial ledger 없이는 promotion 금지 citeturn637223search0turn637223search1 |
| White/SPA data snooping | bootstrap multiple-rule testing | 여러 전략을 뒤진 뒤 최고점을 고르는 편향 제어 | 구현 주의 필요 | 대규모 mutation family에 SPA/Reality Check를 보조 검정으로 사용 citeturn637223search3turn637223search4 |
| Robot Wealth crypto alpha 연구 | 2024–2025 practitioner | carry·momentum·price/volume을 비용·turnover·decay와 함께 평가; 같은 carry가 venue마다 다르게 작동 | practitioner, 감사된 펀드 track record 아님 | venue-specific funding semantics, alpha half-life 분석 citeturn574444search0turn574444search1 |
| `mykola-zadir/crypto-quant-research` | GitHub, 2026 현재 28 commits 확인 | 444 tests, 184 cumulative trials, negative results 공개; vol forecasting/vol breakout 유망, CSMOM·trend·lead-lag 다수 실패 | 단일 개발자 repo, 외부 독립 검증 아님 | 구조와 실패 기록 방식은 강력한 참고; 성과는 복제 전 신뢰 금지 citeturn923947view0 |
| Freqtrade | GitHub/docs, 2026 | `lookahead-analysis`, `recursive-analysis`, dry-run/backtest | GPL, 전략 경제성 보증 아님 | 독립 leakage benchmark runner로 활용 citeturn974331search0turn974331search1turn974331search2 |
| Hummingbot V2 | GitHub/docs, 2026 | Controller/Executor 분리, paper/live, grid/TWAP/XEMM/LP executor | execution framework, alpha 검증 아님 | execution simulator/interface 참고 citeturn974331search4turn974331search5 |
| NautilusTrader | GitHub, `2.0.0rc10`, 2026-11-30 | deterministic event-driven backtest/live, risk/accounting/catalog | v2 RC는 production 권고 아님 | 독립 event-driven replay engine 후보 citeturn974331search6turn974331search7 |
| hftbacktest | GitHub | L2/L3, queue position, latency, Binance/Bybit, market-making/basis examples | microstructure simulation data 필요 | SHOCK/MM 후보를 일봉 engine에서 분리 citeturn974331search8 |
| Passivbot | GitHub, v9.0.0 2026-12-05 | explicit long/short universe, backtest/optimizer, equity HSL, live reconciliation; public-domain license | grid/martingale 계열 위험 큼 | 수익 전략 복제보다 live risk reconciliation/HSL 설계 참고 citeturn442900search0turn442900search1 |
| Qlib | GitHub, v0.9.8 2026-10-08 | full ML research→portfolio→execution pipeline, MIT | equity-centric | feature/experiment workflow 참고 citeturn796617search0turn796617search2 |
| RD-Agent | GitHub, v1.0.0 2026-09-23 | factor/model R&D loop, MIT | 자동 연구가 수익 보증 아님 | hypothesis→implementation→feedback loop 참고 citeturn796617search4turn796617search5 |
| Autoresearch | GitHub, 2026 | 고정 evaluator 아래 제한된 코드만 반복 수정 | trading-specific 아님 | QFOS evaluator immutable 원칙에 매우 적합 citeturn796617search6 |
| OpenEvolve | GitHub, v0.4.1 2026-11-02 | MAP-Elites/islands, evaluator 기반 quality-diversity | 평가함수 오염 시 그대로 overfit | model mutation에만 제한 적용 citeturn796617search8turn796617search9 |
| AlphaAgent | GitHub, 2026 데이터 package | DSL factor expressions, IC/turnover reports, offline panel, SHA manifest | 중국 A주 중심, 데이터 라이선스 별도 | DSL/manifest/factor library 설계 참고 citeturn442900search2 |

커뮤니티 조사는 “아이디어 생성기”로는 유용했지만 증거 가중치는 낮게 두는 편이 맞다. 2026년 Reddit에는 실제 수수료·basis를 넣은 BTC/ETH/SOL funding carry 사전등록 실험이 전부 OOS 음수였다는 기록, 5분 order-flow 실험에서 손실은 줄었지만 순수익에는 실패했다는 기록, 오염된 holdout을 발견하고 연구를 재시작했다는 기록 등이 있었다. 이들은 동료심사를 거친 연구가 아니므로 전략 성과의 증거로 채택하지 않지만, **“carry는 funding만 보면 안 된다”, “flow가 방향성보다 vol/execution에 유용할 수 있다”, “holdout contamination은 반드시 별도 상태로 관리해야 한다”**는 실패 가설을 만드는 데 가치가 있다. citeturn574444reddit4turn574444reddit5turn574444reddit6

반대로 “그리드가 횡보장에서 꾸준히 번다”, “RSI/cointegration이면 반전한다”, “높은 funding은 공짜 carry다” 같은 커뮤니티 주장은 실전 비용·inventory·basis·squeeze를 넣으면 자주 무너진다는 부정 기록이 반복된다. 따라서 커뮤니티 전략은 `COMMUNITY_CLAIM` 상태에서 시작하고, 경제 메커니즘과 falsification criterion을 쓰기 전에는 model registry에 승격시키지 않는 것이 적절하다. citeturn574444reddit8turn574444search3

사용자의 `idmonz/quant_alpha_local_bootstrap`, `qfos_alpha_research_lab`, `btc_deterministic_trader`, `qfos_research_evidence`는 이번 웹 접근에서는 현재 HEAD를 열지 못했다. 네 URL 모두 이 세션의 웹 도구에서 inaccessible 상태였으므로 **과거 대화에서 확인했던 commit SHA를 2026-12-11의 최신 상태라고 재주장하지 않는다.** citeturn682991view0turn682991view1turn682991view2turn682991view3

## 기존 실패를 v0.3의 식별 실험으로 바꾸는 방법

v0.3에서 가장 먼저 해야 할 일은 “좋은 새 전략”을 더 찾는 것이 아니라, 기존 전략의 실패 원인을 **서로 경쟁하는 가설로 분해**하는 것이다.

| 기존 결과 | 경쟁 원인 가설 | 다음 식별 실험 | 승격/폐기 기준 |
|---|---|---|---|
| X01 2025 강함, 2026 약화 | 진짜 cross-sectional alpha / 시장 beta / winner concentration / funding transfer / survivor bias | 가격 P&L·funding·BTC beta·sector beta·top-month contribution·liquidation을 일별 분해 | hedge 후 순알파가 비용 후 남고, point-in-time universe와 liquidation engine에서도 유지해야 함 |
| X01-BETA 악화 | beta hedge가 alpha를 제거 / beta estimate noise / reweight가 rank spread를 훼손 | **leg reweighting 없이** 원래 X01을 유지하고 별도 BTC hedge overlay만 적용 | overlay가 residual beta를 줄이면서 net Sharpe·MDD 중 하나 이상 개선해야 함 |
| X01-BUFFER turnover -36.81%, 수익 악화 | rank 신호 반감기가 짧음 / top-2 band가 너무 둔함 | rank gap 및 score decay curve를 event-time으로 추정; 비용 기반 hysteresis와 비교 | 비용 절감보다 lost-alpha가 작아야 함 |
| SHOCK-ALIGN lag1에서 붕괴 | 진짜 post-shock short-horizon effect / 일봉 open timing artifact | 1m·5m·15m·1h·4h event-time replay, 1/5/15/60/240분 delay grid | sign과 net edge가 현실 delay에서 유지되지 않으면 폐기 |
| SHOCK-TAKER = FADE | candle taker ratio가 너무 거칠거나 논리가 잘못됨 | aggTrades signed flow·OI Δ·liquidation events를 shock 전후 5/15/60분으로 분리 | taker feature의 conditional lift가 bootstrap CI에서 0과 구분되지 않으면 제거 |
| FADE가 상승 squeeze에서 붕괴 | reversal과 information continuation 혼합 | OI↑/OI↓ × signed-flow persistence × basis expansion으로 event class 생성 | continuation/reversal class가 사전등록 방향과 일치하지 않으면 폐기 |
| C01 adaptive carry가 static보다 나쁨 | 예측오차 + re-entry cost + basis risk | funding forecast accuracy와 strategy P&L을 분리, trade/no-trade decision만 검증 | forecast가 실제 비용 threshold를 예측하지 못하면 adaptive layer 폐기 |
| A02 raw basis CS 실패 | raw basis의 경제적 정의가 불충분 | PERP3식 funding anchor·basis·spot valuation의 분해 | replication package 변수 정의를 확보하지 못하면 임의 구현 금지 |
| Residual momentum 연도별 불안정 | factor model noise / real idiosyncratic momentum 없음 | shrinkage beta/PCA residual vs raw rank를 동일 turnover budget에서 비교 | residualization이 일관된 incremental alpha를 만들지 못하면 family 보류 |

여기서 X01의 베타 문제는 v0.2 방식과 전혀 다르게 처리해야 한다. 기존 X01-BETA는 두 leg의 상대 비중을 직접 바꿨기 때문에 원래 rank-spread 자체를 변형했다. v0.3에서는 원래 전략을 보존하고, 사후적으로 포트폴리오 beta만 별도 hedge하는 방식이 더 깨끗한 식별 실험이다.

\[
r^{X01}_t=\sum_i w_{i,t}r_{i,t}
\]

\[
\hat\beta^{p}_t=
\operatorname{Shrink}
\left(
\frac{\operatorname{Cov}(r^{X01},r^{BTC})}
{\operatorname{Var}(r^{BTC})}
\right)
\]

\[
w^{BTC\_hedge}_t
=
-\operatorname{clip}
\left(
\hat\beta^{p}_t,\,-h_{\max},h_{\max}
\right)
\]

이렇게 하면 “X01의 상대강도 알파”와 “그 위에 얹힌 시장 beta”를 분리할 수 있다. beta estimate 자체는 estimation risk가 크므로 expanding 또는 60/120일 shrinkage 두 개만 사전등록하고, 가장 좋은 lookback을 사후 선택하지 않는다. Kelly나 risk sizing도 plug-in estimate가 과도한 exposure를 만들 수 있다는 기존 shrinkage 연구가 있으므로, v0.3에서 full-Kelly는 benchmark조차 사용하지 않는 것이 안전하다. citeturn830160search8

SHOCK 계열은 일봉을 버리고 **event-time experiment**로 옮겨야 한다. 상승·하락 충격을 일봉 하나로 압축하면 liquidation cascade, 정보 재평가, 정상적인 trend continuation이 모두 같은 event가 된다. 최근 liquidation 연구 역시 사건 유형이 이질적이고 하나의 invariant early-warning signal을 기대하기 어렵다는 방향을 제시한다. citeturn931142search6turn931142search7 따라서 다음 분류가 더 적합하다.

\[
Shock_t =
\frac{r_{t,\Delta}}{\hat\sigma_{t,\Delta}}
\]

\[
FlowPersist_t=
\frac{\sum_{\tau=t}^{t+H} signedVolume_\tau}
{\sum_{\tau=t}^{t+H}|volume_\tau|}
\]

\[
OIShock_t=
\frac{\Delta OI_{t-H:t+H}}
{\sigma(\Delta OI)}
\]

`down shock + OI 급감 + 공격적 sell flow 둔화`는 liquidation exhaustion/reversal 가설, `shock + OI 증가 + 동일방향 flow 지속 + basis expansion`은 information/leveraged continuation 가설, 둘 다 아니면 **Cash**로 처리한다. 이 분류가 사후 P&L을 보고 정해지면 의미가 없으므로 event rule은 먼저 고정한다.

## v0.3 신규 모델 후보와 모델 계보

v0.3에서는 “같은 가격 모멘텀의 파라미터 변형”보다 **다른 payer와 다른 경제 메커니즘**을 우선한다. 다음 모델들은 아직 백테스트되지 않은 **사전등록 후보**다.

| ID / Parent | 정의와 수식 | 포지션·실행 | 핵심 데이터 | 반증 조건 / benchmark | 현재 상태 |
|---|---|---|---|---|---|
| **X01-HEDGE** / X01 | 기존 14d rank는 그대로 유지, portfolio beta만 BTC perp로 shrinkage hedge | 주간 top1 +0.5 / bottom1 -0.5 + 별도 BTC hedge; gross cap 1.5x | perp OHLC, funding, BTC returns | X01 대비 residual beta↓인데 비용후 Sharpe/MDD 둘 다 악화하면 reject | PROPOSED |
| **X01-COSTBAND** / X01-BUFFER | rank band 대신 예상 score advantage가 비용+불확실성 문턱을 넘을 때만 교체: \(\Delta \hat\mu > C+\kappa SE\) | 주간 평가, 진입 문턱 > 유지 문턱인 hysteresis | rank score, realized decay, fees/funding | turnover 감소분보다 lost-alpha가 크면 reject | PROPOSED |
| **D01-PERP3** / A02 | funding anchor·log basis·spot valuation을 각각 표준화한 cross-sectional composite. 정확한 변수는 원 논문/replication 정의를 먼저 고정 | weekly L/S, top/bottom quantile, dollar-neutral | spot/perp, funding, liquidity, PIT universe | raw basis benchmark와 equal-weight factor benchmark 모두 못 이기면 reject | SPEC_REQUIRES_SOURCE_PARITY |
| **D02-BASIS-CONV** / C01 | 같은 자산의 basis dislocation이 funding transfer 후 수렴하는지 직접 예측. 방향성 가격 P&L과 basis P&L 분리 | spot/perp hedge, no directional beta, slow turnover | spot/perp trade+mark, funding timestamp | funding 제외 basis convergence가 비용을 못 넘으면 reject | PROPOSED |
| **V01-IVRV-RISK** / A05 | ATM IV와 term slope로 향후 RV를 예측하고 alpha sleeve leverage만 조절; 방향성 alpha는 생성하지 않음 | Cash~risk-budget scaling, 최대 gross cap | Deribit IV surface, realized vol | 단순 historical RV forecast보다 OOS loss 및 portfolio tail risk 개선 없으면 reject | PROPOSED RISK OVERLAY |
| **V02-VCB** / A11 | realized vol compression 후 가격 breakout; 외부 repo의 exact frozen rule을 먼저 재현하고 mutation은 1회만 허용 | BTC→ETH replication, next-bar execution | 1h/4h OHLC, funding | BTC와 ETH 둘 중 하나만 통과하면 미승격; DSR global ledger 필수 | REPLICATION PRIORITY |
| **S01-SHOCK-CAUSE** / SHOCK-ALIGN | shock를 `reversal / continuation / abstain`로 분리: OI, signed flow, basis 변화 사용 | event-time 1m/5m; short/long/cash | aggTrades, OI, liquidation/event data, basis | 5–60분 delay에서 sign stability 없으면 reject | HIGH PRIORITY |
| **L01-LIQUIDITY-CS** / A08 | turnover volatility, bid-ask spread, depth/Amihud 등 liquidity risk를 PIT cross-section으로 조합 | weekly L/S, liquidity floor, borrow/funding | historical book/spread/depth or defensible proxy | price-momentum exposure 제거 후 alpha가 사라지면 redundant | DATA-DEPENDENT |
| **E01-UNLOCK-RV** / A06 | unlock notional / circulating supply와 unlock value / ADV를 event severity로 사용, market beta hedge 후 abnormal return 측정 | event window long/short/cash, no pre-event hindsight | verified unlock timestamps, circulating supply, ADV | event timestamp/source uncertainty가 크거나 replication 부족하면 reject | LOW-MEDIUM PRIORITY |
| **O01-VRP-DEFINED** / A05 | naked short-vol이 아니라 capped-loss option structure로 \(IV^2-\widehat{RV}^2\) 수확 | defined-risk spread; delta hedge 비용 포함 | historical option bid/ask/greeks | quote-level fill 후 premium이 사라지거나 tail loss가 hurdle 초과하면 reject | HIGH DATA COST |
| **H01-ABSTAIN** / HMOE-Lite | 전략 기대 순수익의 posterior lower bound가 0 이하이면 Cash | family-level allocation, no forced selection | strategy daily net ledgers | static equal-risk/cash보다 OOS 개선 못하면 reject | MUST-BUILD BASELINE |
| **H02-BOCPD** / HMOE-DYN | HMM 대신 online change-point posterior로 regime uncertainty 추정 | change probability 높으면 risk budget 축소, 전략 방향 선택에는 직접 사용하지 않음 | family P&L, market vol/dispersion/flow | H01 대비 tail risk 개선 없이 turnover만 늘면 reject | SECONDARY |
| **H03-CONTEXT** / HMOE-DYN | contextual expert weighting: strategy family score + uncertainty + cost, abstention 포함 | max 2 active families, family cap, cash residual | point-in-time family P&L/features | H01/H02/equal-risk를 CPCV·walk-forward에서 못 이기면 reject | LATE STAGE |

D01-PERP3는 특히 주의가 필요하다. 논문이 “basis와 spot valuation이 중요하다”고 했다는 이유만으로 QFOS가 임의의 `7일 수익률` 같은 proxy를 만들어서는 안 된다. **원문 또는 replication package에서 exact variable construction을 확보할 때까지 `SPEC_REQUIRES_SOURCE_PARITY`**로 둔다. 이것이 v0.3 연구 원칙의 핵심이다.

V01도 “옵션으로 돈 벌기” 모델이 아니다. 2026년 Deribit 연구는 ATM IV와 term slope가 realized volatility 예측에는 기여하지만 방향성 return forecast는 robust하지 않다고 보고한다. 따라서 첫 실험은 옵션 신호가 QF-T01/X01/HMOE의 **risk budget을 개선하는가**이지, 옵션 방향성 알파를 곧바로 주장하는 것이 아니다. citeturn931142search9

반대로 V02 vol-compression breakout은 직접 복제 우선순위가 높다. 공개 `crypto-quant-research` 저장소는 vol-compression breakout이 BTC→ETH로 복제되고 forward testing 중이라고 보고하지만, 같은 저장소 스스로 DSR gate는 통과하지 못했다고 명시한다. 이는 “유망하지만 미확정”이라는 QFOS 연구 상태와 정확히 맞는다. citeturn923947view0

## HMOE를 더 복잡하게 만들기 전에 거쳐야 할 비교 계층

기존 HMOE-Lite/DYN의 방향은 맞지만, 바로 HMM·contextual bandit·Bayesian optimizer를 넣는 것은 위험하다. 최근 crypto portfolio 연구에서도 복잡한 DCC/return-maximizing allocator가 단순 equal-weight 또는 risk-based rule보다 OOS에서 반드시 낫지 않았고, turnover만 증가한 사례가 있다. citeturn830160search0turn830160search2

v0.3 allocator 연구는 다음처럼 **난이도 사다리**로 고정하는 것이 좋다.

\[
\text{Benchmark}_{0}=Cash
\]

\[
\text{Benchmark}_{1}=EqualFamily
\]

\[
\text{Benchmark}_{2}=InverseVol
\]

\[
\text{Benchmark}_{3}=Shrinkage\ Risk\ Parity
\]

그 뒤에야 H01-ABSTAIN을 평가한다.

H01의 핵심은 전략을 “고르는 것”이 아니라 **거래할 충분한 증거가 없으면 아무것도 하지 않는 것**이다.

\[
LCB_{k,t}
=
\hat{\mu}_{k,t}
-
z_{\alpha}\widehat{SE}_{k,t}
-
\widehat C_{k,t}
\]

\[
w_{k,t}=0
\quad\text{if}\quad
LCB_{k,t}\le 0
\]

양의 LCB를 가진 family만 risk budget 경쟁에 참여한다. 이는 기존 ADAPT가 “상위 두 전략을 고른다”는 구조보다 훨씬 직접적으로 `Cash`를 정상적인 행동으로 만든다.

family risk budget은 개별 model이 아니라 경제 메커니즘 단위로 제한한다.

| Family | 포함 예시 | 기본 cap 가설 |
|---|---|---|
| Directional trend | T01, T-PERP, breakout | 35% risk budget |
| Cross-sectional relative value | X01, residual, D01 | 30% |
| Reversal/event | SHOCK, unlock | 15% |
| Carry/basis | C01, D02 | 20% |
| Volatility/options | V01, V02, O01 | 20% |
| Liquidity/microstructure | L01, S01 | 15% |
| Cash | abstention | 0–100% |

이 숫자들은 **실거래 배분안이 아니라 v0.3 연구용 constraint proposal**이다. 특히 family caps를 동시에 모두 채우는 것이 아니라 gross-risk ceiling 아래에서 작동하도록 해야 한다.

동적 레버리지는 알파가 아니다. 다음처럼 **가장 보수적인 제약이 최종 노출을 결정**하도록 해야 한다.

\[
L_t
=
\min
\left(
L_{\alpha},
L_{\sigma},
L_{\mathrm{CVaR}},
L_{\mathrm{margin}},
L_{\mathrm{liquidity}},
L_{\mathrm{uncertainty}}
\right)
\]

Kelly를 쓰더라도 full Kelly를 적용하면 안 된다. 실무에서는 parameter uncertainty가 크고 plug-in Kelly가 과도하게 공격적일 수 있다는 오래된 shrinkage 연구와 최근 Bayesian Kelly 연구가 모두 이 문제를 지적한다. 따라서 QFOS에서 Kelly는 **후반부 sizing benchmark**로만 두고, 초기 v0.3은 volatility/CVaR/maintenance-margin cap으로 충분하다. citeturn830160search7turn830160search8

H02-BOCPD는 regime을 “Bull/Bear/Chop이라는 이름”으로 예측하는 모델이 아니라 **환경이 바뀌고 있다는 posterior uncertainty를 측정하는 모델**로 쓰는 것이 더 안전하다. BOCPD는 기존 HMM과 달리 새 change point를 online으로 탐지할 수 있고, 금융 order flow에서 market-impact prediction 개선 사례가 있다. citeturn830160search6

H03 contextual bandit은 마지막 단계다. transaction cost와 cardinality constraint를 함께 다루는 contextual-bandit portfolio 연구가 존재하지만, 이는 QFOS에서 직접 수익이 난다는 증거가 아니다. static baseline보다 분명한 OOS incremental value가 있을 때만 추가한다. citeturn830160search9

## 데이터·검증·Research Memory를 v0.3에서 고정할 명세

현재 v0.2의 가장 큰 기술 부채는 **실험 결과는 있는데 원자료와 full ledger가 완전히 남아 있지 않다**는 점이다. v0.3에서는 수익률보다 먼저 이것을 고쳐야 한다. 이미 로컬 설계 문서가 Data Factory → deterministic DSL → backtest/validation → portfolio → paper/live 분리를 요구하므로, 새 플랫폼을 만드는 것이 아니라 그 구조에 불변 research memory를 붙이면 된다. fileciteturn1file0

모든 dataset snapshot은 최소 다음 identity를 가져야 한다.

```text
dataset_id
venue
market_type
symbol
schema_version
source_url_or_endpoint
availability_timestamp
event_timestamp
downloaded_at
row_count
byte_count
first_event_ts
last_event_ts
sha256
missingness_summary
duplicate_summary
timezone
price_type = trade | mark | index | option_mid
```

특히 funding은 `fundingTime`, 해당 시점의 mark price, rate, 실제 데이터 availability timestamp를 따로 저장해야 한다. OHLC close와 funding timestamp를 대충 같은 bar에 합치는 방식은 금지한다. perp factor에서 funding과 liquidation이 전략 결과를 뒤집을 수 있다는 최신 연구가 있기 때문이다. citeturn865226search3

실험 ledger는 append-only로 다음 identity를 갖는다.

```text
trial_id
parent_trial_id
family_id
hypothesis_id
pre_registration_hash
dataset_manifest_hash
strategy_spec_hash
cost_model_hash
code_commit
evaluator_version
started_at
completed_at

research_status
economic_verdict
validation_verdict
deployment_status
```

`CLOSED`와 `PROFITABLE`을 절대 같은 상태로 만들지 않는다. 음의 수익 전략도 실험이 완전하면 `CLOSED + ECONOMIC_FAIL`이다.

검증은 하나의 “PBO 숫자”로 끝내지 않는다. v0.3의 기본 순서는 **purged anchored/rolling walk-forward → embargo → symbol/venue replication → cost stress → parameter perturbation → block bootstrap/HAC → global-trial DSR → CSCV/PBO 또는 SPA/Reality Check**다. CPCV는 보조적 robustness view로 사용하되, 모든 시계열 문제에서 만능 OOS 대체재로 취급하지 않는다. DSR은 trial count를 실제 global ledger에서 가져오지 못하면 `N/A`로 기록한다. citeturn637223search0turn637223search1turn637223search7turn637223search8

독립 실행 엔진도 두 단계면 충분하다. 일봉/4시간 전략은 QFOS deterministic engine과 Freqtrade/Nautilus 중 하나를 cross-check하고, SHOCK/MM/flow처럼 microstructure에 의존하는 전략은 hftbacktest 등 event/LOB simulator로 분리한다. Freqtrade의 `lookahead-analysis`와 `recursive-analysis`는 Pine/feature 포팅 후 leakage 검사에 유용하지만 “Freqtrade가 통과시켰다 = 전략이 수익성 있다”는 의미는 아니다. citeturn974331search1turn974331search2

Pine은 다음 순서로만 economic test로 넘어간다.

```text
SOURCE_PRESENT
→ SEMANTIC_SPEC_FROZEN
→ PYTHON_PORT_COMPLETE
→ NUMERIC_PARITY
→ EVENT_PARITY
→ STATE_PARITY
→ ECONOMIC_EXPERIMENT
```

Volume Weighted Bands가 첫 parity 후보이고, Dynamic Z-Score Deviation이 두 번째다. Pivot/MTF/lower-TF 기반 Pine은 그 뒤에 둔다. 기존 Pine 감사도 이 순서를 지지한다. fileciteturn1file3 fileciteturn1file4

## 다음 직접 실행 순서와 Codex 일괄 구현 명세

v0.3에서 바로 실행할 연구는 모델 수를 늘리는 것이 아니라 **여섯 개의 사전등록 실험군**으로 제한하는 것이 좋다.

첫 번째는 `R-X01-DECOMP`다. X01을 가격 P&L, funding P&L, beta P&L, idiosyncratic residual, asset contribution, monthly concentration, liquidation/margin path로 분해한다. 원래 X01, X01-HEDGE, X01-COSTBAND 외에는 파라미터 mutation을 금지한다. 가장 중요한 질문은 “X01이 진짜 cross-sectional alpha였는가?”다.

두 번째는 `R-VOLBREAK-REP`이다. 공개 `crypto-quant-research`의 vol-compression breakout exact rule을 코드 레벨로 먼저 복제하고, BTC와 ETH에서 같은 frozen specification을 독립적으로 실행한다. 외부 저장소의 보고 성과를 QFOS 성과로 간주하지 않는다. 해당 repo 자체도 DSR gate 미통과와 forward-testing 상태를 명시한다. citeturn923947view0

세 번째는 `R-SHOCK-EVENT`다. SHOCK-ALIGN을 1m/5m/15m/1h event engine으로 재작성하여 OI·signed flow·basis·liquidation availability를 결합하고, `reversal / continuation / abstain`을 사전등록한다. 1·5·15·60·240분의 실제 실행 delay와 maker/taker/spread/slippage를 모두 기록한다. **일봉 결과와 비교하지 말고 별도 family로 취급**한다.

네 번째는 `R-PERP-FACTOR`다. 최신 perpetual-futures literature의 exact basis/funding/spot-valuation definition을 먼저 canonicalize하고, dynamic point-in-time liquid universe에서 raw basis, PERP3-like composite, X01을 동일한 gross exposure·turnover budget으로 비교한다. factor zoo 연구가 적은 공통 요인으로 많은 alpha를 설명한다는 점을 이용해 factor exposure correlation과 incremental alpha를 동시에 측정한다. citeturn865226search2turn865226search4

다섯 번째는 `R-VOL-STATE`다. 옵션 데이터가 확보되면 ATM IV와 term slope의 realized-volatility forecast만 먼저 검증하고, 방향성 alpha는 만들지 않는다. 해당 signal로 QF-T01/X01의 gross leverage를 줄였을 때 tail loss가 개선되는지를 본다. 옵션 quote history가 불완전하면 이 실험은 `DATA_BLOCKED`로 닫고 synthetic IV를 만들지 않는다. citeturn931142search9

여섯 번째는 `R-HMOE-BASELINES`다. `Cash → EqualFamily → InverseVol → Shrinkage Risk Parity → H01-Abstain → H02-BOCPD → H03-Contextual` 순서로만 진행한다. 앞 단계의 OOS risk-adjusted result를 못 이기면 다음 단계로 가지 않는다. 복잡성이 그 자체로 promotion 이유가 되어서는 안 된다.

Codex에 한 번에 전달할 구현 계약은 다음과 같다.

```text
PROJECT: QFOS v0.3 — Evidence-First Alpha Research Upgrade

MISSION
Implement the minimum infrastructure and frozen experiment specs required to run:
1. R-X01-DECOMP
2. R-VOLBREAK-REP
3. R-SHOCK-EVENT
4. R-PERP-FACTOR
5. R-VOL-STATE
6. R-HMOE-BASELINES

DO NOT:
- enable live trading
- change account/risk/leverage settings
- optimize on 2024–2026 exposed data and call it OOS
- invent missing market data
- promote a strategy from README/community/paper claims
- overwrite failed trials
- alter evaluator thresholds during a trial family

RESEARCH REGISTRY
Add immutable:
family_id
model_id
parent_model_id
hypothesis_id
source_ids
source_version
economic_mechanism
payer
formula
point_in_time_inputs
signal_timestamp
execution_timestamp
position_rule
gross_cap
margin_model
fee_model
slippage_model
funding_model
borrow_model
capacity_model
falsification_rule
benchmarks
validation_state
economic_state

DATA MANIFEST
Every raw object:
sha256, bytes, rows, first_ts, last_ts,
event_ts, availability_ts, venue, market_type,
symbol, price_type, schema_version, source.

GLOBAL TRIAL LEDGER
Append-only.
No delete, overwrite, renumber, or reset.
All parameter mutations count as trials.

EXECUTION ACCOUNTING
Per instrument/day or event:
position_before
signal
target_position
fill_quantity
fill_price
position_after
price_pnl
funding_pnl
borrow_pnl
fee
slippage
margin_used
maintenance_margin
liquidation_buffer
net_pnl
equity

X01 DECOMPOSITION
Implement frozen original X01 first.
Then:
X01-HEDGE:
  preserve original long/short legs;
  estimate portfolio BTC beta using pre-specified shrinkage;
  hedge beta with a separate BTC perp position;
  never alter long/short ranking weights.

X01-COSTBAND:
  trade only when estimated score advantage exceeds
  full expected turnover cost + uncertainty hurdle;
  separate enter and exit thresholds.
Report signal-decay curves before P&L selection.

SHOCK EVENT ENGINE
Use 1m/5m base event data.
Never use daily candle taker ratio as the final flow feature.
Support:
  aggTrades signed flow
  OI changes
  perp basis
  liquidation events when timestamped data exists
  explicit DATA_UNAVAILABLE state
Test execution delays:
  1m, 5m, 15m, 60m, 240m
No event may trade before all required inputs are available.

PERP FACTORS
Do not approximate paper variables from names.
Store exact source definition before implementation.
Compare:
  raw basis
  source-parity PERP composite
  X01
under identical universe, gross exposure and cost rules.

VOLATILITY
Replicate external vol-compression breakout with frozen rule
before any mutation.
BTC and ETH are independent replication targets.
IV features may first affect risk sizing only, not direction.

HMOE
Mandatory benchmark ladder:
Cash
EqualFamily
InverseVol
ShrinkageRiskParity
H01_ABSTAIN
H02_BOCPD
H03_CONTEXTUAL

A more complex allocator cannot be accepted unless it improves
pre-registered OOS metrics net of cost over all simpler baselines.

VALIDATION
Use point-in-time universe and delisting history.
Purged walk-forward + embargo.
Separate symbol and venue replication where data allows.
Cost grid.
Funding actual timestamps.
Parameter perturbation.
HAC/block bootstrap as applicable.
DSR uses global trial count only.
PBO/CSCV only when the design is statistically valid.
SPA/Reality Check for large related rule families.
Report N/A instead of fabricating invalid statistics.

PINE
Implement parity state machine:
SOURCE_PRESENT
SEMANTIC_SPEC_FROZEN
PYTHON_PORT_COMPLETE
NUMERIC_PARITY
EVENT_PARITY
STATE_PARITY
ECONOMIC_EXPERIMENT

First targets:
Volume Weighted Bands
Dynamic Z-Score Deviation

ACCEPTANCE CRITERIA
- same data/spec/config/code gives identical economic result hash
- every run has raw-data hashes or closes DATA_BLOCKED
- zero-row data cannot produce ECONOMIC_PASS
- no trial can close without complete accounting identity
- failed hypotheses are recorded with equal detail
- all 2024–2026 previously touched intervals are tagged EXPOSED
- strategy completion, statistical validation, economic pass,
  paper eligibility and live eligibility are separate states
- no live order path is enabled
```

이 작업명세의 핵심은 새로운 “AI 트레이더”를 만드는 것이 아니라 **알파를 주장할 수 있는 증거의 질을 높이는 것**이다. Autoresearch의 고정 evaluator 방식, OpenEvolve의 quality-diversity 방식, RD-Agent의 hypothesis→implementation→feedback 구조는 모두 활용할 수 있지만, evaluator·holdout·trial ledger를 에이전트가 수정할 수 있게 두면 연구 자동화가 곧 과최적화 자동화가 된다. citeturn796617search6turn796617search8turn796617search4

이번 조사에서 가장 중요한 신규 연구 방향은 세 가지다. **첫째, X01을 더 튜닝하기 전에 정말 독립적인 cross-sectional alpha인지 분해하는 것. 둘째, 가격 방향보다 상대적으로 강한 외부 증거가 축적된 volatility·liquidity·perpetual-basis 영역으로 연구 예산을 이동하는 것. 셋째, HMOE를 “많은 전략을 골라주는 AI”가 아니라 불확실하면 Cash를 선택하고 독립 수익원별 risk budget만 배분하는 보수적 meta-allocator로 재설계하는 것**이다. 최근 factor-zoo와 perpetual-futures 연구, 현실적인 momentum 연구, 옵션 volatility 연구는 모두 이 방향과 일관된다. citeturn865226search0turn865226search2turn865226search4turn931142search9

검색 범위는 주요 학술 데이터베이스에 노출된 논문·working paper, GitHub의 대표 오픈소스 연구/실행 프레임워크, Reddit·QuantConnect와 practitioner 연구를 폭넓게 포함했지만 인터넷 전체를 전수조사한 것은 아니다. Elite Trader 일부 글, 폐쇄형 Discord/Telegram, 유료 Quantpedia 전문, Kaiko·Glassnode·Amberdata의 일부 유료 데이터/리서치, 비공개 GitHub, 사용자의 네 `idmonz` 저장소 최신 HEAD는 이번 접근에서 완전히 감사하지 못했다. 따라서 v0.3에서는 이 미접근 영역을 `NOT_ACCESSED`로 source registry에 남기고, 접근한 것처럼 처리해서는 안 된다.