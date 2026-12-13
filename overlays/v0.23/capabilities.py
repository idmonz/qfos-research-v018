from refresh import *
import csv

items = """Alpha Factory T0/T1|quant|5|docs/AF3_POINT_IN_TIME_OOS_REPORT.md|신호의 독립 OOS 적격성|유동성 수요와 역선택 가설|BTCUSDT.P 15m 원본|Pine 선별 및 이식|지표·게이트|동일 회전비|walk forward|기존 후보군|단일 후보 선검증|PIT 분리|표본과 방향 중복|RESEARCH_REFERENCE
AF3R|quant|7|docs/AF3R_NEW_WINDOW_REPLICATION_REPORT.md|기각 재현|방향성 위험|신규 고정 창|3개 원형|동결 구현|기존 계약|재현|3개|통합 전 단계|세 후보 모두 실패|표본 이동|REJECTED_IMPLEMENTATION
Alpha discovery|quant|22|docs/FAILURE_ATTRIBUTION_DISCOVERY_V2.md|기각 원인|방향 수요 가설|7200행 OOS|저장 손익 진단|분해|기존 비용|실패귀속|4개 열|사후 귀속|재탐색 방지|4개 기각|RESEARCH_REFERENCE
Profit V13|quant|93|reports/PROFIT_V13_KO.md|W1 증분|현물 시장위험|6종 일봉|기존 규칙|단순|편도 10+2bp|gross와 risk 대조|Q22 6경로|현물 독립|노출 통제|XRP 집중|RESEARCH_REFERENCE
Profit V14|quant|94|reports/PROFIT_V14_KO.md|VWB|추세 추종과 급반전|6종 일봉|Pine 밴드|VWMA EMA ATR|편도 10+2bp|현금흐름|Q22 7경로|현물 독립|Python 검산|TV 불확실|VALIDATION_BLOCKED
Profit V18|quant|98|reports/PROFIT_V18_ECONOMIC_DISCOVERY_KO.md|저비용 정책|시장 베타|2022~24|노출 대조|정책|원시 단위 비용|순액과 방향효과|동결|과거 베타|+188.5111 USDT|증분 방향 미확인|RESEARCH_REFERENCE
QFOS3|quant|123|research/qfos3_exposure_followup/REPORT_KO.md|가속도 추세|추세 추종과 손절|2종 일봉|Pine 원식|TEMA|편도 15/30bp|사전 노출 대조|8원장|long cash|과거 보정 분리|2024 약화|REJECTED_IMPLEMENTATION
VSE3|quant|106|reports/VSE3_STAI_RAW_V6_DUAL_VOLUME_GRID_KO.md|그리드와 청산|추세 인벤토리 위험|기노출 2024|사용자 Pine|체결 규칙|호가 단위 수수료|전체 손익|기존 경로|단일 시장|청산 기여 분해|체결 불확실|RESEARCH_REFERENCE
VSE4|quant|107|reports/VSE4_USER_APPROVED_REALTIME_VAT_DZD_KO.md|VAT DZD|회귀와 손실 꼬리|15m|사용자 규칙|경로 의존|펀딩 월5|78거래|동결|800+200|승률 51.28%|비용 후 -31.01351|REJECTED_IMPLEMENTATION
Fund OS|quant|71|docs/fund_os/04_CURRENT_DURABLE_TRUTH.md|권한과 계약|경제 우위 미판정|실행 영수증|상태기계|다중 게이트|자본 경계|적격성|기존 감사|기관별 역할|모듈 경계|실제 수익 별개|RESEARCH_REFERENCE
Cross instrument|quant|74|reports/FUND_OS_CROSS_INSTRUMENT_V3_KO.md|상품 이전|수수료 절감과 FX 위험|동시 mid·M1|시점별 환산|ATR 환산|수수료 FX 미체결|순절감|고유 2결정|상품별 분리|단위 환산|신호 0|SOURCE_BLOCKED
Fast Bot|fast|17|reports/NATIVE_BASIS_EXECUTION_GATE_V1_KO.md|베이시스|레버리지 수요와 leg 위험|현물과 만기물|괴리|마진 경로|펀딩 헤지|약정자본 수익|고정 게이트|격리 지갑|NO_TRADE|마진 스트레스|REJECTED_IMPLEMENTATION
BTC Trader|btc|12|docs/QFOS_EXECUTION_INTEGRATION_CLOSURE_KO.md|결정론적 집행|체결 위험|관측 이벤트|상태 전이|감시기|미체결 비용|안전 복구|시뮬레이션|가상 주문|부팅 잠금과 축소|시장 체결 미증명|RESEARCH_REFERENCE
Lab True Flow|lab|109|reports/DIRECTIONAL_V2_DATA_COVERAGE.md|방향성 자료|정보 비대칭|거래·수신|RPI 분리|품질 게이트|시각 불확실성|커버리지|기존 자료|실행 입력|미관측량 분리|과거 receive 미확인|SOURCE_BLOCKED
Lab F2 M3|lab|112|research/f2_first_week/README_KO.md|품질|체결 시계|15m·수신 이벤트|연속성|결측 처리|가용성 비용|661/672|7일|상태 입력|정상 분모|과거 품질 한정|RESEARCH_REFERENCE
QFOS Q18|research|0|package/reports/48_v0.18_Recovery_and_Handoff_KO.md|공통 장부|다중 위험|8종 일봉|단순 경제군|단순 및 ERC|순주문 펀딩|HAC Holm|75개 기여|공통 NAV|EQ1 EQ2|유의 기여 0|RESEARCH_REFERENCE
QFOS Q22|research|5|overlays/v0.22/Q22_REPORT_KO.md|비용 후 증분|베타 위험|현물 선물 분리|기존 후보|일별 회계|운영비|paired Holm|5건|동일 상품|lag1 패리티|채택 0|RESEARCH_REFERENCE
QFOS Q23|research|6|overlays/v0.23/experiment.py|경제 가설|위험 보상·급등 선호|C8 일봉|A L|단순 순위|공통 후비용|Holm 8|2가설|추가 대체 진단|12장부|검정력 부족|EXPERIMENTAL"""


def main():
    g = read(D / "GIT_RESEARCH_GRAPH.json")["core"]
    records = []
    for line in items.splitlines():
        a = line.split("|")
        k = a[1]
        n = a[2]
        p = a[3]
        assert len(a) == 16 and n not in ("37", "38", "39", "40", "41", "47", "48")
        h = g[k]["pr"][n]["head_sha"] if n != "0" else g[k]["branches"]["main"]
        repo = old.dst(k) if k != "research" else I / "q23.git"
        data = sp.check_output(["git", "-C", repo, "show", h + ":" + p])
        assert len(data) > 10
        records.append(
            a
            + [
                h,
                hashlib.sha1(
                    b"blob " + str(len(data)).encode() + b"\0" + data
                ).hexdigest(),
                hashlib.sha256(data).hexdigest(),
            ]
        )
    with (D / "QFOS_CROSS_REPOSITORY_CAPABILITY_MATRIX.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        w = csv.writer(f)
        w.writerow(
            "계열 저장소 PR 경로 목적및알파 지급가설및위험 자료시계 가설생성 모델 비용 평가 예산 구성 해결 한계 상태 commit blob sha256".split()
        )
        w.writerows(records)
    print(len(records))


if __name__ == "__main__":
    main()

