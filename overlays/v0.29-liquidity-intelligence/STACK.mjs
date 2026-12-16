// Q38-NY-STACK. Rebuild: node STACK.mjs /path/to/pinned/overlays/v0.26 [/path/to/ALPHA_RETURN_MATRIX.csv] [--daily|--ledger]
// Public market data GET only. Default stdout is STACK.json. --daily and --ledger emit CSV (USD PnL and signed target ledger).
// Export 4 pinned files using git show 86ae8a4f767cac7aa71f4cded91bfec325f98978:overlays/v0.26/<file> without changing branches.
// Requires Node 20+ full ICU, LF input. No token, API keys, account or orders. No historical clock extension.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
const sha=s=>createHash('sha256').update(s).digest('hex');
const pins={
  "Q26_STANDALONE.csv": "263e6c5fd73352f4883e31a34022c3c4acd5c622f574c16854fa704fe038b34d",
  "Q26_CONTRIBUTIONS.csv": "a10bf345e4f7823f0ffcab7e5119936c62dbd9c82dae1b9b2b86d2eb65b43da6",
  "Q25_STANDALONE.csv": "f6d26791f8298c7de7aee3e9129446dee339511eb3a8a3a122e21f50dfaab76a",
  "RESULTS.csv": "9b95aa0285f3b8449054da69b5edb94fdd7c1bcc65c6b16d0524d333232662a4",
  "ALPHA_RETURN_MATRIX.csv": "6c7e7d29454a3a1e8a77bb4dc11db64ac6f99b11628a5f2b905f479b0cc955af"
};
const tapes={
  "BTCUSDT": [
    "9f367c8350c2aedb4a17d4a86a5e101ddf46ef00a659fac4d129afec61a1bc34",
    "ea62c6d77b5ae83d5f371ec76591da92215be5cc81604745c7daa0baf3d73d3e"
  ],
  "ETHUSDT": [
    "925d8209717ac3c61e62ff12211444f93e8890b6de46848462552f0ae44e4259",
    "e02928a6282d8451f005f211b05fb86b1b93c44508f8c6e439aad6e88de729c3"
  ]
};
const book={
  "sizes": [
    1000,
    10000,
    50000,
    100000,
    250000,
    500000,
    1000000
  ],
  "curves": {
    "BTCUSDT": {
      "buy": [
        0.011365,
        0.011365,
        0.011375,
        0.08201,
        0.40685,
        0.823005,
        1.46144
      ],
      "sell": [
        0.01136,
        0.01136,
        0.011365,
        0.02183,
        0.519145,
        1.077805,
        1.885505
      ]
    },
    "ETHUSDT": {
      "buy": [
        0.03611,
        0.03612,
        0.131805,
        0.516815,
        1.09634,
        1.558545,
        2.2398
      ],
      "sell": [
        0.03611,
        0.03611,
        0.03611,
        0.03611,
        0.285315,
        0.74806,
        1.59397
      ]
    }
  }
};
const brief={
  "study": "Q38-NY-STACK P0 | FS03 x FS10; historical screen only; neither confirmation nor operational authorization",
  "decision": "WATCH U/V; do not add C/L or promote S/G/R. No new positive independent source established. Null prospective T0.",
  "seed": "2026-12-16T07:07:32.461Z plan recorded before this desk retrieved klines. Existing related results were known. Not external preregistration. 8 paths + 3 ex post scale controls; overlaps separate session research. No global trial-count claim.",
  "refs": [
    "Q26 isolated commit 86ae8a4f767cac7aa71f4cded91bfec325f98978 overlays/v0.26 (not merged by this study)",
    "M28 commit d16e822c1e2af5dd4031bf685e08ff2d1eea1b78 blob 89cd17a1ebe21237ea3281053a6152ba9b86e170 overlays/v0.28-economic-discovery/ALPHA_RETURN_MATRIX.csv; use only midnight bridge",
    "Binance USD-M fapi/v1/klines and fundingRate 2024-11-01 through 2026-12-14 inclusive; per symbol 18576 hourly, 2322 funding records. SHA256 JSON arrays K and F=[time,rate,mark].",
    "Static depth medians from I38: eight samples 2026-12-16T07:06:11.698Z through 07:11:28.005Z, not historical fills."
  ],
  "hypotheses": [
    "U NY weekdays including holidays, 09 bar sign, 11 open to 13 open. V if quote volume above prior 20 same-slot weekdays median. Each 500 USDT per symbol; unfilled budget idle.",
    "C same nonzero sign: buy smaller and sell larger signed hourly return equally. L same only if both below medians. S=.5V+.5C, G=.5V+.5L, S0=.5U+.5C; net BTC and ETH separately.",
    "R scales S by min(1,6%/trailing 20 weekday S volatility annualized at 252; 5bp). Controls multiply S by mean weekday scaler, equal average entry gross, matched realized volatility ex post. No risk control is an extra alpha. throttle=[lowest multiplier,weekdays below 1]."
  ],
  "methods": [
    "Standalone = daily USDT/1000 fixed, 365 annualized; decline in cumulative P&L / initial notional. Two-hour round trips counted by instrument after netting, not independent events. USD linear fees 5bp per side, funding mark x signed qty x rate debited at strictly interior rounded 8h slots. No winter entry funding; sensitivities re-run histories. Entry sizes continuous at model open, pre-size check at 09 close. No claims about lots, fills or queue.",
    "Bridge = 10k prior-NAV return path from daily P&L, no compounding assumption on positions. Q26 fixed holdings scaled by .75 unless full. Full+ adds gross. Verify separate contribution series and published stats. No EQ rebalancing at 11/13 NY, no incremental core crossing. Only session sleeves share clocks. No reconstructed account quantities or wallet.",
    "Cash proxy: Q25 2k DGS3MO after lag/haircut including entry, truncate to 514 d and debit 2 USDT exit; 1k control half. No investment access assumed. Gross proxy = sum of noncoincident core proxy peak and session peak of sum of leg highs. Free proxy = published idle minimum less session peak and sleeve additive drawdown. Not margin, free collateral or liquidation evidence.",
    "Static book stress charges 5bp separately as fee plus snapshot mid-to-VWAP BP per side at next bucket; no extra half-spread. Capacity rows use 1k-normalized PnL at each budget. No path claims re volatility impact/latency.",
    "Portfolio effects include overlay mean on worst 5% of fixed USD daily PnLs. Performance ES uses worst ceil(5%n) daily returns. Pairs use Pearson, full-sample residual on BTC UTC open/last, downside conditional first leg, rolling 60d, joint tail counts and Jaccard of additive underwater days. Shannon/participation ranks of correlation, not independent bets.",
    "Returns paired by UTC date; 1999 circular moving-block bootstrap sums, 2.5/97.5% percentile, 14/28 days. Descriptive only; controls/scales held fixed. Late period is historical, not a prospective holdout; no forward fill of EQ."
  ],
  "references": [
    "https://eprints.lancs.ac.uk/id/eprint/172093/1/Babiak_Trading_Volume.pdf Low activity in a broad cross-section is not a liquid-major hourly signal.",
    "https://doi.org/10.1016/j.irfa.2021.101908 Liquidity dependence; abstract only.",
    "https://doi.org/10.1016/j.najef.2022.101733 Intraday crypto reversal vs continuation, not this clock."
  ]
};
const pull=async(get)=>{
 const H=3600000,D=H*24,A=Date.UTC(2024,10,1),B=Date.UTC(2026,11,15);
 const out={};
 for(const symbol of ["BTCUSDT","ETHUSDT"]){
  const p=out[symbol]={K:[],F:[]};
  for(const [name,key,step,limit,add] of [["klines","K",H*1000,1000,{interval:"1h"}],["fundingRate","F",D*250,1000,{}]]){
   const ranges=[];for(let t=A;t<B;t+=step)ranges.push({...add,symbol,startTime:t,endTime:Math.min(B,t+step)-1,limit});
   for(let i=0;i<ranges.length;i+=3){
    const page=await Promise.all(ranges.slice(i,i+3).map(args=>get(name,args)));
    for(const z of page){if(!Array.isArray(z)||z.length===0)throw Error("empty market page");p[key].push(...z);}
   }
  }
 }
 return out;
};

const check=(ok,s)=>{if(!ok)throw Error(s)},sum=x=>x.reduce((a,b)=>a+b,0),mean=x=>sum(x)/x.length;
const sd=x=>{const m=mean(x);return Math.sqrt(sum(x.map(v=>(v-m)**2))/(x.length-1))};

function build(D,delay=0,prev=false){
 const symbols=['BTCUSDT','ETHUSDT'],H=3600000,first=Date.UTC(2024,10,1);
 const tz=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',hour:'numeric',hourCycle:'h23'});
 const prevVol=[[],[]],hist=[],out=[];
 for(const sym of symbols){
  const {K,F}=D[sym];
  check(K.length===18576&&K.every(([t,o,h,l,c,v,e,a],i)=>t===first+i*H&&e===t+H-1&&+l>0&&+h>=Math.max(+o,+c)&&+l<=Math.min(+o,+c)&&+v>0&&+a>0),'klines');
  check(F.length===2322&&F.every((x,i)=>Math.abs(+x.fundingTime-first-i*8*H)<=5000&&x.symbol===sym&&Number.isFinite(+x.fundingRate)&&+x.markPrice>0),'funding');
 }
 for(let i=0;i<774;i++){
  const t=first+i*H*24, date=new Date(t).toISOString().slice(0,10);
  const weekday=![0,6].includes(new Date(t).getUTCDay());
  const j= +tz.format(t+13*H)===9?13:14;
  check(+tz.format(t+j*H)===9,'NY clock');
  const e=j+2+delay,x=j+4;
  const B=symbols.map((sym,k)=>{
   const {K,F}=D[sym],base=i*24,bar=K[base+j],entry=+K[base+e][1],exit=+K[base+x][1],f=F[i*3+2];
   const s=prevVol[k].slice(-20).sort((a,b)=>a-b),med=(s[9]+s[10])/2;
   if(weekday)prevVol[k].push(+bar[7]);
   const fd=(e<16&&x>16)?+f.markPrice*(+f.fundingRate):0;
   const high=Math.max(exit,...K.slice(base+e,base+x).map(r=>+r[2]));
   return {entry,exit,ref:prev?+bar[4]:entry,high,fd,
    sign:weekday?Math.sign(+bar[4]-bar[1]):0,r:+bar[4]/bar[1]-1,ratio:+bar[7]/med,
    day: +K[base+23][4]/K[base][1]-1};
  });
  if(!Number.isFinite(B[0].ratio))continue;
  const U=B.map(b=>.5*b.sign),V=U.map((a,k)=>B[k].ratio>1?a:0);
  const a=U[0]*U[1]>0?.5*Math.sign(B[1].r-B[0].r):0;
  const C=[a,-a],L=B.every(b=>b.ratio<1)?C:[0,0];
  function order(...parts){
   let price=0,funding=0,turn=0,raw=0,gross=0,bound=0,cf=0;
   const q=[],leg=[];
   for(const [k,b] of B.entries()){
    const units=parts.map(([w,s])=>w*1000*s[k]/b.ref),u=sum(units);
    const flow=u*(b.exit-b.entry),cash=-u*b.fd,vol=Math.abs(u)*(b.entry+b.exit);
    price+=flow;funding+=cash;turn+=vol;gross+=Math.abs(u)*b.entry;bound+=Math.abs(u)*b.high;
    raw+=sum(units.map(Math.abs))*(b.entry+b.exit);
    cf+=-u*b.entry-.0005*Math.abs(u*b.entry)+cash+u*b.exit-.0005*Math.abs(u*b.exit);
    q.push(u);leg.push(flow+cash-.0005*vol);
   }
   const net=price+funding-.0005*turn;
   check(turn<=raw+1e-8&&Math.abs(net-cf)<1e-8,'ledger');
   return {price,funding,turn,raw,gross,bound,net,q,leg};
  }
  const S=order([.5,V],[.5,C]);
  const scale=hist.length>=20?Math.min(1,60/(sd(hist.slice(-20))*Math.sqrt(252))):1;
  if(weekday)hist.push(S.net);
  if(date<'2025-02-01')continue;
  check(hist.length>=20,'warmup');
  out.push({date,weekday,e,x,B,scale,
   U:order([1,U]),V:order([1,V]),C:order([1,C]),L:order([1,L]),S,
   G:order([.5,V],[.5,L]),S0:order([.5,U],[.5,C]),R:order([.5*scale,V],[.5*scale,C])});
 }
 return out;
}

function recover(X,days){
 const csv=k=>X[k+'.csv'].trim().split('\n').slice(1).map(r=>r.split(','));
 const p=csv('Q26_STANDALONE'),q=csv('Q26_CONTRIBUTIONS'),c=csv('Q25_STANDALONE'),m=csv('ALPHA_RETURN_MATRIX');
 check(p.length===514&&q.length===514&&m.length===514&&c.length===545,'length');
 const paths={},src=Object.fromEntries(csv('RESULTS').map(r=>[r[0],r.slice(1).map(Number)]));
 const pnl=(rows,j)=>{let nav=1e4;return rows.slice(0,514).map(r=>{const gain=nav*(+r.at(j));nav+=gain;return gain})};
 for(const [j,name] of ['EQ1','EQ2','ALWAYS'].entries()){
  const a=paths[name]=pnl(p,j+1);
  check(Math.abs(sum(a)-src[name][2])<1e-7,name+' total');
  if(j<2){
   let nav=1e4;
   for(const [i,row] of q.entries()){
    const b=nav*(+row[2*j+1]),u=nav*(+row[2*j+2]);
    check(Math.abs(b-.75*a[i])<1e-7,'attribution');
    nav+=b+u;
   }
   check(Math.abs(sum(a)*.75-src[name+'_IDLE'][2])<1e-7,'idle');
  }
 }
 check(p.every((r,i)=>[r[0],q[i][0],c[i][0],m[i][5].slice(0,10)].every(s=>s===days[i].date)&&m[i][5].endsWith('T00:00:00.000Z')),'dates');
 paths.M28=m.map(r=>+r[6]);
 paths.CASH=pnl(c,-1); paths.CASH[513]-=2; // 10bp close on 2k at the shortened horizon
 return {paths,src};
}

const variance=x=>sd(x)**2,cov=(x,y)=>{const mx=mean(x),my=mean(y);return sum(x.map((v,i)=>(v-mx)*(y[i]-my)))/(x.length-1)};
const corr=(x,y)=>cov(x,y)/(sd(x)*sd(y)),times=(x,a)=>x.map(v=>v*a),add=(x,y,a=1)=>x.map((v,i)=>v+a*y[i]);
const tail=x=>x.map((v,i)=>i).sort((a,b)=>x[a]-x[b]).slice(0,Math.ceil(.05*x.length));
const losses=x=>-mean(tail(x).map(i=>x[i]));
const dd=x=>{let n=0,h=0;return x.map(v=>{n+=v;h=Math.max(n,h);return h-n})};
const pf=x=>sum(x.filter(v=>v>0))/-sum(x.filter(v=>v<0));
function perf(p,account=false){
 let nav=1e4,h=nav,mdd=0;
 const r=p.map(v=>{const ret=v/(account?nav:1e3);nav+=v;h=Math.max(h,nav);mdd=Math.max(mdd,1-nav/h);return ret});
 const ann=365*mean(r),vol=sd(r)*Math.sqrt(365),sortino=ann/Math.sqrt(365*mean(r.map(v=>Math.min(0,v)**2)));
 return [sum(p),ann*100,vol*100,ann/vol,sortino,account?100*mdd:Math.max(...dd(p))/10,losses(r)*100,pf(p)];
}
function paired(a,b,block=14){
 const x=add(a,b,-1),n=x.length;
 let state=38019;
 const draws=Array.from({length:1999},()=>{
  let v=0;
  for(let i=0;i<n;i+=block){
   state=(Math.imul(1664525,state)+1013904223)>>>0;
   const start=Math.floor(n*state/2**32);
   for(let j=0;j<block&&i+j<n;j++)v+=x[(start+j)%n];
  }
  return v;
 }).sort((a,b)=>a-b);
 return [sum(x),draws[49],draws[1949]];
}
const keys=['U','V','C','L','S0','S','G','R'];
function vectors(days){
 const v=Object.fromEntries(keys.map(k=>[k,days.map(d=>d[k].net)]));
 const scales=[mean(days.filter(d=>d.weekday).map(d=>d.scale)),sum(days.map(d=>d.R.gross))/sum(days.map(d=>d.S.gross)),sd(v.R)/sd(v.S)];
 [v.MeanScale,v.MeanGross,v.ExPostRisk]=scales.map(a=>times(v.S,a));
 return {v,scales};
}

function breadth(paths,v,days){
 const z={EQ1:paths.EQ1,EQ2:paths.EQ2,M28:paths.M28,ALWAYS:paths.ALWAYS,U:v.U,V:v.V,C:v.C};
 const f=days.map(d=>d.B[0].day);
 const a=Object.keys(z),y=a.map(k=>z[k]);
 const resid=x=>add(x,f,-cov(x,f)/variance(f));
 const commonRho=x=>x.map(i=>x.map(j=>corr(i,j)));
 function rank(x){
  const A=commonRho(x),n=x.length;
  for(let t=0;t<400;t++){
   let h=0,p,q;
   for(let i=0;i<n;i++)for(let j=i+1;j<n;j++)if(Math.abs(A[i][j])>h){h=Math.abs(A[i][j]);p=i;q=j}
   if(h<1e-12)break;
   const u=A[p][p],w=A[q][q],v=A[p][q];
   const theta=.5*Math.atan2(2*v,w-u),c=Math.cos(theta),s=Math.sin(theta);
   for(let i=0;i<n;i++)if(i!==p&&i!==q){
    const b=A[i][p],d=A[i][q]; A[i][p]=A[p][i]=b*c-d*s;A[i][q]=A[q][i]=b*s+d*c;
   }
   A[p][p]=u*c*c-2*v*s*c+w*s*s; A[q][q]=u*s*s+2*v*s*c+w*c*c; A[p][q]=A[q][p]=0;
  }
  const e=A.map((r,i)=>r[i]/n).sort((a,b)=>b-a);
  check(Math.abs(sum(e)-1)<1e-8&&Math.min(...e)>-1e-8,'eigen');
  return [Math.exp(-sum(e.filter(v=>v>0).map(v=>v*Math.log(v)))),1/sum(e.map(v=>v*v)),e[0]];
 }
 const overlap=[];
 for(let i=0;i<y.length;i++)for(let j=i+1;j<y.length;j++){
  const u=y[i],w=y[j],keep=(x,where)=>x.filter((_,k)=>where[k]<0),du=dd(u),dw=dd(w);
  const roll=u.slice(59).map((_,k)=>corr(u.slice(k,k+60),w.slice(k,k+60))).filter(Number.isFinite);
  const tw=new Set(tail(w)),joint=tail(u).filter(k=>tw.has(k)).length;
  overlap.push([a[i],a[j],corr(u,w),corr(resid(u),resid(w)),corr(keep(u,u),keep(w,u)),joint,tail(u).length,
   du.filter((v,k)=>v>0&&dw[k]>0).length/du.filter((v,k)=>v>0||dw[k]>0).length,
   Math.min(...roll),Math.max(...roll),roll.at(-1)]);
 }
 return {pairHeader:'A B rho residualBTC rhoGivenALoss jointBottom5 tailN underwaterJaccard min60 max60 last60',
  overlap,rankHeader:'ShannonEffectiveRank participationRatio topPCfraction',
  ranks:{EQpair:rank(y.slice(0,2)),all:rank(y),allResidualBTC:rank(y.map(resid)),noEq2orU:rank([y[0],y[2],y[3],y[5],y[6]])},
  dollarsPerUnitBTCreturn:Object.fromEntries(y.map((x,i)=>[a[i],cov(x,f)/variance(f)]))};
}

function sleeves(days,delay,pre,book){
 const {v,scales}=vectors(days),stats={},economics={},checks={},trades={},capacity={},breaks={},state={};
 const w=days.filter(d=>d.weekday),zero=days.map(()=>0);
 const perfHeader='net_USDT arithAnnPP volPct SR Sortino drawdownPctStart ES05pct dailyPF';
 for(const [k,p] of Object.entries(v))stats[k]=perf(p);
 for(const k of keys){
  const x=days.map(d=>d[k]),tot=s=>sum(x.map(r=>r[s]));
  const active=x.filter(r=>r.turn>0),orders=x.flatMap(r=>r.leg.filter((v,i)=>r.q[i]!==0));
  const wins=orders.filter(u=>u>0),los=orders.filter(u=>u<0);
  const t=tot('turn'),raw=tot('raw'),net=tot('net'),gross=tot('price')+tot('funding');
  const month={},regime=[0,0,0];
  const signed=days.map((d,i)=>{
   month[d.date.slice(0,7)]=(month[d.date.slice(0,7)]||0)+x[i].net;
   regime[d.B.filter(b=>b.ratio>1).length]+=x[i].net;
   return sum(d.B.map((b,j)=>b.entry*x[i].q[j]));
  });
  check(Math.abs(sum(orders)-net)<1e-8,'trade attribution');
  economics[k]=[active.length,tot('price'),tot('funding'),raw,t,.0005*t,.0005*(raw-t),100*(1-t/raw),1e4*gross/t,
   tot('gross')/days.length,mean(signed),Math.max(...x.map(r=>r.bound))];
  trades[k]=[orders.length,wins.length/orders.length,pf(orders),mean(orders),mean(wins),mean(los),...([0,1].map(i=>sum(x.map(r=>r.leg[i]))))];
  checks[k]=[net-.0005*t,net-.0015*t,sum(delay.map(d=>d[k].net)),sum(pre.map(d=>d[k].net)),net-Math.max(...v[k]),net-Math.max(...Object.values(month)),Math.min(...trades[k].slice(-2)),net-Math.max(...regime)];
  state[k]=[...regime,sum(v[k].slice(-90)),sum(v[k].slice(-60)),sum(v[k].slice(-30)),sum(v[k].slice(-90,-30))];
  if(!['U','V','S','R'].includes(k))continue;
  capacity[k]=[1,10,100,1000].map(mult=>{
   let extra=0;
   for(const [i,d] of days.entries())for(const [j,s] of ['BTCUSDT','ETHUSDT'].entries()){
    const q=x[i].q[j],b=d.B[j];
    for(const [u,p] of [[q,b.entry],[-q,b.exit]]){
     const a=Math.abs(u)*p,idx=book.sizes.findIndex(y=>y>=a*mult);
     check(idx>=0,'book coverage'); extra+=a*book.curves[s][u>0?'buy':'sell'][idx]/1e4;
    }
   }
   return [1e4*extra/t,net-extra];
  });
 }
 const vg=sum(days.map(d=>d.V.gross))/sum(days.map(d=>d.U.gross));
 const pairs={U: [v.U,zero],V:[v.V,zero],V_U:[v.V,v.U],V_exPostGrossU:[v.V,times(v.U,vg)],C:[v.C,zero],S_V:[v.S,v.V],G_S:[v.G,v.S],R_S:[v.R,v.S],R_MeanGross:[v.R,v.MeanGross],R_MeanScale:[v.R,v.MeanScale],R_ExPostRisk:[v.R,v.ExPostRisk]};
 for(const [k,[a,b]] of Object.entries(pairs))breaks[k]=[...paired(a,b),...paired(a,b,28).slice(1)];
 return {from:days[0].date,to:days.at(-1).date,n:days.length,weekdays:w.length,scales,VgrossToU:vg,
  throttle:[Math.min(...w.map(d=>d.scale)),w.filter(d=>d.scale<1).length],
  perfHeader,stats,econHeader:'activeDays price funding rawTurn netTurn fee savedOnce savedPct breakEvenBP meanEntryGross meanSignedEntry peakSumHigh',economics,
  tradeHeader:'nettedRoundTrips winRate PF expectancy avgWin avgLoss BTCnet ETHnet',trades,
  stressHeader:'net10bp net20bp delay1h preSize09close dropBestDay dropBestMonth dropBestLeg dropBestRVOLbin',checks,
  stateHeader:'bothLow oneHigh bothHigh last90 last60 last30 prev60',state,
  capacityHeader:'USD budgets 1k 10k 100k 1m each [extraBookBP,netPer1kAfterBook]',capacity,
  bootstrapHeader:'deltaUSDT lo14 hi14 lo28 hi28',breaks};
}

function portfolio(days,core,summary){
 const {paths,src}=core,{v}=vectors(days),report={};
 for(const k of ['EQ1','EQ2']){
  const base=paths[k],idle=times(base,.75),zero=times(base,0),stats={},attribution={},blocks={};
  for(const [tag,ext] of Object.entries({full:times(base,.25),idle:zero,cash1k:times(paths.CASH,.5),cash2k:paths.CASH,...v})){
   const p=add(idle,ext);
   stats[tag]=perf(p,true);
   if(!keys.includes(tag))continue;
   const x=summary.economics[tag],fees=.75*src[k][11]+x[5];
   attribution[tag]=[cov(p,ext)/variance(p),mean(tail(p).map(i=>ext[i])),mean(tail(base).map(i=>ext[i])),
    sum(p)-sum(base),sum(p)-fees,sum(p)-3*fees,src[k+'_IDLE'][18]+x.at(-1),
    src[k+'_IDLE'][16]-x.at(-1)-Math.max(...dd(ext))];
   if(['S','R','U','V'].includes(tag)){
    stats['full+'+tag]=perf(add(base,ext),true);
    blocks[tag]=[...paired(p,base),...paired(p,add(idle,paths.CASH))];
   }
  }
  for(const [name,q] of [['full',src[k]],['idle',src[k+'_IDLE']]]){
   const s=stats[name];
   check([0,1,2,3,5,6].every((i,j)=>Math.abs(s[i]-q[[2,3,5,6,7,8][j]])<1e-7),'base metrics');
  }
  report[k]={stats,attribution,blocks};
 }
 return {header:'Prior mocked NAV 10k. net_USDT arithAnnPP volPct SR Sortino MDDpct ES05pct dailyPF',
  riskHeader:'sleeveVarianceShare PnL_OnPortfolioWorst5 PnL_OnCoreWorst5 netMinusFull net10bp net20bp grossProxy freeProxyAfterOverlayDD',
  blocksHeader:'vsFull lo14 hi14 vsCash2k lo14 hi14',...report};
}

function run(D,inputs,book){
 const days=build(D),delay=build(D,1),pre=build(D,0,true),common=days.slice(0,514),core=recover(inputs,common);
 for(const d of days){
  for(const [k,a,b] of [['S','V','C'],['S0','U','C'],['G','V','L']]){
   const expected=.5*(d[a].net+d[b].net)+.0005*(d[k].raw-d[k].turn);
   check(Math.abs(expected-d[k].net)<1e-8,'double count: '+k);
  }
  check(Math.abs(d.R.net-d.scale*d.S.net)<1e-8,'risk scaling');
 }
 const main=sleeves(common,delay.slice(0,514),pre.slice(0,514),book);
 const late=sleeves(days.slice(514),delay.slice(514),pre.slice(514),book);
 const overlap=breadth(core.paths,vectors(common).v,common),bridge=portfolio(common,core,main);
 const matrix=['date,r20,mom,r20_turn,mom_turn',...common.map(d=>[d.date,...[d.V.net,d.U.net,d.V.turn,d.U.turn].map(x=>(x/1000).toFixed(12))].join(','))].join('\n')+'\n';
 check(sha(matrix)==='c3904f75d7926c7e6d23b3afc02aa0ebac014dd4d56aadd78653f22221846bde','session control');
 const csv=['date,EQ1,EQ2,M28_bridge,ALWAYS,'+keys.join(','),...days.map((d,i)=>[d.date,...['EQ1','EQ2','M28','ALWAYS'].map(k=>i<514?core.paths[k][i].toFixed(6):''),...keys.map(k=>d[k].net.toFixed(6))].join(','))].join('\n')+'\n';
 const ledger=['date,entryUTC,exitUTC,policy,qBTC,qETH,price,funding,raw_turn,net_turn,fee,net',...days.flatMap(d=>keys.map(k=>{const r=d[k];return [d.date,d.e,d.x,k,...r.q,r.price,r.funding,r.raw,r.turn,r.turn*.0005,r.net].join(',')}))].join('\n')+'\n';
 return {main,late,overlap,bridge,csv,ledger,sessionControl:sha(matrix),dailyHash:sha(csv)};
}

function verify(D,inputs){
 for(const [key,v] of Object.entries(pins))check(sha(inputs[key])===v,'file drift: '+key);
 for(const [key,[a,b]] of Object.entries(tapes)){
  const {K,F}=D[key];
  check(sha(JSON.stringify(K))===a&&sha(JSON.stringify(F.map(r=>[r.fundingTime,r.fundingRate,r.markPrice])))===b,'market drift: '+key);
 }
 const {csv,ledger,...z}=run(D,inputs,book);
 check(z.dailyHash==='c3db53b6f5118e49713f73c312dce81c07e7a3436514cfde5f4472038ee7eb24','matrix drift');
 const result=JSON.stringify({brief,pins,tapes,...z},(k,v)=>{
  if(typeof v!=='number')return v;
  check(Number.isFinite(v),'nonfinite');
  return +v.toFixed(6);
 },2).replace(/\[\n[\s\-\d.,"a-zA-Z_]+?\n\s*\]/g,s=>s.includes('"')?s:s.replace(/\s+/g,''))+'\n';
 return {csv,ledger,result};
}

const args=process.argv.slice(2).filter(x=>!x.startsWith('--'));
if(!args[0])throw Error('Supply the pinned Q26 directory');
const inputs={};
for(const k of Object.keys(pins)){
 const path=k==='ALPHA_RETURN_MATRIX.csv'?(args[1]||new URL('../v0.28-economic-discovery/'+k,import.meta.url)):join(args[0],k);
 inputs[k]=readFileSync(path,'utf8');
 check(sha(inputs[k])===pins[k],'wrong file: '+k);
}
const D=await pull(async(name,args)=>{
 const r=await fetch('https://fapi.binance.com/fapi/v1/'+name+'?'+new URLSearchParams(args));
 if(!r.ok)throw Error(name+' HTTP '+r.status);
 return r.json();
});
const z=verify(D,inputs);
process.stdout.write(process.argv.includes('--daily')?z.csv:process.argv.includes('--ledger')?z.ledger:z.result);
