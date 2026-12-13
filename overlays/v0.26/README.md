# QFOS Q26 · Executable Economic Alpha Expansion

[한국어 최종 보고서](Q26_REPORT_KO.md) · [Q25 인수 보충](Q25_ACCEPTANCE_SUPPLEMENT_KO.md) · [등록 계약](DESIGN.md) · [Q27 인수](NEXT_Q27_HANDOFF.md)

검토 ZIP을 새 폴더에 풀고 아래 첫 명령을 실행한다. 외부 매니페스트 및 원격 조회 영수증으로 ZIP 자체 해시도 확인한다.

~~~text
python -B overlays/v0.26/verify26.py
~~~

## 권한 있는 로컬 재현

기존 저장소 루트, 고정된 Q21 상태·C8, Q24 수량 장부와 Q25 계산 테이프, Q26 internal/public 원문, Foundation 복원 Git 객체가 필요하다. Python 3.14.5, NumPy 2.4.6, pandas 2.3.3, SciPy 1.17.1을 사용했다. 기존 파일을 수정하지 않고 새 임시 폴더에 재현한다.

~~~text
python -B qfos_memory.py start "carry"
python -B qfos_memory.py verify
python -B qfos_memory.py pr "research#8"
python -B qfos_memory.py latest Q25_STATE_PINE
python -B qfos_memory.py latest Q26_GATE
python -B qfos_memory.py failure MEMFLOW
python -B overlays/v0.26/replay26.py
python -B overlays/v0.26/test26.py
python -B qfos_memory.py audit-git overlays/v0.26/internal/q26.git
~~~

새 게시 이후 루트에서 qfos_memory.py update와 events를 실행한다. MEMORY_APPROVED.json은 게시된 결과 커밋을 가리킨다. 계산, 보고서, 현재 tip의 커밋을 구분한다. Q25_STATE 접두어는 Q26에서 보충한 원래 상태다. GATES_NOT_MET은 차단과 미판정도 포함한다.

공개 수집 코드는 재현 명령에 포함하지 않는다. public26.py는 당시 수집 경로, pilot26.py와 restart26.py는 Lab 단기 시험, evidence26.py는 수집물과 세 거래소 REST 정렬 진단이다. 새로운 시각의 응답은 별도 보존한다. lifecycle26.py의 로컬 서비스 집계는 조사 시점의 비공개 입력이다. 검토본에는 원자료, 계정, 장비별 설정과 절대 경로를 넣지 않았다.

Q25·Q25M3·Q26별 STANDALONE과 CONTRIBUTIONS의 숫자는 일별 소수 수익률이다. 각 조합별 baseline + increment가 통합 순수익이다. 서로 다른 기간을 채워 합치지 않는다. CAPITAL과 MATCH의 gross는 USDT 상당 명목액이며 RESULTS의 mean_reset_gross는 NAV 비율이다. 순주문 상계 절감액은 이미 반영됐다.
