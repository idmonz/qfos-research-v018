# Q24.1 인수와 Q25 이후의 재개 조건

2026-12-14 KST · [기존 계약](../v0.24/NEXT_Q25_HANDOFF.md) 보존 · [원래 역할 계약](../v0.24.1/ROLE_SPECIFIC_VALIDATION_CONTRACT.json) 보존

## 재개 지점

기존 계약의 Q24 말단은 계보상의 중간 지점이다. Q24 원장의 끝 01057e4b1770c175cfc4de15d93f08b13b1b157995bb5a4e352f5f86638b8f8e에서 Q24.1이 이어졌다. 연구 인수 기준은 476ee632c26c3874907ba8dc324733caa2d26d9a다. Q24.1 원장의 마지막 레코드 해시는 394df6162db79d680de5f640ecc350b73975d3141c68a97fe00b1bca8def7acf이고 파일 전체 해시는 b1346811a3d2453efe96ef4e3b83a6ad178c2e8bf5e0f270e64f8ad9114a4c9c다.

Q25는 위 레코드에서 직접 이어졌다. 다음 연구는 [장부 검산](Q25_ACCOUNTING.json)의 tail과 [원장](Q25_LOCAL_TRIAL_LEDGER.jsonl) 마지막 줄의 SHA-256이 1c59eeecd33cf50f04a42ebfaec9fd68a45b3b121cb3c6da5ffdb06e19651dcd인지 비교하고 seq 444부터 별도 버전에 기록한다. 줄바꿈은 해시에서 제외한다. Q21 미복원 17개와 전역 독립 시행 수 미상은 유지한다. DSR과 전역 PBO는 확정하지 않는다.

## 계승할 결론

- Q22의 5개, Q23의 8개, Q24의 9개, Q24.1의 36개 미채택을 유지한다. C12B의 회전율 개선은 회귀 기준이다. 실패한 규칙의 순위·폭·표본을 바꾸지 않는다.
- Q23의 L 단독 순 Sharpe는 0.561, EQ2는 1.420, 7/8 EQ2와 1/8 L은 1.565였다. 연 산술 순수익 차이는 −0.450%p, 변동성 차이는 −0.831%p였다. EQ2와 L의 일별 상관 −0.197과 고점 미회복 구간 중첩 86.4%는 동시에 성립한다. 대체 실험은 달랐으며 최고 월 제외와 지연 시험에 실패했다.
- [Q24.1 보고서](../v0.24.1/QFOS_WEAK_ALPHA_STACKING_REPORT_KO.md)에서 12개 후보 중 단독 순 Sharpe 음수는 4개였다. 모멘텀·펀딩·반전 Top1과 Top2의 상관은 각각 0.806, 0.732, 0.792였다. 7개 전략군 다양성과 평균 절대상관을 우선한 순서였고 780일 공통 구간의 36개 비교 모두 EQ2가 앞섰다. 각 조합 전체에 걸친 동일 위험·동일 gross 대조가 부족했다. 이 결과를 다른 시장이나 모든 약한 알파 결합으로 일반화하지 않는다.
- 같은 역사에서 조합 순서·가중치·문턱을 다시 최적화하지 않는다. 별도 미소비 표본의 신규 사전등록에서는 추정 오차를 차감한 기대 순수익, 기존 책과 부호 있는 공분산, 거래비용, 꼬리 손실, 역할을 함께 사용한다. 각 학습 구간 안에서만 추정하고 동일 예상 위험·총노출 및 단순 축소 대조군을 먼저 고정한다. 동일 메커니즘의 변형은 한 군으로 유지한다.

## 버전과 작업 순서

[PR #7](https://github.com/idmonz/qfos-research-v018/pull/7)은 main으로 전환해 병합했다. main은 f26c136eec2ccc7be11c70dc2536540dc7f90478이다. Q25 게시 브랜치는 research/v025-economic-breadth다. #7 승인은 후속 병합·삭제·배포로 이어지지 않는다.

저장소 루트의 AGENTS.md와 qfos_memory.py가 진입점이다. 환경별 캐시는 로컬에만 둔다.

~~~text
python -B qfos_memory.py start "carry"
python -B qfos_memory.py verify
python -B qfos_memory.py pr "research#7"
python -B qfos_memory.py branch "research#research/v024-portfolio"
python -B qfos_memory.py latest EQ2
python -B qfos_memory.py latest Q25_EQ2
python -B qfos_memory.py failure BASIS
python -B overlays/v0.25/verify25.py
~~~

원격 메타데이터 변경 후 승인된 루트에서 update와 events를 실행한다. 버전, UID, PR, 커밋, blob, 기각 근거를 함께 인수한다. Q25의 GATES_NOT_MET은 미판정과 차단도 포함하므로 [원래 상태](Q25_STATISTICS.json)를 함께 읽는다. 기존 동결판 안에 새 캐시를 쓰지 않는다.

## 관측 개시와 자격 판정

[5단계 계약](FUTURE_OBSERVATION_CONTRACT_V2.json)에서 8,559~257,166일은 과거 표준오차와 정상성을 가정한 검정력 민감도다. 과거 탐색, 공학적 수집 시험, 미래 경제성 증거, 정식 통계 자격, 운영 자격은 별도로 관리한다. 공학적 수집은 지금 시작했고 미래 경제성 표본은 0일이다.

연속 수집은 별도 계약에서 원문 보존 권리·시계·규칙 이력·비용·수집 주기를 확정한다. 경제성 T0와 워밍업 이후 첫 완전한 UTC일부터 대응 관측을 적립한다. 수신 시점 원문, 상태 전이, 지연 및 수정본을 구분하고 필수 자료의 누락·역전은 판정을 동결한다. 중간에는 품질만 확인한다. 사전에 고정한 단일 종점에서만 손익을 평가한다. 검정력 미달은 미판정으로 남긴다.

기존 L 5개 실험의 확증 기준은 [원 계약](../v0.24/FUTURE_OBSERVATION_CONTRACT.json)과 기존 인수 문서를 모두 계승한다. Holm 8, 14일 중심, 7·14·28일 각 19,999회, 1%p, 최선 월 제외, 40bp 및 추가 1일 지연 조건을 바꾸지 않는다. Q25의 비용 2배 진단으로 이를 대체하지 않는다. 모든 금융·운영 권한은 0이다.
