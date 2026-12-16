// Q38-SESSION-P0 research only. Public historical data; no order or account endpoints.
// Node 20+, full ICU, no dependencies. Usage: node session.mjs <new-output-directory>
// Keep the original receipt alongside this script. Do not suppress raw revision failures.
// First pass used hosted JS with the public market-data connector; CLI uses equivalent REST pages.
import {mkdir,writeFile,readFile} from "node:fs/promises";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
const cfg={"symbol":["BTCUSDT","ETHUSDT"],"lo":"2022-07-01","hi":"2026-12-15","primaryBegin":"2022-09-01","windows":[[2025,9,1,11,30],[2026,9,1,11,30]]};

async function download(cfg,readPage){
  const H=36e5,begin=Date.parse(cfg.lo),end=Date.parse(cfg.hi);
  const result={};
  const anchors=cfg.windows.map(([y,m,d,v,e])=>[Date.UTC(y,m-1,d),Date.UTC(y,v-1,e)]);
  const contracts=[
    ["h",H,1500,[[begin,end]],"1h","https://fapi.binance.com/fapi/v1/klines"],
    ["f",H*8,999,[[begin,end]],null,"https://fapi.binance.com/fapi/v1/fundingRate"],
    ["q",H/4,1500,anchors,"15m","https://fapi.binance.com/fapi/v1/klines"],
    ["m",H,1500,[[begin,Date.parse("2023-11-03")]],"1h","https://fapi.binance.com/fapi/v1/markPriceKlines"],
    ["s",H,1000,anchors,"1h","https://api.binance.com/api/v3/klines"]
  ];
  for(const symbol of cfg.symbol){
    const src=result[symbol]={};
    for(const [key,step,max,windows,interval,endpoint] of contracts){
      const a=src[key]=[];
      for(const [l,r] of windows)for(let startTime=l;startTime<r;startTime+=step*max){
        const limit=Math.min(max,(r-startTime)/step),endTime=startTime+limit*step-1;
        const params={symbol,startTime,endTime,limit};
        if(interval)params.interval=interval;
        const x=await readPage(endpoint,params,key);
        if(!Array.isArray(x)||x.length!==limit)throw Error("Incomplete "+symbol+"/"+key+" @ "+startTime);
        a.push(...x);
      }
    }
  }
  return result;
}

function session(cfg, data, digest){
  const H=36e5,D=24*H,lo=Date.parse(cfg.lo),end=Date.parse(cfg.hi),begin=Date.parse(cfg.primaryBegin);
  const date=t=>new Date(t).toISOString().slice(0,10);
  const ny=new Intl.DateTimeFormat("en-US",{timeZone:"America/New_York",hourCycle:"h23",hour:"numeric"});
  const rows=[], receipt=[];
  const sum=a=>a.reduce((s,x)=>s+x,0);
  const mean=a=>sum(a)/a.length;
  const median=a=>{const b=[...a].sort((x,y)=>x-y);return (b[(b.length-1)>>1]+b[b.length>>1])/2;};
  const req=(x,s)=>{if(!x)throw Error(s);};
  const dir=Math.sign;
  const anchors=cfg.windows.map(([y,m,d,u,e])=>[Date.UTC(y,m-1,d),Date.UTC(y,u-1,e)]);
  for(const symbol of cfg.symbol){
    const {h,f,q,m,s}=data[symbol];
    const grid=(a,step,intervals,mark=false)=>{
      let j=0;const map=new Map();
      for(const [l,r] of intervals)for(let t=l;t<r;t+=step){
        const b=a[j++];
        req(b&&b[0]===t&&b[6]===t+step-1,"gap, duplicate or bad close: "+symbol+date(t));
        let [,o,hi,low,c,v,,usd,n,,buy]=b.map(Number);
        req(low>0&&hi>=Math.max(o,c)&&low<=Math.min(o,c)&&[o,hi,low,c].every(Number.isFinite),"OHLC");
        if(!mark)req(usd>0&&v>0&&n>0&&buy>=0&&buy<=usd&&[usd,v,n,buy].every(Number.isFinite),"trade volume");
        map.set(t,{t,o,hi,low,c,v,usd,n,buy});
      }
      req(j===a.length,"unexpected extra data");return map;
    };
    const bars=grid(h,H,[[lo,end]]),marks=grid(m,H,[[lo,Date.parse("2023-11-03")]],true);
    const spot=grid(s,H,anchors),quart=grid(q,H/4,anchors);
    let markFallbacks=0,boundaryChecks=0,markDeviation=0;
    const fund=new Map();
    req(f.length*8*H===end-lo,"missing 8h event");
    f.forEach((v,i)=>{
      const t=lo+i*8*H;
      req(v.symbol===symbol&&Math.abs(v.fundingTime-t)<60e3&&Number.isFinite(+v.fundingRate)&&v.fundingRate!=="","funding clock");
      const price=+v.markPrice||marks.get(t)?.o;
      req(price>0&&Number.isFinite(price),"mark missing");
      if(!+v.markPrice)markFallbacks++;
      if(+v.markPrice&&marks.has(t)){boundaryChecks++;markDeviation=Math.max(markDeviation,Math.abs(price/marks.get(t).o-1)*1e4);}
      fund.set(t,{t,rate:+v.fundingRate,mark:price,proxy:!+v.markPrice});
    });
    const sessions=[],volByDay=Array.from({length:7},()=>[]),leadRolling=[],vis=[];
    let leadBegin=-1;
    for(let day=lo;day<end;day+=D){
      const dow=new Date(day).getUTCDay(),isWeekday=dow>=1&&dow<=5;
      const t=day+(14+(9-Number(ny.format(day+14*H))))*H; // NY 09:00 belongs to same UTC date
      req(+ny.format(t)===9&&+ny.format(t+4*H)===13,"NY DST");
      const a=bars.get(t),prev=bars.get(t-H),k=anchors.findIndex(([l,r])=>day>=l&&day<r);
      if(k!==leadBegin){leadRolling.length=0;leadBegin=k;}
      const burn=k>=0&&leadRolling.length<20;
      const past=sessions.slice(-20),how=volByDay[dow].slice(-8);
      const v=past.map(z=>z.usd),m20=median(v);
      const side=dir(a.c-a.o),gate=a.usd>m20;
      const settle=fund.get(day+16*H);
      const row={symbol,day,date:date(day),dow,isWeekday,t,nyOpenUTC:(t-day)/H,anchor:k<0?0:+date(day).slice(0,4),burn};
      if(day>=begin&&isWeekday){
        req(past.length===20&&how.length===8,"insufficient prior history");
        const r=a.c/a.o-1,range=a.hi/a.low-1,flow=(2*a.buy/a.usd)-1;
        const broad=past.map(z=>z.hi/z.low-1);
        const ew=v.reduce((m,x)=>m+(2/21)*(x-m),v[0]);
        const mad=median(v.map(x=>Math.abs(x-m20)));
        const E=a.c>a.usd/a.v?1:a.c<a.usd/a.v?-1:0;
        const expansion=range>median(broad),flowAligned=dir(flow)===side;
        const net20=sum(vis.slice(-20)),trend=dir(prev.c/bars.get(t-24*H).o-1);
        const br=a.c>prev.hi?1:a.c<prev.low?-1:0;
        const fail=a.hi>prev.hi&&a.low>=prev.low&&a.c<=prev.hi?-1:
          a.low<prev.low&&a.hi<=prev.hi&&a.c>=prev.low?1:0;
        const orient={R20:gate?side:0,MOM:side,REV:-side,LONG:1,MEAN:a.usd>mean(v)?side:0,EW:a.usd>ew?side:0,
          HOW:a.usd>median(how)?side:0,Z:a.usd>m20+1.4826*mad?side:0,
          FLOW:gate&&flowAligned?side:0,VWAP:E,VWAP_REV:-E,BR:br,FAIL:fail,
          RANGE:expansion?side:0,PULL:side===-trend?trend:0,
          SWITCH:gate&&flowAligned?side:-side,TRAIL:vis.length<20?0:dir(net20)*side};
        const fills={};
        for(const [label,wait] of [["ref",0],["quarter",0.25],["core",1],["late",2]]){
          if(wait===0.25&&k<0)continue;
          const start=t+(1+wait)*H,exit=t+4*H;
          const pin=wait===0.25?quart.get(start).o:bars.get(start).o,pout=bars.get(exit).o;
          const amt=settle.rate*settle.mark/pin,inside=settle.t>start&&settle.t<exit;
          const ret=pout/pin-1;
          const turn=1+pout/pin;
          fills[label]={start,exit,pin,pout,ret,fund:inside?-amt:0,turn,bound:settle.t===start?-amt:0,proxy:inside&&settle.proxy};
        }
        const em=side*(fills.core.ret+fills.core.fund);
        vis.push(em); // trailing selector only sees completed prior-day outcomes
        Object.assign(row,{orient,fills,r,flow,quote:a.usd,rvol:a.usd/m20,seasonRange:range/median(broad),vol20:m20,priorRange:median(broad),tradeablePreview:Math.min(a.usd,m20),settle});
        if(k>=0){
          const b=spot.get(t),p1=spot.get(t+H).o,p2=spot.get(t+4*H).o;
          row.spot={side:dir(b.c-b.o),ret:p2/p1-1,gate:b.usd>median(leadRolling.map(a=>a.s)),gateF:a.usd>median(leadRolling.map(a=>a.f))};
        }
      }
      if(day>=begin)rows.push(row);
      if(isWeekday){
        if(k>=0)leadRolling.push({f:a.usd,s:spot.get(t).usd});
        sessions.push(a);volByDay[dow].push(a.usd);
      }
    }
    receipt.push({symbol,markFallbacks,boundaryChecks,markDeviation,maxFundingOffsetMs:Math.max(...f.map((e,i)=>Math.abs(e.fundingTime-lo-i*8*H))),
      counts:{h:h.length,s:s.length,f:f.length,q:q.length,m:m.length},
      hashes:Object.fromEntries(Object.entries({h,f:f.map(x=>[x.symbol,x.fundingTime,x.fundingRate,x.markPrice]),m,q,s}).map(([key,a])=>[key,digest(JSON.stringify(a))]))});
  }
  const a=rows.filter(x=>x.symbol==="BTCUSDT"),b=rows.filter(x=>x.symbol==="ETHUSDT");
  const paired=a.map((x,i)=>{
    const y=b[i];req(y.date===x.date,"bad common clock");
    if(x.isWeekday){
      const same=x.orient.MOM===y.orient.MOM;
      x.orient.SYNC=same?x.orient.MOM:0;y.orient.SYNC=same?y.orient.MOM:0;
      x.orient.FOLLOW=y.orient.MOM;y.orient.FOLLOW=x.orient.MOM;
      x.orient.REL=x.r>y.r?-1:x.r<y.r?1:0;y.orient.REL=-x.orient.REL;
    }
    return [x,y];
  });
  return {paired,receipt};
}

function dayResult(pair, name, clock="core", sideCostBp=5, wt=[0.5,0.5]){
  const y={date:pair[0].date,n:0,p:0,f:0,c:0,t:0,abs:0,netExposure:0,bound:0,proxy:0,perLeg:[0,0]};
  pair.forEach((a,i)=>{
    if(!a.isWeekday||!wt[i])return;
    const d=a.orient[name],fill=a.fills[clock];if(!Number.isFinite(d)||!fill)throw Error("bad strategy or clock");if(!d)return;
    const w=wt[i],p=d*fill.ret,f=d*fill.fund,c=sideCostBp/1e4*fill.turn*Math.abs(d);
    y.n++;y.p+=w*p;y.f+=w*f;y.c+=w*c;y.t+=w*Math.abs(d)*fill.turn;
    y.abs+=w*Math.abs(d);y.netExposure+=w*d;y.bound+=w*d*fill.bound;
    y.proxy+=+fill.proxy;y.perLeg[i]=w*(p+f-c);
  });
  y.net=y.p+y.f-y.c;
  return y;
}

function matrix(paired,dayResult,first="2025-02-01",last="2026-06-29"){
  const out=["date,r20,mom,r20_turn,mom_turn"];
  for(const pair of paired){
    const day=pair[0].date;
    if(day<first||day>last)continue;
    const a=dayResult(pair,"R20"),b=dayResult(pair,"MOM");
    out.push([day,...[a.net,b.net,a.t,b.t].map(x=>x.toFixed(12))].join(","));
  }
  return out.join("\n")+"\n";
}

function economics(paired,dayResult) {
  const sum=a=>a.reduce((s,x)=>s+x,0),mean=a=>sum(a)/a.length;
  const pct=(a,p)=>[...a].sort((a,b)=>a-b)[Math.ceil(p*a.length)-1];
  const sd=a=>{const m=mean(a);return Math.sqrt(sum(a.map(x=>(x-m)**2))/(a.length-1));};
  const corr=(a,b)=>{const ma=mean(a),mb=mean(b);return sum(a.map((x,i)=>(x-ma)*(b[i]-mb)))/(a.length-1)/sd(a)/sd(b);};
  const div=(x,y)=>y===0?null:x/y;
  function score(arr) {
    const n=arr.length,g=sum(arr.map(r=>r.p)),f=sum(arr.map(r=>r.f)),c=sum(arr.map(r=>r.c)),turn=sum(arr.map(r=>r.t));
    const v=arr.map(r=>r.net),u=v.filter(x=>x!==0),gain=u.filter(x=>x>0),loss=u.filter(x=>x<0);
    const best=Math.max(...v),byMon={},byYear={};let eq=0,peak=0,dd=0;
    for(const x of arr){eq+=x.net;peak=Math.max(eq,peak);dd=Math.max(dd,peak-eq);
      for(const [slice,y] of [[7,byMon],[4,byYear]]){const key=x.date.slice(0,slice);y[key]=(y[key]||0)+x.net;}}
    const z=sum(v),gross=g+f,active=arr.filter(x=>x.n>0).length,legs=sum(arr.map(x=>x.n));
    const av=mean(arr.map(x=>x.abs)),grossTime=av*2/24;
    return {days:n,activeDays:active,legs,preFundingPct:g*100,fundingPct:f*100,paidPct:c*100,
      net5Pct:z*100,net10Pct:(gross-turn*.001)*100,net20Pct:(gross-turn*.002)*100,turn,
      BEoneWayBp:div(1e4*gross,turn),minAdverseBoundaryPct:(z+sum(arr.map(x=>Math.min(0,x.bound))))*100,
      creditBoundaryPct:(z+sum(arr.map(x=>x.bound)))*100,proxyCoveredLegs:sum(arr.map(x=>x.proxy)),
      avgAbsAtEntry:av,avgAbsFullDay:grossTime,avgNetAtEntry:mean(arr.map(x=>x.netExposure)),
      fixedPctMDD:dd*100,ES5dailyBp:1e4*mean([...v].sort((a,b)=>a-b).slice(0,Math.ceil(n*.05))),
      dailyPF:div(sum(gain),-sum(loss)),winPctActive:div(gain.length*100,active),activeDayBp:div(z*1e4,active),
      avgWinDayBp:mean(gain)*1e4,avgLossDayBp:mean(loss)*1e4,
      exBestDayPct:(z-best)*100,exBestMonPct:(z-Math.max(...Object.values(byMon)))*100,exBestYrPct:(z-Math.max(...Object.values(byYear)))*100,
      btcPP:sum(arr.map(x=>x.perLeg[0]))*100,ethPP:sum(arr.map(x=>x.perLeg[1]))*100,
      ratio365:div(mean(v)*Math.sqrt(365),sd(v)),sd365pct:sd(v)*Math.sqrt(365)*100};
  }
  const names=Object.keys(paired[0][0].orient),calendar=Object.fromEntries(names.map(k=>[k,paired.map(pair=>dayResult(pair,k))]));
  const scoreAll=Object.fromEntries(names.map(k=>[k,score(calendar[k])]));
  const yearly=Object.fromEntries(names.map(k=>[k,Object.fromEntries(["2022","2023","2024","2025","2026"].map(y=>[y,100*sum(calendar[k].filter(x=>x.date.startsWith(y)).map(x=>x.net))]))]));
  const partitions={early:x=>x.date<"2024",middle:x=>x.date.startsWith("2024"),
    lateOther:x=>x.date>="2025"&&!x.anchor,known:x=>x.anchor&&!x.burn,lateAll:x=>x.date>="2025"};
  const byEra={};
  for(const name of ["R20","MEAN","MOM","FLOW","RANGE","SWITCH","TRAIL","REV","EW"]){
    const a=calendar[name];byEra[name]={};
    for(const [k,fn] of Object.entries(partitions)){
      const sub=a.filter((_,i)=>fn(paired[i][0]));
      const s=score(sub);
      byEra[name][k]=[s.days,s.activeDays,s.legs,s.preFundingPct+s.fundingPct,s.net5Pct,s.net10Pct,s.exBestDayPct,s.fixedPctMDD];
    }
  }
  let seed=38021;
  const rnd=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);
  const ci=(v,len)=>{
    const n=v.length, rolled=[...v,...v.slice(0,len)];
    let pre=[0];for(let x of rolled)pre.push(pre.at(-1)+x);
    const samples=[];
    for(let k=0;k<5000;k++){
      let a=0;
      for(let j=0;j<n;j+=len){const i=Math.floor(rnd()*n);a+=pre[i+Math.min(n-j,len)]-pre[i];}
      samples.push(100*a);
    }
    return [pct(samples,.025),pct(samples,.975)];
  };
  const compare=v=>({sumPct:100*sum(v),ci7:ci(v,7),ci28:ci(v,28)});
  const reg={},base=calendar.MOM;
  const obs=paired.filter(p=>p[0].isWeekday);
  for(const name of ["R20","MEAN","FLOW","RANGE","EW"]){
    const a=calendar[name],sumABS=v=>sum(v.map(y=>y.abs)),ratio=sumABS(a)/sumABS(base);
    const gate=obs.map(p=>p.map(y=>Math.abs(y.orient[name])));
    // Calendar-date block resampling always keeps both shared market legs together.
    const uncond=obs.map(p=>p.map((y,i)=>dayResult(p,"MOM","core",5,i===0?[.5,0]:[0,.5]).net));
    const rotations=[];
    for(let k=6;k<obs.length-5;k++){
      let z=0;for(let j=0;j<obs.length;j++){
        const gs=gate[(j+k)%obs.length];z+=gs[0]*uncond[j][0]+gs[1]*uncond[j][1];
      }rotations.push(z*100);
    }
    const delta=(ratio=1)=>a.map((x,i)=>x.net-ratio*base[i].net);
    const weightedL=obs.map(p=>p.reduce((s,q)=>s+Math.abs(q.orient[name])*.5*(q.fills.core.ret+q.fills.core.fund-.0005*q.fills.core.turn),0));
    const weightedS=obs.map(p=>p.reduce((s,q)=>s+Math.abs(q.orient[name])*.5*(-q.fills.core.ret-q.fills.core.fund-.0005*q.fills.core.turn),0));
    const full=scoreAll[name];
    reg[name]={raw:compare(a.map(x=>x.net)),deltaToMOM:compare(delta()),sameAvgEntrySize:ratio,matchedNetPct:ratio*scoreAll.MOM.net5Pct,deltaMatched:compare(delta(ratio)),
      sameSdAfter:full.sd365pct/scoreAll.MOM.sd365pct,sameSdMatchedNetPct:scoreAll.MOM.net5Pct*full.sd365pct/scoreAll.MOM.sd365pct,
      alwaysLongSameGatePct:100*sum(weightedL),alwaysShortSameGatePct:100*sum(weightedS),
      rotations:rotations.length,rotMean:mean(rotations),rotQuantiles:[pct(rotations,.025),pct(rotations,.975)],rotGeFraction:rotations.filter(x=>x>=full.net5Pct).length/rotations.length,
      marketCorr:corr(a.map(x=>x.net),calendar.LONG.map(x=>x.p)),betaToLong:corr(a.map(x=>x.net),calendar.LONG.map(x=>x.p))*sd(a.map(x=>x.net))/sd(calendar.LONG.map(x=>x.p))};
  }
  const clock={};
  for(const name of ["R20","MEAN","MOM","REV"]){
    clock[name]={};
    for(const l of ["ref","core","late"]){
      const v=score(paired.map(p=>dayResult(p,name,l)));clock[name][l]=[v.preFundingPct,v.fundingPct,v.paidPct,v.net5Pct,v.net10Pct,v.BEoneWayBp,v.creditBoundaryPct];
    }
  }
  const health={};
  for(const name of ["R20","MEAN","MOM","FLOW","SWITCH","TRAIL"]){
    const a=calendar[name];
    const rolling=[];
    for(let j=90;j<=a.length;j++)rolling.push(sum(a.slice(j-90,j).map(x=>x.net))*100);
    health[name]={window90:[Math.min(...rolling),pct(rolling,.5),Math.max(...rolling),rolling.filter(x=>x>0).length/rolling.length],
      trailing:[7,30,90,180,365].map(n=>{const s=score(a.slice(-n));return [n,s.activeDays,s.legs,s.preFundingPct+s.fundingPct,s.net5Pct,s.exBestDayPct];})};
  }
  const halfLife={};
  for(const name of ["R20","MEAN","MOM"]){
    const ds=obs.flat().filter(z=>z.orient[name]);
    const move=(q,l,r)=>q.orient[name]*(q.fills[r].pin-q.fills[l].pin)/q.fills.ref.pin;
    halfLife[name]=[ds.length,1e4*mean(ds.map(q=>move(q,"ref","core"))),
      1e4*mean(ds.map(q=>move(q,"core","late"))),
      1e4*mean(ds.map(q=>q.orient[name]*(q.fills.ref.pout-q.fills.late.pin)/q.fills.ref.pin))];
  }
  const sanity={};
  for(const k of names){
    let err=0,diff=0;
    paired.forEach((p,j)=>{
      const direct=p.reduce((s,a)=>{
        if(!a.isWeekday)return s;
        const z=a.orient[k],f=a.fills.core,q=.5*z/f.pin,carry=a.nyOpenUTC===13?a.settle.rate*a.settle.mark*q:0;
        return s+q*(f.pout-f.pin)-carry-Math.abs(q)*.0005*(f.pout+f.pin);
      },0);
      err=Math.max(err,Math.abs(direct-calendar[k][j].net));diff+=direct-calendar[k][j].net;
    });
    if(err>1e-12)throw Error("unit cash-flow reconciliation");sanity[k]=[err,diff];
  }
  const csv=["date,"+names.join(",")];
  paired.forEach(([x],i)=>csv.push([x.date,...names.map(k=>calendar[k][i].net.toFixed(12))].join(",")));
  return {scoreAll,yearly,byEra,reg,clock,health,halfLife,sanity,daily:csv.join("\n")+"\n"};
}

function mechanism(paired,data,dayResult,cfg){
  const H=36e5,days=paired.filter(p=>p[0].isWeekday),sum=a=>a.reduce((s,x)=>s+x,0),avg=a=>sum(a)/a.length,pct=(a,p)=>[...a].sort((a,b)=>a-b)[Math.ceil(a.length*p)-1];
  const bySym={},capacity={},liqCondition={},shiftState={};
  const records=[];
  for(const [i,symbol] of cfg.symbol.entries()){
    const one=days.map(p=>p[i]),a=data[symbol];
    const bars=new Map(a.h.map(x=>[x[0],x])),spot=new Map(a.s.map(x=>[x[0],x]));
    for(const y of [2025,2026]){
      const sample=one.filter(q=>q.anchor===y);
      const score=[];
      for(const [j,d] of sample.entries()){
        if(d.burn)continue;
        const vol=sample.slice(j-20,j).map(x=>+spot.get(x.t)[7]);
        const gate=+spot.get(d.t)[7]>avg(vol);
        const spotRule=d.spot.side*(gate?1:0),futRule=d.orient.MEAN;
        const row=[d.date,spotRule,futRule];
        const earn=(x,c)=>{const z=d.fills[c];return x*(z.ret+z.fund)-.0005*Math.abs(x)*z.turn;};
        const cols=[d.spot.side,-d.spot.side,1,spotRule,d.spot.gate?d.spot.side:0].map(x=>x*d.spot.ret-.001*Math.abs(x));
        const clocks=["ref","quarter","core","late"];
        score.push({spot:cols,spotOnF:clocks.map(c=>earn(spotRule,c)),fut:clocks.map(c=>earn(futRule,c)),spotRule,futRule});
      }
      const totals=k=>score[0][k].map((_,i)=>100*sum(score.map(x=>x[k][i])));
      const spotRet=score.map(x=>x.spot[3]),futRet=score.map(x=>x.fut[2]);
      const ref=totals("spot");
      bySym[symbol+"_"+y]={nWeekdays:score.length,nSpot:score.filter(z=>z.spotRule).length,nFutures:score.filter(z=>z.futRule).length,
        nRuleDisagreements:score.filter(z=>z.spotRule!==z.futRule).length,
        spot:ref,spotDropBest:100*(sum(spotRet)-Math.max(...spotRet)),spotSignalOnFutures:totals("spotOnF"),futures:totals("fut"),futuresCoreDropBest:100*(sum(futRet)-Math.max(...futRet))};
    }
    for(const row of one){
      if(!row.orient.R20)continue;
      const {pin,pout,start,exit}=row.fills.core;
      records.push({symbol,date:row.date,expected:row.tradeablePreview,actualIn:+bars.get(start)[7],actualOut:+bars.get(exit)[7],x:pout/pin});
    }
  }
  // Realized next-hour turnover is only an ex-post benchmark; no full fills inferred.
  for(const budget of [1e3,1e4,1e5,1e6]){
    const each=budget/2;
    const exp=records.map(r=>each/r.expected*1e4),act=records.map(r=>Math.max(each/r.actualIn,each*r.x/r.actualOut)*1e4);
    capacity[budget]={entryPerActiveLeg:each,legs:records.length,
      indicativeP50P95MaxBp:[pct(exp,.5),pct(exp,.95),Math.max(...exp)],realizedHourShareP50P95MaxBp:[pct(act,.5),pct(act,.95),Math.max(...act)],
      over1pctExAnte:exp.filter(x=>x>100).length,over1pctAfter:act.filter(x=>x>100).length};
  }
  for(const gate of ["R20","MEAN"]){
    const all=days.flat();let seen=0;
    for(const [tag,fn] of Object.entries({high:a=>!!a.orient[gate],low:a=>!a.orient[gate],highEDT:a=>a.orient[gate]&&a.nyOpenUTC===13,highEST:a=>a.orient[gate]&&a.nyOpenUTC===14})){
      const a=all.filter(fn),c=a.map(q=>q.orient.MOM*(q.fills.core.ret+q.fills.core.fund)),
        fee=a.map(q=>.0005*q.fills.core.turn);
      const v=avg(c),z=avg(fee);
      liqCondition[gate+"_"+tag]={n:a.length,fundedBps:v*1e4,meanNetBp:1e4*(v-z),reversalNetBp:1e4*(-v-z),
        flowMean:avg(a.map(q=>q.orient.MOM*q.flow)),volumeMedian:pct(a.map(y=>y.quote),.5),
        meanVolAdjustedRange:avg(a.map(y=>y.seasonRange)),meanAbsAfterBp:1e4*avg(a.map(q=>Math.abs(q.fills.core.ret)))};
    }
  }
  // Descriptive diagnosis, not a tradable regime oracle.
  for(const k of ["MOM","SWITCH","TRAIL"]){
    const pairs=days.slice(20);
    const active=pairs.flat().filter(q=>q.orient[k]);
    const bad=active.filter(q=>q.orient[k]*(q.fills.core.ret+q.fills.core.fund)<0);
    const flips=pairs.slice(1).reduce((s,p,j)=>s+p.filter((q,i)=>q.orient[k]*q.orient.MOM!==pairs[j][i].orient[k]*pairs[j][i].orient.MOM).length,0);
    const negative=bad.map(q=>.5*(q.orient[k]*(q.fills.core.ret+q.fills.core.fund)-.0005*q.fills.core.turn));
    shiftState[k]={legs:active.length,wrongGrossDirection:bad.length,wrongDirectionContributionPct:100*sum(negative),
      switches:flips,cumulativeNetPct:100*sum(pairs.map(p=>dayResult(p,k).net))};
  }
  return {bySym,capacity,liqCondition,shiftState};
}

function liquidity(data,cfg) {
  const H=36e5,start=Date.parse(cfg.primaryBegin),sum=a=>a.reduce((s,x)=>s+x,0),mean=a=>sum(a)/a.length,quant=(a,p)=>[...a].sort((x,y)=>x-y)[Math.ceil(a.length*p)-1],median=a=>{const b=[...a].sort((a,b)=>a-b);return .5*(b[(b.length-1)>>1]+b[b.length>>1]);};
  const corr=(a,b)=>{let ma=mean(a),mb=mean(b);return sum(a.map((x,i)=>(x-ma)*(b[i]-mb)))/Math.sqrt(sum(a.map(x=>(x-ma)**2))*sum(b.map(y=>(y-mb)**2)));};
  const peak=a=>a.indexOf(Math.max(...a));
  const profiles={},fc={},map=["symbol,UTC_day_type,UTC_hour,n,quote_mean_mUSDT,quote_median_mUSDT,trade_weighted_share_pct,day_weighted_share_pct,mean_abs_log_O_C_bp,rms_log_O_C_bp,med_true_range_bp,trades_mean,taker_buy_mUSDT,taker_sell_mUSDT,abs_taker_quote_imbalance,abs_bp_per_100m_median,scheduled_funding_events,mean_funding_bp"];
  for(const symbol of cfg.symbol){
    const fMap=new Map(data[symbol].f.map(a=>[Math.round(a.fundingTime/(8*H))*8*H,+a.fundingRate]));
    for(const src of ["h","s"]){
      const rows=data[symbol][src],buckets={},hist=Array.from({length:168},()=>[]),roll=[],prior=[];
      const totalByDay=new Map();
      for(const b of rows){const day=Math.floor(b[0]/(24*H));totalByDay.set(day,(totalByDay.get(day)||0)+Number(b[7]));}
      for(const b of rows){
        const [t,o,hi,low,c,, ,v,n,,buy]=b.map(Number),dt=new Date(t),h=dt.getUTCHours(),dw=dt.getUTCDay(),weekday=dw!==0&&dw!==6;
        const r=Math.log(c/o)*1e4,rv=Math.abs(r),prev=roll.at(-1)?.c??o,tr=1e4*(Math.max(hi,prev)-Math.min(low,prev))/prev;
        const z={dailyShare:100*v/totalByDay.get(Math.floor(t/(24*H))),t,c,v,n,buy,r,rv,tr,imb:Math.abs(2*buy/v-1),impact:rv*1e8/v,fund:fMap.get(t)};
        let history=hist[24*dw+h];
        if(src==="h"&&t>=start){
          const a=roll.slice(-20),b=history.slice(-8);
          if(a.length!==20||b.length!==8)throw Error("warmup");
          const estimate=(a,k)=>{const v=a.map(y=>y[k]);return [mean(v),median(v),v.reduce((s,x)=>s+2/(v.length+1)*(x-s))];};
          const forecasts=Object.fromEntries(["v","tr"].map(k=>[k,[...estimate(a,k),...estimate(b,k)]]));
          prior.push({weekday,v,tr,...{forecasts}});
        }
        history.push(z);roll.push(z);
        if(t<start)continue;
        const key=dt.toISOString().slice(0,10),anchor=cfg.windows.find(([y,m,d,u,e])=>t>=Date.UTC(y,m-1,d)&&t<Date.UTC(y,u-1,e));
        for(const group of [...(src==="h"?["full"]:[]),...(anchor?[String(anchor[0])]:[])]){
          for(const segment of ["all",weekday?"weekday":"weekend"]){
            const tag=group+"_"+segment;
            (buckets[tag]??=Array.from({length:24},()=>[]))[h].push(z);
          }
        }
      }
      for(const [tag,hours] of Object.entries(buckets)){
        const v=hours.map(a=>mean(a.map(x=>x.v))),vol=hours.map(a=>mean(a.map(x=>x.rv)));
        const share=v.map(x=>100*x/sum(v)),dayShare=hours.map(a=>mean(a.map(x=>x.dailyShare)));
        profiles[symbol+"_"+src+"_"+tag]={n:sum(hours.map(x=>x.length)),profileCorr:corr(dayShare,vol),quote14pct:dayShare[14],peakQuoteHour:peak(dayShare),tradeWeightedCorr:corr(v,vol),tradeWeighted14pct:share[14],peakAbsHour:peak(vol),quote14m:v[14]/1e6};
        if(src!=="h"||!tag.startsWith("full_")||tag.endsWith("_all"))continue;
        hours.forEach((a,i)=>{
          const funding=a.filter(x=>x.fund!==undefined),values=[a.length,v[i]/1e6,median(a.map(x=>x.v))/1e6,share[i],dayShare[i],vol[i],Math.sqrt(mean(a.map(x=>x.r*x.r))),median(a.map(x=>x.tr)),mean(a.map(x=>x.n)),mean(a.map(x=>x.buy))/1e6,mean(a.map(x=>x.v-x.buy))/1e6,mean(a.map(x=>x.imb)),median(a.map(x=>x.impact)),funding.length,funding.length?1e4*mean(funding.map(x=>x.fund)):null];
          map.push([symbol,tag.slice(5),i,...values.map(y=>y===null?"":+y.toFixed(7))].join(","));
        });
      }
      if(src==="h"){
        for(const [tag,arr] of [["all",prior],["weekday",prior.filter(a=>a.weekday)],["weekend",prior.filter(a=>!a.weekday)]]){
          const result={n:arr.length};
          for(const k of ["v","tr"]){
            const den=sum(arr.map(x=>x[k]));
            result[k]=Array.from({length:6},(_,j)=>100*sum(arr.map(x=>Math.abs(x.forecasts[k][j]-x[k])))/den);
          }
          fc[symbol+"_"+tag]=result;
        }
      }
    }
  }
  return {profiles,fc,map:map.join("\n")+"\n"};
}

function compareStates(paired){
  const sum=a=>a.reduce((s,x)=>s+x,0),avg=a=>sum(a)/a.length,pct=(v,p)=>[...v].sort((a,b)=>a-b)[Math.ceil(v.length*p)-1];
  const out={};
  // Post-hoc mechanism audit, NOT a selection gate. Conditioning on same bar range changes the estimand.
  for(const name of ["R20","MEAN"]){
    const cells={},records=[];
    for(const [index,p] of paired.entries())for(const x of p){
      if(!x.isWeekday)continue;
      const rangeBin=+!!(x.seasonRange>=.75)+ +(x.seasonRange>=1)+ +(x.seasonRange>=1.5);
      const key=[x.symbol,x.date.slice(0,4),x.nyOpenUTC,rangeBin].join(":");
      const net=1e4*(x.orient.MOM*(x.fills.core.ret+x.fills.core.fund)-.0005*x.fills.core.turn);
      (cells[key]??=[[],[]])[+!!x.orient[name]].push({net,index});
      records.push([x,net,!!x.orient[name],index]);
    }
    const byState={};
    for(const hi of [false,true])for(const exp of [false,true]){
      const a=records.filter(([x,y,q])=>hi===q&&exp===(x.seasonRange>1)).map(x=>x[1]);
      byState[(hi?"hiV":"loV")+"_"+(exp?"hiR":"loR")]=[a.length,avg(a)];
    }
    let used=0,cap=0,day=Array(paired.length).fill(0);
    for(const [key,[l,h]] of Object.entries(cells)){
      if(!l.length||!h.length)continue;
      const w=l.length*h.length/(l.length+h.length);
      cap+=w;used+=l.length+h.length;
      for(const x of h)day[x.index]+=x.net*w/h.length;
      for(const x of l)day[x.index]-=x.net*w/l.length;
    }
    out[name]={byState,totalCells:Object.keys(cells).length,commonCells:Object.values(cells).filter(([l,h])=>l.length&&h.length).length,
      overlapLegs:used,totalLegs:records.length,
      unconditionalDiffBp:avg(records.filter(x=>x[2]).map(x=>x[1]))-avg(records.filter(x=>!x[2]).map(x=>x[1])),
      conditionalDiffBp:sum(day)/cap};
  }
  return out;
}

function pack(cfg,S,E,L,M,X,dayResult,matrix,digest){
  const {paired,receipt}=S,{daily,...economy}=E,{map,...liq}=L;
  const matrix514=matrix(paired,dayResult),file=(o)=>JSON.stringify(o,(_,v)=>typeof v==="number"&&Math.abs(v)>1e-10?+v.toFixed(8):v)+"\n";
  const id="Q38-SESSION-P0";
  return {"session_matrix.csv":matrix514,"liquidity_map.csv":map,"session_daily_full.csv":daily,
    "session_results.json":file({id,cfg,...economy}),"liquidity_diagnostics.json":file({id,cfg,...liq,...M,explanatoryRangeControl:X}),
    "session_receipt.json":JSON.stringify({id,cfg,source:receipt,
      dataHashes:"SHA-256 of compact JSON array per symbol in ascending UTC order; h,q,m,s = complete exchange kline rows; f = [symbol,fundingTime,fundingRate,markPrice] with provider strings preserved.",
      outputs:{session_matrix:digest(matrix514),session_daily_full:digest(daily),liquidity_map:digest(map)},
      accountingMaxAbsError:Math.max(...Object.values(economy.sanity).map(x=>x[0])),
      dates:paired.length,clocksNY:{EDT:paired.filter(([q])=>q.isWeekday&&q.nyOpenUTC===13).length,EST:paired.filter(([q])=>q.isWeekday&&q.nyOpenUTC===14).length},
      strategyCount:Object.keys(economy.scoreAll).length},null,2)+"\n"};
}

function evaluate(cfg,data){
  const S=session(cfg,data,digest),E=economics(S.paired,dayResult),L=liquidity(data,cfg);
  const M=mechanism(S.paired,data,dayResult,cfg),X=compareStates(S.paired);
  return pack(cfg,S,E,L,M,X,dayResult,matrix,digest);
}
function digest(s) {return createHash("sha256").update(s,"utf8").digest("hex");}
async function httpPage(endpoint,params){
  const url=endpoint+"?"+new URLSearchParams(params);
  const r=await fetch(url,{signal:AbortSignal.timeout(30000),redirect:"error"});
  if(!r.ok)throw Error("Public read "+r.status+" at "+url);
  return r.json();
}
export {cfg,download,evaluate};
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const dir=process.argv[2];if(!dir)throw Error("Specify a new output directory");
  const expected=JSON.parse(await readFile(new URL("session_receipt.json",import.meta.url),"utf8"));
  const raw=await download(cfg,httpPage);
  const outputs=evaluate(cfg,raw);
  const actual=JSON.parse(outputs["session_receipt.json"]);
  if(JSON.stringify(actual.source.map(x=>x.hashes))!==JSON.stringify(expected.source.map(x=>x.hashes))){
    throw Error("Source digest changed: do not silently replace the original sample; investigate formatting or provider revisions");
  }
  for(const k of Object.keys(expected.outputs))if(actual.outputs[k]!==expected.outputs[k])throw Error("Output mismatch: "+k);
  await mkdir(dir,{recursive:false});
  for(const [name,body] of Object.entries(outputs))await writeFile(dir+"/"+name,body,{flag:"wx"});
}
