# QFOS 저장소 수명주기 및 정리 기준

## 결정 원장

`BRANCH_PR_DISPOSITION.csv`에서 저장소와 head 또는 PR 번호로 조회한다. Q23의 원격 209개 브랜치와 당시 열린 108개 PR을 별도 317행으로 고정했다. 마지막 #6 원본은 원격 재조회 SHA를 반영했다. 브랜치별 고유 기능 표본, 결과와 선행 분류는 기존 연구 인덱스의 증거 범위를 따른다. 파일 표본은 구현 체계 전체의 검증을 의미하지 않는다. 증거가 부족하면 미확인으로 남긴다. `merged_at_exact_sha`는 같은 SHA의 과거 병합 기록, `reachable_from_default`는 기본 브랜치에서의 실제 도달성이다. 동일한 변경 내용만으로 도달성을 인정하지 않는다.

|판정|브랜치|열린 PR|처리|
|---|---:|---:|---|
|MERGED_REACHABLE|33|0|기본 브랜치 포함 확인. 소비자와 다른 참조의 재검토 후 정리 심사|
|SUPERSEDED_ARCHIVED|0|0|대체 구현의 동등성, 실패 기록 보존 및 복구가 증명된 경우에만 적용|
|UNIQUE_REUSABLE|17|17|독자 기능을 선별하고 기존 대조군과 회귀시험|
|REJECTED_RESEARCH|1|1|기각 사유를 고정하고 의존 PR 해소까지 보존|
|ACTIVE_RESEARCH|7|6|누적 연구 main 및 이번 일괄 통합 계보|
|RUNTIME_REQUIRED|19|5|기본 브랜치 또는 선행 운영 기준 유지. 실운영 확인 범위는 별도 표시|
|PROTECTED|5|0|Evidence 기본 브랜치, Lab 증거 브랜치, Quant R6 관련 3건 변경 금지|
|UNKNOWN|127|79|소유자·근거·종속성 검토까지 유지. 삭제 후보에서 제외|

- 정리 심사 33건은 Quant 26, BTC 3, Lab 2, Fast 2건이다. 정확한 목록은 `LIFECYCLE_SNAPSHOT.json`의 저장소별 `prior_cleanup_review`와 CSV의 `CLEANUP REVIEW` 행이다. 이는 삭제 허가가 아니다. 기존 조건을 통과하지 못한 다른 브랜치를 건수 목표에 맞추어 추가하지 않는다.
- 통합 대상이었던 Research #1~6의 원본은 현재 main에서 도달 가능하다. #6 병합, #1 자동 병합 처리, #2~5 종료 및 여섯 태그 게시만 승인·집행됐다. 최초 표의 `authorized_now`는 일괄 승인 전 판정이다. 기준 시점 이후의 결과는 `MAIN_MERGE_RECEIPT.json`과 `LIFECYCLE_AFTER.json`을 따른다. 후속 #7이 사용하는 Q23 기준도 유지한다.
- 재사용 심사 순서는 BTC #12·13·7, Fast #18·17·7, Lab #113·109, Quant #112·124·93·94·98·122·123·106·104다. 저장소별 Foundation 후보는 BTC #13, Fast #18, Lab #113, Quant #124다. 운영 기준과 연구 기준의 차이를 확인하고 공통 회계·자료·시험·체결 모듈만 격리 검토한다. 음의 경제성 결과는 원장에 보존한다. 구현 채택으로 전략 판정을 변경하지 않는다.
- 미확인 PR 79건 중 70건은 다른 열린 PR의 직접 기준이다. 종속 관계를 해소할 때 자식의 고유 변경을 먼저 검토한다. BTC #7, Lab #19·45·46·105·110, Quant #44·45는 PR 응답의 기준 SHA와 실제 브랜치 SHA가 달랐다. 이 8건은 채택 직전에 최신 기준을 다시 고정하고 차이와 시험을 재계산한다.

## 복구 조건과 시험 범위

1. 제한된 로컬 보관소 `QFOS_Foundation/vault`의 저장소별 기본 bundle을 `review` 복원 영수증의 SHA-256 및 ref 목록과 대조했다. 독립 복원본의 ref와 고정 커밋 존재를 다시 확인했다. 기존 전체 복원 및 fsck 영수증을 사용했으며 전체 자료를 반복 전개하지 않았다. 4개 통합 후보의 review bundle도 해시·복원 트리·선행 조건을 재검사했다.
2. `overlays/v0.24/internal/lifecycle/research-post-foundation.bundle`은 Research 기본 복원본 Q20 `7916a431263c6d428aa9f00dea1bd5ed1cc3bd9c`을 요구한다. 같은 디렉터리의 `quant-post-foundation.bundle`은 Quant review 복원본 `31d8365704a875c308ee0142b900f65e38c1fe2b`를 요구한다. 이 두 증분 파일만으로는 복구할 수 없다.
3. 증분 시험은 원본 저장소와 분리된 bare 저장소에서 기존 복원본의 객체를 기준으로 삼았다. `git bundle verify`, `git bundle unbundle`, 복원 ref 지정, `git fsck --connectivity-only`, 조상 관계와 트리 동일성 검사를 수행했다. 복구 시 CSV의 archive·requires_base·archive_ref·sha·tree를 이 순서로 대조한다. 증분 head 내부의 과거 커밋도 원본 SHA로 직접 확인한다. 실제 증거는 `LIFECYCLE_RECOVERY.json`에서 확인할 수 있다. 원자료와 bundle은 배포하지 않는다.
4. 재검산은 원래 조사 자료와 복원 환경이 있는 별도 로컬 사본에서 `python -B lifecycle_recovery.py`, `python -B lifecycle_disposition.py` 순서로 수행한다. 현재 GitHub 상태는 새 시점으로 분리한다. 최초 PR 스택 전용 조회기 `lifecycle_remote.py`는 병합 전 상태를 전제로 하며 기존 스냅샷을 덮어쓸 수 없다. 조사 이후의 #7 및 병합 커밋은 다음 보존 주기에 추가한다.

## 이후 운영 원칙

Research의 main은 누적 연구 기준이다. Q24부터 버전별 단기 브랜치 하나와 검토용 PR 하나에 의미 있는 개발 커밋을 쌓는다. 개별 시행은 Trial Ledger에 가설·대조군·비용·판정·실패·정확한 코드와 자료 해시를 추가한다. 주요 연구 배포에만 Release를 사용한다. 완료 시 최신 기준, 보호 범위, 정책·트리거, 소비자, 시험, 봉인 분리와 복구를 다시 확인하고 필요한 승인을 받아 원본 SHA를 보존하는 방식으로 main에 통합한다. 원본 태그는 이동하지 않는다.

브랜치 정리 직전에는 원격 SHA 일치, 독자 커밋 도달성 또는 검증된 대체 이력, 독립 복구, 다른 PR·CI·VPS·서비스·문서 참조와 운영 담당 여부를 다시 검사한다. 한 항목이라도 미확인이면 보류한다. 승인 목록에는 정확한 저장소·ref·SHA·허용 행위·복구 위치를 함께 고정한다. 원격 삭제·PR 종료·병합은 해당 권한 범위에서만 시행한다. 운영 저장소의 코드 병합과 운영 배포는 각각 별도 심사하며 연구 통합으로 실거래·Testnet·공식 승격·주문·자본 권한은 바뀌지 않는다.
