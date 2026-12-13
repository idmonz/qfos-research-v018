# QFOS 연구 시작 계약

QFOS 관련 작업을 시작할 때 이 루트에서 다음을 실행한다. 다른 프로젝트에는 적용하지 않는다.

```text
python -B overlays/v0.23/memory.py start "해당 오류·모듈·전략의 검색어"
python -B overlays/v0.23/memory.py verify
```

- Quant lint 문제는 `start "Ruff SIM102"`, 펀딩 회계는 `frontier "accounting"`, 투자 가설은 `lineage EQ1`과 `failure U08V`처럼 구체화한다. 코드의 정확한 PR·커밋·blob과 선행 실패를 개발 기록에 남긴다. 운영 기준과 연구 기준을 구분한다.
- 새 Git 변경이 있으면 승인된 연구 환경에서 `python -B overlays/v0.23/memory.py update`로 메타데이터를 갱신하고 변경 경보를 검토한다. 대조 폴더를 사용해 이전 스냅샷을 보존한다. 새 tip과 main에는 자동 자격이 없다.
- 비교 전 경제적 지급자·위험·시계·대조군·비용·다중검정과 실패 조건을 등록한다. 비용 후 공통 NAV와 순수량을 확인한다. 원자료·봉인 결과·비밀정보를 게시하지 않는다. 본 계약으로 실거래, Testnet, 공식 등록, 운영 변경 권한을 얻지 않는다.
