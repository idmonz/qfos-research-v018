# Q24 인수 계약

1. 기존 연구 루트에서 아래를 먼저 수행한다. 209개 원격 경로와 259개 PR은 Q23 관측 시점의 탐색 기준이다. 현재 tip과 이전 시점은 구분한다. CI가 통과한 SHA, 이전 해법과 경제적 실패를 확인한 뒤 시작한다.

```powershell
python -B overlays/v0.23/memory.py verify
python -B overlays/v0.23/memory.py start "Ruff SIM102"
python -B overlays/v0.23/memory.py frontier "microstructure"
python -B overlays/v0.23/memory.py pr "quant#122"
python -B overlays/v0.23/memory.py lineage EQ2_REPLACE_L
python -B overlays/v0.23/memory.py portfolio EQ2
python -B overlays/v0.23/memory.py failure U08V
python -B overlays/v0.23/memory.py mechanism netting
python -B overlays/v0.23/memory.py method timing
python -B overlays/v0.23/memory.py history 44
python -B overlays/v0.23/test_memory.py
```

2. 원격 변경 확인은 승인된 로컬 Foundation 환경의 별도 연구 복제본에서 `python -B overlays/v0.23/memory.py update`로 수행한다. 원본 검토본의 해시를 보존한다. GitHub 읽기와 gh 인증이 필요하다. 이전 상태는 internal/graph_*.json, 경보는 internal/latest_alerts.json에 있다. 브랜치·PR·태그는 목록을 다시 읽고 부모·파일 식별은 변경된 tip을 중심으로 보완한다. HEAD_DRIFT_REVIEW와 RUFF_PIN_LOST를 해소하기 전 새 SHA에 기존 검증 등급을 붙이지 않는다. PR #124는 기준 부모와 수정 SHA를 함께 유지한다.
3. Q23 임시 원장의 끝 해시 f7f3372a144cf2212e46dfe767550217995076c09103a8c47c6f3e7727fb1e00을 다음 구간의 선행 영수증으로 연결한다. Q22 5건, Q23 8건의 미채택을 보존한다. 기존 Q21 17개 미복원과 전역 독립 시행 수 미상 상태를 유지한다.
4. Q23의 L은 **독립 구간 검증 대기**만 허용된다. 단독·혼합·대체를 별도 가설로 기록한다. 양의 성과를 이유로 월·기간·종목·순위 폭을 바꾸지 않는다. A의 부호 반전도 신규 경제 근거 없이 시행하지 않는다. 신규 평가에는 승인 후 수집한 독립 구간, 시점별 거래 가능 종목과 계약 규칙, 실제 수수료와 펀딩 영수증이 필요하다. 최소 효과 1%p와 목표 검정력 80%를 충족할 표본 산출, 의존 블록, 다중성 및 중단 규칙을 먼저 고정한다. 장기 자료가 모이기 전에는 효과 크기를 보고하고 승격을 보류한다.
5. 이미 검증된 과거 원장은 코드 변경의 회귀에만 활용한다. U09는 독립 후보와 선택창, U10은 추가로 실제 보유량·체결·마진·헤지 순서가 필요하다. Q23의 이상화한 BTC 헤지는 U10 인증이 아니다. M3 연속 적격 12주·준비 28일·1/2/4주 블록·19,999회·Holm 4·상대 MSE 2% 조건은 그대로다. F2 당시 배포와 사후 정정, VPS 실제 배치 SHA는 별도 영수증을 요구한다.
6. 대체 전략은 Grid의 오픈 재고 전체 MTM, 시장조성 큐·부분체결·취소와 최초 노출시각, Carry 동시 양면 호가·환전·담보 이전, 옵션의 만기별 체인·마진·정산 계약을 확보한 경로만 실행한다. 증거가 없는 경로의 손익은 null이다. 새 운영 권한은 없다.
