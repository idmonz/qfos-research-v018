"use strict";
const sizes=[1e3,1e4,5e4,1e5,25e4,5e5,1e6], parents=[1e3,1e4,1e5,1e6];
const B37=["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","ADAUSDT"];
const grid=s=>s.startsWith("P:")&&B37.includes(s.slice(2)) ? [...new Set(sizes.concat(parents.flatMap(n=>[1,2,3,4,5,6,8,10,12].map(k=>n/k))))].sort((a,b)=>a-b):sizes;
const sum=a=>a.reduce((s,x)=>s+x,0), mean=a=>a.length?sum(a)/a.length:null;
const med=a=>{const z=[...a].sort((x,y)=>x-y),i=z.length>>1;return z.length?(z[i]+z[z.length-1-i])/2:null};
function walk(book,side,notional){
 const ask=+book.asks[0][0],bid=+book.bids[0][0],mid=(ask+bid)/2;
 if(!(ask>bid&&bid>0&&notional>0&&[1,-1].includes(side)))throw Error("invalid sweep");
 const target=notional/mid,ladder=side===1?book.asks:book.bids;
 let q=0,cost=0,available=0,levels=0;
 for(const [price,size] of ladder){available+=+size;
   if(q>=target)continue;
   const dq=Math.min(+size,target-q);q+=dq;cost+=dq*+price;levels++;
 }
 const unfilled=Math.max(0,target-q),vwap=q>0?cost/q:null;
 const full=unfilled<=Math.abs(target)*1e-12;
 const bp=full?1e4*side*(vwap/mid-1):null,half=5e3*(ask-bid)/mid;
 return {signalUTC:null,quoteUTC:book.T,receiveUTC:book.receive,bid,ask,mid,target,available,displayedUsed:q,unfilled,levels,vwap,full,bp,half,increment:full?bp-half:null};
}
// Store a sufficient cost projection, not a redistributed book. Each cost in 1e-5 bp from mid, including half-spread.
function project(rows,hash){
 const id=new Map(), grouped=[];
 for(let i=0;i<8;i++){
 const b=rows.filter(x=>x.idx===i);
 if(new Set(b.map(x=>x.s)).size!==b.length)throw Error("duplicate batch "+i);
 const item={i,sha256:hash(JSON.stringify(b)),r:[]};
 for(const q of b){
 const {s,T,E,submit,receive}=q;
 if(q.error||!q.bids?.length||!q.asks?.length||!(submit<=receive)||(!s.startsWith("S:")&&!(T>0&&T<=receive&&receive-T<=10000))||(E!==null&&!(E>=T&&E<=receive))||!(+q.bids[0][0]<+q.asks[0][0])||(id.has(s)&&id.get(s)>=(q.id??T))){item.r.push([s,submit,receive,T,E,q.id,"EXCLUDED"]);continue;}
 const all=[s,submit,receive,T,E,q.id,...[q.bids,q.asks].map(x=>+x[0][0])];
 id.set(s,q.id??T);
 for(const side of [1,-1]){
 const levels=side===1?q.asks:q.bids;
 if(levels.some(([p,v],j)=>!(+p>0&&+v>0&&Number.isFinite(+p+ +v))||(j&&side*(+p- +levels[j-1][0])<=0)))throw Error(s+" invalid ladder");
 const g=grid(s),a=g.map(x=>walk(q,side,x));
 if(a.some((y,j)=>y.full&&(y.bp<y.half-1e-6||(j&&(!a[j-1].full||y.bp<a[j-1].bp-1e-6)))))throw Error("nonmonotone");
 const partial=a.find(y=>!y.full);
 all.push([levels.length,+a[0].available.toPrecision(12),partial?partial.vwap:null,...a.map(x=>x.full?Math.round(1e5*x.bp):null)]);
 }
 item.r.push(all);
 }
 grouped.push(item);
 }
 return grouped;
}
function decode(groups){
 return groups.flatMap(g=>g.r.filter(r=>r[6]!=="EXCLUDED").map(([s,submit,receive,T,E,id,bid,ask,buy,sell])=>{
 const mid=(ask+bid)/2,h=5e3*(ask-bid)/mid,k=grid(s);
 const cost=(side,N)=>{
   const sideData=side===1?buy:sell,i=k.findIndex(v=>Math.abs(v-N)<=N*1e-10);
   if(i<0)throw Error("outside grid "+N);
   const bp=sideData[3+i];
   return bp==null?null:bp/1e5;
 };
 return {i:g.i,s,submit,receive,T,E,id,bid,ask,mid,h,cost,buy,sell};
 }));
}
function medians(books){
 const curves={};
 for(const s of new Set(books.map(x=>x.s))){
 const a=books.filter(x=>x.s===s);
 const side=d=>sizes.map(n=>{const z=a.map(x=>x.cost(d,n));return z.length===8&&z.every(Number.isFinite)?+med(z).toFixed(7):null});
 curves[s]={buy:side(1),sell:side(-1)};
 }
 return curves;
}

// B37 replay from frozen cohort; table time is close of signal. Funding on (entry,exit] scheduled grid.
function historical(csv,data,hash){
 const start=1704067200000,h=3600000,N=25248,lines=csv.trim().split(/\r?\n/).slice(1),digests={};
 if(lines.length!==904)throw Error("wrong cohort");
 for(const s of B37){
   const [bars,f]=data[s];digests[s]=hash(JSON.stringify(data[s]));
   if(bars.length!==N||f.length!==N/8||bars.some((b,j)=>b[0]!==start+j*h||!(b[1]>0&&b[2]>0&&b[3]>=b[4]&&b[4]>=0))||f.some((r,j)=>Math.abs(r[0]-start-j*8*h)>60000||!(r[2]>0)||!Number.isFinite(r[1])))throw Error("data "+s);
 }
 let prev=-1e6,maxError=0,differingRound=0;
 const groups=lines.map(line=>{
  const [dt,z,rev,trend]=line.split(","),t=Date.UTC(+dt.slice(0,4),+dt.slice(4,6)-1,+dt.slice(6,8),+dt.slice(8)),i=(t-start)/h;
  if(!(i-prev>=26))throw Error("cluster spacing "+dt);prev=i;
  const legs=[...z.matchAll(/([A-Z]+)([-+])/g)].map(([,u,sign])=>{
   const s=u+"USDT",d=sign==="+"?1:-1,[p,f]=data[s],j=i-1,r=p[j][2]/p[j][1]-1,lag=p.slice(j-24,j);
   if(!(d*r>=Math.sqrt(mean(lag.map(b=>(b[2]/b[1]-1)**2)))&&p[j][3]>med(lag.map(b=>b[3]))&&d*(2*p[j][4]-p[j][3])>0))throw Error("source mismatch "+s+" "+dt);
   function at(lag){
    const e=i+lag,x=i+9,E=p[e][1],X=p[x][1],k=Math.floor(x/8),fund=k*8>e?f[k][1]*f[k][2]:0;
    const ratio=X/E,price=1e4*d*(ratio-1),funding=-1e4*d*fund/E,g=price+funding;
    const check=1e4*((d/E)*(X-E-fund));if(Math.abs(g-check)>1e-8)throw Error("cashflow identity");
    return {ratio,price,funding,g};
   }
   return {s,d,one:at(1),two:at(2),four:at(4),priorVolume:p[i][3]};
  });
  if(!legs.length||new Set(legs.map(x=>x.s)).size!==legs.length)throw Error("line "+dt);
  const a=mean(legs.map(x=>x.one.g-5*(1+x.one.ratio))),b=mean(legs.map(x=>-x.one.g-5*(1+x.one.ratio)));
  if(Math.max(Math.abs(a- +trend),Math.abs(b- +rev))>.005)differingRound++;
  maxError=Math.max(maxError,Math.abs(a- +trend),Math.abs(b- +rev));
  if(+(+a.toFixed(4)).toFixed(2)!==+trend||+(+b.toFixed(4)).toFixed(2)!==+rev)throw Error("B37 4→2 bp display differs "+dt);
  return {i,year:+dt.slice(0,4),legs};
 });
 const dist=(fn,arr=groups)=>{
   const y=arr.map(fn),avg=mean(y),v=Array(Math.ceil(N/168)).fill(0);
   arr.forEach((g,i)=>v[Math.floor(g.i/168)]+=y[i]-avg);
   const se=Math.sqrt(v.length/(v.length-1)*sum(v.map(x=>x*x)))/y.length;
   return {mean:avg,ci95:[avg-1.96*se,avg+1.96*se],withoutBest:(sum(y)-Math.max(...y))/(y.length-1),es05:mean([...y].sort((a,b)=>a-b).slice(0,Math.ceil(y.length*.05)))};
 };
 const policy=(u,x)=>u==="split"?{g:(x.one.g+x.two.g)/2,ratio:(x.one.ratio+x.two.ratio)/2}:x[u];
 const net=(u,g,c=5)=>mean(g.legs.map(x=>{const b=policy(u,x);return b.g-c*(1+b.ratio)}));
 const clocks={};
 for(const u of ["one","two","four","split"]){
  const gross=dist(g=>net(u,g,0)),net5=dist(g=>net(u,g)),delta5=dist(g=>net(u,g)-net("one",g));
  const years=[2024,2025,2026].map(y=>mean(groups.filter(g=>g.year===y).map(g=>net(u,g))));
  clocks[u]={gross,net5,delta5,years,breakEven:gross.mean/mean(groups.map(g=>mean(g.legs.map(x=>1+policy(u,x).ratio))))};
 }
 return {groups,summary:{sha256_csv:hash(csv),digests,n:groups.length,legs:sum(groups.map(g=>g.legs.length)),maxError,differingRound,clocks}};
}

function stress(groups,books){
 const dict=Object.fromEntries(B37.map(s=>[s,books.filter(x=>x.s==="P:"+s)]));
 const refs=[],pct=(z,p)=>[...z].sort((a,b)=>a-b)[Math.ceil(z.length*p)-1];
 for(const N of parents){
   const part=groups.flatMap(g=>g.legs.filter(x=>x.priorVolume>0).map(x=>100*N/g.legs.length/x.priorVolume));
   const scenarios=[];
   for(let i=0;i<8;i++){
     const bl=Object.fromEntries(B37.map(s=>[s,dict[s].find(x=>x.i===i)]));
     if(Object.values(bl).some(x=>!x))continue;
     const g0=[],g1=[],both=[],depleted=[],attempt=[];
     for(const g of groups){
       const K=g.legs.length,desired=N/K;
       const a=g.legs.map(x=>{
        const b=bl[x.s];
        const a1=b.cost(x.d,desired),a2=b.cost(x.d,desired/2),z=b.cost(-x.d,desired);
        if(![a1,a2,z].every(Number.isFinite))return null;
        const calc=(u,k)=>{
        const y=x[u];return [y.g,k+z*y.ratio,1+y.ratio];};
        const fast=calc("one",a1),slow=calc("two",a1),split=calc("one",a2).map((v,j)=>(v+calc("two",a2)[j])/2);
        const blocked=fast.map((v,j)=>(v+slow[j])/2);
        return {fast,slow,split,blocked};
       });
       if(a.some(x=>!x))continue;
       attempt.push(g);
       for(const [u,v] of [["fast",g0],["slow",g1],["split",both],["blocked",depleted]])v.push([0,1,2].map(j=>mean(a.map(x=>x[u][j]))));
     }
     const val=v=>{
      const gross=mean(v.map(a=>a[0])),sweep=mean(v.map(a=>a[1])),fees=mean(v.map(a=>a[2]));
      return {gross,sweep,maxFee:(gross-sweep)/fees,net2:gross-sweep-2*fees,net4:gross-sweep-4*fees,net5:gross-sweep-5*fees};
     };
     if(attempt.length)scenarios.push({i,n:attempt.length,fast:val(g0),slow:val(g1),split:val(both),blocked:val(depleted)});
   }
   const pooled=Object.fromEntries(["fast","slow","split"].map(u=>[u,Object.fromEntries(["gross","sweep","maxFee","net2","net4","net5"].map(k=>{
    const z=scenarios.map(g=>g[u][k]);
    return [k,z.length?[med(z),Math.min(...z),Math.max(...z)]:null];
   }))]));
   const delta=scenarios.map(g=>g.split.net5-g.fast.net5),noRecovery=scenarios.map(g=>g.blocked.net5-g.fast.net5),halfRecovery=delta.map((x,i)=>(x+noRecovery[i])/2);
   refs.push({N,priorHourRatioPct:{valid:part.length,median:med(part),p95:pct(part,.95),max:Math.max(...part)},batches:scenarios.length,includedPerBatch:scenarios.map(g=>g.n),pooled,deltaBlocked5:med(noRecovery),deltaHalfRecovery5:med(halfRecovery),splitMinusFastNet5:delta.length?[med(delta),Math.min(...delta),Math.max(...delta)]:null});
 }
 return refs;
}

function models(books){
 const rows=[],family=["linear","sqrt","p72","fitPower","hinge"];
 for(const s of new Set(books.map(x=>x.s)))for(const d of [1,-1]){
 const data=books.filter(b=>b.s===s).flatMap(b=>sizes.map(n=>[b.i,n/1e6,b.cost(d,n),b.h])).filter(x=>x[2]!==null).map(([i,x,y,h])=>({i,x,y:Math.max(0,y-h)}));
 const tr=data.filter(x=>x.i<4),te=data.filter(x=>x.i>=4);
 if(tr.length<14||te.length<14)continue;
 const dot=(f,g)=>sum(tr.map(z=>f(z.x)*g(z.x))),xy=f=>sum(tr.map(z=>f(z.x)*z.y)),err=f=>sum(tr.map(z=>(f(z.x)-z.y)**2));
 const fit=(f,delta=null)=>{const a=xy(f)/dot(f,f),fn=x=>a*f(x);return {fn,delta,loss:err(fn)}};
 const pow=d=>fit(x=>x**d,d),sel=a=>a.sort((u,v)=>u.loss-v.loss)[0],f=x=>Math.min(.1,x),g=x=>Math.max(0,x-.1);
 const aa=dot(f,f),ab=dot(f,g),bb=dot(g,g),det=aa*bb-ab*ab;
 const m=(bb*xy(f)-ab*xy(g))/det,n=(aa*xy(g)-ab*xy(f))/det;
 const fn=x=>m*f(x)+n*g(x),hinge=det>0&&m>=0&&n>=0?{fn,loss:err(fn)}:sel([fit(f),fit(g)]);
 const candidates=[pow(1),pow(.5),pow(.72),sel(Array.from({length:39},(_,i)=>pow((i+2)/20))),hinge];
 rows.push({s,d,train:tr.length,test:te.length,delta:tr.some(z=>z.y>1e-4)?candidates[3].delta:null,mae:candidates.map(a=>mean(te.map(z=>Math.abs(z.y-a.fn(z.x)))))});
 }
 return {family,byMarket:Object.fromEntries(["P","S","A","all"].map(m=>{const a=rows.filter(x=>m==="all"||x.s.startsWith(m+":"));return [m,{pairsides:a.length,mae:family.map((_,i)=>mean(a.map(x=>x.mae[i]))),medianMAE:family.map((_,i)=>med(a.map(x=>x.mae[i])))}]})),rows};
}
async function fetchTape(get){
 const B=1704067200000,N=25248,H=3600000,S=["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","ADAUSDT"],all={};
 for(const symbol of S){
   async function load(type,step,L) {
     const a=[];
     for(let i=0;i<N/step;i+=L){
       const n=Math.min(N/step-i,L),st=B+i*step*H,en=st+n*step*H-1;
       const p={symbol,startTime:st,endTime:en,limit:n,...(type==="klines"?{interval:"1h"}:{})};
       let x;
       for(let attempt=0;attempt<2;attempt++){
         try{x=await get(type,p);if(Array.isArray(x)&&x.length===n)break;}catch(e){if(attempt===1)throw e;}
       }
       if(!Array.isArray(x)||x.length!==n)throw Error(symbol+" "+type+" at "+i+", wanted "+n+" got "+JSON.stringify(x)?.slice(0,150));
       for(const b of x){
         const expected=B+a.length*step*H;
         if(type==="klines"){
           if(b[0]!==expected||b[6]!==expected+H-1||![b[1],b[4],b[7],b[10]].map(Number).every(Number.isFinite)||+b[1]<=0||+b[4]<=0||+b[7]<+b[10]||+b[10]<0)throw Error("bar "+symbol+" "+expected);
           a.push([b[0],+b[1],+b[4],+b[7],+b[10]]);
         }else{
           if(b.symbol!==symbol||Math.abs(b.fundingTime-expected)>60000||!(+b.markPrice>0)||!Number.isFinite(+b.fundingRate))throw Error("funding "+symbol+" "+expected);
           a.push([b.fundingTime,+b.fundingRate,+b.markPrice]);
         }
       }
     }
     return a;
   }
   all[symbol]=await Promise.all([load("klines",1,1000),load("fundingRate",8,1000)]);
 }
 return all;
}
// Independent audit: price distance vs. midpoint, with queue totals rather than VWAP from walk().
function audit(rows,groups){
 const books=decode(groups);
 let checked=0,err=0;
 for(const b of books){
   const raw=rows.find(r=>r.s===b.s&&r.idx===b.i);
   for(const d of [1,-1]){
    const lv=d===1?raw.asks:raw.bids;
    for(const N of grid(b.s)){
      const target=N/b.mid;let rem=target,ir=0;
      for(const [p,q] of lv){const u=Math.min(rem,+q);ir+=u*(+p-b.mid);rem-=u;if(rem<=0)break;}
      const bp=b.cost(d,N);
      if(rem>target*1e-12){if(bp!==null)throw Error("invented depth");continue;}
      if(bp===null)throw Error("censored sufficient depth");
      err=Math.max(err,Math.abs(1e4*d*ir/N-bp));checked++;
    }
   }
 }
 if(err>5.1e-6)throw Error("independent book arithmetic");
 return {checked,maxAbsErrorBp:err};
}
function validate(){
 const q={T:1,receive:1,bids:[[99,1],[98,1]],asks:[[101,1],[102,1]]};
 const a=walk(q,1,300),b=walk(q,-1,100),c=walk(q,1,150);
 if(a.full||a.bp!==null||a.unfilled!==1||a.vwap!==101.5||!b.full||Math.abs(b.bp-100)>1e-8||Math.abs(c.bp-133.333333333333)>1e-8||Math.abs(c.bp-(c.half+c.increment))>1e-8)throw Error("sweep test");
 let stopped=false;try{walk({...q,bids:[[102,1]]},1,200)}catch{stopped=true}
 if(!stopped)throw Error("crossed book");
 return {censored:true,bidSpread:true,partialLevel:true,crossed:true};
}
function decodeFill(b,d,N){
 const rate=b.cost(d,N),a=d===1?b.buy:b.sell,q=N/b.mid;
 return {symbol:b.s,signalUTC:null,quoteUTC:b.T,receiveUTC:b.receive,mid:b.mid,bid:b.bid,ask:b.ask,side:d,notional:N,target:q,available:a[1],levelsAvailable:a[0],vwap:rate===null?a[2]:b.mid*(1+d*rate/1e4),unfilled:rate===null?Math.max(q-a[1],0):0,bp:rate,halfSpreadBp:b.h,incrementBp:rate===null?null:Math.max(0,rate-b.h)};
}
function replay(groups,csv,data,hash){
 if(groups.length!==8||groups.some((g,i)=>g.i!==i))throw Error("batch order");
 const bk=decode(groups);
 const P=bk.filter(b=>b.s.startsWith("P:")),S=bk.filter(b=>b.s.startsWith("S:")),A=bk.filter(b=>b.s.startsWith("A:"));
 if(P.length!==96||S.length!==24||A.length!==12)throw Error("coverage differs");
 const checks={};
 for(const [name,set] of [["P",P],["S",S],["A",A]]){
  const t=set.filter(b=>b.T!==null);
  checks[name]={books:set.length,levels:sum(set.map(x=>x.buy[0]+x.sell[0])),maxRequestMs:Math.max(...set.map(x=>x.receive-x.submit)),maxQuoteToReceiveMs:t.length?Math.max(...t.map(x=>x.receive-x.T)):null,maxWithinBatchSkewMs:t.length?Math.max(...groups.map(g=>{const a=t.filter(x=>x.i===g.i).map(x=>x.T);return a.length?Math.max(...a)-Math.min(...a):0})):null};
 }
 const {groups:G,summary}=historical(csv,data,hash);
 const mm=medians(bk),marginal=A.map(b=>b.s);
 const aux=Object.fromEntries([...new Set(marginal)].map(s=>[s,[1,-1].map(d=>sizes.map(n=>med(A.filter(x=>x.s===s).map(b=>b.cost(d,n)).filter(Number.isFinite))))]));
 const output={id:"Q38-I1",authority:"RESEARCH_ONLY",status:"MARKET_ADAPTATION_AND_STATIC_PROXY",prior:"d16e822c1e2af5dd4031bf685e08ff2d1eea1b78",checks,excluded:groups.flatMap(g=>g.r.filter(x=>x[6]==="EXCLUDED").map(x=>[g.i,...x.slice(0,3)])),firstSubmit:new Date(Math.min(...bk.map(b=>b.submit))).toISOString(),lastReceive:new Date(Math.max(...bk.map(b=>b.receive))).toISOString(),projectionHash:hash(JSON.stringify(groups)),sweepChecks:validate(),sizes,medians:mm,auxiliaryObservedMediansBuySell:aux,depthModels:models(bk),fixedExit:summary,stress:stress(G,bk)};
 return JSON.parse(JSON.stringify(output,(_,v)=>typeof v==="number"?+v.toFixed(9):v));
}

const capture=async (tools,idx)=>{
const names=["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","ADAUSDT","XAUUSDT","XAGUSDT","COPPERUSDT","CLUSDT","BZUSDT","NATGASUSDT"];
const jobs=[...names.map(s=>["P",s]),...[names[0],names[1],"ETHUSDC"].map(s=>["S",s]),["A",["BTC/USD","ETH/USD"]]];
const seg=await Promise.all(jobs.map(async ([src,sym])=>{
const submit=Date.now();
try{const resp=src==="P"?await tools.perp({symbol:sym,limit:1000}):src==="S"?await tools.spot({symbol:sym,limit:1000}):await tools.usfeed({symbol:sym,feed:"us"});
const receive=Date.now();const x=resp.structuredContent?.result??resp.structuredContent??(resp.content?JSON.parse(resp.content[0].text):resp);
return (src==="A"?sym:[sym]).map(s=>{let v=src==="A"?x.orderbooks[s]:x;
const as=q=>src==="A"?q.map(z=>[z.price,z.size]):q;
return {idx,s:src+":"+s,submit,receive,T:v.T??(v.timestamp?Date.parse(v.timestamp):null),E:v.E??null,id:v.lastUpdateId??null,bids:as(v.bids),asks:as(v.asks)};
});}catch(err){return [{idx,s:src+":"+sym,submit,receive:Date.now(),error:String(err)}];}}));return seg.flat();};

// Caller supplies read-only functions perp(params), spot(params), usfeed(params).
// No network on default invocation. Only --fetch / --dump-tape read public bars/funding.
function round9(x){return JSON.parse(JSON.stringify(x,(_,v)=>typeof v==="number"?+v.toFixed(9):v))}
async function cli(args){
 const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
 const read=f=>fs.readFileSync(f,"utf8").replace(/\r\n/g,"\n");
 const ref=f=>JSON.parse(read(path.join(__dirname,"IMPACT_I38_"+f+".json")));
 const sha=s=>crypto.createHash("sha256").update(s).digest("hex");
 const groups=ref("BOOKS_A").concat(ref("BOOKS_B")),expected=ref("RESULTS");
 const assert=(a,b,msg)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(msg)};
 assert(sha(JSON.stringify(groups)),expected.projectionHash,"projection SHA256");
 const books=decode(groups);
 assert(validate(),expected.sweepChecks,"sweep checks");
 assert(round9(medians(books)),expected.medians,"curves");
 assert(round9(models(books)),expected.depthModels,"model tests");
 if(args[0]==="--fills"){
   for(const b of books)for(const d of [1,-1])for(const n of grid(b.s))console.log(JSON.stringify(decodeFill(b,d,n)));
   return;
 }
 if(!args.length||args[0]==="--books"){console.log("PASS: "+books.length+" books; arithmetic, training and holdout curves only");return}
 const grabTape=()=>fetchTape(async(type,p)=>{
   if(!["klines","fundingRate"].includes(type))throw Error("not a public market endpoint");
   const res=await fetch("https://fapi.binance.com/fapi/v1/"+type+"?"+new URLSearchParams(p));
   if(!res.ok)throw Error(type+": HTTP "+res.status);
   return res.json();
 });
 if(args[0]==="--dump-tape"){console.log(JSON.stringify(await grabTape()));return}
 if(!args[1])throw Error("supply B37_LONG_CLUSTERS.csv and normalized tape.json or --fetch");
 const csv=read(args[0]);assert(sha(csv),expected.fixedExit.sha256_csv,"cohort SHA256");
 const data=args[1]==="--fetch"?await grabTape():JSON.parse(read(args[1]));
 for(const s of B37)assert(sha(JSON.stringify(data[s])),expected.fixedExit.digests[s],"series SHA256 "+s);
 const actual=replay(groups,csv,data,sha);
 assert(actual,expected,"result drift; inspect inputs/version");
 console.log(JSON.stringify(actual));
}
if(typeof module==="object")module.exports={walk,project,decode,medians,grid,decodeFill,fetchTape,historical,models,stress,audit,validate,replay,capture,cli};
if(typeof require==="function"&&require.main===module)cli(process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1});
