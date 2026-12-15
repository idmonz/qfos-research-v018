// QFOS v3.6 / T2-RBV1. Research only; no credentials, orders or account calls.
// Public Binance USD-M REST endpoints. Offline inputs: {K:{SYMBOL:rows},F:{SYMBOL:events}}.
// Standalone example (Node >=18, save as .mjs):
//   const d=await fetchT2(); console.log(JSON.stringify(t2(d),null,2));
// t2(data,true) also returns a daily net matrix; it is not an independent prospective sample.
const T2S = ['BTC','ETH','BNB','SOL','XRP','ADA'].map(s=>s+'USDT');
const T2Start = Date.parse('2025-02-01T12:00Z'), T2End = Date.parse('2026-06-30T12:00Z');
async function fetchT2(get=async(path,args)=>{
  const r=await fetch('https://fapi.binance.com/fapi/v1/'+path+'?'+new URLSearchParams(args));
  if(!r.ok) throw Error(path+' '+r.status); return r.json();
}){
  const K={},F={};
  for(const symbol of T2S){
    K[symbol]=await get('klines',{symbol,interval:'12h',startTime:1730419200000,endTime:1782863999999,limit:1214});
    if(symbol===T2S[0]) continue;
    F[symbol]=[];
    for(let startTime=T2Start;startTime<T2End;){
      const part=await get('fundingRate',{symbol,startTime,endTime:T2End,limit:1000});
      F[symbol].push(...part);
      if(part.length<1000) break;
      const next=part.at(-1).fundingTime+1;
      if(next<=startTime) throw Error('funding cursor'); startTime=next;
    }
  }
  return {K,F};
}
// SHA-256 for ASCII JSON receipts; input sizes in this study < 2^29 bytes.
function shaAscii(s){
  const h=[],k=[],w=new Int32Array(64),frac=x=>Math.floor((x%1)*4294967296)|0;
  for(let n=2;k.length<64;n++){
    let prime=true;for(let j=2;j*j<=n;j++) if(n%j===0){prime=false;break}
    if(prime){if(h.length<8)h.push(frac(Math.sqrt(n))); k.push(frac(Math.cbrt(n)))}
  }
  if(s.length>=2**29||/[^\x00-\x7f]/.test(s))throw Error('ASCII receipt only');
  const buf=new Uint8Array(64*Math.ceil((s.length+9)/64));
  for(let i=0;i<s.length;i++)buf[i]=s.charCodeAt(i);
  buf[s.length]=128;const v=new DataView(buf.buffer);v.setUint32(buf.length-4,s.length*8);
  const r=(x,n)=>(x>>>n)|(x<<(32-n));
  for(let t=0;t<buf.length;t+=64){
    for(let i=0;i<16;i++)w[i]=v.getInt32(t+4*i);
    for(let i=16;i<64;i++){
      const a=w[i-15],b=w[i-2];
      w[i]=w[i-16]+(r(a,7)^r(a,18)^(a>>>3))+w[i-7]+(r(b,17)^r(b,19)^(b>>>10));
    }
    let [a,b,c,d,e,f,g,z]=h;
    for(let i=0;i<64;i++){
      const u=z+(r(e,6)^r(e,11)^r(e,25))+((e&f)^(~e&g))+k[i]+w[i];
      const q=(r(a,2)^r(a,13)^r(a,22))+((a&b)^(a&c)^(b&c));
      z=g;g=f;f=e;e=(d+u)|0;d=c;c=b;b=a;a=(u+q)|0;
    }
    [a,b,c,d,e,f,g,z].forEach((x,i)=>h[i]=(h[i]+x)|0);
  }
  return h.map(x=>(x>>>0).toString(16).padStart(8,'0')).join('');
}

function t2({K,F},matrix=false){
  const assert=(ok,name)=>{if(!ok) throw Error(name)};
  const H=43200000,D=2*H,base=1730419200000+H,first=(T2Start-base)/D,end=(T2End-base)/D;
  const N=end-first, A=T2S.slice(1), sum=x=>x.reduce((s,v)=>s+v,0), mean=x=>sum(x)/x.length;
  const abs=x=>sum(x.map(Math.abs)), dot=(x,y)=>sum(x.map((a,i)=>a*y[i])), ctr=x=>x.map(v=>v-mean(x));
  const ss=x=>dot(x,x), corr=(a,b)=>dot(ctr(a),ctr(b))/Math.sqrt(ss(ctr(a))*ss(ctr(b)));
  const seq=n=>Array.from({length:n},(_,i)=>i), z=()=>A.map(()=>0);
  const check=(x,n)=>assert(x.every(Number.isFinite),n);
  const receipt={}; assert(N===514 && first===92,'calendar');
  for(const symbol of T2S){
    const k=K[symbol], f=F[symbol];
    assert(k.length===1214&&k.every((r,i)=>r.length===12&&r[0]===base-H+i*H&&r[6]===r[0]+H-1&&+r[1]>0&&+r[5]>0),'bar continuity '+symbol);
    receipt[symbol]={klineSHA256:shaAscii(JSON.stringify(k)),bars:k.length};
    if(symbol===T2S[0])continue;
    assert(f.length===3*N&&f.every((r,i)=>r.symbol===symbol&&Math.abs(r.fundingTime-(T2Start+14400000+i*28800000))<60000&&+r.markPrice>0&&r.fundingRate!==''&&r.fundingRate!=null&&Number.isFinite(+r.fundingRate)),'funding continuity '+symbol);
    Object.assign(receipt[symbol],{fundingSHA256:shaAscii(JSON.stringify(f.map(r=>[r.fundingTime,r.fundingRate,r.markPrice]))),events:f.length});
  }
  // 12 UTC open t. Log returns only for signals; P&L uses actual linear contract quantities.
  const price=(s,t,early=0)=>+K[s][t*2+1-early][1], logR=(s,a,b)=>Math.log(price(s,b)/price(s,a));
  const fund=A.map(s=>seq(N).map(i=>sum(F[s].slice(3*i,3*i+3).map(r=>+r.markPrice*+r.fundingRate))));
  const btc=T2S[0], market=seq(N).map(j=>price(btc,first+j+1)/price(btc,first+j)-1);
  function signal(t,method){
    const span=method==='M28'?28:7, hi=t-1, lo=hi-span;
    const returns=s=>seq(60).map(i=>logR(s,lo-60+i,lo-59+i));
    const x=returns(btc), xc=ctr(x), shock=logR(btc,lo,hi);
    const beta=[];
    let u=A.map(s=>{
      const y=returns(s), b=dot(xc,ctr(y))/ss(xc), a=mean(y)-b*mean(x);
      beta.push(b);
      const sd=Math.sqrt(ss(y.map((v,i)=>v-a-b*x[i]))/58), raw=logR(s,lo,hi);
      if(method==='PLAIN'||method==='MATCH')return -raw;
      return (method==='M28'?1:-1)*(raw-span*a-b*shock)/sd;
    });
    u=ctr(u);
    if(method!=='PLAIN'){
      const b=ctr(beta), g=dot(u,b)/ss(b);
      u=u.map((x,i)=>x-g*b[i]);
    }
    const target=u.map(v=>1000*v/abs(u));
    check(target,'target');assert(Math.abs(sum(target))<1e-7&&Math.abs(abs(target)-1000)<1e-7,'dollar');
    if(method!=='PLAIN')assert(Math.abs(dot(target,beta))<1e-7,'beta');
    return {target,beta};
  }
  // Auxiliary stress only. Current exchangeInfo snapshot, NOT a point-in-time rule feed.
  // Quantities sized at 00 UTC before the 12 UTC open, rounded toward zero, tiny changes skipped.
  const step=[.001,.01,.01,.1,1],minNotional=[20,5,5,5,5];
  function run(method,phase=0,stress=false){
    let q=z(),beta=z(),trades=0,skipped=0,checks=0,peak=10000,nav=10000,dd=0;
    let cf=0,peakGross=0,netPeak=0,betaPeak=0,netAtReset=0,betaAtReset=0;
    const daily=[],groups=[], turn=[], gross=[], flow=[], byName=z(), fundingByName=z(), tradingByName=z(), targets=[];
    const half={};let latest=0;
    for(let j=0;j<N;j++){
      const t=first+j,p=A.map(s=>price(s,t)),next=A.map(s=>price(s,t+1));
      let vol=z();
      if(j%7===phase){
        const a=signal(t,method); beta=a.beta; targets.push(a.target); latest=groups.length;groups.push(0);
        const qty=a.target.map((d,i)=>{
          const ref=price(A[i],t,stress?1:0);
          const v=stress?Math.trunc(d/ref/step[i])*step[i]:d/ref;
          if(stress&&Math.abs(v-q[i])>1e-10&&Math.abs(v-q[i])*ref<minNotional[i]){skipped++;return q[i]}
          return v;
        });
        vol=qty.map((v,i)=>Math.abs(v-q[i])*p[i]);
        cf-=dot(qty.map((v,i)=>v-q[i]),p);
        q=qty;
        const reset=q.map((v,i)=>v*p[i]);
        netAtReset=Math.max(netAtReset,Math.abs(sum(reset)));
        betaAtReset=Math.max(betaAtReset,Math.abs(dot(reset,beta)));
        trades+=vol.filter(v=>v>1e-8).length;
        checks++;
      }
      const notional=q.map((v,i)=>v*p[i]);
      peakGross=Math.max(peakGross,abs(notional),abs(q.map((v,i)=>v*next[i])));
      netPeak=Math.max(netPeak,Math.abs(sum(notional)));
      betaPeak=Math.max(betaPeak,Math.abs(dot(notional,beta)));
      if(j===N-1){
        vol=vol.map((v,i)=>v+Math.abs(q[i])*next[i]);cf+=dot(q,next);
        trades+=q.filter(v=>Math.abs(v)>1e-10).length;
      }
      const gains=q.map((v,i)=>v*(next[i]-p[i])), carry=q.map((v,i)=>-v*fund[i][j]);
      A.forEach((s,i)=>{byName[i]+=gains[i];fundingByName[i]+=carry[i];tradingByName[i]+=vol[i]});
      const pnl=sum(gains)+sum(carry)-.001*sum(vol);
      daily.push(pnl);turn.push(sum(vol));gross.push(sum(gains));flow.push(sum(carry));
      if(groups.length)groups[latest]+=pnl;
      const date=new Date(base+t*D), key=date.getUTCFullYear()+'H'+(date.getUTCMonth()<6?1:2);
      half[key]=(half[key]||0)+pnl;
      nav+=pnl;peak=Math.max(peak,nav);dd=Math.min(dd,nav/peak-1);
    }
    check(daily,'daily');assert(Math.abs(cf-sum(gross))<1e-7,'cash flow reconciliation');
    assert(Math.abs(sum(groups)-sum(daily))<1e-7,'holding reconciliation');
    const metrics={rebalances:checks,changedLegsInclExit:trades,skipped,pricePnL:sum(gross),funding:sum(flow),turnover:sum(turn),fee5:sum(turn)*.0005,slippage5:sum(turn)*.0005,
      net5:sum(gross)+sum(flow)-.0005*sum(turn),net10:sum(daily),net30:sum(gross)+sum(flow)-.003*sum(turn),
      breakEvenBp:(sum(gross)+sum(flow))*1e4/sum(turn),maxDrawdownPct:100*dd,
      dailyES5USDT:mean([...daily].sort((a,b)=>a-b).slice(0,Math.ceil(N*.05))),
      sdDailyUSDT:Math.sqrt(ss(ctr(daily))/(N-1)),betaToBTC:dot(ctr(daily),ctr(market))/ss(ctr(market))/10000,
      corrBTC:corr(daily,market),winHolds:groups.filter(v=>v>0).length,half,
      bestHold:Math.max(...groups),withoutBest:sum(daily)-Math.max(...groups),
      peakGross,peakAbsDollarAtReset:netAtReset,peakAbsBetaAtReset:betaAtReset,peakAbsDollarAcrossDays:netPeak,peakAbsBetaDollarAcrossDays:betaPeak,
      pnlByName:Object.fromEntries(A.map((s,i)=>[s,byName[i]+fundingByName[i]-.001*tradingByName[i]]))};
    return {metrics,daily,targets};
  }

  // Paired, circular 14-day blocks. Same seeded draws across each contrast.
  function ci(x){
    let seed=1614;
    const totals=seq(9999).map(()=>{
      let s=0;
      for(let i=0;i<N;i+=14){
        seed=(1664525*seed+1013904223)>>>0;
        const start=Math.floor(seed*N/4294967296);
        for(let j=0;j<14&&i+j<N;j++)s+=x[(start+j)%N];
      }
      return s;
    }).sort((a,b)=>a-b);
    return [totals[249],totals[9749]];
  }
  const names=['RBV1','PLAIN','MATCH','M28'],variants=names.map(n=>run(n));
  const baseCase=variants[0],stats={},contrast={};
  for(const [i,{metrics,daily,targets}] of variants.entries()){
    stats[names[i]]={...metrics,net10CI95vsCash:ci(daily)};
    if(i===0)continue;
    const diff=baseCase.daily.map((v,j)=>v-daily[j]);
    contrast[names[i]]={
      netDifference:sum(diff),pairedInterval95:ci(diff),dailyNetCorr:corr(baseCase.daily,daily),
      meanTargetCosine:mean(targets.map((a,j)=>dot(a,baseCase.targets[j])/Math.sqrt(ss(a)*ss(baseCase.targets[j]))))
    };
  }
  contrast.cash={netDifference:sum(baseCase.daily),pairedInterval95:ci(baseCase.daily)};
  const phaseNet10=Object.fromEntries(names.map(name=>[name,seq(7).map(p=>run(name,p).metrics.net10)]));
  const sizingStress=Object.fromEntries(names.map(n=>[n,run(n,0,true).metrics]));
  const out={experiment:'T2-RBV1',status:'CONSUMED_HISTORY_RESEARCH_ONLY',N,receipt,stats,contrast,phaseNet10,sizingStress};
  if(matrix) out.daily=seq(N).map(j=>[new Date(T2Start+j*D).toISOString(),...variants.map(v=>v.daily[j])]);
  return out;
}

export { fetchT2, t2 };
