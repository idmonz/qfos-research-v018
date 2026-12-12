# QFOS Quant Alpha 심층 자료조사 및 영구 연구 자산화 보고서

Role: 퀀트 연구 총괄 · Alpha Research System Architect

## 연구 기록 감사와 영구 보존

이번 연구에서는 요청한 네 개 원문을 실제 로컬 파일 기준으로 다시 읽고 식별했다. `Alpha Discovery III`, `Independent Alpha Research — 2차`, `Alpha Discovery IV`를 서로 다른 연구 계보로 분리했으며, `붙여넣은 텍스트(4)(1).txt`와 `붙여넣은 텍스트(1)(20261210-173337)(1).txt`는 SHA-256이 완전히 동일한 **동일 원문의 중복본**임을 확인했다. 따라서 향후 연구 원장에서는 네 개 보고서가 아니라 세 개의 고유 연구 보고서 + 한 개의 duplicate pointer로 처리하는 것이 맞다. 기존 QF-T01·QF-X01 수익률 역시 원문 스스로 독립 검증된 알파가 아니라고 명시하고 있다. fileciteturn2file0

`Independent Alpha Research — 2차`에서 QF-T01은 BTC·ETH·SOL·BNB의 저회전율 30일 추세 계열, QF-X01은 14일 횡단면 상대강도 상위 1개 Long·하위 1개 Short의 주간 리밸런싱 전략으로 기록돼 있다. 기존 기록의 QF-T01 2022~2025 CAGR 45.54%, QF-X01 27.57%, 그리고 두 전략의 사후 연간 50:50 합성 P01 38.76%는 모두 **탐색적 역사 결과**로 유지해야 하며, 통합 일별 원장·point-in-time universe·독립 엔진 재현·prospective 검증을 통과한 결과로 승격하면 안 된다. fileciteturn2file0

기존 로컬 멀티에이전트 설계도 확인했다. 이미 Data Factory → deterministic alpha DSL → backtest/validation → multi-agent loop → portfolio → paper/live 분리라는 구조와, 실패 실험 보존·dry-run 기본값·미래 데이터 누수 금지·검증 산출물 없는 전략 승격 금지라는 원칙이 들어 있다. 따라서 새로운 “AI 연구 플랫폼”을 하나 더 만드는 것보다 이 구조에 **영구 Research Memory 계층을 붙이는 것**이 적절하다. fileciteturn2file8 fileciteturn2file9

이번에 21개 Pine 원본도 실제 파일에서 모두 해시했고 Pine 버전, indicator/strategy 이름, `input.*` 파라미터를 기계적으로 추출했다. 이름을 보고 수식을 추측하지 않았으며, 아직 완전한 공식으로 정규화하지 않은 Pine은 `SOURCE_PRESENT_NOT_FULLY_CANONICALIZED`로 표시했다. 특히 Pine은 “파일이 있다”와 “Python 포팅이 수치적으로 동일하다”를 분리해야 하므로, parity fixture를 통과하기 전에는 백테스트 모델로 간주하지 않는 것이 맞다.

## 모델 레지스트리 감사와 명세 수정

Alpha Discovery IV에서 정의한 MVE 계열에는 실제 구현 전에 반드시 수정해야 할 명세 결함이 있다. 원문은 MVE-0을 `Equal Capital`이라고 부르면서 실제로는 T01 40%, X01 40%, Carry 20%를 할당하고 있고, MVE-1은 60일 변동성 역수 가중을 사용하면서 `Equal Risk`라는 표현을 사용한다. MVE-2는 `RV10/RV60 >= 1.6 OR median correlation >= 0.75`인 STRESS와 TREND/CHOP 정의가 동시에 성립할 수 있다. fileciteturn2file1

따라서 레지스트리에서 원본을 지우지 않고 다음 버전으로 교정했다.

| 원본 | 확인된 문제 | 새 명세 |
|---|---|---|
| MVE-0 Equal Capital | 40/40/20은 equal capital이 아님 | `MVE-0-FIXED_40_40_20`; 진짜 equal capital은 별도 1/3 benchmark |
| MVE-1 Equal Risk | covariance·marginal contribution을 풀지 않음 | `MVE-1-INVERSE_VOL`; true ERC는 `MVE-1B-ERC`로 별도 연구 |
| MVE-2 | STRESS와 TREND/CHOP 중첩 | **STRESS 우선 판정** 후 BULL/BEAR/CHOP 결정 |
| MVE-3 | `eta`, 점수 horizon, projection, cash residual 불명 | 새 버전에 eta·EWMA horizon·sigma floor·simplex projection·turnover cap을 고정 |
| MVE-4 | HMM 재학습 시 latent state label switching | 이전 emission과 deterministic matching; 미래수익으로 state 이름 지정 금지 |
| Portfolio netting | 같은 기초자산이면 상계할 위험 | venue/account/instrument/contract/margin mode가 동일할 때만 executable netting |
| Carry accounting | 담보를 자본에 중복 포함할 위험 | equity는 한 번만 계산, collateral은 reserved capital/constraint로 처리 |

특히 **spot과 perpetual은 절대로 주문·수수료 차원에서 상계하면 안 된다.** BTC spot long과 BTC perpetual short는 가격 위험을 경제적으로 헤지할 수는 있지만 서로 다른 계약이며, 각각 수수료·funding·margin cashflow를 가진다. 전략별 virtual position은 항상 남기고, 주문 상계는 완전히 동일한 executable instrument 안에서만 허용해야 한다.

MVE-3도 현재 형태로는 재현 불가능하다. 원문에 제시된 지수형 expert update만으로는 `eta`, 성과 집계 기간, volatility normalization, weight caps 적용 순서와 residual cash가 정해지지 않는다. 이들을 정하지 않은 상태에서 결과를 계산하면 구현자가 임의로 선택한 값이 사실상 숨은 hyperparameter가 된다. MVE-4 역시 HMM 상태 0/1/2가 재학습할 때 서로 뒤바뀔 수 있으므로 state label을 고정하지 않으면 같은 전략 이름이 달마다 다른 포트폴리오 동작을 의미하게 된다.

## 실험 원장 재구성과 현재 증거 수준

현재 QFOS에서 가장 중요한 것은 “좋아 보인 전략 목록”보다 **어떤 숫자가 어떤 실험 계약에서 나왔는지**를 보존하는 것이다. 그래서 이번 아카이브에서는 결과를 `PROPOSED`, `EXECUTED_REPORTED_NOT_REPRODUCED`, `EXPLORATORY_POSITIVE_NOT_VALIDATED`, `ECONOMIC_FAIL`, `REGIME_UNSTABLE`, `CROSS_VALIDATION_FAIL` 등으로 분리했다.

QF-T01과 QF-X01은 계속 우선 연구 후보로 남길 근거가 있지만, 둘 다 현재 생존한 대형 코인 집합을 사용했다는 생존자 편향 문제가 남아 있다. QF-X01의 2022~2023 funding settlement 가격 일부는 Mark Price 시계열 proxy로 재구성됐고, 월별 수익 집중도 검사에서는 상위 5개월을 제거할 때 누적 성과가 거의 소멸한 기록도 있다. 따라서 “4년 연속 양수”와 “반복 가능한 구조적 알파”는 같은 문장이 아니다.

QF-R01 평균회귀의 2022년 대규모 손실, A02 basis cross-section의 2025년 -40%대 결과, A03 Volume Shock의 Group-B 2024 교차검증 실패, Long/Short/Cash의 2024/2025 성과 반전은 모두 삭제할 실패가 아니라 **regime dependence를 증명하는 귀중한 음성 데이터**다. 이런 negative evidence가 향후 ensemble classifier의 training label이나 hypothesis filter가 될 수 있다.

Carry도 E1과 QF-C01을 하나로 합치면 안 된다. E1은 분기 단위 고정 보유·초기 perp notional 수준 collateral·4시간 평가 구조였고, C01은 더 보수적인 담보와 다른 비용·기회비용 가정을 적용한 버전이다. 같은 funding/carry family이지만 denominator와 margin contract가 달라 결과가 다른 것이므로 separate lineage가 맞다.

또한 2026년 데이터는 이미 여러 연구와 adaptive ensemble 실험에 노출됐다. 따라서 앞으로 2026 H1/H2를 `pristine OOS`라고 부르면 안 된다. DSR은 많은 전략을 시도했을 때 최고 Sharpe가 선택 편향과 비정규 수익률 때문에 부풀려지는 문제를 보정하기 위해 제안됐다. citeturn252134search5 QFOS처럼 AI·Pine·수동 mutation까지 많은 trial을 가진 시스템에서는 **global trial count를 복원하기 전에 DSR/PBO 숫자를 계산해도 통계적 의미가 불완전하다.**

## 외부 GitHub·논문·실무 기록에서 얻은 신규 근거

외부 자료조사에서 가장 중요한 결론은 **QFOS의 내부 실패와 외부 문헌이 서로 모순되기보다, 구현 세부사항과 비용이 알파를 결정한다는 방향으로 수렴한다는 것**이다.

2024년 *Anatomy of cryptocurrency perpetual futures returns*는 134개 predictor를 basis, momentum, volume, size, volatility로 분류했고 48개 유의한 return strategy를 확인한 뒤 basis와 price-volume factor가 이들을 설명할 수 있다고 보고했다. citeturn252134search4 2023년 *An empirical investigation on risk factors in cryptocurrency futures*도 2017~2021 표본에서 basis가 가장 강한 횡단면 선물 신호이며 momentum premium은 basis를 통제하면 상대적으로 약하다고 보고했다. citeturn523479search2 그러나 QFOS의 단순 A02 basis ranking은 2025년에 크게 실패했다. 이 차이는 “basis 논문이 틀렸다”가 아니라 venue, perpetual-vs-dated contract, formation/holding period, universe와 거래비용 정의가 달라지면 같은 이름의 factor가 다른 전략이 된다는 것을 보여준다.

2026년 peer-reviewed *Crypto Factor Zoo (.Zip)*는 2018~2024 데이터로 36개 factor를 분석해, 시장요인 외 2~3개 요인만으로 남은 유의한 alpha 대부분을 설명할 수 있었고 bid-ask spread·turnover volatility 같은 liquidity proxy가 강하게 남았다고 보고했다. citeturn523479search3 이는 QFOS가 인디케이터 개수 자체를 늘리기보다 **독립적인 경제 메커니즘 수를 관리하고, 비슷한 trend/reversal 변형을 같은 family로 묶어야 한다**는 근거다.

공개 GitHub 가운데 `mykola-zadir/crypto-quant-research`는 특히 유용하다. 이 저장소는 preregistration, DSR, PBO/CSCV, permutation, Newey-West, 실제 funding과 비용, 누적 trial ledger를 갖고 있으며 다수의 negative result를 의도적으로 보존한다. 저자 자신의 공개 결과에서도 funding carry는 premium 자체는 보이지만 basis blow-out을 무시하면 Sharpe가 과장될 수 있다고 구분한다. 이는 결과 숫자를 복사할 대상이 아니라 **QFOS 연구 절차를 공격적으로 반증하는 reference implementation**으로 가치가 있다. citeturn504574search0

`FionaNi-DS/crypto-residual-momentum`은 2024~2025 untouched OOS에서 net Sharpe 1.44를 주장하지만, Newey-West 검정의 p-value가 약 0.057이라 통상 5% 기준을 넘지 못했다는 제한도 함께 공개한다. citeturn504574search2 이 결과는 QF-X02를 폐기할 근거도, 채택할 근거도 아니다. 대신 QFOS의 4자산 residual momentum과 외부 8자산 연구가 왜 다른지 **universe·beta model·formation/holding·cost convention을 동일화해 재현**할 가치가 있다.

`aurelien-gentile/crypto-pairs-trading`은 one-year formation, monthly reselection, Johansen/Engle-Granger, formation-window OLS residual, 두 leg funding, Newey-West/HAC, robustness study를 공개하고 있다. citeturn504574search1 Stat-arb를 다시 연구한다면 단순 correlation pair가 아니라 이 정도의 point-in-time pair formation과 structural-break 검사를 최소 기준으로 삼아야 한다.

Freqtrade의 공식 `lookahead-analysis`는 baseline과 signal별 sliced run을 비교해 미래정보 사용을 탐지하지만, 발생하지 않은 signal은 확인하지 못하고 cross-sectional pairlist-dependent 전략에서는 false positive 가능성이 있다. citeturn252134search0turn252134search2 `recursive-analysis`도 startup candle 변화에 따른 indicator sensitivity를 측정할 뿐 전략 성과를 검증하는 도구가 아니다. citeturn252134search1 따라서 QF-X01 같은 cross-sectional 전략에는 자체 synthetic causality fixture가 반드시 병행돼야 한다.

리스크 측면에서는 Daniel–Moskowitz의 *Momentum Crashes*가 시장 급락 이후 고변동성 급반등에서 momentum loser-short가 큰 손실을 겪는 현상을 문서화했다. citeturn523479search0turn523479search4 이는 QF-X01, Short/Cash, L/S/C의 숏 exposure가 단순 MDD 이상으로 crash-state stress를 받아야 할 이유다. Moreira–Muir의 volatility-managed portfolio 연구는 변동성이 높을 때 노출을 줄이는 방식이 여러 전통 factor의 Sharpe를 개선할 수 있음을 보여주지만, 이 결과가 crypto에 자동 적용되는 것은 아니다. citeturn523479search1turn523479search5 QFOS에서는 inverse-vol을 **baseline mutation**으로만 시험하고 자동 채택하면 안 된다.

내부 `idmonz/quant_alpha_local_bootstrap`, `qfos_alpha_research_lab`, `btc_deterministic_trader`, `qfos_research_evidence`는 이번 공개 웹 검색으로 현재 HEAD를 신뢰성 있게 확인하지 못했다. 그래서 최신 commit·CI·실험 건수를 추정하지 않았고 source catalog에 `CURRENT_WEB_ACCESS_UNVERIFIED`로 기록했다. 후속 구현 시 인증된 GitHub 접근이나 실제 local checkout으로 다시 감사해야 한다.

## 직접 개발로 연결할 우선 연구

다음 단계에서는 10개를 한꺼번에 최적화하지 않고, 각 실험마다 **baseline + 단 하나의 핵심 mutation**만 허용하는 것이 좋다. 이것은 수익률 목표가 아니라 반증 순서다.

| 우선 실험 | Baseline | 단 하나의 mutation | 핵심 실패 기준 |
|---|---|---|---|
| R01 Common Ledger | T01 + X01 + Cash | 없음 | 같은 데이터/비용에서 기존 결과를 재현하지 못하면 ensemble 중단 |
| R02 X01 Beta Neutral | 기존 X01 | 60일 rolling beta-neutral sizing | turnover 증가 후 20bp net 성과 개선 없음 |
| R03 T01 Vol Sizing | T01 1x | 60일 vol target 15%/20%, cap 1.5x | MDD만 줄고 비용 후 기대수익 소멸 |
| R04 Shock Classifier | A03 | OI+funding+taker imbalance 분류만 추가 | Group-B 2024형 squeeze 손실 지속 |
| R05 Static vs Regime | fixed 40/40/20 | STRESS-first MVE-2 v2 | 비용·trial adjustment 후 static 대비 증분 없음 |
| R06 DZD Ablation | QF-R01 | Pine DZD exact signal 하나만 추가 | parity 실패 또는 incremental net edge 없음 |
| R07 VWB Ablation | T01/breakout | Pine VWB state 하나만 추가 | turnover만 증가 |
| R08 Options VRP | Cash | defined-risk delta-hedged VRP 하나 | bid-ask/hedging/jump cost 후 edge 소멸 |
| R09 Unlock Event | beta-neutral event baseline | unlock size/liquidity normalization | placebo/event-time test 통과 실패 |
| R10 PIT Universe | 현재 X01 | listing/delisting 포함 point-in-time universe | 기존 edge가 survivor bias로 붕괴 |

모든 실험에서 10/20/40bp round-trip 비용, actual funding, 적어도 1일 execution delay sensitivity, delisting, opportunity cost, asset/month concentration, raw-data manifest SHA, code/spec hash와 trial ID를 기록해야 한다. 특히 R01이 먼저다. **T01·X01·Cash를 공통 일별 원장으로 정확히 재현하지 못한다면 HMM, 온라인 전문가, 옵션, ML을 더 얹는 것은 의미가 없다.**

## 보존 산출물과 현재 판정

이번 연구는 대화 내용만 남긴 것이 아니라 실제 기계 판독형 연구 아카이브를 생성했다. 기존 저장소나 실거래 시스템은 수정하지 않았고 주문·자금 변경도 하지 않았다.

핵심 보고서는 [QFOS 심층 연구 보고서](sandbox:/mnt/data/qfos_research_archive_2026-12-11/QFOS_DEEP_RESEARCH_2026-12-11_KO.md)이며, 전체 묶음은 [QFOS Research Archive ZIP](sandbox:/mnt/data/QFOS_research_archive_2026-12-11.zip)으로 보존했다.

기계 판독형 자산은 [Model Registry JSON](sandbox:/mnt/data/qfos_research_archive_2026-12-11/model_registry.json), [Model Registry YAML](sandbox:/mnt/data/qfos_research_archive_2026-12-11/model_registry.yaml), [Experiment Ledger CSV](sandbox:/mnt/data/qfos_research_archive_2026-12-11/experiment_ledger.csv), [Source Catalog CSV](sandbox:/mnt/data/qfos_research_archive_2026-12-11/source_catalog.csv), [Research Archive JSON](sandbox:/mnt/data/qfos_research_archive_2026-12-11/research_archive.json)으로 만들었다.

구현 계약은 [Reproduction Spec](sandbox:/mnt/data/qfos_research_archive_2026-12-11/reproduction_spec.yaml), [Data Dictionary](sandbox:/mnt/data/qfos_research_archive_2026-12-11/data_dictionary.md), [Evidence Gaps](sandbox:/mnt/data/qfos_research_archive_2026-12-11/evidence_gaps.md), [Codex Handoff](sandbox:/mnt/data/qfos_research_archive_2026-12-11/codex_handoff.md), [Changelog](sandbox:/mnt/data/qfos_research_archive_2026-12-11/CHANGELOG.md)에 분리했다.

현재의 최종 판정은 변하지 않는다. **독립 재현·prospective evidence까지 통과한 실거래 알파는 0개다.** 다만 이제 T01/X01의 탐색적 양성 증거, R01·A02·A03·L/S/C의 실패 증거, carry의 collateral/capital-efficiency 문제, MVE 계열의 명세 결함, 21개 Pine 소스와 외부 연구를 하나의 immutable research lineage로 연결할 기반은 생겼다. 다음 개발에서 가장 높은 가치의 작업은 또 다른 알파를 추가하는 것이 아니라 **R01 공통 일별 T01/X01/Cash 원장을 point-in-time·비용·funding·delay·hash까지 완성하고 독립 엔진에서 재현하는 것**이다.