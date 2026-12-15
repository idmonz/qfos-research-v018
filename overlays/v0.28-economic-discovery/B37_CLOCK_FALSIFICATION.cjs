"use strict";
// No network. Input schema and date contracts in B37_CLOCK_FALSIFICATION.json
function evaluate(lines,P,F){
 const T=Date.UTC(2025,0,1),q=900000;
 const mu=(a,f)=>a.reduce((s,x)=>s+f(x),0)/a.length;
 const groups=lines.map(row=>{
  const [stamp,leg,ref]=row.split(","),t=Date.UTC(+stamp.slice(0,4),+stamp.slice(4,6)-1,+stamp.slice(6,8),+stamp.slice(8,10));
  const a=(t-T)/q,sides=leg.match(/[A-Z]+[+-]/g);
  const score=(wait,hold)=>{
   const rows=sides.map(r=>{
    const s=r.slice(0,-1),d=r.endsWith("+")?1:-1, u=a+wait,v=u+hold,p=P[s],z=F[s];
    if(p.length!==35060||z.length!==1096)throw Error(s);
    const E=p[u],X=p[v],j=Math.floor(u/32)+1;
    const carry=32*j<=v?1e4*d*z[j]/E:0,price=1e4*d*(1-X/E),cost=5*(1+X/E);
    return {price,carry,cost,net:price+carry-cost,stress:price+carry-2*cost};
   });
   return Object.fromEntries(["price","carry","cost","net","stress"].map(k=>[k,mu(rows,r=>r[k])]));
  };
  if(a+36<P.BTC.length&&Number(score(4,32).net.toFixed(4)).toFixed(2)!==ref)throw Error("reference: "+stamp);
  return {t,n:sides.length,early:score(1,16),later:score(4,16)};
 });
 const stats=k=>{
  const net=mu(groups,x=>x[k].net),z=Array(53).fill(0);
  for(const x of groups)z[Math.floor((x.t-T)/604800000)]+=(x[k].net-net)/groups.length;
  const se=Math.sqrt(53/52*z.reduce((s,x)=>s+x*x,0));
  return {price:mu(groups,x=>x[k].price),funding:mu(groups,x=>x[k].carry),net,stress:mu(groups,x=>x[k].stress),nominal95:[net-1.96*se,net+1.96*se],exBest:(net*groups.length-Math.max(...groups.map(x=>x[k].net)))/(groups.length-1)};
 };
 return {groups:groups.length,legs:groups.reduce((s,x)=>s+x.n,0),early:stats("early"),later:stats("later")};
}
function aligned(P,F,D){
 const avg=a=>a.reduce((s,v)=>s+v,0)/a.length;
 const med=a=>{const b=a.slice().sort((x,y)=>x-y);return (b[11]+b[12])/2;};
 const shots=[],legacy=[];
 for(const s of Object.keys(D)){
  const p=P[s],f=F[s],d=D[s];let last=-99;
  const r=d.map(b=>b[1]/b[0]-1);
  for(let i=24;i<d.length-10;i++){
   const z=Math.sign(r[i]),v=d[i][2];
   if(!z||Math.abs(r[i])<Math.sqrt(avg(r.slice(i-24,i).map(x=>x*x)))||v<=med(d.slice(i-24,i).map(x=>x[2]))||z*(2*d[i][3]-v)<=0)continue;
   const u=(i+1)*4+1,exit=u+16,j=Math.floor(u/32)+1;
   const px=1e4*z*(1-p[exit]/p[u]),cash=32*j<=exit?1e4*z*f[j]/p[u]:0,cost=5*(1+p[exit]/p[u]);
   const x={s,i,net:px+cash-cost,stress:px+cash-2*cost};shots.push(x);
   if(i-last>=8){legacy.push(x);last=i;}
  }
 }
 shots.sort((a,b)=>a.i-b.i);const groups=[];
 for(const x of shots){const g=groups.at(-1);if(!g||x.i-g[0].i>=26)groups.push([x]);else if(x.i===g[0].i)g.push(x);}
 const compute=z=>({clusters:z.length,legs:z.flat().length,net:avg(z.map(g=>avg(g.map(x=>x.net)))),stress:avg(z.map(g=>avg(g.map(x=>x.stress))))});
 return {perSymbol8h:compute(legacy.map(x=>[x])),global26h:compute(groups)};
}
if(typeof require==="function"&&require.main===module){
const fs=require("node:fs"), [csv,src]=process.argv.slice(2),rows=fs.readFileSync(csv,"utf8").split(/\r?\n/).filter(s=>s.startsWith("2025")),srcObj=JSON.parse(fs.readFileSync(src,"utf8"));
const [p,f,d]=srcObj.v2025;
console.log(JSON.stringify({existingCohort:evaluate(rows,p,f),v2025:aligned(p,f,d),recent:aligned(...srcObj.recent)},null,2));}
