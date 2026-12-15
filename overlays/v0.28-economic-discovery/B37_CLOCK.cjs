"use strict";
// node B37_CLOCK.cjs short-result.json 15m-input.json. No network access, no trading.
function lagCheck(events,tape,t0){
 const q=900000,avg=(a,f)=>a.length?a.reduce((s,x)=>s+f(x),0)/a.length:null;
 const outputs=[];
 for(const s in tape){const [bars,f]=tape[s];if(bars.length!==2592||bars.some((b,i)=>b[0]!==t0+i*q||b[6]+1!==t0+(i+1)*q||!(+b[1]>0&&+b[4]>0)))throw Error("quarter-hour data "+s);
 if(f.length!==81||f.some((b,i)=>Math.abs(b[0]-t0-i*32*q)>60000||!(+b[2]>0)))throw Error("funding "+s);}
 const matched=(z,field)=>{
 const a=z.filter(x=>x.e.crowd), c=z.filter(x=>!x.e.crowd);
 const ctrl=t=>c.filter(x=>x.e.stratum===t.e.stratum);
 if(a.some(t=>!ctrl(t).length))throw Error("unmatched stratum");
 const net=avg(a,x=>x[field]),reference=avg(a,x=>avg(ctrl(x),v=>v[field]));
 return {total:z.length,crowd:a.length,all:avg(z,x=>x[field]),net,reference,delta:net-reference};
 };
 for(const [wait,hold] of [[1,1],[1,16],[1,32],[4,32],[8,32]]){
 const z=[];
 for(const e of events){
  const [bars,f]=tape[e.s],a=(e.i+1)*4+wait,b=a+hold;
  if(b>=bars.length)continue;
  const E=+bars[a][1],X=+bars[b][1];
  const cash=f.reduce((s,x,j)=>s+(32*j>a&&32*j<=b?+x[1]*+x[2]:0),0);
  const gross=1e4*e.d*(1-X/E+cash/E),cost=5*(1+X/E);
  if(wait===4&&hold===32&&Math.abs(gross-cost-e.now.rev)>1e-8)throw Error("1h reference and 15m disagree");
  z.push({e,rev:gross-cost,stress:gross-2*cost,trend:-gross-cost});
 }
 const byDay=Array(27).fill(0);const mu=avg(z,x=>x.rev);
 for(const x of z)byDay[Math.floor((x.e.i+1)/24)]+=(x.rev-mu)/z.length;
 const g=k=>byDay.slice(k).reduce((s,v,i)=>s+v*byDay[i],0);
 const se=Math.sqrt(27/26*(g(0)+2*(2*g(1)+g(2))/3));
 const removeBestDay=Math.min(...Array.from({length:27},(_,i)=>avg(z.filter(x=>Math.floor((x.e.i+1)/24)!==i),v=>v.rev)));
 outputs.push({waitMin:wait*15,holdMin:hold*15,allNominal95:[mu-1.96*se,mu+1.96*se],worstLeaveOneDayOut:removeBestDay,matchedCommon258:matched(z.filter(x=>x.e.later),"rev"),reversal:matched(z,"rev"),reversalStress:matched(z,"stress"),continuation:matched(z,"trend")});
 }
 return outputs;
}
const hashes={"BTCUSDT":"117543d34cff75d4e86d1ebb24784828664799d3f98ef4643338e98cd904de2a","ETHUSDT":"64023ee1c549d4c09e953f3df58ed14ebeaaa9058f40002d9b405cb01469a3e2","BNBUSDT":"186790a0d19d7dc74940bd5392efc9829dd0498b420f0d46b223693ac70b15a5","SOLUSDT":"d356cadb7a31a04d87431cc4688b8c7fcd988bfbb4abe3f492674be8b17abf06","XRPUSDT":"8c1db8b49e46d7120c285d85bb4347e664d845ca3cadb37f711c5476e447959b","ADAUSDT":"2f407e8adb7ee1f24995fc7703fa19dd64d1e252baebd46457ef392013251f60"};
if(typeof require==="function"&&require.main===module){
 const fs=require("node:fs"),sha=x=>require("node:crypto").createHash("sha256").update(JSON.stringify(x)).digest("hex");
 const [ev,src]=process.argv.slice(2),events=JSON.parse(fs.readFileSync(ev,"utf8")).six.eventRows,tape=JSON.parse(fs.readFileSync(src,"utf8"));
 if(sha(events.map(e=>[e.s,e.i,e.d,e.crowd]))!=="135eafa933c79d2223ea6dbd732fa174a67c0dda6953385b268e1f476f9cf3aa")throw Error("event panel differs");
 for(const s of Object.keys(hashes))if(sha(tape[s])!==hashes[s])throw Error("raw source differs: "+s);
 console.log(JSON.stringify(lagCheck(events,tape,1794960000000),null,2));
}
