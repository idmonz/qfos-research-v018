# 실행 모형: 입력 식별 상태
- Almgren–Chriss: 선형 비용·가격 분산·위험회피 고정 조건의 초과 쌍곡선 inventory 경로만 구현. kappa>0 선행 집행, 0 TWAP 등가. 실제 eta, sigma, lambda와 거래 시계 보정은 미확인.
- Avellaneda–Stoikov: 재고 예약가격과 단순 호가폭. Poisson 체결 강도, queue, 실제 markout을 식별할 원자료 없음. 그리드/재고 정책 손익 없음.
- Kyle: 동시·선행 signed aggregate USD flow, 회귀 계수는 100k USDT당 bp. 자체 주문 인과, 미드프라이스, 일반화 불가.
- Square root: sigma, participation, Y를 별도. 표의 20bp/5분 및 Y 0.5/1/2는 가정, V는 사후 거래대금. 용량 한계나 체결을 보장하지 않는다.
- Glosten–Milgrom: 정보 거래자 비율 미식별. 공격 체결→나중 거래가 1/5/30초를 markout으로 보고, 동시 mid/BBO가 없어 realized/effective spread 미측정.
- Roll: 거래차분의 1차 공분산 음수만 스프레드 대용. 양수는 null. Agg 집계의 의존성과 거래가격 반등으로 불확실.
- Cont–Kukanov–Stoikov OFI: L1 시간순 입력 사양 및 합성 계산만. 실측 quote sequence 부재로 주문 취소/신규/체결 구분이나 resiliency 없음.
- 5초 표본은 두 날짜×두 세션의 제한적 시간 블록이다. 표의 수백 행을 독립 5초 미래 사건이라고 세지 않는다.
