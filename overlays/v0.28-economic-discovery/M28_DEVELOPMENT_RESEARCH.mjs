// V3.7 Desk A. Historical development only. Node >=18, uses original V3.6 replay.
// node M28_DEVELOPMENT_RESEARCH.mjs /path/to/XVI/input_tape.csv > result.json
// No broker calls. Same input_tape as XV combined_tape.csv, pinned by hash.
// Optional 2nd argument --matrix emits derived PnL, not exchange bars.
import { fetchT2, t2 } from '../v0.27-global-frontier/T2_RESIDUAL_REPLAY.mjs';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
const hash=x=>createHash('sha256').update(x).digest('hex');
async function get(path,args){
  const r=await fetch('https://fapi.binance.com/fapi/v1/'+path+'?'+new URLSearchParams(args));
  if(!r.ok)throw Error(path+': '+args.symbol+' '+r.status);return r.json();
}
const H=3600000,D=24*H, s0=Date.parse('2025-02-01T12:00Z'), s1=Date.parse('2026-06-30T12:00Z'),s2=Date.parse('2026-12-15T12:00Z');
const btc='BTCUSDT', original='ETH BNB SOL XRP ADA'.split(' ').map(x=>x+'USDT');
// CMC snapshot 2025-01-26 (https://coinmarketcap.com/historical/20250126/),
// ranks 1..35 minus BTC (factor), USDT,USDC,USDe,DAI. BGB/LEO -1121 on retrieval;
// SHIB and PEPE map to 1000 contracts. NOT a complete historical listing archive.
const vintage='ETH XRP SOL BNB DOGE ADA TRX LINK AVAX XLM HBAR TON SUI 1000SHIB DOT LEO LTC BGB BCH HYPE UNI 1000PEPE NEAR TRUMP AAVE OM APT ONDO ICP XMR'.split(' ').map(x=>x+'USDT');
const valid=vintage.filter(s=>!['LEOUSDT','BGBUSDT'].includes(s));
// Binance announcement detail endpoints (URLs below) posted 02/13 10:00 and 06/12 06:00 UTC.
// Exit at first weekly decision after publication, before later settlement. No successor substitution.
// https://www.binance.com/en/support/announcement/detail/4d13052b4be943f5b155cb9150ca902c
// https://www.binance.com/en/support/announcement/detail/fe307fba935b44698fde4db01e84a7eb
const exitNews={OMUSDT:Date.parse('2026-02-13T10:00Z'),TONUSDT:Date.parse('2026-06-12T06:00Z')};
const sum=a=>a.reduce((x,y)=>x+y,0),mean=a=>sum(a)/a.length,dot=(x,y)=>sum(x.map((v,i)=>v*y[i])),ss=x=>dot(x,x),ctr=x=>x.map(v=>v-mean(x)),corr=(x,y)=>dot(ctr(x),ctr(y))/Math.sqrt(ss(ctr(x))*ss(ctr(y))),seq=n=>Array.from({length:n},(_,i)=>i);
function check(ok,m){if(!ok)throw Error(m)}
async function acquire(){
 const old=await fetchT2(get), wide={K:{...old.K},F:{...old.F}}, late={K:{},F:{}};
 for(const s of valid) if(!wide.K[s]){
   wide.K[s]=await get('klines',{symbol:s,interval:'12h',startTime:1730419200000,endTime:1782863999999,limit:1214});
   wide.F[s]=[];
   for(let n=s0;n<s1;){
    let u=await get('fundingRate',{symbol:s,startTime:n,endTime:s1,limit:1000});
    wide.F[s].push(...u);if(u.length<1000)break;
    check(u.at(-1).fundingTime>=n,'cursor');n=u.at(-1).fundingTime+1;
   }
 }
 for(const symbol of [btc,...original]){
   late.K[symbol]=await get('klines',{symbol,startTime:s1-90*D,endTime:s2+12*H-1,interval:'12h',limit:1000});
   if(symbol!==btc)late.F[symbol]=await get('fundingRate',{symbol,startTime:s1,endTime:s2,limit:1000});
 }
 return {old,wide,late};
}
function prep({K,F}){
 const book={},hashes={};
 for(const s of Object.keys(K).sort()){
  const k=K[s],f=F[s]||[];check(k.length&&k.every((x,j)=>x[0]%(12*H)===0&&x[6]===x[0]+12*H-1&&(!j||x[0]-k[j-1][0]===12*H)&&(+x[7]>0||x[0]>exitNews[s])&&+x[1]>0&&+x[2]>=Math.max(+x[1],+x[4])&&+x[3]<=Math.min(+x[1],+x[4])&&+x[3]>0),'bars '+s);
  const slots=f.map(x=>Math.round(x.fundingTime/H)*H);
  check(f.every((x,j)=>x.symbol===s&&+x.markPrice>0&&x.fundingRate!=null&&x.fundingRate!==''&&Number.isFinite(+x.fundingRate)&&Math.abs(slots[j]-x.fundingTime)<60000&&(!j||[1,2,4,8].includes((slots[j]-slots[j-1])/H))),'fund '+s);
  hashes[s]=[k.length,hash(JSON.stringify(k)),f.length,hash(JSON.stringify(f.map(x=>[x.fundingTime,x.fundingRate,x.markPrice])))];
  const charges=new Map();
  for(const [i,r] of f.entries()){
   // Round published UTC slot: existing position pays at exit boundary, new one not charged at entry.
   let t=Math.ceil(slots[i]/(12*H))*12*H;
   charges.set(t,(charges.get(t)||0)+Number(r.fundingRate)*Number(r.markPrice));
  }
  book[s]={index:new Map(k.map(x=>[x[0],x])),charges};
 }
 return {book,hashes};
}
function ci(a,block=14){
 let seed=1614;const q=seq(9999).map(()=>{let s=0;for(let i=0;i<a.length;i+=block){
 seed=(1664525*seed+1013904223)>>>0;const k=Math.floor(seed*a.length/4294967296);
 for(let j=0;j<block&&i+j<a.length;j++)s+=a[(k+j)%a.length];}
 return s;}).sort((a,b)=>a-b);return [q[249],q[9749]];
}
function risk(a){const k=Math.ceil(a.length*.05);let nav=10000,pk=nav,dd=0;
 for(let v of a){nav+=v;pk=Math.max(pk,nav);dd=Math.min(dd,nav/pk-1);}
 return {net:sum(a),ddPct:100*dd,ES5:mean([...a].sort((x,y)=>x-y).slice(0,k)),sd:Math.sqrt(ss(ctr(a))/(a.length-1))};
}
function research({old,wide,late},csv,prior,includeDaily=false){
 const checkT2=t2(old,true),eq=['receipt','stats','contrast','phaseNet10','sizingStress'];
 for(let field of eq)check(JSON.stringify(checkT2[field])===JSON.stringify(prior[field]),'original receipt drift: '+field);
 const W=prep(wide),L=prep(late);
 function run({names=original,book=W.book,start=s0,end=s1,span=28,mode="M28",phase=0,wideTest=false,midnight=false}={}){
  const bar=(s,t)=>book[s].index.get(t),px=(s,t)=>{const v=bar(s,t);check(v&&+v[7]>0,'missing price '+s+' '+t);return +v[1];};
  const log=(s,t,u)=>Math.log(px(s,u)/px(s,t));
  const elig=(s,t)=>{if(!wideTest)return true;if(exitNews[s]&&t>=exitNews[s])return false;
   if(!bar(s,t-89*D))return false;
   const v=seq(14).map(i=>{const z=t-(i+2)*D;return +bar(s,z)[7]+ +bar(s,z+D/2)[7];}).sort((x,y)=>x-y);
   return .5*(v[6]+v[7])>=1e6;
  };
  const N=(end-start)/D,a=seq(N).map(()=>0),groups=[],legs={},q={},b={},dates={},counts=[];let price=0,funding=0,turn=0,netDrift=0,betaDrift=0,maxGross=0,cash=0;
  const stop=end-(midnight?D/2:0);
  for(const s of names){q[s]=b[s]=legs[s]=0;dates[s]=[];}
  for(let t=start;t<stop;t+=D/2){
    const j=Math.floor((t-start+(midnight?D/2:0))/D);let val=0;
    if(((t-start)/D)%7===phase){
     const use=names.filter(s=>elig(s,t));counts.push(use.length);check(use.length>=3,'too thin');
     const hi=t-D,lo=hi-span*D,ret=s=>seq(60).map(i=>log(s,lo+(i-60)*D,lo+(i-59)*D)),x=ret(btc),xc=ctr(x),shock=log(btc,lo,hi);
     let u=use.map(s=>{
      const y=ret(s);b[s]=dot(xc,ctr(y))/ss(xc);
      const alpha=mean(y)-b[s]*mean(x),vol=Math.sqrt(ss(y.map((r,i)=>r-alpha-b[s]*x[i]))/58);
      const raw=log(s,lo,hi),res=raw-b[s]*shock,adj=raw-alpha*span-b[s]*shock;
      return ({RAW:raw,RAW_PROJ:raw,BETA_ONLY:res,NO_INTERCEPT:res/vol,NO_SCALE:adj,NO_PROJ:adj/vol,M28:adj/vol})[mode];
     });
     u=ctr(u);
     if(!['RAW','NO_PROJ'].includes(mode)){const v=ctr(use.map(s=>b[s])),g=dot(u,v)/ss(v);u=u.map((x,i)=>x-g*v[i]);}
     const gross=sum(u.map(Math.abs)),target={};for(let i=0;i<use.length;i++){const s=use[i];target[s]=1000*u[i]/gross/px(s,t);dates[s].push(t);}
     for(const s of names){const v=target[s]||0;if(q[s]!==v){const d=(v-q[s])*px(s,t);cash-=d;turn+=Math.abs(d);val-=Math.abs(d)*.001;legs[s]-=Math.abs(d)*.001;}q[s]=v;}
     groups.push(0);
    }
    let n=0,be=0,g=0;
    for(const s of names)if(q[s]){
      const p=px(s,t),np=px(s,t+D/2),z=q[s]*p;n+=z;be+=z*b[s];g+=Math.abs(z);
      const f=book[s].charges.get(t+D/2);check(Number.isFinite(f),'funding slot missing '+s+' '+t);
      const r=q[s]*(np-p),y=-q[s]*f;price+=r;funding+=y;val+=r+y;legs[s]+=r+y;
      if(t+D/2===stop){let d=q[s]*np;cash+=d;turn+=Math.abs(d);val-=Math.abs(d)*.001;legs[s]-=Math.abs(d)*.001;}
    }
    netDrift=Math.max(netDrift,Math.abs(n));betaDrift=Math.max(betaDrift,Math.abs(be));maxGross=Math.max(maxGross,g);
    a[j]+=val;if(groups.length)groups[groups.length-1]+=val;
  }
  check(Math.abs(price-cash)<1e-6&&Math.abs(sum(a)-sum(Object.values(legs)))<1e-6,'self-financing');
  return {a,m:{...risk(a),price,funding,turn,net30:price+funding-.003*turn,breakEvenBp:(price+funding)*1e4/turn,bestRemoved:sum(a)-Math.max(...groups),netDrift,betaDrift,maxGross,n:[Math.min(...counts),Math.max(...counts)],groups:groups.length,legs},
  dates:Object.fromEntries(Object.entries(dates).map(([s,v])=>[s,[v.length,new Date(v[0]).toISOString().slice(0,10),new Date(v.at(-1)).toISOString().slice(0,10)]]))};
 }
 const cases={};for(const mode of ['RAW','RAW_PROJ','BETA_ONLY','NO_INTERCEPT','NO_SCALE','NO_PROJ','M28'])cases[mode]=run({mode});
 cases.M7=run({span:7});
 for(const omit of [['ETH'],['XRP'],['ETH','XRP']])cases['drop_'+omit.join('_')]=run({names:original.filter(s=>!omit.includes(s.slice(0,-4)))});
 const base=cases.M28.a;
 const err=Math.max(...base.map((x,i)=>Math.abs(x-checkT2.daily[i][4])));check(err<1e-7,'decomposed parity');
 check(Math.max(...cases.RAW_PROJ.a.map((x,i)=>Math.abs(x-cases.BETA_ONLY.a[i])))<1e-7,'projection invariance');
 const later={start:s1,end:s2,book:L.book},wide35={names:valid,wideTest:true},wide30={...wide35,names:valid.slice(0,-5)};
 for(const [k,z] of Object.entries({wide35,wide30,later})){
  cases[k]=run(z);cases[k+'_RAW_PROJ']=run({...z,mode:'RAW_PROJ'});
 }
 const sensitivity={};for(const [k,z] of Object.entries({wide35,later})){
  sensitivity[k]=seq(7).map(phase=>run({...z,phase}).m.net);
 }
 const c={};for(const k of ['M28','wide35','wide30','later']){const v=cases[k].a,ctl=cases[k==='M28'?'RAW_PROJ':k+'_RAW_PROJ'].a,delta=v.map((x,i)=>x-ctl[i]);c[k]={CI14:ci(v),CI28:ci(v,28),vsRawProj:sum(delta),pairedCI14:ci(delta),corrRaw:corr(v,ctl),corrM28:k==='later'?null:corr(v,base)};}
 const bridge=run({midnight:true});const sha=hash(csv);check(sha==='82977732e6da32f4943d52aaf081d71842ed0038dbe538bebfe56e9109932f47','XVI tape version');
 const [header,...rows]=csv.trimEnd().split('\n').map(x=>x.split(','));check(rows.length===514&&rows.every((x,i)=>x[0]===new Date(s0+i*D).toISOString().slice(0,10)),'calendar');
 const v=bridge.a,portfolio={clock:'UTC 00, M28 begins day1 noon and flattens final midnight (12h early); holds unchanged otherwise. Fixed-dollar PnL overlays, no wallet, collateral or cross-account netting.',sha,m28:risk(v),rows:{}};
 for(const k of ['EQ1','EQ2','ALWAYS','PERP_RES_MOM','PERP_LOWIDIO']){
  const y=rows.map(r=>+r[header.indexOf(k)]);check(y.every(Number.isFinite),'bad tape');
  const aux=q=>y.map((x,i)=>q(x,v[i])),add=aux((x,z)=>x+z),sub=aux((x,z)=>.75*x+.25*z),delta=aux((x,z)=>z-x),tail=y.map((x,i)=>[x,v[i]]).sort((a,b)=>a[0]-b[0]).slice(0,26);
  portfolio.rows[k]={base:risk(y),corr:corr(y,v),add:risk(add),sub25:risk(sub),m28OnWorst26:sum(tail.map(x=>x[1])),m28MinusBaseCI14:ci(delta)};
 }
 const summary=Object.fromEntries(Object.entries(cases).map(([k,t])=>[k,t.m]));
 const matrix=[['noon_start_UTC','M28_USDT','W35_USDT','W35_RAW_PROJ_USDT','W30_USDT','midnight_start_UTC','M28_BRIDGE_USDT'].join(','),...base.map((x,i)=>[new Date(s0+i*D).toISOString(),x,cases.wide35.a[i],cases.wide35_RAW_PROJ.a[i],cases.wide30.a[i],new Date(s0+i*D-D/2).toISOString(),bridge.a[i]].join(','))].join('\n')+'\n';
 const out={status:'development only; no prospective observations, authorization or merge',originalParity:eq,maxDailyReplayDifference:err,wideInput:W.hashes,lateInput:L.hashes,wideMembership:cases.wide35.dates,stats:summary,phaseNet10:sensitivity,bootstrap:c,portfolio,derivedMatrixSHA256:hash(matrix)};
 if(includeDaily)out.matrix=matrix;
 return out;
}

const prior=JSON.parse(readFileSync(new URL('../v0.27-global-frontier/T2_RESIDUAL_RECEIPT.json',import.meta.url),'utf8'));
const tape=readFileSync(process.argv[2],'utf8');
const out=research(await acquire(),tape,prior,process.argv.includes('--matrix'));
console.log(JSON.stringify(out));
