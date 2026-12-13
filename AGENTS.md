# QFOS 연구 시작 계약

이 루트의 QFOS 작업에만 적용한다. 작업 전에 아래 명령을 실행하고 오류·모듈·전략의 실제 검색어를 넣는다.

```text
python -B qfos_memory.py start "Ruff SIM102"
python -B qfos_memory.py verify
```

- `frontier accounting`, `lineage EQ1`, `latest EQ2`, `failure U08V`, `method HMM`, `pr "quant#122"`처럼 구체화한다. 접두어는 `python -B qfos_memory.py`다. 개발 기록에 원본 버전·커밋·PR·blob과 기각 이력을 남긴다. 같은 이름의 모델은 uid로 구분한다.
- Git 변경 또는 새 연구 기록이 있으면 승인된 연구 환경에서 `python -B qfos_memory.py update`로 메타데이터를 갱신하고 `python -B qfos_memory.py events`로 경보를 검토한다. 갱신은 루트의 로컬 캐시에서 진행한다. 고정된 과거 패키지에서 버전별 갱신기를 실행하지 않는다. 이전 인덱스 복구 또는 갱신 대기 상태라면 해당 분기 tip을 다시 확인한다.
- 병합·브랜치 정리 후에도 `branch`와 `pr`로 이전 SHA를 조회한다. 검증은 당시 범위와 정확한 SHA에만 해당한다. 새 tip·main·연구 게시에는 금융 전략 등급을 자동 부여하지 않는다.
- 비교 전에 지급자·위험·관측 시계·대조군·비용·다중검정과 실패 조건을 등록한다. 비용 후 공통 NAV와 순주문을 확인하고, 독립 미래 관측과 소비한 표본을 분리한다. 원자료·봉인 결과·비밀정보를 게시하지 않는다. 이 계약으로 실거래·Testnet·승격·운영 권한을 얻지 않는다.
