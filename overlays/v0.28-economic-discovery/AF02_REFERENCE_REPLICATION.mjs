// QFOS v3.7: reference replay of XIV alpha_engine.py PERP RESMOM, not an academic-paper replication.
// Compare to XVI input_tape.csv (path = first argument). No orders or live qualification.
// Original UTC midnight price modeled at signal contemporaneous open, one-day-extra-lag sensitivity separate.
// Per original event clock funding within (t,t+1d]; header net5/net10/net15 = one-way fee scenarios in bp.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const hash=x=>createHash('sha256').update(x).digest('hex');
const csv=readFileSync(process.argv[2],'utf8');
if(hash(csv)!=='82977732e6da32f4943d52aaf081d71842ed0038dbe538bebfe56e9109932f47')throw Error('tape hash');
const K={},F={},startTime=Date.parse('2024-10-01T00:00Z'),endTime=Date.parse('2026-12-14T00:00Z')-1;
async function get(path,args){const r=await fetch('https://fapi.binance.com/fapi/v1/'+path+'?'+new URLSearchParams(args));if(!r.ok)throw Error('http '+r.status);return r.json();}
for(const symbol of ['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT']){
 K[symbol]=await get('klines',{symbol,startTime,endTime,interval:'1d',limit:1000});F[symbol]=[];
 for(let t=startTime;t<=endTime;){let p=await get('fundingRate',{symbol,startTime:t,endTime,limit:1000});F[symbol].push(...p);if(p.length<1000)break;t=p.at(-1).fundingTime+1;}
}
const reference=({K,F},csv,hash)=>{
 const sy=['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT'],ts=t=>Date.parse(t+'T00:00Z'),T=ts('2024-10-01'),D=86400000,A=sy.map(s=>K[s]),n=A[0].length;
 const sum=x=>x.reduce((a,b)=>a+b,0), mean=x=>sum(x)/x.length, ctr=x=>x.map(v=>v-mean(x)), dot=(a,b)=>sum(a.map((v,i)=>v*b[i]));
 const fail=m=>{throw Error(m)};
 const U=sy.map(s=>{const u=Array(n).fill(0),counts=Array(n).fill(0); F[s].forEach((r,j)=>{if((j&&F[s][j-1].fundingTime>=r.fundingTime)||!(+r.markPrice>0))fail('fund');const i=Math.ceil((r.fundingTime-T)/D)-1;if(i>=0&&i<n){u[i]+=+r.fundingRate*+r.markPrice;counts[i]++;}});if(!counts.slice(1,-1).every(x=>x>0))fail('coverage');return u;});
 const R=A.map(k=>k.map((r,i)=>{if(r[0]!==T+i*D)fail('clock');return i?Math.log(+r[4])-Math.log(+k[i-1][4]):0;}));
 const M=R[0].map((_,i)=>mean(R.map(r=>r[i])));const hashes=Object.fromEntries(sy.map(s=>[s,[K[s].length,hash(JSON.stringify(K[s])),F[s].length,hash(JSON.stringify(F[s].map(r=>[r.fundingTime,r.fundingRate,r.markPrice])))]]));
 const score=(j,i)=>{const x=ctr(M.slice(i-88,i-28)),y=ctr(R[j].slice(i-88,i-28)),b=dot(x,y)/dot(x,x);return sum(R[j].slice(i-28,i).map((v,l)=>v-b*M[i-28+l]));};
 function replay(start,end,lag=0){
  const p=[];let q=sy.map(()=>0),price=0,funding=0,turn=0;
  for(let i=(ts(start)-T)/D;i<(ts(end)-T)/D;i++){
   const px=A.map(k=>+k[i][1]),next=A.map(k=>+k[i+1][1]);let vol=0;
   if(!p.length||p.length%14===0){
    const order=sy.map((_,j)=>j).sort((j,k)=>score(k,i-lag)-score(j,i-lag));const v=sy.map((_,j)=>(j===order[0]?500:j===order[3]?-500:0)/px[j]);
    vol=dot(v.map((x,j)=>Math.abs(x-q[j])),px);q=v;
   }
   if(i+1===(ts(end)-T)/D)vol+=dot(q.map(Math.abs),next);
   const g=dot(q,next.map((x,j)=>x-px[j])),f=-dot(q,U.map(x=>x[i]));price+=g;funding+=f;turn+=vol;p.push(g+f-.0005*vol);
  }
  const metrics={price,funding,turn,net5:sum(p),net10:price+funding-.001*turn,net15:price+funding-.0015*turn};return {metrics,p};
 }
 const b=replay("2025-02-01","2026-06-30"),late=replay("2026-07-01","2026-12-13"),sheet=csv.trimEnd().split('\n').slice(1).map(r=>+r.split(',')[4]);
 if(sheet.length!==b.p.length)fail("tape length");
 return {hashes,period:b.metrics,later:late.metrics,tapeMaxAbs:Math.max(...b.p.map((x,i)=>Math.abs(x-sheet[i]))),safetyLagOneDay:replay("2025-02-01","2026-06-30",1).metrics,laterLagOneDay:replay("2026-07-01","2026-12-13",1).metrics};
};
const result=reference({K,F},csv,hash);
if(result.tapeMaxAbs>.005001||Math.abs(result.period.net5-300.25258)>.00001)throw Error("replication drift");
console.log(JSON.stringify(result));
