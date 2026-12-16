// QFOS 3.8 | independent derived-data checks only. No orders; no vendor strategy code.
// Node >=18: node ORB_REPLAY.mjs [local-directory/wp01-opening-gap-breakouts]
// Public input files by Ludwig J. Marx. Verify Git blob IDs before any calculation.
// Entries and exits are historical simulation results, not live transactions.
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

const sourceRepo = 'LudwigJMarx/quant-research';
const revision = '5df778945e19b25d9dea14de3f748e5c3c5745be';
const folder = 'wp01-opening-gap-breakouts';
const manifest = [
  {"path":"results/qc_mnq/trades_v2.csv","sha":"edadf4befd2e07ef2df2f62bf7a0df5c5e05aaa0","bytes":29339},
  {"path":"results/qc_mnq/trades_v3.csv","sha":"64b95626d3d50675e78695a79356c0718eb990db","bytes":30092},
  {"path":"results/qc_mnq/trades_v4.csv","sha":"1e859b033dc48d4ed2054057f0a2034e3e76c65f","bytes":31842},
  {"path":"results/qc_mnq/equity_v4.csv","sha":"b4894aba3fdd0ad529e536e13d6a6b8b5f9fcb41","bytes":13475},
  {"path":"results/qc_mnq/exposure_v4.csv","sha":"1030a21754fbc5d0ee87f7a31e4bf999ceaeca6e","bytes":13234},
  {"path":"results/qc_test_sample/daily_v51_2015_2019.txt","sha":"88547e68b8e61a59296f8cb735f386be42f0c857","bytes":25457},
  {"path":"results/qc_variants/daily_v51.txt","sha":"ad2e88532ad17af2585ddd1f1c3c574164f21d6c","bytes":35070},
  {"path":"results/qc_variants/var_qc.txt","sha":"93fc962b04a51a97f8c6badbaff5572c6a0157fd","bytes":4436},
  {"path":"results/qc_mnq/statistics_nq_test_sample.json","sha":"e5fb86cc9b048591fdde42415774d8df0c1e62bf","bytes":1596}
];
async function loadInput({path,sha,bytes}) {
  let raw;
  if (process.argv[2]) raw = await readFile(join(process.argv[2],path));
  else {
    const url=['https://raw.githubusercontent.com',sourceRepo,revision,folder,path].join('/');
    const res = await fetch(url, {redirect:'error'});
    if(!res.ok) throw Error(path+': HTTP '+res.status);
    raw=Buffer.from(await res.arrayBuffer());
  }
  const got=createHash('sha1').update('blob '+raw.length+'\0').update(raw).digest('hex');
  if(got!==sha||raw.length!==bytes) throw Error(path+': not the pinned blob (preserve LF)');
  return raw.toString('utf8');
}

// Manual transcription of QuantStack NQ Stack report, 29 Nov 2026, pages 1, 2, 8, 10.
// https://quantstackai.com/reports/NQ-Stack-Backtest-Report.pdf
// Q inferred, not observed; assume one uniform contract round-turn fee across splits.
// Tick stresses are mechanical arithmetic, not vendor Monte Carlo replications.
const aggregateCheck = ()=>{const fee=893/470, input=[["IS",1374,289199,90583,9777,23.6],["OOS",417,82553,38541,2151,22.5],["all",1791,371752,129124,11928,23.4]],x=input.map(([id,n,gp,gl,c,pts])=>{const q=Math.round(c/fee),net=gp-gl;
if(Math.round(q*fee)!==c)throw Error("fee check failed");
return{id,n,pf:gp/gl,net,per_trade:net/n,q_inferred:q,mean_qty:q/n,net_per_contract_weighted:net/q,net_per_contract_equal_trade_proxy:2*pts-fee,extra_slippage_be_points:net/q/2,extra_4_ticks_net:net-q*2,extra_12_ticks_net:net-q*6}});
const [i,o,a]=x;
const pct=(x,y)=>100*(x/y-1);
if(i.net+o.net!==a.net||i.q_inferred+o.q_inferred!==a.q_inferred||i.n+o.n!==a.n||Math.round(a.extra_slippage_be_points*100)!==1932)throw Error("split mismatch");
const contribution_qty=(o.mean_qty-i.mean_qty)*(i.net_per_contract_weighted+o.net_per_contract_weighted)/2, contribution_unit=(o.net_per_contract_weighted-i.net_per_contract_weighted)*(i.mean_qty+o.mean_qty)/2;
return {x,feeAssumed:fee,delta:{oos_trade_share:100*o.n/a.n,pf_percent:pct(o.pf,i.pf),per_trade_percent:pct(o.per_trade,i.per_trade),qty_percent:pct(o.mean_qty,i.mean_qty),unit_percent:pct(o.net_per_contract_weighted,i.net_per_contract_weighted),unweighted_unit_pct:pct(o.net_per_contract_equal_trade_proxy,i.net_per_contract_equal_trade_proxy),per_trade_change:o.per_trade-i.per_trade,contribution_qty,contribution_unit},dollar_share_trades_2p:100*220487/a.net,dollar_share_short:100*148518/a.net,dollar_share_target:100*320018/a.net,nontarget_net:a.net-320018,calmarDollar5y:a.net/5/2939,one_contract_reweight_trade_mean:a.net_per_contract_equal_trade_proxy,impliedSameVolumeNetAtEqualFractionalSize:a.net_per_contract_equal_trade_proxy*a.q_inferred,netGapAtEqualNonIntegerQuantity:a.net-a.net_per_contract_equal_trade_proxy*a.q_inferred,sharpe:Math.sqrt(252)*186.06/508.30}};

function audit(files) {
  const lines = i => files[i].trim().split(/\r?\n/);
  const ok = (x,m) => { if (!x) throw Error(m); };
  const sum = x => x.reduce((a,b)=>a+b, 0);
  const avg = x => x.length?sum(x)/x.length:null;
  const stat = (x,field) => avg(x.map(t=>t[field]));
  const trade = i => lines(i).slice(1).map(line=>{
    const [d,dir,r,proxy,entry,stop,exit] = line.split(",");
    return {d,dir:+dir,r:+r,proxy:+proxy,loss:+proxy-r,entry:+entry,stop:+stop,exit};
  });
  const [v2,v3,v4] = [0,1,2].map(trade);
  const key = x=>x.d+":"+x.dir;
  for (const x of [v2,v3,v4]) ok(new Set(x.map(t=>t.d)).size===x.length, "duplicate date");
  const signature = a=>({n:a.length,meanR:stat(a,"r"),sumR:sum(a.map(t=>t.r)),triggerR:stat(a,"proxy"),
    fillGapR:stat(a,"loss"),entryPoints:stat(a,"entry"),stopPoints_ifHit:stat(a.filter(t=>t.exit==="stop"),"stop")});
  function pair(a,b) {
    const common = (x,y)=>x.filter(t=>y.some(u=>key(t)===key(u)));
    const only = (x,y)=>x.filter(t=>!y.some(u=>key(t)===key(u)));
    const ac=common(a,b),bc=common(b,a),ao=only(a,b),bo=only(b,a);
    ok(ac.every((x,i)=>key(x)===key(bc[i])), "unaligned");
    const diffs=bc.map((x,i)=>x.r-ac[i].r);
    return {commonA:signature(ac),commonB:signature(bc),
      deltaR:avg(diffs),nChanged:diffs.filter(r=>Math.abs(r)>1e-8).length,
      onlyA:signature(ao),onlyB:signature(bo),deltaSumR:signature(b).sumR-signature(a).sumR,
      fromCommon:sum(diffs),fromComposition:signature(bo).sumR-signature(ao).sumR};
  }
  function perf(r) {
    let v=1,peak=1,mdd=0;
    for (const z of r) {ok(Number.isFinite(z)&&z>-1,"bad return");v*=1+z;peak=Math.max(peak,v);mdd=Math.min(mdd,v/peak-1);}
    const mu=avg(r),sd=Math.sqrt(sum(r.map(x=>(x-mu)**2))/(r.length-1));
    return {rows:r.length,active:r.filter(x=>x!==0).length,total:v-1,mdd,
      CAGR252:v**(252/r.length)-1,SR252rf0:Math.sqrt(252)*mu/sd};
  }
  const daily = i=>lines(i).map(x=>x.split(/\s+/));
  const early=daily(5),late=daily(6),variants=daily(7);
  const eq = lines(3).slice(1).map(x=>x.split(",")),ex = lines(4).slice(1).map(x=>x.split(","));
  ok(eq.length===v4.length&&ex.length===v4.length,"missing exposure or NAV");
  const returns = new Map(v4.map((t,i)=>{
    ok(t.d===eq[i][0]&&key(t)===ex[i][0]+":"+ex[i][1],"bad date or direction");
    return [t.d,{d:t.d,r:eq[i][1]/(i?eq[i-1][1]:100000)-1,L:+ex[i][2]}];
  }));
  const days = late.map(([d])=>returns.get(d)||{d,r:0,L:0});
  ok(new Set(days.map(t=>t.d)).size===late.length&&days.filter(t=>t.L>0).length===v4.length,"calendar mismatch");
  const calc = (a,bp)=>perf(a.map(t=>t.r-bp*1e-4*t.L));
  const best10 = [...days].sort((a,b)=>b.r-a.r).slice(0,10);
  let lo=0,hi=100;
  ok(calc(days,lo).total>0&&calc(days,hi).total<0,"no break-even bracket");
  for(let k=0;k<50;k++){const m=(lo+hi)/2;if(calc(days,m).total>0)lo=m;else hi=m;}
  // Ex post sensitivity: 20-session circular blocks, common random draws across costs.
  function diag(x) {
    const p=x.map(t=>t.r),n=p.length,sorted=[...p].sort((a,b)=>a-b);
    const byMonth=new Map();
    for(const t of x){const m=t.d.slice(0,7);byMonth.set(m,(byMonth.get(m)??1)*(1+t.r));}
    const best=[...byMonth].sort((a,b)=>b[1]-a[1])[0][0];
    return {dailyReturnGainLossRatio:sum(p.filter(r=>r>0))/-sum(p.filter(r=>r<0)),
      meanActiveReturn:avg(p.filter(Boolean)),positiveActiveRate:p.filter(r=>r>0).length/p.filter(Boolean).length,
      worstDay:sorted[0],lower5Mean:avg(sorted.slice(0,Math.ceil(n*.05))),meanEntryLeverageActive:avg(x.filter(t=>t.L>0).map(t=>t.L)),
      bestMonth:best,dropBestMonth:perf(x.map(t=>t.d.startsWith(best)?0:t.r))};
  }
  function interval(x,block=20,B=4096) {
    let seed=3801216;
    const rnd=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
    const z=[0,5,10].map(bp=>x.map(t=>Math.log1p(t.r-bp*1e-4*t.L)));
    const paths=z.map(()=>[]);
    for(let trial=0;trial<B;trial++){
      const g=[0,0,0];
      for(let i=0;i<x.length;i+=block){
        const start=Math.floor(rnd()*x.length);
        for(let j=0;j<block&&i+j<x.length;j++){
          const ix=(start+j)%x.length;
          for(let k=0;k<3;k++)g[k]+=z[k][ix];
        }
      }
      paths.forEach((a,k)=>a.push(Math.expm1(252*g[k]/x.length)));
    }
    return paths.map((v,k)=>{
      v.sort((a,b)=>a-b);
      return {bp:[0,5,10][k],block,B,p025:v[Math.floor(.025*B)],p975:v[Math.floor(.975*B)]};
    });
  }
  const dev=perf(late.map(x=>+x[1])),pre=perf(early.map(x=>+x[1]));
  const score=variants.find(t=>t[0]==="V51_relvol4")[1];
  ok(Math.abs(dev.SR252rf0-score)<0.001&&Math.abs(calc(days,0).total-1.9681272)<1e-7,"baseline mismatch");
  const end=v3.at(-1).d;
  const nq=JSON.parse(files[8]);
  return {unit:"decimal return, ex post diagnostics only",v2:signature(v2),v3:signature(v3),v4:signature(v4),
    minuteToSecond:pair(v2,v3),through:end,volumeFilter:pair(v3,v4.filter(t=>t.d<=end)),
    qqq:{backward:pre,development:dev,variants:variants.length,reportedSR:+score,above:variants.filter(v=>+v[1]>+score).length},
    mnq:{baseDiagnostics:diag(days),circularCAGR252:interval(days),extraRTbp:[0,1,5,10].map(bp=>({bp,...calc(days,bp)})),incrementalBreakEvenRTbp:(lo+hi)/2,
      removeBestTen:perf(days.map(t=>best10.includes(t)?0:t.r)),
      annual:[2020,2021,2022,2023,2024,2025,2026].map(year=>({year,...calc(days.filter(t=>t.d.startsWith(String(year))),0)}))},
    vendorEngineNQ2015_19:{trades:nq.runtimeStatistics.einstiege,SR:nq.statistics["Sharpe Ratio"],CAGR:nq.statistics["Compounding Annual Return"],dd:nq.statistics.Drawdown}};
}

const inputs = await Promise.all(manifest.map(loadInput));
const output = {sourceRepo,revision,folder,manifest,derived:audit(inputs),vendorArithmetic:aggregateCheck()};
console.log(JSON.stringify(output,(k,v)=>typeof v==='number'?+v.toFixed(8):v,2));
