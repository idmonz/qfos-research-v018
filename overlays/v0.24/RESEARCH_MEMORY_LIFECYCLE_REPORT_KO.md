# 공통 연구 검색과 기록 관리

## 사용 범위

저장소 루트의 qfos_memory.py가 공통 진입점이다. Q23의 검색 구현과 과거 스냅샷은 원본 SHA로만 불러온다. 이후 버전은 overlays/v*/MEMORY_APPROVED.json으로 추가한다. 승인 목록은 연구 기록의 출처만 확인한다. 금융 자격은 0이다. 오프라인에서는 저장소 원본과 승인 목록만으로 조회할 수 있다.

```text
python -B qfos_memory.py start "Ruff SIM102"
python -B qfos_memory.py verify
python -B qfos_memory.py latest EQ2
python -B qfos_memory.py portfolio EQ2 --version Q23
python -B qfos_memory.py stats EQ2_BAND
python -B qfos_memory.py failure EQ2_BAND
python -B qfos_memory.py method HMM
python -B qfos_memory.py branch research/v022-convergence
python -B qfos_memory.py pr "research#5"
python -B qfos_memory.py events --limit 0
python -B qfos_memory.py audit-git .
python -B overlays/v0.24/test_memory24.py
```

audit-git은 전체 이력을 보유한 로컬 Git 저장소를 지정한다. 일반 폴더에서는 사용 가능한 Git 경로를 인수로 준다. 갱신은 인증된 gh가 있는 환경에서 루트의 python -B qfos_memory.py update를 실행한 뒤 events로 검토한다. 목록을 다시 가져와 이전 인덱스와 달라진 브랜치와 PR 상태만 경보에 추가한다. 태그 6개는 MAIN_MERGE_RECEIPT.json에서 별도로 대조한다. VPS의 실제 배치 상태는 이 CLI가 보증하지 않는다.

## 검증한 범위

경제성 커밋 0b03aa756eeab1c8c87f53bf65b3e542a773b983까지 고정했다. Git 13개 blob을 검산했다. Q18~Q21의 대표 원표 5개에서 472행을 연결했고 신규 8개 출처를 승인 목록에 고정했다. Q24 결과와 Q23의 동명 모델은 서로 다른 UID로 조회된다. UID에는 버전, 전체 커밋, 자료 종류, 모델, 행 식별 해시가 포함된다. Q18 이전 기록은 복구 패키지의 참조이며 당시 원본 commit으로 간주하지 않는다.

[검증 영수증](MEMORY_VERIFICATION.json)의 로컬 전체 환경에는 보고서 48개, 포트폴리오 508행, 시행 812행, 실패 41행이 있다. 812행에는 재현·대조·차단도 포함된다. 472행이 전 역사 전수라는 해석도 허용하지 않는다. Q22 원장이 없는 환경에서는 해당 행을 불러오지 않는다. 과거 HMM·ERC 해석은 historical_only로 표시하고 Q24 방법론으로 연결한다. 9개 미채택은 stats와 failure 사이의 UID로 추적한다.

기존 Q23 14개와 새 시험 18개를 통과했다. 기존 42개 해시와 원장 343행을 유지했다. 병합 사실과 별도 종결의 차이, 사라진 브랜치, 등록되지 않은 새 버전, 원본 변조, 동시 갱신, 기록 중단, 손상된 포인터, 최신 경보 순서를 시험했다. 연구소 6곳의 메타데이터 갱신 중 Q23 최종 tip, main 병합, PR #1~6과 새 Q24 브랜치·PR #7 변화가 감지됐다. 자동 등급 승계는 없다.

## 복구와 확장

.qfos_memory 안의 SHA256 이름별 세대는 로컬 전용이다. 쓰기 잠금과 직전 세대 일치 확인 후 후보 파일을 다시 읽고 PREVIOUS와 CURRENT를 원자적으로 교체한다. CURRENT가 손상되면 직전 유효 세대를 읽는다. 두 포인터 모두 무효이면 조회를 차단한다. 이전 세대를 쓴 경우에는 경보와 원격 tip을 재검토하고 다시 갱신한다. 기존 감사 스냅샷에 새 결과를 덮어쓰지 않는다.

다음 연구에서는 결과를 먼저 커밋하고 해당 버전의 등록 파일에 version, commit, blob, sha256, name, group을 추가한다. 소스 변경이나 PR 상태만으로 승인 목록을 수정하지 않는다. 정식 버전의 SHA256.json은 등록 파일을 포함해 동결한다. 본 검토 ZIP 단독 검증은 verify24.py로 가능하며 CLI에는 부모 Q23 파일이 필요하다.
