# QFOS Research v0.18 — Reconstructed cumulative research release

**연구 전용 · authority=0 · 정식 T1/실거래 미승인**

Q14 원본 파일을 그대로 보존하고 Q15(C10), Q16(C11), Q17(C12/C12B)을 Q14 형식으로 통합한 복원판. 원본 Q18은 제공되지 않았으므로 별도 신규 실험을 주장하지 않는다.

- [종합 감사·인계](reports/48_v0.18_Recovery_and_Handoff_KO.md)
- [누적 보고서 색인](reports/00_REPORT_INDEX_v018.md)
- [Q18 수용 영수증](Q18_ACCEPTANCE.json)
- [원본 delta 경로 매핑](logs/v018/source_file_mapping.json)
- [실제 재실행 대조](logs/v018/replay_comparisons.json)
- [Q14 원래 실행 안내](README_v14.md)

## 검증 및 재실행 (Python)
패키지 루트에서 실행. 별도 환경 및 출력 경로를 사용한다. Q14 환경 의존성은 기존 requirements 및 environment.lock 참조. 이번 replay 환경 버전은 logs/v018/runtime.json에 기록.

```
python tools/verify_v018.py
python tools/replay_v018.py ../q18_replay_new
```

두 번째 명령은 기존 결과를 변경하지 않고 C10/C11/C12/C12B와 회귀시험을 실행한다. 환경별 부동소수점 차이가 발생하면 자동 byte parity 검사에서 실패하며 새로 감사해야 한다. 기존 `tools/build_release.py`는 Q14 전용으로 보존되었고 Q18 검증에는 사용하지 않는다.

## 소형 overlay로 복구
이미 제공된 Q14 ZIP을 보유한 경우, 이를 새 디렉터리에 추출한 후 Q18 overlay ZIP을 **동일 패키지 루트 안에** 해제한다. 원래 Q14 파일은 덮어쓰지 않는다. 이후 `python tools/verify_v018.py`를 실행한다. full ZIP과 동일 파일 집합 및 해시를 얻는다(상위 디렉터리명 제외).

기존 README.md와 보고서 원문, PACKAGE_SHA256_v014.json은 무수정 보존되어 있다. Q18의 진입점은 이 README_v18.md이다.
