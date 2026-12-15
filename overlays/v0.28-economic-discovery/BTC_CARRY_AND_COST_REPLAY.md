# Offline F1/G1 source contract
Single CommonJS pure calculation. No broker, service, shell or local code. Module exports analyze(I,Y,prior,q26,q25). No raw data distributed.
- A=2025-02-01 00 UTC, C=2026-12-15 00 UTC, 1d UTC bars; daily opening field only up to C. Reject gaps. Use each symbol in ADAUSDT, BNBUSDT, BTCUSDT, DOGEUSDT, ETHUSDT, LINKUSDT, SOLUSDT, XRPUSDT. No historical universe eligibility claim.
- I[symbol]=[S,P,...pages] where S=Binance GET /api/v3/klines (spot) and P=/fapi/v1/klines (USDⓈ-M linear perpetual), symbol, interval=1d, limit=1000, startTime=A,endTime=C+1; 683 each. prior[symbol]=numeric spot opening on 2025-01-31. Open UTC row millisecond timestamps, same as REST, not the microsecond Vision files. pages /fapi/v1/fundingRate from Jan 22 2025 00 UTC through C inclusive, limit=1000 non-overlapping 150-day windows (300-day windows used for BTC/ETH). Require 2,077 events per symbol including 30 warmup+boundary. Sum funding on actual millisecond timestamps in (day,day+1], raw rate*settlement mark.
- Y chronological [UTC ms,decimal] FRED DGS3MO (https://fred.stlouisfed.org/data/DGS3MO), 486 nonmissing rows from 2025-01-02 to 2026-12-11; quotes divided by 100. No point-in-time vintage claim. q26,q25 = optional original text overlays/v0.26/{Q26,Q25}_STANDALONE.csv at 86ae8a4f767cac7aa71f4cded91bfec325f98978. Source policy engine26.py, capital prior CAPITAL.csv. Q25 market25.py/economy25.py cash proxy: 3-calendar-day-lag 3m Treasury yield less 100bp clipped at 0 on 2,000, 10bp at each endpoint. Multiply all by 2.5 for 5,000 reference. Annual cash opportunity is neither a realized bond trade nor accessible on-exchange collateral remuneration. USD=USDT assumption. Q25 was 545 days so 514-day cash diagnostic charges a new terminal 2 at day 514; compare original cash after restoring 2.
- Rows keys start index:end exclusive index:policy:asset:fixed qty:interval placeholder 28 for ALWAYS/GATE. Windows [0,514] & [514,682] with separate opening and flatten fees; do not claim independent future inference. STRATEGIES: BTC ALWAYS=Q26 original +0.019 BTC spot −0.019 linear, GATE Monday previous 7-day sum positive excluding last hour. ETH and .033 BTC fixed sizes approximated at restart as floor(2000/start spot to .001), not verified historical lot rules. C8 NEW_HYPOTHESIS two variants: prior-day open sizing fractional spot long, equal coin UM short; EW all vs TOP2 based on lagged 7-day raw funding-rate sum ranked largest to smallest (no profitability prescreen, deterministic alphabetical tie). Reset each 28 days; 14/56 sensitivity, source and lag held fixed. BTC, ETH, C8 are separate alternatives not combined. An initial implementation included contemporaneous first-price C8 sizing; outputs superseded by delayed prior open, not eligible for independent confirmation. No performance-based reselection. Evidence scales use fixed 5k committed (spot budget 2k), gross diagnostic at daily opens, account margin/transfer/timing not inferred. Price + mark funding − abs paired quantity change * [spot * .001 + perp * .0005] including terminal; doubleNet doubles both leg fees only. USD amounts, no terminal mark-to-market assumption beyond open pair. No actual fills, depth, queue, separate margin movements, point-in-time pairs, borrow or spread slippage modeled. Gross>5000 on any day disqualifies 1x coverage; intraday breaches can exceed daily count. Original ALWAYS maximum hour gross from pinned CAPITAL.csv 4,787.95 vs recomputed daily 4,736.46. M5 low turnover unrelated to actual tradable bill holdings. FRED link and Binance raw keys only.
- 22 reported alternatives across two periods + one initial C8 development sizing version with 12 diagnostics (second window mechanically identical). All descriptive. Cash and other comparisons are controls, not independent hypotheses. 

## F1_CARRY.cjs
```js
"use strict";
// Offline analysis, no account, private service or order path.
// Call analyze(I,Y,prior[,q26,q25]) using inputs per source contract in README.
function analyze(I,Y,prior,q26,q25) {
const A=Date.UTC(2025,1,1), D=86400000,H=3600000, iso=t=>new Date(t).toISOString().slice(0,10);
const sy=["ADAUSDT","BNBUSDT","BTCUSDT","DOGEUSDT","ETHUSDT","LINKUSDT","SOLUSDT","XRPUSDT"];
const days=Array.from({length:682},(_,k)=>A+k*D);
const grid=sy.map(symbol=>{
 const [S,P,...pages]=I[symbol],F=pages.flat();
 if([S,P].some(x=>x.length!==683||x.some((v,j)=>v[0]!==A+D*j||!(+v[1]>0)))||!(prior[symbol]>0))throw Error("opens");
 if(F.length!==2077||F.some((v,j)=>v.symbol!==symbol||Math.abs(v.fundingTime-(A-10*D+j*8*H))>5000||!(+v.markPrice>0)||!isFinite(+v.fundingRate)))throw Error("funding");
 const paid=days.map(t=>F.filter(x=>t<x.fundingTime&&x.fundingTime<=t+D));
 const scores=days.map(t=>{let u=t-H;const f=F.filter(x=>u-7*D<x.fundingTime&&x.fundingTime<=u);if(f.length!==21)throw Error("lag");return f.reduce((a,x)=>a+ +x.fundingRate,0)});
 return {symbol,s:S.map(x=>+x[1]),p:P.map(x=>+x[1]),scores,count:paid.map(v=>v.length),unit:paid.map(v=>v.reduce((a,x)=>a+x.markPrice*x.fundingRate,0))};
});
const bill=days.map(t=>{const [v,y]=Y.filter(([v])=>v<=t-3*D).at(-1);if(t-v>10*D||!Number.isFinite(y))throw Error("rate");return 5000*Math.max(0,y-.01)/365});
const records=[], daily={};
function one(l,r,policy,asset,q=0,interval=28){
 let weights=sy.map(()=>0),id=[l,r,policy,asset,q,interval].join(":"),changes=0,events=0,turn=0;
 const book=daily[id]=[];
 for(let k=l;k<r;k++){
  const rank=sy.map((_,j)=>j).sort((a,b)=>grid[b].scores[k]-grid[a].scores[k]||a-b);
  const winners=policy==="TOP2"?rank.slice(0,2):rank;
  let g=0,f=0,c=0,gross=0,byAsset=[];
  for(const [j,{symbol,s,p,scores,unit,count}] of grid.entries()){
   let w=weights[j];
   if(policy==="ALWAYS")w=symbol===asset?q:0;
   else if(policy==="GATE"){if(new Date(days[k]).getUTCDay()===1)w=symbol===asset&&scores[k]>0?q:0;}
   else if((k-l)%interval===0)w=winners.includes(j)?2000/winners.length/(k?s[k-1]:prior[symbol]):0;
   const change=Math.abs(w-weights[j]),exit=k===r-1?w:0;
   const pr=w*((s[k+1]-s[k])-(p[k+1]-p[k])),fu=w*unit[k],co=change*(.001*s[k]+.0005*p[k])+exit*(.001*s[k+1]+.0005*p[k+1]);
   turn+=change*(s[k]+p[k])+exit*(s[k+1]+p[k+1]);changes+=(change>0)+(exit>0);events+=(w>0)*count[k];
   gross+=w*(s[k]+p[k]);g+=pr;f+=fu;c+=co;byAsset.push(pr+fu-co);weights[j]=w;
  }
  book.push([iso(days[k]),gross,g,f,c,g+f-c,bill[k]-5*((k===l)+(k===r-1)),...byAsset]);
 }
 const sum=j=>book.reduce((a,z)=>a+z[j],0),net=sum(5),cash=sum(6),grossPeak=Math.max(...book.map(z=>z[1]));
 records.push({id,days:r-l,changes,events,turn,grossPeak,daysGrossAbove5000:book.filter(z=>z[1]>5000).length,
 price:sum(2),funding:sum(3),fees:sum(4),net,doubleNet:net-sum(4),cash5000:cash,
 excess5000:net-cash,excess2000:net-cash*.4,breakEvenCashBudget:net/cash*5000,
 exBestDay:net-Math.max(...book.map(z=>z[5])),breakevenAllLegBP:(sum(2)+sum(3))/turn*1e4,
 attribution:Object.fromEntries(sy.map((s,j)=>[s,sum(7+j)]))});
}
for(const [l,r] of [[0,514],[514,682]]){
 for(const [s,q] of [["BTCUSDT",.019],["ETHUSDT",l?1.239:.605],...(l?[["BTCUSDT",.033]]:[])])for(const p of ["ALWAYS","GATE"])one(l,r,p,s,q);
 for(const interval of [28,14,56])for(const p of ["EW","TOP2"])one(l,r,p,"C8",0,interval);
}
const navCheck={};
if(q26&&q25){
 const s=q26.trim().split(/\r?\n/).slice(1).map(x=>x.split(",")),b=q25.trim().split(/\r?\n/).slice(1).map(x=>x.split(","));
 for(const [p,col] of [["ALWAYS",3],["GATE",4],["CASH",null]]){
  let nav=1e4,e=[];const book=daily["0:514:"+(p==="CASH"?"ALWAYS":p)+":BTCUSDT:0.019:28"];
  for(const [k,row] of book.entries()){
   if(row[0]!==s[k][0]||b[k][0]!==row[0])throw Error("date");
   const pnl=nav*(col?+s[k][col]:+b[k].at(-1));nav+=pnl;
   e.push(Math.abs(pnl-(col?row[5]:.4*row[6]+(k===513?2:0))));
  }
  navCheck[p]=Math.max(...e);if(navCheck[p]>1e-7)throw Error("replay error: "+p);
 }
}
return {navCheck,records,daily,columns:["date","dayOpenGross","price","funding","fee","net","bill5000",...sy]};
}
if(typeof module!=="undefined")module.exports=analyze;
```
