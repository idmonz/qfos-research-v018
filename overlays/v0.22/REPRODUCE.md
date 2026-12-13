# Q22 재현 절차

Windows와 Python 3.14.5, Git, 연구 루트의 기존 전용 환경을 사용한다. ZIP은 코드와 집계 검토용이다. Q22_SOURCE_LOCK.json, STRATEGY_SOURCE_LOCK.json의 파일과 R1 의존 폴더를 원래 루트에 갖춘 경우에만 경제성 재현을 실행한다. 이전 Q21 봉인 Git, Q20_PRIVATE 파생 원장, C8, Quant의 v13·v14 프레임, Pine 지표와 #123 현물 검증 파일이 필요하다. 원자료 접근은 읽기 전용이다.

검토 ZIP을 새 디렉터리에 풀고 해당 디렉터리에서 실행한다. 첫 명령은 표준 라이브러리만 사용한다.

```powershell
python -B verify22.py
```

연구 루트의 overlays/v0.22에서 다음 명령을 사용한다. 기존 패키지를 변경하지 않는다. 새 환경 구성 시 별도 가상환경에서 고정 패키지의 로컬 휠로 설치한다. 복구 도구는 같은 상위 폴더에 임시 디렉터리를 만들고 자신이 생성한 파일만 정리한다.

```powershell
$env:PYTHONUTF8="1"
$env:PYTHONDONTWRITEBYTECODE="1"
$env:GIT_OPTIONAL_LOCKS="0"
$python = (Resolve-Path "../../.qfos_v020_work/env/Scripts/python.exe").Path
& $python -B replay22.py
```

replay22.py의 하위 명령은 다음 순서다. 개별 실행 시에는 별도 복제 경로에서만 사용한다. 사전등록과 입력 잠금 파일을 그대로 보존한다. register.py는 기존 사전등록이 있으면 다시 생성하지 않는다. 평가 전의 원본 장부 검증 세 명령을 생략하지 않는다.

```text
python -B preflight.py
python -B parity.py
python -B sources.py
python -B register.py
python -B native.py 0
python -B native.py 1
python -B accel.py
python -B evaluate.py
python -B audit22.py
python -B reconcile22.py
python -B test22.py
python -B ledger22.py
```

- 원본 해시 검증 실패, 디스크 여유 12 GiB 미만, 권한 오류는 강제 우회하지 않는다. 도중 중단 시 같은 연구 폴더의 parity.py는 입력 키와 SHA256이 맞는 최근 주간 세대를 선택한다. 현물 및 통계 계산은 개별 단계 단위로 재시작한다. 주간 체크포인트는 원본에 쓰지 않는다.
- Q22_BASELINE_LEDGER.json의 파일은 로컬 internal에만 있다. 선물 NPZ의 ledger 열은 Q22_ACCOUNTING_PARITY.json을 따른다. q는 해당 날 거래 후 보유량이고 마지막 행은 정산 뒤 전량 청산한다. 원가 장부 NPY는 Q22_INVENTORY_CHECK.json을 따른다. 현물 U03A 행은 NAV, 수량, 현금, 수수료, 불리한 체결액, 절대 거래액, 목표, 당월 비용, 누적 외부비용 순이다. U05·U03B의 daily와 events에는 현금과 보유량, 주문 및 비용이 남는다. paired_returns.csv의 net, control, delta는 일별 소수 수익률이다.
- 초기 두 현물 로더는 scripts 모듈 누락으로 중단됐다. 동일한 두 고정 커밋의 alpha_lifecycle_v8.py와 robustness.py를 읽도록 해결했다. 각 해시는 INDEPENDENT_AUDIT.json의 supplement에 있다. 경제성 사양은 바꾸지 않았다.
- PARITY_PREREG.json의 수치 한계와 Q22_PREREGISTRATION.sha256을 먼저 확인한다. 새 데이터를 수집하거나 원격 저장소에 쓰는 코드는 이 검토본에 포함하지 않는다. 로그에는 최종 성공 명령의 표준 출력만 싣는다.
