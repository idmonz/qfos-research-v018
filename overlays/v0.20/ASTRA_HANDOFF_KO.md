# v0.20 인계와 재현

[연구 보고서](REPORT_KO.md) · [수용 판정](Q20_ACCEPTANCE.json) · [데이터 계약](DATA_CONTRACT.md) · [설계](design.json) · [시행 원장](trial_registry_delta.csv) · [실패·차단](fail_blocked.csv)

## 상태와 보존

Q19 PR #1을 기준으로 쌓은 별도 연구 브랜치다. Q18 557개와 Q19 29개 파일을 유지한다. main으로 직접 병합하지 않는다. 원자료 정본은 비공개 R2이고, 이번 시점 캡처와 행 단위 분석 자료는 로컬 비공개 작업 폴더에 있다. PR은 그 내용의 해시만 보유한다. 실거래·시험거래·주문·정식 T1·풀 권한은 모두 0이다. R6와 봉인 결과에는 접근하지 않았다. 설계와 실행 코드의 로컬 동결 시각은 외부 공증을 거치지 않았다.

[원본 비교](receipts/legacy_parity.json)에서 C7 20개, C12B 15개를 Python으로 재현했다. FAM_EW 0bp 밴드 CAGR 3.427758277376247%가 기준이다. 상쇄되는 추세·충격 비중 3곳에 최대 3.47×10⁻¹⁹의 부호 차이를 주면 동일 부호인지 판단하는 분기가 달라져 35개 일수익률이 바뀐다. [반사실](receipts/cancel.json)의 CAGR 차이는 +0.0014570696548643625%p로 과거 보고된 절대 오차와 정확히 같다. 해당 조건의 수수료와 위험 강제 조정은 0이다. 원 JS 실행 추적이 없어 그 코드에서 반올림이 시작된 연산까지 특정하지 못했다. 실패 기록은 REPLAY_PARITY_BLOCKED로 보존했고 허용오차나 기존 극소 비중 처리는 바꾸지 않았다. 새 Python 경계 조정은 별도 시행이다.

## 계보 및 후속 조건

Lab automation/research cc7b6c056b9133d07e2832c2b2ab5f942cd7a103의 AGENTS와 L2 상태 우선 프로토콜, Quant main 426b33b75c03f4b38715fb15b05f719fbbe01c1b의 AGENTS와 GLOBAL_TRIAL_STATISTICS_AND_POWER_V1, Q18 C5~C12 및 Q19 C13 공개 가능한 연구 기록을 대조했다. Q18의 845개 과거 셀과 Quant 문서상 미복원 과거 Sharpe 17건을 독립 시행수로 합산하지 않았다. 새 876행에는 대조, 진단, 차단과 실패가 포함된다. 전역 DSR 및 SPA 판정은 보류한다. 후보군 간 상관과 전역 선택 집합을 조정하지 못했다. C7의 위험예산 기준, C9 상계, C10 기여도, C12 부정 결과와 비교하고 C13 동일 거래소 캐리에 외부 현물·환율 및 독립 지갑을 추가했다.

|가설과 계보|조건과 예상 방향|제약과 기각 조건|
|---|---|---|
|C11-03 ETF·CME|BTC, 실제 발표 후 순유출 서프라이즈와 선물 베이시스·OI 동반 하락 시 다음 세션 매도 압력|발표 원본·정정 이력·거래 달력·당시 OI가 없어 크기 0. 유출 단독 대비 추가 설명력이 없거나 비용 미달 시 기각|
|C11-04 토큰 보유자 귀속|귀속 가능한 90일 현금흐름에서 희석 가치를 차감해 당시 시가총액으로 나눈 월별 순위 상위 매수·하위 매도|BTC 제외. 당시 유통량·언락·권리·차입·거래 가능 유니버스가 없어 크기 0. 섹터·크기 통제 후 소멸 시 기각|
|C01/C04/C13 캐리|동량 BTC 현물 매수·무기한 매도, 매일 합산 40% 한도, 펀딩과 가격차 변화에서 양쪽 비용 차감|호가·FX·담보 및 자금 조달 검증 전 편입 금지. 거래소 손실과 장중 청산으로 순편익 소멸 가능|
|G01 유동성 공급|BTC 고정 간격 양방향 호가, 재고한도 내 1단위씩, 5초 후 잔량 시가평가 및 헤지비용 차감|주문 순번과 취소 식별이 없어 크기 0. 무체결~가시 잔량 상한 사이 보수적 손익이 음수면 기각. 손실 추격 증액 금지|
|V01/C11-11 옵션|BTC 30일 내재분산에서 실현분산 예측과 헤지비용 차감, 양수일 때 손실 제한 스프레드와 델타 헤지|당시 양방향 옵션 호가·그릭·증거금·꼬리 손실 검증 전 크기 0. 호가 소진·갭 이후 우위 소멸 시 기각|

위 차단 가설은 아이디어 기록이며 성과 시험을 열지 않았다. F0은 아카이브, F1은 부분 지원, F2는 동시 가용 호가가 없고 F3는 원자료 QA·상태 연구 범위다. F4는 축적 중이다. source_manifest의 foundation은 11월 4일 레지스트리 상태다. 이후 Q19 F2 수집 영수증과 구분한다. F1의 OI를 최신 수정 자료로 대체하지 않았다. 8월 원자료는 V3 최초 연속 체인 QA 용도로만 11월 설계와 별도로 검사했다.

## 재현 순서

저장소 루트, Python 3.14.5, Windows PowerShell 기준이다. 검증·연구 환경에서만 실행한다. Python 기본 라이브러리로 원본과 Overlay 해시를 검사할 수 있다.

```powershell
$P = "overlays/v0.20"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:PYTHONUTF8 = "1"
python -B "$P/tools/verify.py"
python -m pip install -r "$P/requirements.txt"
python -B -m unittest discover -s "$P/tests" -v
python -B -m unittest discover -s "overlays/v0.19/tests" -v
```

원본 회귀시험은 일부 C6 감사 경로를 쓰므로 별도 복사본에서만 실행한다. 최초 실행은 import 경로 오류 두 건이 있었고 복사본의 code를 PYTHONPATH에 넣은 뒤 92개가 통과했다. Q19 7개와 Q20 13개도 통과했다.

다음 명령은 승인된 로컬 캡처 폴더를 환경변수 Q20_PRIVATE에 지정한 상태를 전제로 한다. 실험 폴더와 회귀 복사본은 Git 바깥에 만든다. 기존 Q20_PRIVATE 안의 자료를 덮어쓰지 않는다.

```powershell
$D = $env:Q20_PRIVATE
python -B "$P/tools/verify.py" --private $D
$R = Join-Path $env:TEMP ("astra-" + [guid]::NewGuid())
New-Item -Type Directory $R,"$R/results" | Out-Null
Copy-Item -LiteralPath package -Destination "$R/q18test" -Recurse
$env:PYTHONPATH = "$R/q18test/code"
python -B package/tools/run_regression.py "$R/q18test"
Remove-Item Env:PYTHONPATH
Copy-Item -Path "$D/*-USD-*.json","$D/m3.tar","$D/quality.json","$D/rebuilt","$D/*.CHECKSUM","$D/*.zip" -Recurse -Destination $R
python -B "$P/tools/parity.py" $R
python -B "$P/tools/cancellation.py" $R
python -B "$P/tools/wire.py" $R
foreach ($job in "micro","daily","carry","independent","quality") {
  python -B "$P/tools/$job.py" $R "$R/results"
  if ($LASTEXITCODE -ne 0) { throw $job }
}
Get-ChildItem "$R/results" -File | Get-FileHash
```

현재 연구에서 R2를 다시 읽은 경로는 Q19 tools/read_vault_inputs.py의 m3와 catalog 모드다. Q19 tools/audit_catalog.py와 tools/export_research_vault.py에 동결된 Lab 모듈과 기존 F2 캡처를 공급하고 exported-at-ms는 1797051465365를 사용했다. 첫 8월 체인은 catalog.tar와 first.tar를 새 폴더에 복사하고 python -B overlays/v0.20/tools/first_chain.py <새폴더> <고정Lab모듈폴더>로 재생한다. 새 GET은 별도 폴더에서만 허용된 호스트와 로컬 키 경로를 전달한다. 계정 정보는 저장소에 포함하지 않는다. Coinbase 원문은 tools/spot.py로, Binance 두 파일은 source_manifest.json의 URL 및 .CHECKSUM으로 받았다. 변경된 입력은 기존 캡처를 대체할 수 없다. freeze.py와 register.py는 연구 생성 시 사용했으며 읽기 검증에는 필요 없다.

## 참고 자료

[Cont 등](https://arxiv.org/abs/1011.6402)과 [Xu 등](https://arxiv.org/abs/1907.06230)의 주문흐름 설명과 미래 예측을 분리했다. [Albers 등](https://arxiv.org/abs/2108.09750)은 거래소별 시차를 점검할 동기다. [Gârleanu와 Pedersen](https://www.nber.org/papers/w15205) 및 [Boyd 등](https://web.stanford.edu/~boyd/papers/cvx_portfolio.html)의 신호 감쇠·거래비용·여러 기간 의사결정 개념을 차용했다. [BIS의 Crypto carry](https://www.bis.org/publ/work1087.htm)는 헤지된 수익과 자본 제약을 구분하는 배경이다. 논문과 구현 사례는 본 연구의 수익률 증거가 아니다. 상용 미시구조·옵션·온체인·ETF 수정 이력이나 커뮤니티 게시물의 수익률을 성과 입력으로 사용하지 않았다.
