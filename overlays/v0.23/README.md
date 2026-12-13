# QFOS v0.23

[연구 결론](Q23_REPORT_KO.md) · [감사](QFOS_HISTORICAL_RESEARCH_ROOT_CAUSE_KO.md) · [시작 명령](NEXT_Q24_HANDOFF.md) · [CI 복구](CI_RECOVERY_REPORT_KO.md)

검토 폴더에서 Python 표준 라이브러리와 다음 명령으로 무결성·원장·검색 기능을 확인한다. 혼합 언어 검색에서는 짧은 단일 용어와 정확한 ID를 우선한다.

```text
python -B verify23.py
python -B memory.py start "Ruff SIM102"
python -B memory.py frontier "accounting"
python -B memory.py branch "cross-instrument"
python -B memory.py pr "quant#123"
python -B test_memory.py
```

데이터가 있는 연구 루트의 overlays/v0.23에서만 아래를 실행한다. Windows Python 3.14.5와 기존 Q22의 requirements.txt, QFOS_Foundation/proof 및 private/integrated, Q21 부모와 C8 로컬 입력을 사용했다. 기존 원본과 Q22의 SHA를 검증한다. 최소 12 GiB 여유 공간을 유지한다.

```powershell
$python = (Resolve-Path "../../.qfos_v020_work/env/Scripts/python.exe").Path
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:GIT_OPTIONAL_LOCKS = "0"
& $python -B recheck.py
& $python -B test_economics.py
```

recheck.py는 별도 임시 폴더에 사전등록과 코드 두 개만 복사한 다음 `python -B experiment.py`, `python -B independent.py`를 실행한다. 비교 기준인 비공개 books.npz와 pairs.csv가 필요하다. 독립적인 새 재현본이 목적이면 연구 루트의 새 overlays 하위 폴더에서 위 두 명령을 순서대로 직접 실행한다. 원래 경로에서는 검증된 산출물을 덮어쓰지 않는다. 실제 data lake와 연구 자료를 이 ZIP에 포함하지 않는다.

- internal/books.npz는 공통 UTC 밀리초 ts와 경로별 _target, _ledger 배열이다. 열은 Q22_ACCOUNTING_PARITY.json의 순서다. 실제 보유수량은 9~16열, 종단 청산액은 23열이다. projected hedge와 추가·대체 경로에도 동일한 정산을 적용한다.
- internal/pairs.csv는 arm, utc, candidate, base, delta의 8,520개 일별 행이다. Q23_VERIFICATION.json에서 파일과 경로별 해시를 확인한다. Q23_STATS의 scenarios_pp 키는 왕복 bp, 추가 지연일, 추가 편도 마찰 bp다.
- Git 그래프는 조회 가능한 스냅샷이다. 갱신은 보존본을 복제한 별도 연구 경로에서 실행한다. refresh.py는 Foundation common.py의 저장소 매핑과 복구 인덱스를 사용하고 frontier.py가 기능 단위 경로를 확장한다. related.py의 주변 저장소는 탐색용이다. 원문 대조 history.py, 문헌 대조 capabilities.py와 registry.py에는 로컬 보존본과 Git 객체가 필요하다. 과거 근거를 현재 버전으로 치환하지 않는다.
- 내부 CI 작업 폴더, 저장소 관리 스크립트, 제3자 지표·원시 시장자료·보호 내용은 배제했다. 검토 패키지의 로컬 검색은 거래나 원격 변경을 수행하지 않는다.
