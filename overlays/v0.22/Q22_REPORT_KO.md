# QFOS v0.22 CONVERGENCE 연구 결과

2026-12-13 KST · 비공개 오프라인 검토본 · [판정](Q22_ACCEPTANCE.json) · [비교표](Q22_PORTFOLIO_COMPARISONS.csv) · [재현](REPRODUCE.md) · [후속 조건](NEXT_Q23_HANDOFF.md)

**판정은 역사적 경제성 연구 완료, 채택 0건이다.** EQ1에 직접 적용한 변동성 축소 규칙은 예상 위험 한도 초과를 줄이면서 수익률을 낮췄다. 현물 W1과 VWB의 비용 후 평균 차이는 양수였으나 추정 오차가 크다. 두 현물 전략을 무기한선물 포트폴리오에 합할 근거는 확보하지 못했다. 포트폴리오 변경을 지지하지 않는다.

## 1. 어떤 경로를 실행했는가

|구분|결과|
|---|---|
|INTAKE · ACCOUNTING_PARITY|PASS · R1 검토본 57항목, C8 8종목 1,065일 × 2개 원장|
|HISTORICAL_ECONOMIC_RESEARCH|PASS · 13개 arm 중 기준선 2, 평가한 후보 4, 차단 7. 후보의 검정 5건 모두 경제성 기준 미달, 계산 실패 0|
|INDEPENDENT_EVIDENCE|BLOCKED · 다른 산식과 새 디렉터리 재현은 통과. 독립 미래 표본 없음|
|DATA_READINESS · EXECUTION_RESEARCH|BLOCKED · 일봉과 과거 원장은 사용 가능. 미시구조 연속성, 배포 당시 관측과 실제 집행 증명 부족|
|PRODUCTION|BLOCKED · 공식 원장, 승격, 자본, 포지션, 주문, 배포, 실거래, Testnet 권한 모두 0|

신규 경제 정책은 U08V 1개다. 기존 현물 전략을 대상으로 4개 대조를 추가했고 신규 독립 알파는 0개다. 순수 재현·참조는 lag1 두 건, lag0 두 건, W1 6개·VWB 7개·Acceleration Shifts 8개 원장으로 25건이다. 13개 비용 후 표 행과 선물 54개·단일 현물 48개·6종 현물 13개 시나리오는 기본 경로를 포함하며 독립 시험 수에 더하지 않는다. [임시 원장](Q22_LOCAL_TRIAL_LEDGER.jsonl) 152행은 위 항목과 차단을 분리한 해시 체인이다. 기존 Crosswalk 3,287행, 미복원 17슬롯, Q20의 920경로와 665대조, Holm 양수 0을 유지했다.

## 2. 기준선과 위험

동결 일자 2024-01-01부터 2026-11-30까지 보유하고 12월 1일 시가로 청산했다. 10,000 USDT, 왕복 10 bp, 운영비와 현금 수익률 0이다. 주문 전 보유량을 이월해 비용 차감 후 수량을 구했다. Q21의 원장 열, C7, 기존 독립 구현과 일별로 대조했다. 가중치는 완전히 일치했다. 최대 수량 오차는 7.28×10⁻¹², NAV 오차는 5.46×10⁻¹² USDT 이하였다. 수량·금액 허용치는 각각 10⁻⁹와 10⁻⁷이다. 역사적 원장은 float64로 계산하고 거래 단위 시험은 Decimal로 수행했다.

|경로|CAGR|Sharpe|MDD|연 변동성|수수료 USDT|펀딩 순액 USDT|최종 USDT|
|---|---:|---:|---:|---:|---:|---:|---:|
|EQ1 lag1|8.267%|1.313|8.557%|6.198%|461.11|+14.67|12,608.03|
|EQ2 lag1|8.486%|1.420|9.277%|5.859%|401.18|−13.80|12,682.91|
|U08V|6.911%|1.193|8.616%|5.740%|434.31|+22.11|12,153.12|

기존 CAGR 9.1833%·8.3984% 및 EQ1 Sharpe 1.484·MDD 6.979%는 **lag0**에서 확인했다. 요청한 lag1과 시계가 다르므로 둘을 함께 기록했다. EQ1의 거래 직전 이월 보유량은 6% 초과 376일, 최대 15.48%였다. 거래 후 가중치에 체결일 공분산을 적용하면 420일, 최대 7.7169%다. EQ2는 진입 후 343일이다. 이 값들은 사전 예측치와 별도로 측정한 위험이다.

U08V는 신호 시점 이전 20개 종가 수익률로 추정한 연 변동성에 따라 EQ1 비중을 최대 1배, 목표 6%로 409일 축소했다. 진입 후 초과는 234일, 최대 6.5871%로 남았다. EQ1 대비 최종 자산은 454.92 USDT 적었다. 방향이 같은 단일 벡터라 매일 위험과 gross를 같게 맞추면 원래 비교 차이가 없어진다. 슬리브 간 상계 절감 실적도 없다. 계좌·거래소·상품별 상계는 시험으로만 검증했다.

## 3. 사전등록된 비용 후 대조

2026-12-13 12시 53분 06초 KST에 [사전등록](Q22_PREREGISTRATION.json)을 동결했다. SHA256은 `6a9637045d6daccdf773873929a10370bf97d11ef278a41f648cf36338489922`이다. 아래 차이는 후보에서 대조군을 뺀 일별 수익률의 산술평균 × 365다. 연복리 차이와 구분한다.

|후보와 대조군|비용 후 CAGR 후보 / 대조|연평균 차이 %p|명목 95% 구간 %p|Holm p|최대 기여 월 제외 %p|80% 최소 검출 효과 %p|
|---|---:|---:|---:|---:|---:|---:|
|U08V / EQ1|6.91 / 8.27%|−1.287|−2.424 ~ −0.343|0.07675|−1.381|1.81|
|U05 W1 / C_GROSS|11.60 / 9.76%|+1.523|−0.815 ~ +3.679|0.53415|+1.098|3.90|
|U03B VWB / GROSS_CONTROL|4.97 / 3.78%|+1.564|−3.551 ~ +6.663|0.57640|+0.335|8.93|
|U03A BTC / 이전 노출|35.96 / 133.67%|−62.841|−124.787 ~ −6.528|0.14440|−73.378|103.48|
|U03A ETH / 이전 노출|32.31 / 63.66%|−31.163|−90.490 ~ +24.465|0.57640|−41.557|100.45|

[통계표](Q22_STATISTICAL_REVIEW.json)는 동일 날짜 쌍을 원형 이동 블록으로 19,999회 추출했다. 주 분석 14일, 민감도 7·28일, 난수 시드 22001213 + 블록 길이, 양측 검정과 5개 Holm 보정을 사용했다. 0.5%p에 대한 근사 검정력은 약 1.0~5.2%에 그친다. 효과가 없다고 단정할 근거도 약하다. DSR·PBO와 전역 독립 시행 수는 미상이다. 이력 소비와 전략 선택 편향은 이 보정으로 해결되지 않는다.

- **W1과 VWB**는 2022~2024년 1,096일, 6종 현물, 초기 1,000 USDT, 편도 수수료 10 bp와 불리한 체결 2 bp, 매월 5 USDT를 적용했다. W1의 MDD는 34.69%, 대조군은 37.09%였다. 운영비 전 이익 570.51 중 XRP 기여가 262.53 USDT로 46.0%다. 대조군 일별 수익률과 상관이 0.998이다. VWB의 MDD는 34.85%로 대조군 31.46%보다 컸다. 두 위험 대조군의 CAGR은 각각 9.66%, 3.27%였다. 실현 평균 gross는 W1 38.24%와 대조 38.14%, VWB 30.54%와 대조 28.00%로 완전히 같지 않다.
- **Acceleration Shifts**는 2023~2024년 731일 BTC·ETH 각각 long/cash로 계산했다. 2022년 보정 구간의 과거 노출은 둘 다 100%였다. 초기 1,000 USDT, 편도 10+5 bp, 외부 월 5 USDT를 적용했다. #123 원본 결과 4개가 로컬 원장과 일치했다. 합산 편도 15 bp에서 순이익은 850.13·751.99, 30 bp에서 832.48·735.22 USDT다. 같은 평가기간의 평균 노출을 사후 적용한 상대 손익은 15 bp 기준 2023년 +436.89·+391.58, 2024년 −278.06·−41.89 USDT다. 최우수 월 제거 시 둘 다 음수였다. 이 사후 대조는 선택에 쓰지 않았다.
- Pine 원본 해시와 Python 신호·거래원장 검산을 통과했다. TradingView 엔진 인증과 시점별 상장·필터 복원은 미완료다. 현물을 숏 선물로 변환하거나 EQ1에 더하지 않았다.

## 4. 비용, 검산과 제한

[비용 시나리오](Q22_RISK_AND_COST_STRESS.json)에서 10,000 USDT, 운영비 0, 왕복 20/40 bp의 CAGR은 EQ1 6.83/4.01%, EQ2 7.23/4.77%, U08V 5.54/2.86%다. 1,000 USDT와 월 10 USDT에서는 10 bp여도 각각 −4.23%, −3.96%, −5.70%였다. 운영비는 펀드에 월 1회 적용했다. 선물은 별도 슬리피지 0 가정이다. W1과 VWB의 FEE3 CAGR은 각각 11.22%와 3.29%다. 원본의 후보 비용만 바꾼 비대칭 진단이다. 6종 현물은 최소 수량 규칙 때문에 10배 비례 복제하지 않았다. [운영비 39개 진단](Q22_RECONCILIATION.json)은 체결을 고정한 회계 민감도로만 사용한다.

[독립 원가 검산](Q22_INVENTORY_CHECK.json)은 세 원장의 실제 보유량에 각 25,560건의 개별 펀딩을 적용했다. 시가 직후부터 다음 시가까지 오른쪽 경계 포함이며 다음 리밸런싱보다 먼저 정산한다. 이동평균 원가, 실현·미실현 손익과 수수료로 복원한 최대 일별 NAV 오차는 3.64×10⁻¹¹ USDT 이하다. 공통 입력과 보유량을 조건으로 한 계산 검산이다. 1배 잔여 담보는 대용 지표다. 실제 거래소 청산엔진, 이자 수익, 교차 담보 이동은 검증하지 않았다.

[신규 시험](logs/tests.txt) 15개가 통과했다. 권한·네트워크 차단, 시각·결측, 역선물·펀딩, 통화 잠금, 부분체결·취소 불명, 미래 입력 변경, 최초 노출 지연, 5개 프로세스 동시 영수증 작성, 강제 종료 뒤 최신 체크포인트 손상과 복구를 포함했다. 실제 디스크 고장이나 운영 주문 경로의 인증은 아니다. 재현용 새 폴더에서 12개 명령을 실행해 [28개 파일](Q22_REPLAY_CHECK.json)의 해시가 일치했다. 이 중 원래 동결한 사전등록·잠금 5개도 비교 대상이다. R1의 기존 353개 시험과 M3 전체 재생은 반복하지 않았다.

## 5. 유지한 차단과 인계

U02 양면 호가와 자본 이동 증거 부족으로 NO_TRADE, U04 동시 증거 0/38, U06 T0 이후 방향·레이블 미동결, U07 최장 연속 10주로 12주 미달, U08F 가용 시각과 정산 영수증 부족, U09 공통 적격 후보 부족, U10 헤지 계약 및 U09 미성립이다. Grid/MM과 옵션은 체결·마진 자료 준비 단계다.

Q21의 M3 3,008개 중 2,964개 적격, 2,050개 무표시·913개 검토·2669번 격리, 44개 미조회, 적격 13주, paired 94.4558%를 인수했다. 이번에 다시 읽은 M3 배치는 0이다. F2 661/672는 과거 11월 25일~12월 2일의 품질 기록이다. 당시 생산기 해시 불일치와 운영 의존성은 미해결이다. [Q23 인계](NEXT_Q23_HANDOFF.md)에 필요한 증거와 판정 조건을 기록했다.

## 6. GitHub 게시와 보존

R2에 따라 모두 기존 비공개 저장소에 정상 push하고 Draft PR을 만들었다. 아래는 P5 게시 직후의 [원격 조회](GITHUB_P5_READBACK.json)다. 최종 패키지 커밋은 자기 참조를 피하기 위해 ZIP 외부의 GITHUB_FINAL_READBACK.json에 기록한다. CI 없음은 통과로 집계하지 않는다.

|저장소 및 브랜치|전체 SHA|Draft PR|CI|
|---|---|---|---|
|[idmonz/binance_fast_bot_lab · integration/derivatives-foundation](https://github.com/idmonz/binance_fast_bot_lab/tree/integration/derivatives-foundation)|2ed44f1d6da921be993cb90707ad8527ea47277d|[#18](https://github.com/idmonz/binance_fast_bot_lab/pull/18)|[success](https://github.com/idmonz/binance_fast_bot_lab/actions/runs/49063183262) · [success](https://github.com/idmonz/binance_fast_bot_lab/actions/runs/49063173820)|
|[idmonz/quant_alpha_local_bootstrap · integration/research-foundation](https://github.com/idmonz/quant_alpha_local_bootstrap/tree/integration/research-foundation)|31d8365704a875c308ee0142b900f65e38c1fe2b|[#124](https://github.com/idmonz/quant_alpha_local_bootstrap/pull/124)|[failure](https://github.com/idmonz/quant_alpha_local_bootstrap/actions/runs/49063183591)|
|[idmonz/qfos-research-v018 · research/foundation-r1](https://github.com/idmonz/qfos-research-v018/tree/research/foundation-r1)|456f976d92ab1b0804a97d82c8d3fc4752559e7d|[#4](https://github.com/idmonz/qfos-research-v018/pull/4)|없음|
|[idmonz/qfos-research-v018 · research/v022-convergence](https://github.com/idmonz/qfos-research-v018/tree/research/v022-convergence)|4ed499b07250dad026602252f1c43628d668c3bf|[#5](https://github.com/idmonz/qfos-research-v018/pull/5)|없음|
|[idmonz/btc_deterministic_trader · integration/execution-foundation](https://github.com/idmonz/btc_deterministic_trader/tree/integration/execution-foundation)|7e25980c7fa44f18d9308cd7ac48e9344e5abc6e|[#13](https://github.com/idmonz/btc_deterministic_trader/pull/13)|[success](https://github.com/idmonz/btc_deterministic_trader/actions/runs/49063183422)|
|[idmonz/qfos-research-v018 · research/v021-review](https://github.com/idmonz/qfos-research-v018/tree/research/v021-review)|a12f9e68720035dd18e66dccc00eca8822a3d1a2|[#3](https://github.com/idmonz/qfos-research-v018/pull/3)|없음|
|[idmonz/qfos_alpha_research_lab · integration/data-foundation](https://github.com/idmonz/qfos_alpha_research_lab/tree/integration/data-foundation)|c645070d0f38485d85f0a730bbb1668715afa4f6|[#113](https://github.com/idmonz/qfos_alpha_research_lab/pull/113)|[success](https://github.com/idmonz/qfos_alpha_research_lab/actions/runs/49063183146) · [success](https://github.com/idmonz/qfos_alpha_research_lab/actions/runs/49063173613)|

Quant의 Windows와 Ubuntu CI가 Ruff SIM102 1건과 RUF100 2건으로 실패했다. src/research/sparse_screen.py 360행, tests/test_candidate_lifecycle.py 663행, tests/test_handoff_ledger.py 320행이다. 부모 426b33b75c03f4b38715fb15b05f719fbbe01c1b와 통합 SHA의 src, scripts, tests 경로 Git 차이는 0이다. 고정 후보는 유지했다. BTC는 기존 #12의 연구 브랜치를 기반으로 했다. Lab과 Fast는 각각 두 실행을 확인했다. Evidence는 읽기 전용으로 유지했다.

원본 네 후보는 추가 파일만 게시했다. 통합 후보 밖의 전략은 해시와 경로만 연결했다. 외부 지표 코드와 시장 원문의 재배포를 피했다. Q21 internal_only 봉인은 직접 전송하지 않았다. Q20 위의 선별 코드와 집계 34개 파일에서 R1 공통 어댑터·시험·한국어 보고서·주제 색인·Q22 계약으로 이어지며 Q22는 이 검토 브랜치를 잇는다. 여러 저장소에 의존하는 R1 코드는 QFOS Research에 두었다. Q21 전체 내부 로그와 보호 자료, 개인 호스트 경로, 인증정보, 거래별 자료와 대형 바이너리, 내부 게시 도구는 제외했다. 네 후보의 추가 파일은 각각 비밀·경로·자료·라이선스 표식과 운영 트리거를 점검했다. 실제 VPS의 자동 갱신 대상은 미확인이다. 운영 참조와 main은 건드리지 않았으며 태그·삭제·병합·배포는 0이다.

로컬 봉인 직접 부모는 e2c7c73b4384f78d8449a2f2bfb1e5db3697b61c이다. Q22의 단계별 커밋을 아래에 기록한다. 원격에는 봉인 원본 대신 동일한 Q22 코드와 집계만 실었다.

|단계|로컬 봉인 계보|GitHub 검토 계보|
|---|---|---|
|P0~2|5b77d4ab60a3d28285c5f9f2f887f29c7747be56|f5cbf173ac594ca1aabe9e59d80cbd6ce84038af|
|P3|bf83f74e0e43137c1f44a3fe8f6bbf7e80c74b34|ccad122955e983a8297c0304513c03f48e332876|
|P4|032c283f0716ca8ce13ad779e23a8871497ec28e|965b8a491e0c0738b587bb36e56870b14fdb993b|
|P5|d74f2daa2a240aaa555c3f6e674a57a61b97aabe|4ed499b07250dad026602252f1c43628d668c3bf|
