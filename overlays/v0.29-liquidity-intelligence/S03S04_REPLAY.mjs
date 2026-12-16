export default (R,X)=>{
const Q=1800000,D=86400000,start=Date.parse(R.start),end=Date.parse(R.end),sum=v=>v.reduce((a,b)=>a+b,0),md=x=>x<0?-1:x>0?1:0;
const tf=new Intl.DateTimeFormat("en-US",{timeZone:"America/New_York",year:"numeric",month:"2-digit",day:"2-digit",weekday:"short",hourCycle:"h23",hour:"2-digit",minute:"2-digit"});
const names=["confirmContinuation","confirmOpposite","failedReversal","failedSameDirection","openingDrift","eventLong","cash"];
const digest=xs=>{let h=2166136261;for(const c of JSON.stringify(xs))h=Math.imul(h^c.charCodeAt(0),16777619)>>>0;return h.toString(16).padStart(8,"0");};
let seed=725399;const rnd=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
const ci=(v,k)=>{const a=Array.from({length:2000},()=>{let s=0,j=0;while(j<v.length){const u=Math.floor(rnd()*v.length);for(let h=0;h<k&&j<v.length;h++,j++)s+=v[(u+h)%v.length];}return s/v.length*1e4;}).sort((a,b)=>a-b);return[a[50],a[1950]];};
const ready=X.map(({symbol,bars,funding},i)=>{
 if(symbol!==R.symbol[i]||bars.length!==(end-start)/Q)throw Error("instrument coverage "+symbol);
 const groups={};for(const [j,b] of bars.entries()){if(b[0]!==start+Q*j||b[6]!==b[0]+Q-1||+b[3]<=0||+b[2]<Math.max(+b[1],+b[4])||+b[3]>Math.min(+b[1],+b[4])||!Number.isFinite(+b[7])||+b[7]<0)throw Error("OHLCV");
 const o=Object.fromEntries(tf.formatToParts(new Date(b[0])).map(u=>[u.type,u.value]));if(o.weekday==="Sun"||o.weekday==="Sat")continue;const d=`${o.year}-${o.month}-${o.day}`;if(d<R.start||d>=R.end)continue;(groups[d]??={})[o.hour+":"+o.minute]=b;}
 const ft=new Map();for(const f of funding){const h=Math.round(f.fundingTime/Q)*Q;if(f.symbol!==symbol||ft.has(h)||Math.abs(h-f.fundingTime)>1000||!Number.isFinite(+f.fundingRate))throw Error("funding time");ft.set(h,+f.fundingRate);}
 if(ft.size!==(end-start)/(4*3600000))throw Error("funding coverage "+symbol);
 const rows=Object.entries(groups).flatMap(([date,z])=>{const [a,b,c,d,e,f]=["09:30","10:00","10:30","11:00","12:00","14:00"].map(h=>z[h]);if([a,b,c,d,e,f].some(x=>!x))throw Error("intraday gaps "+date);
 if([a,b,c,d].some(x=>+x[7]===0))return[];
 const lo=Math.min(a[3],b[3]),hi=Math.max(a[2],b[2]),breakDir=+c[4]>hi?1:+c[4]<lo?-1:0;
 const dClose=+d[4],confirmed=breakDir!==0&&(breakDir>0?dClose>hi:dClose<lo)?breakDir:0,failed=breakDir!==0&&dClose>lo&&dClose<hi?-breakDir:0;
 const weights=[confirmed,-confirmed,failed,-failed,md(+b[4]- +a[1]),confirmed||failed?1:0,0], price=f[1]/e[1]-1;
 const inside=[...ft].filter(([h])=>h>e[0]&&h<f[0]).map(([h,v])=>v*z[tf.formatToParts(new Date(h)).filter(p=>["hour","minute"].includes(p.type)).map(p=>p.value).join(":")][1]/e[1]);
 const dueStart=ft.get(e[0])??0,dueEnd=(ft.get(f[0])??0)*(1+price);
 return [{date,entryUTC:new Date(e[0]).toISOString(),dstOffsetH:new Date(e[0]).getUTCHours()-12,weights,price,inside:sum(inside),boundary:dueStart+dueEnd,observedZeroAfter:e[7]==0||f[7]==0,outsideDir:breakDir}];});
 return{symbol,rows,raw:{bars:bars.length,funding:funding.length,barDigest:digest(bars),fundingDigest:digest(funding.map(x=>[x.fundingTime,x.fundingRate,x.markPrice??null]))}};});
 const cost=(r,j,bps=10,include=false)=>{const w=r.weights[j];return w*r.price-w*(r.inside+(include?r.boundary:0))-Math.abs(w)*(2+r.price)*bps/1e4;};
 const snap=(rows,j)=>{const q=rows.filter(r=>r.weights[j]),v=rows.map(r=>cost(r,j));const gm=sum(q.map(r=>r.price*r.weights[j])), fund=sum(q.map(r=>r.inside*r.weights[j])),t=sum(q.map(r=>2+r.price));return {name:names[j],n:q.length,long:q.filter(r=>r.weights[j]>0).length,grossPct:100*gm,netPct:R.feesBpSide.map(b=>[b,100*sum(rows.map(r=>cost(r,j,b)))]),net10IncludingBoundaryPct:100*sum(rows.map(r=>cost(r,j,10,true))),net10LeaveBestTradePct:100*(sum(v)-Math.max(0,...v)),breakevenBp:t?1e4*(gm-fund)/t:null,ci5MeanBp:ci(v,5),ci10MeanBp:ci(v,10)};};
 return {uid:R.uid,fidelity:"Market adaptation, historical. Quoted fills/NQ strategy reproduction not supported. Series costs and paired dependence by trading day.",result:ready.map(a=>({symbol:a.symbol,raw:a.raw,zeroAfter:a.rows.filter(r=>r.observedZeroAfter).length,dst:Object.fromEntries([...new Set(a.rows.map(r=>r.dstOffsetH))].map(h=>[h,a.rows.filter(r=>r.dstOffsetH===h).length])),folds:[a.rows.filter(x=>x.date<R.split),a.rows.filter(x=>x.date>=R.split),a.rows].map((q,i)=>({name:["develop","later","all"][i],n:q.length,from:q[0].date,to:q.at(-1).date,insideFundingEvents:q.filter(x=>x.inside!==0).length,boundaryFundingEvents:q.filter(x=>x.boundary!==0).length,strategies:names.map((_,j)=>snap(q,j)),pairedDirectionDifference:[[0,1],[2,3]].map(([j,k])=>{const v=q.map(r=>cost(r,j)-cost(r,k));return{comparing:[names[j],names[k]],pairedNetPct:100*sum(v),ci5:ci(v,5),ci10:ci(v,10)};})}))})),daily:ready.map(a=>({symbol:a.symbol,rows:a.rows.map(x=>[x.date,x.dstOffsetH,...x.weights.map((_,i)=>cost(x,i))])}))};
}
