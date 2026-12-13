# Q22 인수와 재현 환경

기존 데스크톱 연구 루트의 overlays/v0.22에서 Python 3.14.5를 사용한다. requirements.txt는 기존 설치 버전을 고정한다. 원본 폴더는 읽기 전용으로 공유한다. Q22_SOURCE_LOCK.json의 상대 경로, SHA-256, Git blob과 부모를 점검한다. 비공개 자료나 누락 파일은 다른 시계열로 대체하지 않는다.

- Python은 기존 .qfos_v020_work/env/Scripts/python.exe를 사용한다. Downloads는 사용자 다운로드 디렉터리다. Git, Foundation/proof 역할의 QFOS_Foundation/proof, R1, Q20·Q21 로컬 읽기 전용 작업 자료가 필요하다. 배포용 검토 자료만으로는 원자료 재현이 불가능하다.
- 실행은 python -B preflight.py로 시작한다. R1 ZIP 및 원래 계약을 확인하고 연구 관련 파일만 선별 잠근다. 원격 게시에는 Q21 내부 자료를 포함하지 않는다. 로컬과 게시용 커밋의 부모가 다르다.
- 여유 12GiB 미만이면 중단한다. 8GiB 운영체제 여유와 4GiB 단일 worker 작업 여유를 가정했다. 주간 처리, 두 세대 체크포인트, 기존 자료 공유를 사용한다. 전체 M3 처리나 재다운로드는 하지 않는다.
- 공식 원격 변경 제한의 예외는 R2 정책으로 승인된 비공개 연구 브랜치·Draft PR·검토 자료다. 운영·계좌·승격·원장 권한은 모두 0이다. 정리 33개, 운영 checkout 및 소실 원인은 기존 보류를 유지한다.
