# QFOS Q24 검토본

[연구 결과](Q24_REPORT_KO.md) · [판정](Q24_ACCEPTANCE.json) · [Q25 인수](NEXT_Q25_HANDOFF.md)

## 검토 순서

1. [Q23 방법론 감사](Q23_METHODOLOGY_AUDIT_SUPPLEMENT_KO.md), [가설 지도](METHODOLOGY_MAP.json), [연구 규칙](METHODOLOGY_REGISTRY.json), [생산성 분모](PRODUCTIVITY.json)
2. [공통 검색](RESEARCH_MEMORY_LIFECYCLE_REPORT_KO.md), [Git 출처 검증](MEMORY_VERIFICATION.json)
3. [승인 및 병합](QFOS_RESEARCH_MAIN_CONSOLIDATION_PLAN.md), [태그와 원본](MAIN_MERGE_RECEIPT.json), [복구 시험](LIFECYCLE_RECOVERY.json), [처리표](BRANCH_PR_DISPOSITION.csv), [저장소 정책](REPOSITORY_LIFECYCLE_POLICY.md)
4. [사전등록](Q24_PREREGISTRATION.json), [비용 후 결과](Q24_PORTFOLIO_COMPARISONS.csv), [검정](Q24_STATISTICAL_REVIEW.json), [원장](Q24_LOCAL_TRIAL_LEDGER.jsonl), [재현 영수증](Q24_TEST_RECEIPT.json)

## 검증

검토 ZIP은 새 폴더에 풀고 그 루트에서 아래 명령을 실행한다. Python 표준 라이브러리만 사용한다. ZIP에 들어 있는 SHA256.json을 기준으로 파일, 원장 체인, 비용 행, 판정과 권한을 확인한다. ZIP 자체의 무결성은 별도 SHA256과 대조한다.

```text
python -B overlays/v0.24/verify24.py
```

Git 전체 이력을 가진 비공개 저장소에서는 다음 명령도 사용할 수 있다. Windows에서 Git 줄바꿈 자동 변환이 적용되면 해시가 달라질 수 있다. 조회에는 정확한 원본 바이트를 사용한다.

```text
python -B qfos_memory.py verify
python -B qfos_memory.py latest EQ2
python -B qfos_memory.py audit-git .
python -B overlays/v0.24/test_memory24.py
```

## 연구 환경 재현

데이터가 허용된 기존 환경에서만 실행한다. Q22 requirements.txt와 원본 잠금, Q23 고정 파일 및 로컬 books.npz, C8 원본, 부모 코드가 필요하다. 별도 폴더에서 처음부터 재생해 기존 결과와 대조하는 진입점은 replay24.py다. 원본 Q24 장부가 있는 로컬 환경에서는 다음 시험도 가능하다.

```text
python -B overlays/v0.24/replay24.py
python -B overlays/v0.24/alternate24.py
python -B overlays/v0.24/future24.py
python -B overlays/v0.24/test_portfolio24.py
```

최초 연구 명령은 Q24 디렉터리의 python -B portfolio24.py와 python -B audit24.py였다. methodology.py는 Foundation의 고정 증거 저장소와 로컬 연구 원본을 요구한다. lifecycle 스크립트는 당시 원격 조사와 승인 전 점검용이다. 병합 전 상태를 현재 상태로 가정해 실행하지 않는다. 보호 결과, 일별 장부, 원자료, 비밀정보, 복구 번들 및 개인 환경은 ZIP에 포함하지 않는다. Q24의 신규 병합이나 운영 권한은 없다.
