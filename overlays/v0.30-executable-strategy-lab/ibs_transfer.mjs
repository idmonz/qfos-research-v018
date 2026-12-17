export default (function transfer(pages,funding){
 const D=864e5,H=36e5,cost=[0,2,5,10,20],opt=[],trades=[],S=["BTCUSDT","ETHUSDT"],sum=a=>a.reduce((s,x)=>s+x,0);
 for(const s of S){
  const a=pages.filter(p=>p.k==="h"&&p.sym===s).sort((a,b)=>a.t-b.t).flatMap(p=>p.data),m=new Map(a.map(x=>[x[0],x])),f=new Map(funding.filter(p=>p.sym===s).flatMap(x=>x.data).map(x=>[Math.round(x.fundingTime/H)*H,x]));if(m.size!==34704||f.size!==4338||a.some((b,i)=>b[0]!==a[0][0]+i*H))throw Error("coverage");
  function carry(start,end,pin){let value=0,n=0,miss=0,bound=0;for(let t=Math.ceil(start/(8*H))*8*H;t<end;t+=8*H){const x=f.get(t);if(!x)throw Error("missing rate");const mark=+x.markPrice;if(t===start){if(mark>0)bound-=+x.fundingRate*mark/pin;continue;}n++;if(mark>0)value-=+x.fundingRate*mark/pin;else miss++;}return{value,n,miss,bound};}
  for(const y of [2023,2024,2025,2026])for(const lag of [0,1]){
   const lo=Date.UTC(y,0,1),hi=Math.min(Date.UTC(y+1,0,1),a.at(-1)[0]+H),days=[];
   for(let t=lo;t<hi;t+=D){
    const z=Array.from({length:23},(_,i)=>m.get(t+i*H)),ex=m.get(t+(23+lag)*H);if(z.some(x=>!x)||!ex||ex[0]>=hi)continue;
    const high=Math.max(...z.map(x=>+x[2])),low=Math.min(...z.map(x=>+x[3])),c=+z.at(-1)[4];
    days.push({t,exec:ex[0],o:+ex[1],ibs:high===low?null:(c-low)/(high-low)});
   }
   for(const policy of ["IBS","LOW_1DAY","ALL_1DAY","ALWAYS_HOLD"]){
    let pos=null;const ev=[];
    const ticket=(a,b,forced)=>{const C=carry(a.exec,b.exec,a.o),gross=b.o/a.o-1;ev.push({s,y,lag,policy,start:a.exec,end:b.exec,pin:a.o,pout:b.o,ibs:a.ibs,forced,gross,turn:1+b.o/a.o,fund:C});};
    for(let i=0;i<days.length;i++){
     const d=days[i],last=i===days.length-1;
     if(policy==="LOW_1DAY"||policy==="ALL_1DAY"){if(!last&&(policy==="ALL_1DAY"||d.ibs!==null&&d.ibs<.10))ticket(d,days[i+1],false);continue;}
     if(pos&&(last||policy==="IBS"&&d.ibs!==null&&d.ibs>.50)){ticket(pos,d,last);pos=null;continue;}
     if(!last&&!pos&&(policy==="ALWAYS_HOLD"||d.ibs!==null&&d.ibs<.10))pos=d;
    }
    trades.push(...ev);
    const gross=sum(ev.map(x=>x.gross)),turn=sum(ev.map(x=>x.turn)),fund=sum(ev.map(x=>x.fund.value)),missing=sum(ev.map(x=>x.fund.miss)),entryBoundary=sum(ev.map(x=>x.fund.bound)),nv=ev.map(x=>x.gross-.0005*x.turn+(missing?0:x.fund.value)),dayDen=days.length-1;
    opt.push({s,y,lag,policy,days:days.length,n:ev.length,exposureFraction:sum(ev.map(x=>(x.end-x.start)/D))/dayDen,grossPct:100*gross,turn,fundPct:missing?null:100*fund,fundingMissingMarks:missing,boundaryFundingPctObserved:100*entryBoundary,priceOnlyNetPct:cost.map(c=>100*(gross-turn*c/1e4)),verifiedFundingNetPct:missing?null:cost.map(c=>100*(gross+fund-turn*c/1e4)),wins5:nv.filter(v=>v>0).length,pf5:nv.some(x=>x<0)?-sum(nv.filter(x=>x>0))/sum(nv.filter(x=>x<0)):null,dropBest5Pct:nv.length?100*(sum(nv)-Math.max(...nv)):null,worstTrade5Bp:nv.length?1e4*Math.min(...nv):null,forced:ev.filter(x=>x.forced).length});
   }
  }
 }
 return {cost,opt,trades};
});
