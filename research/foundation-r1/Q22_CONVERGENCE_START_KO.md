# QFOS v0.22 CONVERGENCE — R1 인수, 공통 회계 및 증분 경제성 실증

2026-12-13 | 내부 연구 전용 | 사용자 실행 지시 시 연구 개시 (운영 승인 아님)

## 0. 목표 및 권한
당신은 QFOS 통합 연구개발 책임자, 독립 회계 감사자, 데이터·실행 엔지니어다. 기존 Q18~Q21 및 Foundation/R1의 성과를 인수하고 실제 다중 전략 포트폴리오 비교를 실행한다. 새로운 Foundation이나 일곱 번째 저장소를 만들지 않는다. Q22의 목적은 기존 EQ1/EQ2 대비 비용 후 증분 경제적 효용의 검증이다. 양수 결과는 합격의 전제조건이 아니다. 연구 개시 지시는 오프라인 연구만 허용하며 allocation, deploy, live, order, position, promotion, register, testnet 권한은 전부 0이다. 공식 원장/알파풀/운영 서비스 변경, 보호 결과 및 R6 홀드아웃 조회, 원격 게시·병합·삭제·태그, 실제 거래소 주문, 추가 워크트리 삭제·prune·GC를 금지한다. 새로운 네트워크 관측·운영 호스트 접근은 별도 허가 범위로 분리한다.

## 1. 인수 및 고정 기준점
- Q21 직접 부모: `e2c7c73b4384f78d8449a2f2bfb1e5db3697b61c`, `refs/sealed/q21`, PARTIAL_QA_QUANT_REVIEW_REQUIRED.
- Quant: `31d8365704a875c308ee0142b900f65e38c1fe2b`; Lab: `c645070d0f38485d85f0a730bbb1668715afa4f6`; Fast: `2ed44f1d6da921be993cb90707ad8527ea47277d`; BTC: `7e25980c7fa44f18d9308cd7ac48e9344e5abc6e`; Evidence: `abc7f7ea145b9b82a5354b3c7e36f19a91a652e2`.
- Foundation R1 검토 ZIP SHA256 `03aa25d821151961e11e25b3ab68ffb2c2d77d02acc315796cd8872d70ba1585` (이번 전달본 기준). SHA256.json 57개, smoke body 해시, INTAKE, source units, readiness, Q22_START_CONTRACT, 전체 R1 코드 및 로그 확인. 원래 Foundation, Q21 원본, 이전 개정 Q22 프롬프트를 로컬에서 찾아 정확한 해시/경로를 기록한다. 찾지 못하면 대체하지 말고 해당 의존 경로만 차단한다.
- 여섯 저장소의 기존 고정 SHA 기반 브랜치·파일 인덱스를 재사용하고 변동분만 검사한다. 통합 후보에 포함되지 않은 W1/VWB/Hourly/Pine 구현은 Q22_DATA_AND_STRATEGY_READINESS의 원본 SHA 및 source path에서 직접 읽어 해당 코드·후속 반증을 연결한다. 201개 원격 브랜치, 100개 열린 PR은 R1 시점 스냅샷이지 새 성과 수가 아니다. 소스 잠금 파일에 path, blob SHA, SHA256, 부모, 의존 버전, 읽기 권한을 명시한다.
- Q18~Q21, 기존 R1 및 4개 통합 후보 불변. Q21을 직접 부모로 하는 신규 로컬 research/v022-convergence (이미 있으면 충돌 없는 후속 이름) 또는 overlay만 생성. R1 코드가 외부 파일에 의존하므로 재현 환경 bootstrap과 사전점검 명령을 별도 산출. 기존 353개 시험 전체나 M3 전체 재생을 반복하지 않는다. 변경 관련 시험 및 표본 감사를 수행한다.

## 2. 작업 단위 및 진행 규율
P0 인수 → P1 회계/시계 일반화 → P2 기준선 재현 → P3 후보별 인수/사전등록 → P4 적격 비교 실험 → P5 통합 및 독립 검산 → P6 인계. 각 작업 상태는 NOT_STARTED/RUNNING/PASS/FAIL/BLOCKED/NOT_APPLICABLE, 이유 및 의존성으로 구분한다. 독립적 경로는 다른 경로가 차단되어도 진행한다. 차단된 작업의 합격 조건을 낮추거나 편의상 새 이름/새 종목/새 기간으로 반복 탐색하지 않는다. 모든 실험은 결과를 열기 전에 사전등록 파일, 해시 및 시간을 기록하고, 결과 확인 후 변경은 새로운 연결된 시행으로 기록한다. 사용자가 이 프롬프트를 실행 지시하면 별도의 반복 확인 없이 오프라인 적격 실험을 진행하되, 기존 계약상 보호된 연구/새 관측/공식 등록에 대한 승인은 부여되지 않는다.

## 3. P1 — Smoke fixture를 연구용 공통 계약으로 일반화
R1 bridge.py는 batch 177, BTCUSDT, 비영(非零) 동결 비중, 최초 보유 0, NAV 10000, 편도 5bp, 1x, 유지율 .5% fixture에 한정한다. 이 파일은 보존하고 신규 모듈에서 기존 구현을 재사용한다.
- InstrumentSpec에 거래소, 상품, 결제·기초·호가 통화, 계약 승수, tick/step/min notional, 유효기간, 데이터 출처를 고정. Spot/linear/inverse를 분리하고 옵션은 데이터 적격 시 확장. float/Decimal 변환·허용 오차 명시.
- MarketData/FeatureSnapshot: event, receive, publication/available, decision, order arrival, fill, settlement 시계 분리. historical revised와 as-received를 혼용하지 않는다. stale/결측/격리/일부 관측 불가를 별도 표시하며 누락을 0으로 채우지 않는다.
- AlphaSignal/PositionTarget: 8개 C8 종목 동시 처리, 0 비중·롱·숏·유지·감축·청산·반전·기존 비영 보유, 최소 주문 미달 및 현금 잔액 지원. 목표와 실제 보유 및 체결 후 수량 구분. 전략별 희망 주문을 계좌/거래소/상품별로 상계한 뒤 순 주문량 계산.
- 통합 장부: 현금, 보유 수량, realized/unrealized PnL, 거래 비용, 펀딩, 담보, 환율, 현금 기회비용, 운영비, 종단 청산. funding은 정산 시점의 실제 보유에만 적용. 동일 자본의 현금/담보 이중 집계 금지. 여러 거래소 및 BTC/USDT 담보 간 이전·환전·잠금 명시. 선물 증거금은 비용과 별개.
- 위험: 실제 보유량과 진입 후 위험을 구분하고 EQ1 lag1 기존 초과 420일/최대 7.7169%를 재현 및 진단. 목표 위험과 실현 위험을 혼동하지 않는다. 위험 정책 개선은 별도 사전등록한 후보이며 EQ1 기준선 교체 금지.
- R1 gate의 항상 차단되는 fixture를 보존. 연구용 execution intent는 순목표/비용/가상 체결 계획과 실제 발송 불가를 구분. 실제 네트워크/주문 백엔드는 격리. 부정 테스트: 허용 키 누락·비정상 권한, 동일 receipt 재시도, 충돌, 중단 지점 복구, 미래 변경 불변성, stale, 부분 체결, unknown cancel, 역선물·펀딩 부호, 수량 내림, 상계, 회계 항등식, 동시 receipt 쓰기. R1의 두 프로세스 순차 시험을 crash/concurrency 완전 인증으로 표현하지 않는다.

## 4. P2 — EQ1/EQ2 회계 패리티
Q21의 동결 C8 종목/날짜 배열과 `daily_10bp_lag1.npz` 및 기존 성과 원장 해시를 인수한다. 원본 전략 함수/비중 계산과 Q21의 교정 결과를 재사용한다. 원래 비용 및 초기화, 동일 1065일 기준, 진입/청산 및 netting을 반영하여 양쪽 기준선의 날짜별 target, holdings, turnover, cash, funding, fee, NAV를 대조. EQ1 역사적 CAGR 약 9.1833%, EQ2 약 8.3984%, EQ1 Sharpe 1.484/MDD 약 6.98%는 비교용 기존 관측값이며 새 수익 결과가 아니다. 기존 Q20 920경로/665 대비/Holm 양수 0의 의미를 유지. 총 수익률 일치만으로 통과하지 않는다. 비중·수량·일별 현금흐름과 단위 검산 및 오차 한계를 사전등록. 검증되지 않은 현금흐름을 기존 값으로 강제 보정 금지. 이 단계는 신규 경제적 시행으로 집계하지 않는다.

## 5. P3/P4 — 연구 후보 사전등록 및 실제 적격 경제성 실행
비교군과 후보를 결과 전에 동결한다. 다음 ID는 제안된 연구 arm이고 서로 독립된 신규 알파 11개라는 뜻이 아니다. 동일 기간 비교는 historical/consumed이며 독립 미래 검증으로 승격하지 않는다. 기준선 재현 및 후보의 원본 신호·입력·비용·시간·거래원장 일치 후에만 결과 계산. 일봉 가격 기반 경로부터 진행한다. 데이터와 비용 경계 미달인 arm은 BLOCKED로 남긴다.

|ID|비교 내용|선행 조건|
|---|---|---|
|U00|EQ1 동결 기준선|원본 parity|
|U01|EQ2 동결 기준선|원본 parity|
|U02|EQ1 + Cross-Venue Carry|동시 양면 호가, 실제 정산시계, 담보/환전/leg risk; 기존 NO_TRADE 유지|
|U03A|EQ1 Trend → Acceleration Shifts 대체|원본 Pine/독립 Python 패리티, 현물 long/cash vs perp long/short 의미 유지; 2023 집중/2024 실패 유지|
|U03B|EQ1 Trend → VWB 대체|원래 신호·비용/노출 패리티, 기존 TV 미검증 표시|
|U04|EQ1 + Hourly Consensus|38건 중 신호/양면호가 동시 확인 0; 모델 민감도와 체결 검증 구별|
|U05|EQ1 + W1 현물 슬리브|시장 베타·XRP·최대 월 집중, 동일 자본/위험/노출 통제|
|U06|EQ1 + Reference Price Residual|T0 이후 별도 방향성/시각/라벨 사전등록|
|U07|EQ1 + M3 Liquidity State 실행 제어|연속 적격 12주 미달 STATE_TEST_BLOCKED; synthetic tests만 가능|
|U08|EQ1 + Funding/Basis 또는 변동성 상태 위험 제어|정산·가용시각, 동결 정책, 관측 영수증; 둘을 별도 arm으로 사전등록|
|U09|적격 후보군 위험예산 통합|후보 선택 규칙 및 학습/평가 분리, 공통 회계 통과|
|U10|U09 + 동적 헤지 또는 실행 정책|실제 보유량 기준, 헤지 비용 및 마진 계약 사전등록|

U03A/B 및 U05를 우선 원본 재현·적격 검토하고, 공통 데이터/전략 시점/원래 의미가 일치하면 역사적 연구를 실행. 기존 spot/cash 규칙을 자의적으로 short perp로 변환하지 않는다. 필요시 공통 spot 연구의 별도 비교군을 사용하고 EQ1과 직접 합산 금지. U02/U04/U06/U07/U08는 각자 필요한 조건만 검증. U09/U10은 충분한 적격 후보가 없으면 실행하지 않는다. Grid/MM/Options는 Q22에서 데이터·계약 및 회계 준비/fixture까지만, 별도 적격 사전등록이 있을 때만 연구하며 Q23로 독립 이관 가능.

사전등록 최소 항목: hypothesis_id, family_id, parent_run_id, baseline, candidate, source hashes, point-in-time universe, observed interval, consumed/protected status, sizing, signal latency, fee units, funding, execution convention, gross/net exposure, risk budget, cost and selection grid, endpoint and sample size, falsification/stop rules, multiplicity family, exact executable command. 모든 평가 기간 및 후보 목록을 결과 열기 전 고정. 10/20/40bp 왕복 비용 스트레스는 동일 비용 정의의 제안된 시나리오이며 원 계약과 다른 경우 별도 표로 유지. 초기 1k/10k USDT 자본 시나리오 및 월 0/5/10 USDT 운영비는 별도 민감도(실계좌 수수료 아님); 운영비는 펀드 전체 한 번만 차감. 신규 자산 선택은 결과 랭킹으로 하지 않는다.

주요 평가: 동일 기간 비용 후 paired return Δr, CAGR, Sharpe/Sortino, MDD, ES, turnover, gross/net, BTC beta, family correlation, marginal risk, funding/fee/slippage attribution, cash/collateral utilization, concentration, leave-one-largest period diagnostic(사후 귀속), 비용 스트레스, 집행 불확실성. 기본 비교는 동일 자본/고정 사전 정책. 동일 gross 및 위험 비교는 사전 추정/lagged 계산, 사후 평균노출 비교는 별도 비인과적 귀속. 통합 전후 상계 효과 분리. paired block bootstrap/의존성 고려, 구간 길이·난수·검정력·다중비교 family는 사전등록. PBO/DSR은 분모·독립 시행 수가 없으면 UNKNOWN. p값·신뢰구간·검정력 및 효과크기 구분. 성과를 확인한 뒤 좋은 전략만 골라 같은 표본에서 독립 검증했다고 표현하지 않는다.

## 6. 데이터 및 연구 원장 경계
Q21 M3 카탈로그 3008, 적격 목록 2964, raw 68,210,345,804 bytes. 2050 무표시/913 구조통과 검토/1 격리(2669), 44 미조회, 13 적격 주/최장 10주/paired availability 94.4558%. 원자료 SHA는 읽기 직전에 확인, 전체 복사 금지. R1의 177번만 직접 표본 확인 기록을 전수 해시로 부풀리지 않는다. 기존 12주·28일 warmup·19,999회·1/2/4주·Holm 4·상대 MSE 2% 계약을 완화하지 않는다. 별도 독립 미래 시점 필요. F2 과거 교정본과 당시 배포 자료를 분리. 661/672 7일 READY는 11/25~12/02의 품질 결과이며 현재 운영 인증이 아니다.
Crosswalk 3287행과 미복원 17개 슬롯, 기존 기각 및 미실행 가설 유지. 새 local trial registry에 canonical economic hypothesis와 parameter/model/period attempt를 분리하고 기존 실행은 exact/thematic/no-exact-link로 기록. Q22에서 동일 가설 재현을 새 독립 알파로 세지 않는다. 공식 전역 원장 기록 권한 0; 로컬 임시 원장은 append-only, immutable receipt, source pointer. 결과가 없으면 null/NOT_EVALUATED, 실패와 차단을 혼동하지 않는다.

## 7. 별도 운영·저장소 Track O (Q22 경제성 연구와 독립)
VPS 의존성 UNKNOWN, F2 생산기 hash mismatch, 28개 Temp + 4개 기존 Lab 소실 원인 UNKNOWN, 33개 원격 정리 후보, 게시·삭제 승인 0을 유지. 원격 변경 금지. 운영 호스트에 접근 권한이 없으면 확인 명령 목록/필요 증거만 인계하고 연구를 지속한다. Fast #17의 late hedge/first-exposure clock 문제는 Maker/Carry 실행 연구의 별도 회귀시험 항목으로 유지. R1이 이를 해소했다고 간주하지 않는다. 저장공간 시작 시 재측정. R1 단일 worker 약 9.68 GiB 예산은 Q22 전체 피크가 아니다. 주 단위 streaming, 원자료 read-only, checkpoint 두 세대, 중단 재개, 최소 여유 임계는 실제 파일/OS 사용량으로 사전 고정. disk full 시 원본 삭제나 새 경로 추측 금지.

## 8. 산출물과 완료 기준
- Q22_SOURCE_LOCK.json, Q22_INTAKE.json, Q22_TASK_DAG.json, Q22_PREFLIGHT_REPORT.md (의존 누락 및 보호 경계)
- 실제 재사용 Adapter 및 신규 테스트, 재현 명령, 환경 lock, Q22_ACCOUNTING_PARITY.json, Q22_BASELINE_LEDGER 또는 해시 및 경로
- Q22_STRATEGY_REGISTRY.json, Q22_PREREGISTRATION.json 및 hash/timestamp, Q22_LOCAL_TRIAL_LEDGER.jsonl
- Q22_PORTFOLIO_COMPARISONS.csv, paired_returns 및 positions/cash/cost ledgers (민감자료 원본은 로컬), Q22_RISK_AND_COST_STRESS.json, Q22_STATISTICAL_REVIEW.json, failed/blocked arms, independent audit receipt
- Q22_ACCEPTANCE.json, Q22_REPORT_KO.md, NEXT_Q23_HANDOFF.md, SHA256.json, 원자료/보호결과/개인경로/자격정보 제외 경량 검토 ZIP. 실행 불가능한 항목을 임의 fixture 결과로 대체하지 않는다.

완료 판정 분리: INTAKE, ACCOUNTING_PARITY, HISTORICAL_ECONOMIC_RESEARCH, INDEPENDENT_EVIDENCE, DATA_READINESS, EXECUTION_RESEARCH, PRODUCTION. 최소 한 개의 적격 실제 비교를 수행했는지 명시; 전부 차단되면 경제성 완료가 아닌 PARTIAL_BLOCKED로 종료하되 검증된 코드와 정확한 재개 조건을 남긴다. 최종 결론에는 결과 수, 새 시행 수, 순수 재현 수, 실패/차단 수, 정확한 명령 및 해시, 미완료 이유를 포함. 수익성이 없더라도 연구 결과를 보존하고 합격으로 변경하지 않는다. 모든 공식 권한 0, 기존 운영/원격 변경 0을 확인한다.
