export default (function leadTest(windows){
const costs=[0,.5,2,5],sum=x=>x.reduce((a,b)=>a+b,0),out=[],rows=[];
for(const symbol of ["BTCUSDT","ETHUSDT"]){
const groups=windows.filter(x=>x.symbol===symbol&&x.stop==="end covered"&&x.d.every((v,i)=>!i||v.a===x.d[i-1].a+1&&v.T>=x.d[i-1].T)).sort((a,b)=>a.t-b.t);
const windowsRows=groups.map(w=>{const b=Array.from({length:60},()=>({first:null,signed:0}));for(const z of w.d){const i=Math.floor((z.T-w.t)/5000);if(i<0||i>=60)throw Error("bad window time");const a=b[i];if(!a.first)a.first={p:+z.p,t:z.T};a.signed+=(z.m?-1:1)*+z.p*+z.q;}
const r=[];for(let i=0;i<58;i++){const a=b[i],p=b[i+1].first,q=b[i+2].first;if(!p||!q||!a.first||p.t-(w.t+(i+1)*5000)>1000||q.t-(w.t+(i+2)*5000)>1000)continue;
r.push({symbol,t:w.t,i,endSignal:w.t+(i+1)*5000,x:a.signed/1e5,pin:p.p,pout:q.p,entry:p.t,exit:q.t,y:1e4*(q.p/p.p-1),turn:1+q.p/p.p});}return{t:w.t,r};});
const boundary=Date.UTC(2026,11,17),cal=windowsRows.filter(w=>w.t<boundary).flatMap(x=>x.r),test=windowsRows.filter(w=>w.t>=boundary).flatMap(x=>x.r);
const slope=sum(cal.map(x=>x.x*x.y))/sum(cal.map(x=>x.x*x.x));if(!Number.isFinite(slope))throw Error("slope unidentifiable");const y2=sum(test.map(x=>x.y*x.y));
const q=mods=>Object.fromEntries(Object.entries(mods).map(([name,fn])=>[name,costs.map(c=>{const pl=test.map(r=>{const v=fn(r);return v*r.y-Math.abs(v)*r.turn*c;});return{cost:c,n:test.filter(r=>fn(r)).length,sumBp:sum(pl),byWindow:Object.fromEntries(windowsRows.filter(x=>x.t>=boundary).map(w=>[new Date(w.t).toISOString(),sum(pl.filter((_,i)=>test[i].t===w.t))]))};})]));
out.push({symbol,nTrain:cal.length,nTest:test.length,slopeBpPer100k:slope,heldR2vsZero:1-sum(test.map(r=>(r.y-slope*r.x)**2))/y2,returnPerTradeReference:"5s interval first trade to next interval first trade",controls:q({CALIBRATED:r=>Math.sign(slope*r.x),FLOW:r=>Math.sign(r.x),REVERSE:r=>-Math.sign(r.x),LONG:()=>1,CASH:()=>0})});
rows.push(...cal.map(x=>({...x,partition:"fit"})),...test.map(x=>({...x,partition:"held"})));
}
return{out,rows};});
