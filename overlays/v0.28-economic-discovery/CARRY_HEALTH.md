# F1 additional observation: funding health is not net capital health
Binance BTCUSDT spot (S) and linear USDⓈ-M perpetual (P) UTC daily /klines opens 2023-11-01 through 2026-12-15, 1141 rows each. Only open is used including terminal. F BTCUSDT /fapi/v1/fundingRate (2023-11-01 00:00, 2026-12-15 00:00] actual fundingTime inclusive at right; 3,420 events and actual mark quotes. Fetch non-overlapping windows with limit=1,000. Inspect missing mark before backfill: earlier 2021-01-01→2023-10-31 API sampling showed 3,100 missing marks, not filled or used. Y FRED DGS3MO / https://fred.stlouisfed.org/data/DGS3MO UTC decimal pairs as in main F1 study but extending history back to 2023-10-25 or earlier. Earlier test added after inspecting 2025–2026; not event-study or independent test. Annual funding rate is simple calendar-normalized sum of raw settlement rates, not a realized wallet yield. Gross peak includes final mark before flatten. 'exBest28Delta' deducts the best contiguous 28-day funding-pair minus bill PnL delta (negative if every contiguous 28-day interval underperformed); no re-entry charges or independent ranges. A .019 BTC position is frozen as diagnostic fixed quantity, not the historical 2,000 USDT reset rule. No credit for idle exchange balances. The case for subsequent tested capital optimization is whether protected, reliably available margin and outside collateral yield together overcome the bill alternative; not automatic leverage or approval.

```js
function history(S,P,F,Y){
 const D=86400000,T=Date.UTC(2023,10,1);let q=.019;
 if(S.length!==1141||P.length!==1141||[S,P].some(a=>a.some((x,k)=>x[0]!==T+k*D||!(+x[1]>0))))throw Error("price");
 if(F.length!==3420||F.some((x,k)=>x.symbol!=="BTCUSDT"||!(+x.markPrice>0)||!Number.isFinite(+x.fundingRate)||Math.abs(x.fundingTime-(T+(k+1)*D/3))>=5000))throw Error("events");
 return [[0,458],[458,972],[972,1140]].map(([l,r])=>{
 const n=r-l;let g=0,f=0,c=0,h=0,peak=0,neg=0,rate=0,events=0,day=[];
 for(let k=l;k<r;k++){
  const t=T+k*D,s=+S[k][1],p=+P[k][1],z=+S[k+1][1],y=+P[k+1][1],u=F.filter(x=>t<x.fundingTime&&x.fundingTime<=t+D);
  const g1=q*((z-s)-(y-p)),f1=q*u.reduce((a,x)=>a+x.markPrice*x.fundingRate,0),c1=q*((k===l)*(.001*s+.0005*p)+(k===r-1)*(.001*z+.0005*y));
  const [v,b]=Y.filter(([v])=>v<=t-3*D).at(-1);if(t-v>10*D)throw Error("rate age");
  const h1=5000*Math.max(b-.01,0)/365-5*((k===l)+(k===r-1));
  day.push(g1+f1-c1-h1);g+=g1;f+=f1;c+=c1;h+=h1;peak=Math.max(peak,q*(s+p),q*(z+y));events+=u.length;rate+=u.reduce((a,x)=>a+ +x.fundingRate,0);neg+=u.filter(x=>+x.fundingRate<0).length;
 }
 let best=Math.max(...day.slice(27).map((_,j)=>day.slice(j,j+28).reduce((a,b)=>a+b,0)));
 return {l,r,n,events,neg,annRatePct:rate*36500/n,price:g,funding:f,cost:c,net:g+f-c,bill:h,delta:g+f-c-h,doubleDelta:g+f-2*c-h,exBest28Delta:g+f-c-h-best,peak};
 });
}
```

```json
[
  {
    "l": 0,
    "r": 458,
    "n": 458,
    "events": 1374,
    "neg": 94,
    "annRatePct": 12.260758831877713,
    "price": 1.1662199999999519,
    "funding": 189.99582630103131,
    "cost": 3.90611386,
    "net": 187.25593244103126,
    "bill": 251.6260273972605,
    "delta": -64.37009495622922,
    "doubleDelta": -68.27620881622923,
    "exBest28Delta": -85.46666011080484,
    "peak": 4032.9251799999997
  },
  {
    "l": 458,
    "r": 972,
    "n": 514,
    "events": 1542,
    "neg": 346,
    "annRatePct": 3.508965136186771,
    "price": -0.27093999999990087,
    "funding": 96.70306832802775,
    "cost": 4.63584819,
    "net": 91.79628013802785,
    "bill": 203.04657534246576,
    "delta": -111.2502952044379,
    "doubleDelta": -115.8861433944379,
    "exBest28Delta": -115.06487601527168,
    "peak": 4736.4556600000005
  },
  {
    "l": 972,
    "r": 1140,
    "n": 168,
    "events": 504,
    "neg": 41,
    "annRatePct": 5.7271259226190505,
    "price": -0.22571999999995018,
    "funding": 35.94276008550618,
    "cost": 3.02045033,
    "net": 32.696589755506224,
    "bill": 60.8931506849315,
    "delta": -28.196560929425274,
    "doubleDelta": -31.21701125942527,
    "exBest28Delta": -26.508045038383642,
    "peak": 3290.7773899999997
  }
]
```