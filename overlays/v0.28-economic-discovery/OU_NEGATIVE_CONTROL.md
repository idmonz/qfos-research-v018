# OU 속도 필터 음성대조 | A4–NC1
최초 OU 손익을 본 **뒤** 보조 검사를 고정하고 실행한 개발 진단이다. 2025-02-01~2026-12-13 UTC 681개 날짜 × 20개 종목. 연속·동일일 상호의존이 크며 13,620개의 독립 사건이 아니다. 원가격이나 손익을 임의로 섞어 전략의 수익성을 추정하지 않는다. 대신 일별 수익 벡터를 한꺼번에 섞어 각 날짜 안의 21종목 동행성은 유지하고 원래 시간질서만 지운다. Fisher–Yates 32회, LCG seed=3704. 기준은 0 < b < exp(−1/30).
- 같은 60일에 절편과 베타를 맞춰 누적 잔차 AR을 적합하면 실제 13,542/13,620 = 99.43%, 셔플 평균 98.93%(범위 97.36–99.73%).
- 앞 60일에 절편과 베타를 맞추고 그 뒤 60일 잔차만 평가하면 실제 9,048/13,620 = 66.43%, 셔플 평균 65.50%(범위 55.90–72.71%).
- 두 경우 모두 관측치가 순열 범위 내다. 동일창 OLS의 X60=0 제약 등으로 시간 순서를 제거해도 대다수가 통과한다. 이 표본에서는 빠른 평균회귀 필터 자체를 경제적 예측력이나 정상성의 증거로 쓰기 어렵다. 창을 단순히 분리하면 수익성이 살아난다는 증거도 아니다. 역사적 시계열을 붕괴한 대조로서 경로 의존을 보존한 검정이나 미래 성과를 뜻하지 않는다. 거래 원장/기존 판정은 그대로다.

## 재실행
원본 OU 모듈의 날짜·심볼 순서 그대로 fetchdata 반환 배열로 test(data)를 호출한다. 4시간봉의 매 UTC 일 종가만 사용한다.

```js
function test(data){
const n=803,limit=Math.exp(-1/30),returns=data.map(d=>Array.from({length:n},(_,t)=>d.P[(t+2)*6-1][2]/d.P[(t+1)*6-1][2]-1));
let seed=3704;const U=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296),res=[];
for(let r=0;r<=32;r++){const idx=Array.from({length:n},(_,i)=>i);if(r)for(let i=n-1;i>0;i--){const j=Math.floor(U()*(i+1));[idx[i],idx[j]]=[idx[j],idx[i]];}
 const R=returns.map(row=>idx.map(i=>row[i])),btc=R[0],row=[0,0];let cases=0;
 for(let t=122;t<=802;t++)for(let j=1;j<21;j++){cases++;const y=R[j];for(let m=0;m<=1;m++){const s=t-60*(1+m);let xx=0,xy=0,mx=0,my=0;for(let d=s;d<s+60;d++){const x=btc[d],v=y[d];xx+=x*x;xy+=x*v;mx+=x;my+=v;}
 const beta=(xy-mx*my/60)/(xx-mx*mx/60),inter=(my-beta*mx)/60;let X=0;xx=xy=mx=my=0;
 for(let d=t-60;d<t;d++){const prev=X;X+=y[d]-inter-beta*btc[d];if(d>t-60){xx+=prev*prev;xy+=prev*X;mx+=prev;my+=X;}}
 const b=(xy-mx*my/59)/(xx-mx*mx/59);if(b>0&&b<limit)row[m]++;}}
 res.push({cases,same:row[0],disjoint:row[1]});}
return {observed:res[0],shuffle:res.slice(1)};}
```

```json
{"observed":{"cases":13620,"same":13542,"disjoint":9048},"shuffle":[{"cases":13620,"same":13463,"disjoint":8175},{"cases":13620,"same":13532,"disjoint":9269},{"cases":13620,"same":13503,"disjoint":8814},{"cases":13620,"same":13332,"disjoint":8780},{"cases":13620,"same":13493,"disjoint":9363},{"cases":13620,"same":13421,"disjoint":9302},{"cases":13620,"same":13475,"disjoint":7662},{"cases":13620,"same":13532,"disjoint":8955},{"cases":13620,"same":13583,"disjoint":9366},{"cases":13620,"same":13498,"disjoint":9455},{"cases":13620,"same":13261,"disjoint":8029},{"cases":13620,"same":13506,"disjoint":9903},{"cases":13620,"same":13433,"disjoint":9494},{"cases":13620,"same":13474,"disjoint":9365},{"cases":13620,"same":13520,"disjoint":9198},{"cases":13620,"same":13468,"disjoint":8501},{"cases":13620,"same":13431,"disjoint":8325},{"cases":13620,"same":13499,"disjoint":9576},{"cases":13620,"same":13429,"disjoint":7613},{"cases":13620,"same":13515,"disjoint":8275},{"cases":13620,"same":13484,"disjoint":9506},{"cases":13620,"same":13511,"disjoint":8939},{"cases":13620,"same":13510,"disjoint":8808},{"cases":13620,"same":13427,"disjoint":9723},{"cases":13620,"same":13465,"disjoint":9008},{"cases":13620,"same":13466,"disjoint":9447},{"cases":13620,"same":13556,"disjoint":8045},{"cases":13620,"same":13552,"disjoint":9389},{"cases":13620,"same":13419,"disjoint":7940},{"cases":13620,"same":13505,"disjoint":9559},{"cases":13620,"same":13520,"disjoint":8815},{"cases":13620,"same":13407,"disjoint":8857}]}
```
