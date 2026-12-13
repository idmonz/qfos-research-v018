# QFOS Research 누적 main 전환 심사 및 집행 기록

[비공개 연구 저장소](https://github.com/idmonz/qfos-research-v018)의 Q19~Q23 계보를 [기존 PR #6](https://github.com/idmonz/qfos-research-v018/pull/6) 한 건으로 통합했다. 사용자 일괄 승인 범위는 아래 여섯 원본의 태그 고정, #6의 기준 변경과 병합, 도달성 확인 후 #1~5 정리, 기존 Q19 로그의 경로 흔적을 비공개로 승계하는 작업에 한정됐다. Q24 병합, 브랜치 삭제, 다른 저장소 변경, 배포, 실거래, Testnet, 자본 배분, 주문 및 공식 알파 승격은 제외됐다.

## 승인 전 고정한 대상

기존 main 및 Q18의 SHA는 `789ae30801ad418b672cb60fbb31553d378726b9`다. 각 행의 변경 수는 당시 직전 기준 대비 파일 수다. PR별 SHA와 태그를 대조했으며 태그 대상은 원본 커밋이다.

|PR|연구 브랜치|원본 SHA|변경 수|검증한 태그|
|---|---|---|---:|---|
|1|research/v019-vault-bridge|46e16087ea35553f88b4c80037a1a28b4d886b20|29|research/v0.19|
|2|research/v020-astra|7916a431263c6d428aa9f00dea1bd5ed1cc3bd9c|44|research/v0.20|
|3|research/v021-review|a12f9e68720035dd18e66dccc00eca8822a3d1a2|34|research/v0.21-review|
|4|research/foundation-r1|456f976d92ab1b0804a97d82c8d3fc4752559e7d|14|research/v0.21-foundation-r1|
|5|research/v022-convergence|6938780b6242e6ccee0806838df5a73c50212b87|51|research/v0.22|
|6|research/v023-frontier|dda5cc8fc950ddccc0c43eb5ae074dcc79db4742|46|research/v0.23|

- 여섯 head가 위 순서로 이어지며 마지막 head는 main보다 13커밋 앞서고 뒤처짐은 0이었다. 순차 병합은 매 단계마다 기준이 바뀐다. 누적 병합은 기준 변경을 한 번으로 제한하면서 여섯 SHA를 모두 보존한다. squash, rebase, 강제 갱신, 별도 통합 PR을 사용하지 않았다.
- GitHub 비교와 로컬 트리 검사에서 최종 차이는 추가 218건이었다. Q18의 559개 경로는 모드와 blob이 모두 동일하고 최종 트리는 777개다. 누적 중간 버전 5건을 포함해 변경본 223건을 검사했다. Q22·Q23 ZIP의 49개와 43개 구성원도 원본과 대조했다.
- Q21은 게시용 검토본 34개 파일만 포함한다. 봉인 참조와 검토본을 구분하고 봉인 커밋이 이 계보의 조상에 없음을 확인했다. 보호 결과는 열람하지 않았다.
- 변경 텍스트의 패턴 검사에서 Q19의 `overlays/v0.19/receipts/q18_regression.log`에 Windows 사용자 경로 표시 2건이 있었다. 기존 비공개 원본을 그대로 승계하도록 승인받았다. 실제 값은 재기재하지 않는다. 다른 탐지 항목은 없었으며 탐지 범위 밖의 비밀정보 부재나 제삼자 재배포권까지 보증하지 않는다.
- 비공개 설정, 자동 병합 및 병합 후 자동 삭제 비활성, Pages 미사용을 확인했다. 조사 시점에 GitHub 워크플로·웹훅·환경·배포 기록은 각각 0건이었다. 브랜치 목록상 보호 표시는 false였다. 상세 보호 정책·ruleset·유효 규칙 조회는 HTTP 403으로 제한돼 정책 부재로 단정할 수 없다. 기존 소비자 조사에서 운영 연동이 확인되지 않았고 VPS 실제 설정은 미확인이다. 운영 호스트에는 접속하거나 변경하지 않았다.
- `LIFECYCLE_MAIN_PREFLIGHT.json`은 병합 전 비교와 탐지 범위, `LIFECYCLE_RECOVERY.json`은 복구 검사, `BRANCH_PR_DISPOSITION.csv`는 변경 전 전체 대상별 원본과 복구 위치를 기록한다. 승인 전 상태를 나타내는 필드는 집행 영수증과 시점이 다르다.

## 승인 후 확인

[병합 커밋 1d4637188517f76a8bbe99d76d88a3ef153ffb3d](https://github.com/idmonz/qfos-research-v018/commit/1d4637188517f76a8bbe99d76d88a3ef153ffb3d)의 부모는 위 Q18과 Q23 순서다. 원격 트리 `0ca7b2d7b2332d4315cfff0d9eacc951321c1945`는 Q23 및 로컬 병합 예측 트리와 일치했다. #6은 기준을 research/v022-convergence에서 main으로 바꿔 병합했다. #1은 자동 병합 처리됐고 #2~5는 원본 도달성 확인 후 닫았다. 각 PR의 GitHub 표시와 원본의 실제 포함 여부를 따로 기록했다. 6개 태그를 다시 대조했다. 근거는 `MAIN_MERGE_RECEIPT.json`이다.

별도 원격 재조회 `LIFECYCLE_AFTER.json`에서 원래 브랜치 삭제 0건, 전체 210개 브랜치와 열린 PR 103개를 확인했다. 최초 표에 없던 [Q24 Draft #7](https://github.com/idmonz/qfos-research-v018/pull/7)이 추가된 직후의 수치다. 이때의 head `b2f0fe8aad519f6c5756943b8ae42f274a669c5c`는 후속 개발로 바뀔 수 있다. #7이 #6 브랜치를 기준으로 사용하는 동안 해당 브랜치를 유지한다.

## 이상 발견 시

버전별 태그와 복구본으로 SHA 및 트리를 먼저 대조한다. main에서 내용 취소가 필요하면 별도 승인으로 첫 부모 기준 병합 취소 PR을 검토하고 후속 변경과의 충돌 및 회귀시험을 확인한다. 강제 되감기나 기존 태그 이동은 하지 않는다. 이번 집행의 효력은 연구 이력 통합에 한정한다.
