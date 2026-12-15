// Offline event study; NODE >=18 public market data only. No keys, orders or accounts. 
// FAPI contracts pair equal fixed entry notional 0.5 alt short + 0.5 ETH long.
// Returns in basis points on gross starting notional; 10bp applied per transaction side to realized marked notionals, 20bp stress.
// UTC day opens AFTER boundary funding. Funding applied (entry, exit]. No fill guarantee. ARB day-resolution model only.
const base="https://fapi.binance.com/fapi/v1/", t0=Date.UTC(2023,9,1), t1=Date.UTC(2026,11,15)-1,D=86400000;
const read=async(p,opts)=>{const a=await fetch(base+p+"?"+new URLSearchParams(opts));if(!a.ok)throw Error(a.status);return await a.json()};
const analyse=(K,F)=>{
const D=86400000,base=Date.UTC(2023,9,1),d=x=>Math.floor((x-base)/D),ts=i=>new Date(base+D*i).toISOString().slice(0,10);
const E=[...Array.from({length:31},(_,i)=>[0,d(Date.UTC(2023,11+i,1)),i]),...Array.from({length:33},(_,i)=>[1,d(Date.UTC(2024,2,16)+i*D*365/12),i])].sort((a,b)=>a[1]-b[1]);
for(let j=0;j<4;j++){if(K[j].length!==1171||F[j].length!==3513||K[j].some((x,i)=>x[0]!==base+D*i||!(+x[1]>0&&+x[7]>0))||F[j].some((x,i)=>Math.round((x.fundingTime-base)/(D/3))!==i))throw Error("data integrity");}
const pnl=(j,a,b,c=10)=>{const r=+K[j][b][1]/+K[j][a][1]-1;let f=0;for(let k=a*3+1;k<=b*3;k++){let q=F[j][k];if(!(+q.markPrice>0))throw Error("no mark");f+=(+q.fundingRate)*(+q.markPrice)/+K[j][a][1];}return [1e4*r,1e4*f,c*(2+r)];};
const fold=(j,a,b,jj=3,c=10)=>{const [r,f,k]=pnl(j,a,b,c),[h,g,l]=pnl(jj,a,b,c);return {raw:r,spread:(h-r)/2,fund:(f-g)/2,fee:(k+l)/2,net:(h-r+f-g-k-l)/2};};
const avg=x=>x.reduce((a,b)=>a+b,0)/x.length;
const out=E.map(([j,t,i])=>{const s=j?"ARB":"DYDX",date=ts(t),P=(q=0,b=3,c=10)=>fold(j,t+q-3,t+q,b,c),pre=P(),post=P(3),pl=P(7),cal=j?d(Date.UTC(2024,2+i,16))-t:0;return {s,i,date,adv30:avg(K[j].slice(t-33,t-3).map(x=>+x[7])),pre:pre.net,post:post.net,preGross:pre.spread,preFund:pre.fund,preFee:pre.fee,postGross:post.spread,postFund:post.fund,postFee:post.fee,raw:pre.raw,pl:pl.net,plPost:P(10).net,delta:pre.net-pl.net,postDelta:post.net-P(10).net,btc:P(0,2).net,cost20:P(0,3,20).net,plus1:P(1).net,minus1:P(-1).net,cal:P(cal).net};});
const summarise=a=>{const keys=Object.keys(a[0]).slice(3);return {n:a.length,...Object.fromEntries(keys.map(k=>[k,avg(a.map(x=>x[k]))])),preWithoutBest:(a.reduce((s,x)=>s+x.pre,0)-Math.max(...a.map(x=>x.pre)))/(a.length-1),prePos:a.filter(x=>x.pre>0).length,postPos:a.filter(x=>x.post>0).length};};
const stats=[out,out.filter(x=>x.s=="DYDX"),out.filter(x=>x.s=="ARB"),out.filter(x=>x.i>0),out.slice(0,32),out.slice(32)].map(summarise);const months=[...new Set(out.map(x=>x.date.slice(0,7)))].map(m=>out.filter(x=>x.date.slice(0,7)===m));let seed=178;const rng=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);const ci={};const draws=Array.from({length:2000},()=>{const a=[];while(a.length<months.length){const j=Math.floor(rng()*months.length);for(let k=0;k<3&&a.length<months.length;k++)a.push(...[months[(j+k)%months.length]]);}return a.flat()});for(const key of ["pre","post","delta","postDelta"]){const x=draws.map(y=>avg(y.map(z=>z[key]))).sort((a,b)=>a-b);ci[key]=[x[50],x[1949]];}return {out,stats,ci,months:months.length};};
(async()=>{const K=[],F=[];for(const symbol of ["DYDXUSDT","ARBUSDT","BTCUSDT","ETHUSDT"]){
 K.push(await read("klines",{symbol,interval:"1d",startTime:t0,endTime:t1,limit:1500}));
 let r=[];for(let startTime=t0;startTime<t1;startTime+=160*D){const v=await read("fundingRate",{symbol,startTime,endTime:Math.min(t1,startTime+160*D-1),limit:1000});if(v.length>=1000)throw Error("funding truncation");r.push(...v);}F.push(r);
}console.log(JSON.stringify(analyse(K,F)));})();