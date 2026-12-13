# QFOS Q24.1 검토본

[한국어 보고서](QFOS_WEAK_ALPHA_STACKING_REPORT_KO.md) · [사전등록](ROLE_SPECIFIC_VALIDATION_CONTRACT.json) · [비교표](PORTFOLIO_STACKING_COMPARISONS.csv) · [원장](Q24S_LOCAL_TRIAL_LEDGER.jsonl)

기존 Q24의 확장이다. Q23과 Q24 원본은 유지했다. 최초 등록 위치는 overlays/v0.24-stack이며 이 디렉터리의 등록본과 SHA256이 같다. 공통 CLI에서 기존 Q24와 버전 순서가 겹치지 않도록 결과 디렉터리를 overlays/v0.24.1로 분리했다.

검토 ZIP을 빈 폴더에 풀고 아래 첫 명령을 실행한다. 해시, 원장, 분할 간격, Shapley 합계, Holm과 판정을 확인한다. 나머지 명령은 Q23·Q24가 포함된 저장소 루트에서 사용한다.

```text
python -B overlays/v0.24.1/verify_stack.py
python -B qfos_memory.py verify
python -B qfos_memory.py latest NESTED
python -B qfos_memory.py latest WF_EQ2
python -B qfos_memory.py failure 12_ERC --version Q24.1
python -B qfos_memory.py trial NESTED --version Q24.1
python -B qfos_memory.py audit-git .
```

Q24.1의 비교군은 WF_EQ1, WF_EQ2로 색인했다. 독립 행렬은 standalone_ 접두어를 쓴다. [정확한 원본](METHOD_SOURCES.json)과 [버전 등록](MEMORY_APPROVED.json)을 확인한다.

## 로컬 재현

원자료 접근이 승인된 기존 연구 환경에서만 아래 명령을 순서대로 실행한다. Q22와 Q23 부모 실행 환경, Q23의 books.npz, 고정 C8, Q18 계산 모듈과 Q24가 필요하다. 시험 버전은 [회귀 영수증](REGRESSION_RECEIPT.json)에 기록했다. 출력은 일치할 때만 재사용한다.

```text
python -B overlays/v0.24.1/matrix.py
python -B overlays/v0.24.1/stack.py
python -B overlays/v0.24.1/validate.py
python -B overlays/v0.24.1/breadth.py
python -B overlays/v0.24.1/audit_stack.py
python -B overlays/v0.24.1/export_daily.py
python -B overlays/v0.24.1/test_stack.py
python -B overlays/v0.24.1/replay_stack.py
```

일별 수익률과 기여도는 internal의 STANDALONE_RETURN_MATRIX.csv, INTEGRATED_SLEEVE_CONTRIBUTION_MATRIX.csv, EQ2_ADD_L_INTEGRATED_CONTRIBUTION_MATRIX.csv, NESTED_INTEGRATED_CONTRIBUTION_MATRIX.csv에서 확인한다. 수량·펀딩·비용·일별 자료는 [행렬 계약](ALPHA_RETURN_MATRIX_CONTRACT.json)을 따른다. 검토 ZIP과 Git에는 원자료와 일별 비공개 장부를 포함하지 않았다. 실거래 및 승격 권한은 없다.


## 정적 검사

작업 위치에 따라 Ruff가 로컬 모듈의 소속을 다르게 추론한다. 저장소 루트에서는 아래와 같이 지정한다. 아래 명령은 PowerShell 기준이다.

```text
python -m ruff check --config 'lint.isort.known-first-party=["matrix","stack","validate","breadth","verify_stack"]' (Get-ChildItem -LiteralPath overlays/v0.24.1 -File -Filter '*.py').FullName
```
