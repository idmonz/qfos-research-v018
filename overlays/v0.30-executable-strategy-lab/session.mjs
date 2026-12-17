export default (function session(pages){
const H=36e5,D=24*H,Q=H/4,costs=[0,2,5,10,20], sy=["BTCUSDT","ETHUSDT"], clocks=[10,10.25,11,12],fmt=new Intl.DateTimeFormat("en-US",{timeZone:"America/New_York",hour:"numeric",hourCycle:"h23"});
const req=(c,m)=>{if(!c)throw Error(m)},mean=a=>a.reduce((s,v)=>s+v,0)/a.length,sum=a=>a.reduce((s,v)=>s+v,0),records=[],coverage=[];
for(const symbol of sy)for(const y of [2025,2026]){
 const lo=Date.UTC(y,8,1),hi=Date.UTC(y,10,30),subset=(k)=>pages.filter(x=>x.sym===symbol&&x.y===y&&x.k===k).sort((a,b)=>a.t-b.t).flatMap(x=>x.data??[]);
 const [fq,ss,ff]=["q","s","f"].map(subset);
 for(const [a,step] of [[fq,Q],[ss,H]]) req(a.length===(hi-lo)/step&&a.every((b,i)=>b[0]===lo+step*i&&b[6]===b[0]+step-1&&+b[1]>0&&+b[4]>0&&+b[7]>0),"bar coverage "+symbol+y);
 const F=new Map(ff.map(x=>[Math.round(x.fundingTime/H)*H,x]));
 req(F.size===(hi-lo)/(8*H)&&ff.every(x=>x.symbol===symbol&&Math.abs(x.fundingTime-Math.round(x.fundingTime/H)*H)<1000&&Number.isFinite(+x.fundingRate)),"funding coverage "+symbol+y);
 const at=t=>fq[(t-lo)/Q], st=t=>ss[(t-lo)/H], h=[], flags={days:0,missingMarks:0,boundaries:0};
 for(let d=lo;d<hi;d+=D){
  const wd=new Date(d).getUTCDay();if(wd===0||wd===6)continue;
  const t=[d+13*H,d+14*H].find(z=>+fmt.format(new Date(z))===9);req(t,"NY clock");
  const s=st(t),fp=[0,1,2,3].map(i=>at(t+i*Q)), spotV=+s[7],perpV=sum(fp.map(x=>+x[7]));
  const spotSide=Math.sign(+s[4]-+s[1]),perpSide=Math.sign(+fp[3][4]-+fp[0][1]);
  if(h.length>=20){
   const vols=h.slice(-20), sg=spotV>mean(vols.map(x=>x[0]))?spotSide:0, pg=perpV>mean(vols.map(x=>x[1]))?perpSide:0;
   const rec={date:new Date(d).toISOString().slice(0,10),symbol,y,signalTime:t+H,spot:sg,perp:pg,mom:perpSide,ungatedSpot:spotSide,fills:{}};
   for(const n of clocks)for(const mode of ["exit13","hold2h"]){
    const start=t+(n-9)*H,end=mode==="exit13"?t+4*H:start+2*H,pin=+at(start)[1],pout=+at(end)[1];req(pin>0&&pout>0,"invalid execution clock");
    let fund=0,bound=0,missing=false,boundMissing=false;
    for(let k=Math.ceil(start/H)*H;k<=end;k+=H){
     if(k%(8*H)!==0)continue;const f=F.get(k);req(f,"funding gap");
     const has=f.markPrice!==""&&f.markPrice!=null&&+f.markPrice>0,mark=has?+f.markPrice:+at(k)[1], amt=-(+f.fundingRate)*mark/pin;
     if(k===start){bound+=amt;boundMissing||=!has;flags.boundaries++;}
     else if(k<end){fund+=amt;missing||=!has;if(!has)flags.missingMarks++;}
    }
    rec.fills[n+"_"+mode]={start,end,pin,pout,ret:pout/pin-1,turn:1+pout/pin,fund,bound,missing,boundMissing};
   }
   flags.days++; records.push(rec);
  }h.push([spotV,perpV]);
 }
 coverage.push({symbol,y,q:fq.length,s:ss.length,f:ff.length,...flags});
}
function ci(a,b=5){let x=23688,r=[],L=a.length;for(let j=0;j<1200;j++){let z=0;for(let k=0;k<L;k+=b){x=(Math.imul(x,1664525)+1013904223)>>>0;const i=x%L;for(let q=0;q<Math.min(b,L-k);q++)z+=a[(i+q)%L];}r.push(z*100);}r.sort((a,b)=>a-b);return[r[29],r[1169]];}
const stats=(rows,key,k,cb=5)=>{const x=rows.map(r=>{const f=r.fills[k],z=r[key];return {p:z*f.ret,f:z*f.fund,b:z*f.bound,t:Math.abs(z)*f.turn,z,missing:!!z&&f.missing,boundMissing:!!z&&f.boundMissing}}),gross=sum(x.map(v=>v.p)),fund=sum(x.map(v=>v.f)),bound=sum(x.map(v=>v.b)),turn=sum(x.map(v=>v.t)),n=x.filter(x=>x.z).length;
const daily=x.map(v=>v.p+v.f-cb/1e4*v.t),s=sum(daily);let nav=0,peak=0,dd=0;for(const q of daily){nav+=q;peak=Math.max(nav,peak);dd=Math.max(dd,peak-nav);}
return {n,grossPct:gross*100,fundPct:fund*100,boundPct:bound*100,missingInterior:x.filter(v=>v.missing).length,missingBoundary:x.filter(v=>v.boundMissing).length,turn,breakEvenBp:turn?(gross+fund)*1e4/turn:null,netPct:costs.map(c=>100*(gross+fund-c/1e4*turn)),dropBest5Pct:100*(s-Math.max(...daily)),mdd5Pct:100*dd,ci5Pct:ci(daily),strictMeasured5Pct:x.some(v=>v.missing)?null:s*100};};
const cells=[],paired=[];
for(const symbol of sy)for(const y of [2025,2026]){
 const rows=records.filter(x=>x.symbol===symbol&&x.y===y);
 for(const key of ["spot","perp","mom"])for(const mode of ["exit13","hold2h"])for(const clock of clocks)cells.push({symbol,y,signal:key,mode,clock,...stats(rows,key,clock+"_"+mode)});
 for(const key of ["spot","perp"])for(const mode of ["exit13","hold2h"])for(const clock of clocks.slice(1)){
 const a=rows.map(r=>{const g=r.fills[clock+"_"+mode],f=r.fills["10_"+mode],z=r[key];return z*(g.ret+g.fund-f.ret-f.fund)-.0005*Math.abs(z)*(g.turn-f.turn);});
 paired.push({symbol,y,signal:key,mode,clock,base:10,delta5Pct:sum(a)*100,ci5Pct:ci(a)});
 }
}
return {records,coverage,cells,paired,costs};
});
