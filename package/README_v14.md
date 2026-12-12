# QFOS Research v0.14 P0/P1

결과와 증거 범위는 [한국어 검증 보고서](P0P1_REPRODUCIBILITY_REPORT_KO.md)와 [수용 게이트](P0P1_ACCEPTANCE.json)에 있다. 이 패키지는 연구 전용이며 실거래, 주문, 계정 API 권한은 0이다.

## 증거 파일

- `source_provenance/`에는 Vault의 원본 HTML 9개와 10개 페이지의 JSON chunk 오프셋 영수증이 있다. `exports/`의 JSON 10개는 원본 HTML에 구현된 내보내기 내용과 바이트가 같다. 개별 Page의 JSON 배열도 순서와 값을 대조했다.
- `datasets/C9_stage/`, `datasets/C8/`에는 원본 바이트 객체, 파생 봉투, 검증된 perpetual projection 및 20개 Parquet 파티션이 있다. 원천은 저장된 Binance connector projection이다.
- `results/v010_long/`, `results/C7_full/`, `results/C8_loao/`, `results/C9_local/`에는 해시가 연결된 장기 결과가 있다. `results/v010_legacy_incomplete/`에는 원본 러너가 ERC에서 중단됐을 때의 매니페스트가 있다.
- `logs/`에는 원본 무결성, 접근 증거, 실행 명령, stdout/stderr, 종료 코드, 독립 검산 및 외부 SPA 결과가 있다. `patches/erc-certified-result.patch`는 원본에 적용할 수 있다.
- `PACKAGE_SHA256_v014.json`는 ZIP 안에서 자기 자신을 제외한 파일을 검증한다. 배포 ZIP은 옆에 있는 `.zip.sha256` 파일로 검증한다.

## 동일 증거로 재실행

원본 `QFOS_Research_v0.13_R1.zip`, 이 ZIP 및 제공된 실행 문서를 보존한다. 새 디렉터리에 패키지를 다시 풀고 재실행용 작업본을 사용한다. 보존할 결과가 있는 디렉터리에 재실행 결과를 쓰지 않는다. 아래 명령은 PowerShell과 Windows amd64를 기준으로 한다. 패키지 루트에서 다른 위치에 가상환경을 만들면 원본 해시 매니페스트와 ZIP에 가상환경 파일이 들어가지 않는다.

```powershell
py -3.14 -m venv ../qfos-v014-replay-venv
$qfosPy = '../qfos-v014-replay-venv/Scripts/python.exe'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& $qfosPy -m pip install --only-binary=:all: -r requirements.txt -r requirements_v12_optional.txt -c environment.lock.txt
& $qfosPy -m pip check
& $qfosPy tools/materialize_exports.py
& $qfosPy code/stage_v13.py stage replay_datasets/C9_stage --exports exports
```

stage stdout에서 `rejected=[]`, `missing=[]`, `rows=44248`, record 20개, `authority=0`, `status=READY_FOR_FULL_IMPORT`를 확인하고 다음을 실행한다.

```powershell
& $qfosPy code/stage_v13.py finalize replay_datasets/C9_stage --lake replay_datasets/C8
& $qfosPy code/lake_v12.py verify replay_datasets/C8
& $qfosPy code/lake_v12.py parquet replay_datasets/C8
& $qfosPy code/lake_v12.py verify replay_datasets/C8
& $qfosPy code/run_v11.py replay_datasets/C8/perp replay_results/v010_long --loo
& $qfosPy code/run_c7_v11.py replay_datasets/C8/perp replay_results/C7_full
& $qfosPy code/run_v12.py replay_datasets/C8 replay_results/C8_loao
& $qfosPy code/run_v13.py replay_datasets/C8 replay_results/C9_local
& $qfosPy code/verify_c9_v13.py replay_results/C9_local
```

v0.10은 동일 입력과 코드 해시의 체크포인트를 다시 읽을 수 있다. C9는 새 출력 경로가 필요하다. 회귀시험은 기존 원본 계보 전체가 있는 별도 복사본에서 `python -m unittest discover -s tests -v`로 실행한다.

패키징된 데이터와 실행 결과를 다시 감사하려면 패키지 루트에서 다음을 실행한다. 재실행 결과까지 같은 방식으로 검증하려면 별도 작업본에서 재실행한 `datasets/`, `results/` 및 C9의 요약 대조 stdout을 같은 상대경로에 둔다.

```powershell
& $qfosPy tools/audit_sources.py
& $qfosPy tools/audit_replays.py
& $qfosPy tools/audit_governance.py
& $qfosPy tools/build_release.py verify
```
