# QFOS Q25 · Economic Breadth

[한국어 보고서](QFOS_Q25_ECONOMIC_BREADTH_REPORT_KO.md) · [최신 인수 계약](NEXT_Q25_HANDOFF_V2_KO.md) · [실험 동결본](Q25_PREREGISTRATION.json) · [판정](Q25_STATISTICS.json) · [향후 관측](FUTURE_OBSERVATION_CONTRACT_V2.json)

Q24.1의 결과와 역할을 유지한다. 기존 비공개 저장소의 research/v025-economic-breadth 브랜치에 추가한 오프라인 연구다. 금전·주문·운영 권한은 없다.

## 경량 검토

검토 ZIP을 빈 폴더에 풀고 해당 폴더에서 실행한다. 첫 명령은 Windows PowerShell 예시다.

~~~powershell
Get-FileHash -Algorithm SHA256 .\QFOS_Q25_Economic_Breadth_Review.zip
python -B overlays/v0.25/verify25.py
~~~

ZIP 해시는 별도 .sha256 및 GitHub 원격 재조회 영수증과 대조한다. verify25.py는 표준 라이브러리만으로 내부 파일, 이전 말단, 판정, 통제 합계와 메모리 blob을 검사한다. 원본 시장 자료 재생과는 범위가 다르다.

## 승인된 로컬 환경

원 저장소 루트의 AGENTS.md 및 qfos_memory.py를 사용한다. 새 코드의 고정 입력은 Q25_PREREGISTRATION.json의 inputs, 원문 해시는 DATA_RECEIPTS.json, 로컬 바이너리 해시는 Q25_ACCOUNTING.json에 있다. Q21의 기존 수신 시각별 상태와 C8, Q24 수량 장부, 38개 월별 원문, 별도 보관한 공개 응답 43개와 당시 수집 영수증이 필요하다. 공개 원문과 개인 환경은 ZIP에 넣지 않았다.

~~~text
python -B qfos_memory.py start "carry"
python -B qfos_memory.py verify
python -B overlays/v0.25/replay25.py
python -B overlays/v0.25/bridge25.py
python -B overlays/v0.25/test25.py
python -B qfos_memory.py audit-git overlays/v0.25/internal/q25.git
~~~

검증 환경은 Python 3.14.5, NumPy 2.4.6, pandas 2.3.3, SciPy 1.17.1이다. 상세 로그 및 버전은 Q25_TEST_RECEIPT.json에 기록했다. replay25.py는 임시 폴더에서 market25, micro25, economy25, stats25, audit25 순서로 신규 계산만 실행한다. 비용과 펀딩 부호는 순손익 = 가격 + 펀딩 + 이자 − 수수료다. embedded_cross는 이미 포함된 금액이다. bridge25.py는 기존 18개 조합만 분해한다. 새 경제성 가설을 추가하지 않는다.

collect25.py는 GET을 사용한 당시 수집 코드다. 재수집 시점의 영수증과 정정된 자료를 원본에 덮어쓰지 않는다. engineering25.py는 계약에 따라 한 차례 실행한 공개 시계 점검으로 새 관측 계약 없이 재시도하지 않는다. preflight25.py는 병합 전 환경과 비공개 관리 도구가 필요한 당시의 점검 코드다. review25.py와 components25.py는 동결 당시 원격 및 로컬 Git 메타데이터용이다. 현재 시점 재실행 결과는 다른 버전으로 보존한다.

루트에서 qfos_memory.py update와 events로 변경 경보를 검토하고 이후 latest Q25_BASIS, stats VOL, failure BASIS 및 pr "research#7"을 조회한다. MEMORY_APPROVED.json은 게시된 결과 커밋에 고정된다. 이후 문서 커밋을 새 전략 자격으로 간주하지 않는다.
