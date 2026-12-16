// Q38-T29: historical, fixed notional; no broker, orders, promotion or scheduling.
// Inputs and output schema in T29_METHOD_KO.md. Requires unmodified v0.28 baseline.
"use strict";
const T=Date.UTC(2026,3,2), D=86400000, H=3600000, N=257, E=T+N*D;
const rules=[["XAUUSDT","0.001","0.001","1000","5",1765440300000,"TRADIFI_PERPETUAL"],["XAGUSDT","0.001","0.001","100000","5",1767780000000,"TRADIFI_PERPETUAL"],["COPPERUSDT","0.1","0.1","70000","5",1772787600000,"TRADIFI_PERPETUAL"],["CLUSDT","0.01","0.01","50000","5",1775034000000,"TRADIFI_PERPETUAL"],["BZUSDT","0.01","0.01","30000","5",1775034600000,"TRADIFI_PERPETUAL"],["NATGASUSDT","0.1","0.1","300000","5",1775035200000,"TRADIFI_PERPETUAL"],["BTCUSDT","0.001","0.001","120","50",1567965300000,"PERPETUAL"],["ETHUSDT","0.001","0.001","2000","20",1574840700000,"PERPETUAL"],["XPTUSDT","0.001","0.001","600","5",1769767200000,"TRADIFI_PERPETUAL"],["XPDUSDT","0.001","0.001","600","5",1769768100000,"TRADIFI_PERPETUAL"],["QQQUSDT","0.01","0.01","2000","5",1775482200000,"TRADIFI_PERPETUAL"],["SPYUSDT","0.01","0.01","2000","5",1775482800000,"TRADIFI_PERPETUAL"],["IWMUSDT","0.01","0.01","2000","5",1780911000000,"TRADIFI_PERPETUAL"]];
const sy=rules.map(x=>x[0]), day=i=>new Date(T+i*D).toISOString().slice(0,10);
const sum=a=>a.reduce((s,x)=>s+x,0), avg=a=>sum(a)/a.length;
function sd(a){let m=avg(a);return Math.sqrt(sum(a.map(x=>(x-m)**2))/(a.length-1));}
const check=(b,s)=>{if(!b)throw Error(s);}, ix=n=>Array.from({length:n},(_,j)=>j);
const G=[[0,1,2],[3,4,5],[6,7]], G13=[[0,1,2,8,9],[3,4,5],[6,7],[10,11,12]];
function score(y){
 const n=y.length, sigma=sd(y), tail=y.slice().sort((a,b)=>a-b).slice(0,Math.ceil(n*.05));
 let p=0,hi=0,dd=0;for(const x of y){p+=x;hi=Math.max(hi,p);dd=Math.max(dd,hi-p);}
 return {net:100*p,annVol:100*Math.sqrt(365)*sigma,sh:sigma?Math.sqrt(365)*avg(y)/sigma:null,
 dd:100*dd,es:100*avg(tail),exBest:100*(p-Math.max(...y))};
}
function paired(a,b){
 const y=a.map((x,i)=>x-b[i]);check(a.length===b.length,"clock mismatch");
 function bs(k){let seed=380000+k, b=[]; for(let j=0;j<3000;j++){
 let u=0,c=0;while(c<y.length){seed=(Math.imul(1664525,seed)+1013904223)>>>0;
 const m=seed%y.length;for(let i=0;i<k&&c<y.length;i++,c++)u+=y[(i+m)%y.length];}
 b.push(100*u);}b.sort((a,b)=>a-b);return [b[74],b[2924]];}
 return [100*sum(y),...bs(14),...bs(28)];
}
const curve={"sizes":[1000,10000,50000,100000,250000,500000,1000000],"curves":{"BTCUSDT":{"buy":[0.011365,0.011365,0.011375,0.08201,0.40685,0.823005,1.46144],"sell":[0.01136,0.01136,0.011365,0.02183,0.519145,1.077805,1.885505]},"ETHUSDT":{"buy":[0.03611,0.03612,0.131805,0.516815,1.09634,1.558545,2.2398],"sell":[0.03611,0.03611,0.03611,0.03611,0.285315,0.74806,1.59397]},"XAUUSDT":{"buy":[0.01356,0.01356,0.01356,0.01356,0.126655,0.783645,1.92368],"sell":[0.01356,0.01356,0.01356,0.03782,0.67152,1.603075,3.00527]},"XAGUSDT":{"buy":[1.178275,1.178275,1.178275,1.17911,2.12613,2.972125,4.904675],"sell":[1.178275,1.178275,1.178275,1.178275,2.569805,3.611275,5.61589]},"COPPERUSDT":{"buy":[0.93633,2.048555,4.42129,6.226045,13.56099,28.58099,59.00812],"sell":[0.93633,2.50316,3.96885,5.227715,10.826025,24.326425,54.10362]},"CLUSDT":{"buy":[0.6569,0.6569,0.656945,1.025775,1.691025,2.686335,4.795075],"sell":[0.6569,0.656945,0.65699,0.998525,1.641745,2.694715,4.66244]},"BZUSDT":{"buy":[0.60654,0.60654,0.676065,1.17631,2.41939,4.182405,7.38683],"sell":[0.60654,0.60654,0.60665,1.187095,2.12068,3.811905,7.037265]},"NATGASUSDT":{"buy":[1.46951,1.46951,3.22299,5.147395,9.79933,19.130755,38.16138],"sell":[1.46951,1.46951,3.39332,3.915185,8.07399,17.8324,30.802335]}},"batches":8,"first":"2026-12-16T07:06:11.698Z","last":"2026-12-16T07:11:28.005Z","basis":"Binance USDM static book, each direction relative mid, per-size median, spread included fee excluded, all 8 required."};
function analyze(base,expected,raw){
 const K=sy.map(s=>raw[s].k), F=sy.map(s=>raw[s].f);
 const prior=base(K.slice(0,8),F.slice(0,8)), M=prior.matrix;
 check(M.map(x=>x.join(",")).join("\n")===expected.trim().split(/\r?\n/).slice(1).join("\n"),"v3.7 mismatch");
 const P=[],Q=[],R=[],Hr=[],Src=[];
 sy.forEach((s,j)=>{
  const k=K[j],f=F[j],h=raw[s].h, off=j===12?67:j>=10?4:0, dh=j===12?130:60;
  check(k.length===N+1-off&&h.length===(N-dh)*24,"input lengths "+s);
  const p=Array(N+1).fill(null),q=ix(N).map(()=>[]);let nSp=0,miss=0;
  k.forEach((x,i)=>{check(x[0]===T+(off+i)*D&&+x[1]>0&&x[6]===x[0]+D-1,"daily");p[off+i]=+x[1];});
  h.forEach(([tm,x,v],i)=>{check(tm===T+dh*D+i*H&&x>0&&v>=0&&(i%24!==0||p[dh+i/24]===x),"hours "+s);});
  const seen=new Set;
  f.forEach((x,i)=>{const u=Math.round(x.fundingTime/H),dd=u*H-T,d=Math.ceil(dd/D)-1;
   check((!i||x.fundingTime>f[i-1].fundingTime)&&x.symbol===s&&Math.abs(u*H-x.fundingTime)<=2000&&
   Number.isFinite(+x.fundingRate)&&+x.markPrice>0&&["Regular","Special"].includes(x.rateType),"funding "+s);
   if(d<off||d>=N)return;const key=u+"_"+x.rateType;check(!seen.has(key),"dupe");seen.add(key);
   const special=x.rateType==="Special";if(special)nSp++;
   q[d].push([dd/H-24*d,+x.fundingRate*+x.markPrice,special]);
  });
  const iv=j<6||j===8||j===9?4:8;
  for(let d=off+1;d<N;d++) for(let h=iv;h<=24;h+=iv)if(!seen.has((T/H+24*d+h)+"_Regular")){
    check(iv===4&&T+d*D+h*H===Date.UTC(2026,5,24,4),"unexpected gap "+s);miss++;
  }
  check(f.length===[1541,1541,1541,1541,1541,1541,771,771,1541,1541,782,782,573][j],"source count");
  P.push(p);Q.push(q);Hr.push(h);Src.push([s,k.length,f.length,h.length,nSp,miss]);
  R.push(ix(N).map(i=>p[i]===null?null:(p[i+1]-p[i]-sum(q[i].map(x=>x[1])))/p[i]));
 });
 let maxCashError=0;
 function weights(i,g,mode){
  const w=sy.map(()=>0),look=ix(56).map(k=>.94**(55-k));let gvol=[];
  for(const ids of g){
   const z=ids.map(j=>{check(P[j][i-57]!==null&&T+(i-57)*D>rules[j][5],"ineligible "+sy[j]);
    const a=R[j].slice(i-57,i-1);
    return ["EQ","G_EQ","LONG_EQ","LONG_GEQ","BH"].includes(mode)?1:1/Math.max(.005,Math.sqrt(sum(a.map((x,k)=>look[k]*x*x))/sum(look)));});
   ids.forEach((j,k)=>{
     const p=P[j], a=R[j].slice(i-29,i-1), base=Math.sign(sum(a));
     let dir=base;
     if(mode==="PRICE")dir=Math.sign(p[i-1]/p[i-29]-1);
     if(mode==="PRICE_SUM")dir=Math.sign(sum(a.map((_,k)=>p[i-28+k]/p[i-29+k]-1)));
     if(mode==="LC")dir=Math.max(0,base);
     if(mode==="SC")dir=Math.min(0,base);
     if(["LONG","LONG_EQ","LONG_GEQ","BH"].includes(mode))dir=1;
     if(mode==="SHORT")dir=-1;
     if(mode==="EWMA"){const price=p.slice(i-57,i-1);let f=price[0],s=f;for(const x of price){f+=(x-f)*2/9;s+=(x-s)*2/33;}dir=Math.sign(f-s);}
     if(mode==="DON"){const a=p.slice(i-29,i);let sig=0;for(let l=14;l<29;l++){const y=a.slice(l-14,l);if(a[l]>Math.max(...y))sig=1;else if(a[l]<Math.min(...y))sig=-1;}dir=sig;}
     w[j]=dir*z[k]/sum(z);
   });
   const rr=ix(56).map(k=>sum(ids.map(j=>w[j]*R[j][i-57+k])));
   gvol.push(mode==="G_RISK"?1/Math.max(.005,sd(rr)):1);
  }
  g.forEach((ids,b)=>ids.forEach(j=>w[j]*=gvol[b]/sum(gvol)));return w;
 }
 function sim({start=57,mode="CARRY",groups=G,delay=0,skipHoliday=false,scale=null,capital=0,depth=false,cap=false,freq=7,limit=N}={}){
  const ids=groups.flat(),zero=()=>sy.map(()=>0);let q=zero(),q0=zero(),legs=zero(),y=[],cash=0,
   price=0,funding=0,special=0,turn=0,fills=0,fee=0,par=[],gross=0,net=0,ignored=0,clipped=0,unadjusted=0,miss=0,events=0,rebalances=0,byDay=[];
  function change(x,p,j,i,h,terminal=false){
    if(!x)return;const nt=Math.abs(x)*p,buy=x>0;let bps=10;
    if(depth){
     const idx=curve.sizes.findIndex(b=>b>=nt*capital),v=curve.curves[sy[j]][buy?"buy":"sell"][idx];
     if(!Number.isFinite(v)){miss++;return;}bps=5+v;
    }
    if(!terminal){const b=Hr[j][(i-(j===12?130:60))*24+h];check(b&&b[1]===p&&b[2]>0,"nonpositive turnover "+j+" "+i+" "+h);
      par.push([nt*(capital||100000)/b[2],j,i]);}
    fills++;turn+=nt;fee+=nt*bps/1e4;cash-=x*p;return nt*bps/1e4;
  }
  for(let i=start;i<limit;i++){
   const signal=i%7===4; // 2026-04-02 Thursday; index 4 is Monday.
   let reset=(freq===1&&i>=60)||signal, decision=i;
   if(skipHoliday&&i===158)reset=false;
   if(skipHoliday&&i===159){reset=true;decision--;}
   if(mode==="BH"&&rebalances>0)reset=false;
   const a=scale?scale[i]:1;let h=reset?delay:0;
   if(reset){rebalances++;const w=weights(decision,groups,mode);ids.forEach(j=>q0[j]=w[j]/(h?Hr[j][(i-(j===12?130:60))*24+h][1]:P[j][i]));}
   let dayPnl=0,dayTurn=turn;const qs=[];
   ids.forEach(j=>{
    let v=q0[j]*a;const p=P[j][i],ep=h?Hr[j][(i-(j===12?130:60))*24+h][1]:p,p1=P[j][i+1];
    if(capital&&!reset)v=q[j];
    if(capital&&reset){
     const [,step,mn,mx,minNt]=rules[j];
     v=Math.trunc(v*capital/+step)*+step/capital;
     if(cap){
      const hist=[1,2,3,4].map(lag=>Hr[j][(i-60-7*lag)*24+h][2]).sort((a,b)=>a-b);
      const bound=.01*(hist[1]+hist[2])/2;
      if(Math.abs(v-q[j])*capital*ep>bound){
       const x=q[j]+Math.sign(v-q[j])*Math.floor(bound/ep/+step)*+step/capital;
       unadjusted+=Math.abs(v-x)*ep;clipped++;v=x;
      }
     }
     const dq=Math.abs(v-q[j])*capital;
     if(dq>1e-9&&(dq<+mn-1e-9||dq*ep<+minNt-1e-9||dq>+mx)){v=q[j];ignored++;}
    }
    const c=change(v-q[j],ep,j,i,h)||0;
    let A=q[j]*(ep-p)+v*(p1-ep),B=0;
    Q[j][i].forEach(([hour,x,sp])=>{const b=-(hour<=h?q[j]:v)*x;B+=b;events++;if(sp)special+=b;});
    const end=i===limit-1?(change(-v,p1,j,i,0,true)||0):0;
    price+=A;funding+=B;legs[j]+=A+B-c-end;dayPnl+=A+B-c-end;gross+=Math.abs(v)*ep;net+=v*ep;
    qs.push(v);q[j]=v;
   });
   y.push(dayPnl);byDay.push([day(i),a,turn-dayTurn,...qs]);
  }
  if(miss)return {unpriced:miss};const cashError=Math.abs(cash+funding-fee-sum(y));maxCashError=Math.max(cashError,maxCashError);
  check(cashError<1e-9&&Math.abs(sum(legs)-sum(y))<1e-9,"accounting");
  par.sort((x,y)=>x[0]-y[0]);const top=par.at(-1);
  return {y,byDay,stat:{...score(y),price:price*100,fund:funding*100,cost:fee*100,turn,
    gross:gross/y.length,signed:net/y.length,be:turn?1e4*(price+funding)/turn:null,net20:100*(price+funding-.002*turn)},
    part:[fills,ignored,par.length,par.length?100*par[Math.ceil(par.length*.95)-1][0]:null,
     top?100*top[0]:null,top?sy[top[1]]:null,top?day(top[2]):null,par.filter(x=>x[0]>.01).length],
    clipped,unadjusted,special:special*100,legs:legs.map(x=>100*x),events,rebalances};
 }
 const profiles={};
 for(const mode of ["CARRY","PRICE","PRICE_SUM","LC","SC","LONG","SHORT","LONG_EQ","LONG_GEQ","BH","G_EQ","G_RISK","EWMA","DON"]){
   profiles[mode]=sim({mode,groups:mode==="LONG_EQ"||mode==="BH"?[G.flat()]:G});
 }
 profiles.GLOBAL_IV=sim({groups:[G.flat()]});profiles.DAILY=sim({freq:1});
 profiles.CARRY_1H=sim({delay:1});profiles.CARRY_15H=sim({delay:15});profiles.PRICE_15H=sim({delay:15,mode:"PRICE"});
 profiles.NONCRYPTO=sim({groups:G.slice(0,2)});
 const A=profiles.CARRY;
 const err=Math.max(...["CARRY","PRICE","LONG","LONG_GEQ"].map((v,k)=>Math.max(...profiles[v].y.map((x,i)=>Math.abs(x-M[i][[1,2,4,5][k]])))));
 check(err<1e-10,"base path");
 check(Math.max(...A.y.map((x,i)=>Math.abs(x-profiles.LC.y[i]-profiles.SC.y[i])))<1e-10,"sign decomposition");
 const sw=(a,b)=>sum(a.byDay.filter(r=>new Date(r[0]).getUTCDay()===1).map(row=>{
  const r=b.byDay[(Date.parse(row[0])-T)/D-57];return row.slice(3).filter((v,j)=>Math.sign(v)!==Math.sign(r[j+3])).length;
 }));
 const concentration={};for(const k of ["CARRY","PRICE"]){
  const x=profiles[k],w=ix(29).map(i=>100*sum(x.y.slice(3+7*i,10+7*i))),mn={};x.y.forEach((v,i)=>{const y=M[i][0].slice(0,7);mn[y]=(mn[y]||0)+100*v;});
  concentration[k]={legs:x.legs.slice(0,8),bestWeek:day(60+7*w.indexOf(Math.max(...w))),bestWeekPP:Math.max(...w),exBestMonth:x.stat.net-Math.max(...Object.values(mn)),monthly:mn,exThreeWeeks:x.stat.net-sum(w.slice().sort((a,b)=>b-a).slice(0,3))};
 }
 const sizes={},liquidity={};for(const capital of [1e3,1e4,1e5,1e6]){
  const z=sim({capital}),d=sim({capital,depth:true}),x=sim({capital,delay:15});
  sizes[capital]={part:z.part,net:z.stat.net,turn:z.stat.turn,gross:z.stat.gross,snapshot:d.unpriced?{unpriced:d.unpriced}:{net:d.stat.net,cost:d.stat.cost},delayedPart:x.part,delayedNet:x.stat.net};
  const key={start:88,capital}, uncapped=sim(key),limited=sim({...key,cap:true}),curveU=sim({...key,depth:true}),curveL=sim({...key,cap:true,depth:true});
  const compact=(s,c)=>[s.stat.net,s.stat.dd,s.stat.gross,s.stat.turn,s.clipped,s.unadjusted,s.part[7],s.part[4],c.unpriced?null:c.stat.net,c.unpriced||0];
  liquidity[capital]={uncapped:compact(uncapped,curveU),limited:compact(limited,curveL),paired:paired(limited.y,uncapped.y)};
 }
 const targets=(i,key)=>{const a=M.slice(i-57-31,i-57-1).map(x=>x[1]);
   check(a.length===30,"forecast history");
   const down=Math.sqrt(2*avg(a.map(x=>Math.min(x,0)**2))),ew=Math.sqrt(sum(a.map((x,k)=>x*x*.94**(29-k)))/sum(a.map((x,k)=>.94**(29-k))));
   return Math.sqrt(365)*(key==="DOWN"?down:key==="EW"?ew:sd(a));};
 const riskScale=(key)=>{const x=Array(N).fill(1);for(let i=88;i<N;i++){
   const sig=targets(i,key),s=Math.min(1.5,.15/Math.max(.01,sig));
   x[i]=key==="TAIL"?(sig>.30?s:1):key==="WEEK"&&i%7!==4?x[i-1]:s;
 }return x;};
 const y0=M.slice(30).map(x=>x[1]),s0=y0.map((_,i)=>Math.min(1.5,.15/(Math.sqrt(365)*sd(M.slice(i,i+30).map(x=>x[1])))));
 const toy={n:y0.length,average:avg(s0),min:Math.min(...s0),max:Math.max(...s0),unit:score(y0),scaled:score(y0.map((x,i)=>x*s0[i])),constant:score(y0.map(x=>x*avg(s0)))};
 const scales=riskScale("ROLL"),gross=A.byDay.map((row,k)=>sum(row.slice(3).map((x,j)=>Math.abs(x)*P[j][57+k])));
 const flat=(x)=>Array(N).fill(x), mu=avg(scales.slice(88)),matched=avg(scales.slice(88).map((x,i)=>x*gross[31+i]))/avg(gross.slice(31));
 const choices={UNIT:flat(1),FIX75:flat(.75),ROLL:scales,EW:riskScale("EW"),DOWN:riskScale("DOWN"),TAIL:riskScale("TAIL"),WEEK:riskScale("WEEK"),MEAN_POST:flat(mu),GROSS_POST:flat(matched)};
 const risk={}, riskTest={},rpaths={};
 const fixedCal=avg(scales.slice(88,158)), expectedCal=sum(scales.slice(88,158).map((x,k)=>x*targets(88+k,"ROLL")))/sum(ix(70).map(k=>targets(88+k,"ROLL")));
 for(const [name,scale] of Object.entries(choices)){
   const x=sim({start:88,scale});risk[name]=x.stat;rpaths[name]=x.y;
   if(!name.endsWith("_POST"))riskTest[name]=sim({start:158,scale});
 }
 riskTest.CAL_MEAN=sim({start:158,scale:flat(fixedCal)});riskTest.CAL_EXPECTED=sim({start:158,scale:flat(expectedCal)});
 const qlike={};for(const name of ["ROLL","EW","DOWN"]){
   qlike[name]=avg(ix(169).map(k=>{const v=Math.max(.01,targets(88+k,name))**2/365;return Math.log(v)+M[k+31][1]**2/v;}));
 }
 const lead=sim({start:88,scale:scales}),ste=sim({start:88,scale:flat(matched)});check(Math.abs(lead.stat.gross-ste.stat.gross)<1e-10,"gross mismatch");let reduced=0,reducedNetDiff=0,expandedNetDiff=0;
 lead.y.forEach((x,i)=>{if(scales[i+88]<matched){reduced++;reducedNetDiff+=100*(x-ste.y[i]);}else expandedNetDiff+=100*(x-ste.y[i]);});
 const attribution={reduced,reducedNetDiff,expandedNetDiff,priceDelta:lead.stat.price-ste.stat.price,fundingDelta:lead.stat.fund-ste.stat.fund,extraCost:lead.stat.cost-ste.stat.cost};
 const broad={};for(const start of [130,186]){
   const b={};
   for(const [name,g] of Object.entries({EIGHT:G,PLUS_METALS:G13.slice(0,3),PLUS_EQUITY:G.concat([G13[3]]),THIRTEEN:G13,EQUITY_ONLY:[G13[3]],NONCRYPTO:[G13[0],G13[1],G13[3]]})){
     b[name]=sim({start,groups:g,delay:15,skipHoliday:true});
   }
   for(const mode of ["LONG","PRICE","LC","LONG_EQ","BH"])b[mode]=sim({start,groups:mode==="LONG_EQ"||mode==="BH"?[G13.flat()]:G13,delay:15,skipHoliday:true,mode});
   broad[day(start)]={stats:mapStats(b),legs:b.THIRTEEN.legs,special:b.THIRTEEN.special,
    pair13v8:paired(b.THIRTEEN.y,b.EIGHT.y),pair13vLong:paired(b.THIRTEEN.y,b.LONG.y),resets:b.THIRTEEN.rebalances};
 }
 function mapStats(b){return Object.fromEntries(Object.entries(b).map(([k,x])=>[k,x.stat]));}
 const pairs={};for(const [a,b] of [["CARRY","PRICE"],["CARRY","PRICE_SUM"],["PRICE_SUM","PRICE"],["CARRY","G_EQ"],["CARRY","GLOBAL_IV"],["CARRY","SHORT"],["CARRY","LONG"],["CARRY_15H","CARRY"],["DAILY","CARRY"]])pairs[a+"-"+b]=paired(profiles[a].y,profiles[b].y);
 const result={sourceTimeExchangeInfo:'2026-12-16T06:55:24.094Z',scope:'historical development only, not observed fills or CAGR',Src,dates:[day(57),day(N-1)],baseReplayErr:err,maxCashError,
   signSwitches:[sw(A,profiles.PRICE_SUM),sw(profiles.PRICE_SUM,profiles.PRICE),sw(A,profiles.PRICE)],
   development:mapStats(profiles),concentration,pairs,sizes,liquidity,toy,
   scaling:{mu,matched,fixedCal,expectedCal,attribution,qlike,
   risk,riskTest:mapStats(riskTest),pairPost:paired(lead.y,ste.y),
   pairCal:paired(riskTest.ROLL.y,riskTest.CAL_MEAN.y),pairExpected:paired(riskTest.ROLL.y,riskTest.CAL_EXPECTED.y)},broad};
 const matrix=[["date","unit","roll","constantGrossPost","fixed75","ewma","down","tail","weekly","rollingScale"].join(","),...lead.y.map((x,i)=>[day(i+88),...["UNIT","ROLL","GROSS_POST","FIX75","EW","DOWN","TAIL","WEEK"].map(k=>rpaths[k][i].toFixed(9)),scales[i+88].toFixed(8)].join(","))].join("\n")+"\n";
 return {result,matrix};
}

module.exports=analyze;
