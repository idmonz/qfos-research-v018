// Desk A4: Avellaneda–Lee pure mean reversion MARKET_ADAPTATION, NOT a replication.
// Inputs: Binance USDⓈ-M klines (4h) + fundingRate, [2024-10-01,2026-12-15) UTC.
// No credentials, network or execution within replay().
const names=["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","ADAUSDT","DOGEUSDT","LINKUSDT","AVAXUSDT","DOTUSDT","LTCUSDT","BCHUSDT","NEARUSDT","FILUSDT","ETCUSDT","AAVEUSDT","UNIUSDT","TRXUSDT","ATOMUSDT","XLMUSDT","SUIUSDT"];
const replay=(data,lag=1,method="OU",speed=1)=>{
 const D=86400000,H=D/24,t0=Date.UTC(2024,9,1),a=Date.UTC(2025,0,1),z=Date.UTC(2026,11,14),sum=x=>x.reduce((a,b)=>a+b,0),mean=x=>sum(x)/x.length,zero=()=>data.map(()=>0);
 const ols=(x,y)=>{const mx=mean(x),my=mean(y),b=sum(x.map((v,i)=>(v-mx)*(y[i]-my)))/sum(x.map(v=>(v-mx)**2)),a=my-b*mx;return [a,b,y.map((v,i)=>v-a-b*x[i])]};
 const n=data[0].P.length;for(const u of data)if(u.P.length!==4830||u.F.length!==2415||u.P.some(([t,p,c,v],i)=>t!==t0+i*4*H||!(p>0&&c>0&&v>=0))||u.F.some(([t,m,r],i)=>Math.abs(t-t0-i*8*H)>60000||!(m>0&&Number.isFinite(r))))throw Error("source mismatch "+u.symbol);
 let last=zero(),s=zero(),trades=0,eligible=0,decomp=zero(),pnl=[],hedges=[],exp=[],all=[];
 for(let t=a;t<=z;t+=D){let k=(t-t0)/(4*H),p=data.map(d=>d.P[k+lag][1]),final=t===z;
 const ret=data.map(d=>Array.from({length:60},(_,i)=>{const j=k-1-6*(59-i);return d.P[j][2]/d.P[j-6][2]-1}));
 const fits=ret.slice(1).map((r,i)=>{const [,b,e]=ols(ret[0],r);let c=0;const X=e.map(x=>c+=x),[inter,phi,v]=ols(X.slice(0,-1),X.slice(1));const valid=phi>0&&phi<Math.exp(-1/30);return {b,ok:valid,m:inter/(1-phi),sigma:Math.sqrt(mean(v.map(y=>y*y))/(1-phi*phi))};});
 const valid=fits.filter(f=>f.ok&&f.sigma>0&&Number.isFinite(f.sigma)),m=mean(valid.map(f=>f.m));let w=zero();if(!final){eligible+=valid.length;
 fits.forEach((f,i)=>{let j=i+1,x=0,score=(m-f.m)/f.sigma;if(f.ok&&f.sigma>0&&Number.isFinite(score)){if(!s[j])x=score< -1.25?1:score>1.25?-1:0;else if(s[j]===1)x=score>-.5?0:1;else x=score<.75?0:-1;}if(x&&!s[j])trades++;s[j]=x;w[j]=(method==="invert"?-1:1)*250*x;w[0]-=w[j]*f.b;});}
 const scale=Math.max(1,sum(w.map(Math.abs))/10000);w=w.map(v=>v/scale);
 const units=w.map((v,j)=>final?0:((1-speed)*last[j]+speed*v/p[j]));
 let row={day:new Date(t).toISOString().slice(0,10),price:0,funding:0,turn:0,betaHedge:0,net:0,grossNotional:0};
 data.forEach((d,j)=>{const quantity=units[j],turn=Math.abs(quantity-last[j])*p[j];let price=0,funding=0;
 if(!final){price=quantity*(d.P[k+lag+6][1]-p[j]);const st=k/2+Math.floor(lag/2)+1;for(let l=st;l<st+3;l++){const [,mark,rate]=d.F[l];funding-=quantity*mark*rate;}}
 row.price+=price;row.funding+=funding;row.turn+=turn;row.grossNotional+=Math.abs(quantity)*p[j];const net=price+funding-turn*.001;decomp[j]+=net;if(!j)row.betaHedge=net;row.net+=net;});last=units;all.push(row);}
 const stats=rows=>{let v=0,top=0,dd=0;for(const r of rows){v+=r.net;top=Math.max(v,top);dd=Math.max(dd,top-v);}
 const get=k=>sum(rows.map(x=>x[k]));return {days:rows.length,gross:get('price'),funding:get('funding'),hedge:get('betaHedge'),turn:get('turn'),avgNotional:get('grossNotional')/(rows.length-1),net10:get('net'),net30:get('net')-.002*get('turn'),dd,bestRemoved:get('net')-Math.max(...rows.map(x=>x.net)),be_bp:1e4*(get('price')+get('funding'))/get('turn')}};
 return {lag,method,speed,trades,eligible,...stats(all),year25:stats(all.filter(x=>x.day.startsWith('2025'))).net10,year26:stats(all.filter(x=>x.day.startsWith('2026'))).net10,decomp,all};
};
const variants=[[1,"OU",1],[2,"OU",1],[1,"invert",1],[1,"OU",0.5]];
function signature(d){let x=2166136261;for(let k of JSON.stringify(d))x=Math.imul(x^k.charCodeAt(0),16777619);return (x>>>0).toString(16).padStart(8,'0')}
async function fetchdata(symbol,beg,end,h,tools){
const P=[],F=[];
for(let startTime=beg;startTime<end;startTime+=1500*4*h){
 const result=await tools.mcp__codex_apps__binance_get_futures_usds_kline_candlestick_data({symbol,interval:"4h",startTime,endTime:Math.min(end,startTime+1500*4*h)-1,limit:1500});
 if(!result.structuredContent?.result)throw Error(symbol+JSON.stringify(result.content).slice(0,240));P.push(...result.structuredContent.result.map(x=>[+x[0],+x[1],+x[4],+x[7]]));}
for(let startTime=beg;startTime<end;){
 const result=await tools.mcp__codex_apps__binance_get_futures_usds_funding_rate_history({symbol,limit:1000,startTime,endTime:end-1});
 const f=result.structuredContent?.result;if(!Array.isArray(f))throw Error(symbol+JSON.stringify(result.content).slice(0,240));F.push(...f.map(x=>[x.fundingTime,+x.markPrice,+x.fundingRate]));if(f.length<1000)break;startTime=f.at(-1).fundingTime+1;}
return {symbol,P,F};}
async function run(tools){const data=[];for(const symbol of names)data.push(await fetchdata(symbol,1727740800000,1797292800000,3600000,tools));return {inputFNV32:data.map(signature),results:variants.map(v=>replay(data,...v))};}
if(typeof module!=='undefined')module.exports={names,replay,variants,signature,fetchdata,run};
