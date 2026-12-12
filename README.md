# QFOS Research v0.18

Q14와 Q18 Overlay를 통합한 557개 파일의 연구 스냅샷입니다. 진입점은 [README_v18.md](package/README_v18.md)입니다.

- [수용 판정](package/Q18_ACCEPTANCE.json)
- [누적 감사 및 연구 인계](package/reports/48_v0.18_Recovery_and_Handoff_KO.md)
- [파일별 SHA-256](package/PACKAGE_SHA256_v018.json)
- [전체 ZIP과 경량 Overlay](https://github.com/idmonz/qfos-research-v018/releases/tag/v0.18)

패키지 무결성 검증은 `package/`에서 `python tools/verify_v018.py`를 실행합니다. 추가 연구는 별도 패키지 복사본에서 실행합니다. 기존 회귀시험은 복사본 안의 감사 파일 두 개를 다시 씁니다. 복사본에서 `python tools/replay_v018.py ../q18_replay_new`로 새 출력 디렉터리를 사용합니다. 이 패키지는 연구 전용이며 실거래 권한은 0입니다.
