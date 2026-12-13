# QFOS Foundation R1 · 오프라인 인수 색인

별도 연구 저장소의 고정 브랜치를 사용한다. 원래 R1 폴더와 Foundation, 로컬 보존본이 필요하다. 운영 및 원장 등록 권한 0. 원본 R1 패키지 전체를 재배포하지 않는다.

- [btc · integration/execution-foundation](https://github.com/idmonz/btc_deterministic_trader/tree/7e25980c7fa44f18d9308cd7ac48e9344e5abc6e) · 7e25980c7fa44f18d9308cd7ac48e9344e5abc6e
- [fast · integration/derivatives-foundation](https://github.com/idmonz/binance_fast_bot_lab/tree/2ed44f1d6da921be993cb90707ad8527ea47277d) · 2ed44f1d6da921be993cb90707ad8527ea47277d
- [lab · integration/data-foundation](https://github.com/idmonz/qfos_alpha_research_lab/tree/c645070d0f38485d85f0a730bbb1668715afa4f6) · c645070d0f38485d85f0a730bbb1668715afa4f6
- [quant · integration/research-foundation](https://github.com/idmonz/quant_alpha_local_bootstrap/tree/31d8365704a875c308ee0142b900f65e38c1fe2b) · 31d8365704a875c308ee0142b900f65e38c1fe2b

## W1
기존 추세 대체 · 비용과 노출 대조를 독립 알파로 승계할 수 없다. #115는 공통 반증 자료다.
고정 신호·거래 원장 일치, 동일 gross·위험 및 별도 기간 대조
- src/profit_v13.py · a27e9a298f79e77b4fac955eddb253dad9b305ec · 01ce21ad64a25c8e7b2bbe34f324c4cf2fdda33b9120a06b1c174da1fb7e8708

## VWB
기존 추세 대체 · 과거 양수 경로의 독립성 미확인. #114는 노출 대조 참고용이다.
원본 가격·비용·목표 비중 재현과 사전 동결 비교
- src/profit_v14.py · ab0adf58b2cb6c56111d947dca77e495485fd4d5 · c06c128229cc5f4795a37962c5e14c0a6b82046d9f0c18a7508933e2c7528323

## Acceleration Shifts
기존 추세 대체 · 양 종목별 왕복 3회, 최대 기여 월 제외 시 음수, 2024년 증분 음수.
독립 기간과 동일 노출 비교를 별도 등록, 기존 실패 보존
- external/pine_references/Acceleration Shifts.ps · 56f7898abf32b33279db87be0fb506d8c7b15fef · 5138c8303fc4c2df74b5377773db5ed76845038d8a47327990e07ced502df2e8
- src/research/qfos3_economic_replay/exposure_followup.py · 56f7898abf32b33279db87be0fb506d8c7b15fef · ad423b77546c6dea9fe4ea6add17d0f68b924acaecb12fbd876e13aa4199d575

## Hourly Consensus
실행 정책 · 확정 신호와 양방향 체결가 동시 확인 0/38.
원래 신호 시각과 동일 진입 및 양방향 실행가 확인
- research/hourly_consensus/evaluate.py · 9763d3073f60c2bfa034d9e2c6a15c1052da4f7e · 2376be7fa87c0a93cf01bfdb68258f90250119403a8536dc9a71c99ab540a006
- research/hourly_execution_audit/audit.py · 9763d3073f60c2bfa034d9e2c6a15c1052da4f7e · b7e0e7e1628482c0613692383cbdd0c9f973cd5c33e9e50ddb0a4672278904a7

## Funding/Basis State
상태 변수·위험 제어 · 등록·교차검사 증거만 연결. 등록 이후 실제 월간 결과 미확인.
정산시각·가용시각·고정 정책·기존 월간 관찰 영수증 확인
- research/profit_vse4/prospective_funding/economics.py · 7674c790833fdd2ad0b1edeb7e50bc5e4c0b2822 · 2b7624066261a4228931bf73bacfe1db724ca9894ef6a13e6dcdc11af85836da
- research/profit_vse4/prospective_funding/adjudicate.py · 7674c790833fdd2ad0b1edeb7e50bc5e4c0b2822 · 3975f7f85e153f3fe0720d5c85107a407a5ccf91db690aa1b57d9319d13fcc75

## Reference Price Residual
상태 변수 · T0 구조 증거만 존재. 성과 시행 미소비.
결과를 가린 방향성 규칙과 사건 프로토콜을 승인
- scripts/run_v039_f1_t0_mechanism_preflight.py · 84006383592ea7082180ca5221158f97ad9b3f4f · 39d6334cce4701e93ed4552200fdc063feae236eb969f27992dd8d3d50801a3f

## Cross-Venue Carry
독립 현금흐름 가설 · 동일 거래소 마진 검증을 복수 거래소 담보에 대입할 수 없다. NO_TRADE 유지.
양쪽 동시 호가·정산·담보·환전·한쪽 체결 위험
- fastbot/v4a/analysis.py · 344e60be38eb6bc74cdf1af46901040cf1145148 · 3530d7fe38917e69325804347937e4fed87b745dc8bed51c886eb88bae689ace
- fastbot/carry/paired_execution.py · 344e60be38eb6bc74cdf1af46901040cf1145148 · 24179d30ce6ebd90a2762ce5ee8dafa3d0963ebcfa66be0a43a064ca6104bf26
- fastbot/carry/margin.py · 344e60be38eb6bc74cdf1af46901040cf1145148 · 6c7a5d094f8b94e7e97d8dac34bcd3b23791f9bfe5817e2d3812e3089d32e493
- overlays/v0.20/tools/carry.py · e2c7c73b4384f78d8449a2f2bfb1e5db3697b61c · 808b1b9c021a74b17fdd80a462a4678f0030d27fbe969a18576d37b4c3f223c3

## Liquidity Resilience / True Flow
상태 변수·실행 정책 · 최장 10주. 일반 수량 미관측을 RPI 0으로 대체하지 않는다.
최소 연속 12주와 별도 검정력, 전진 계약 및 다중 검정 사전 확정
- overlays/v0.21/tools/calendar21.py · e2c7c73b4384f78d8449a2f2bfb1e5db3697b61c · 832e988aa6fb9f879c54973f4ba6fa5a7827eed507f960c286762110f8f97285
- src/qfos_lab/directional_v2/microstructure.py · 6e19eca7c663cb8b4234c4b2a73b2c2121176b60 · 2dc3f83bcaef85d16807655eafa5c07d05ed32db5b24feaedaa578b4feca1994
- src/qfos_lab/directional_v2/rpi_features.py · 6e19eca7c663cb8b4234c4b2a73b2c2121176b60 · fcddc486d99e4d00decf933b96006a3b382280d1eb32e61784ae70d1a8a94fe6

## Grid / Market Making
미검증 가설·실행 정책 · 메이커 진단 일부만 확보. 격자 전략 전체 구현과 체결 원장은 미확인.
대기열·실행 하한·전 재고 MTM·손실 후 배수 증액 금지
- fastbot/v11/shadow.py · 344e60be38eb6bc74cdf1af46901040cf1145148 · 0f26105f0ac81eec821f704fda9a883c4e91ab00a5b99eaf1e232ea4293673ae
- contracts/btcusdc_maker_shadow_evidence_contract_v1.json · 7d795c5214c407c8ae4272a4740f7e0cd59dcd8e · 5bd4e2b765e8874db0cd224ea283a0585f1871a218790957e4d18fe4aa6d9552

## Options / Volatility
미검증 가설·위험 제어 · 정적 요약은 실행 호가 원장이 아니다.
동시 만기·행사가별 양면 호가, Greeks, 변동성곡선·헤지비용·마진
- fastbot/v10/options.py · 344e60be38eb6bc74cdf1af46901040cf1145148 · 6717d9fb19292099c7654e817638099da7c54dc687d8c3642e5d78b28f07522d
- fastbot/v10/options_shadow.py · 344e60be38eb6bc74cdf1af46901040cf1145148 · 7d94bfd24fef3429e510327b99e8b13ae564db14db69bdf3709c01b17fb1ab5a
- fastbot/v9/volatility.py · 344e60be38eb6bc74cdf1af46901040cf1145148 · b1ee5d189ac3f0960289f0c5dde5bb94b45db8f1218488dd9063ebabfdd0a074