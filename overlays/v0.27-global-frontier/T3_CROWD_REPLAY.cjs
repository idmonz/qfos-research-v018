const HASHES={
 BTCUSDT:"c748b62c65e8e63522255c40f7cbadab119518744b9a883abfbe4748d180a282",
 ETHUSDT:"f17c8f27d34efa65b7986711b0bcacae3b81465fd7b7928cedbe378b6bcc17d4"
};
function crowd(data,sha){
 const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
 const med=a=>{const b=[...a].sort((x,y)=>x-y);return (b[b.length/2]+b[b.length/2-1])/2;};
 const all=[];
 for(const s of Object.keys(HASHES)){
  const [spot,perp,oi,fund]=data[s];
  if(sha(JSON.stringify(data[s]))!==HASHES[s]||spot.length!==648||perp.length!==648||oi.length!==648||fund.length!==81)throw Error("wrong vintage "+s);
  const ret=perp.map(k=>+k[4]/+k[1]-1),basis=perp.map((k,i)=>+k[4]/+spot[i][4]-1);
  let old=-20;
  for(let i=24;i<=637;i++){
   const k=perp[i],d=Math.sign(ret[i]),vol=+k[7];
   if(i-old<8||Math.abs(ret[i])<Math.sqrt(mean(ret.slice(i-24,i).map(x=>x*x)))||vol<=med(perp.slice(i-24,i).map(x=>+x[7]))||d*(2*+k[10]-vol)<=0)continue;
   old=i;
   const last=fund.filter(x=>x[0]<=k[6]).at(-1);
   const t=+oi[i][1]>+oi[i-4][1]&&last&&d*+last[1]>0&&d*(basis[i]-med(basis.slice(i-24,i)))>0;
   function value(delay,perSide){
    const tin=perp[i+2+delay],tout=perp[i+10+delay], E=+tin[1],X=+tout[1];
    const px=1e4*d*(1-X/E),f=1e4*d*fund.filter(x=>x[0]>tin[0]&&x[0]<=tout[0]).reduce((a,x)=>a+(+x[1])*(+x[2]),0)/E;
    const c=perSide*(1+X/E);
    return {price:px,funding:f,cost:c,net:px+f-c};
   }
   all.push({s,i,day:Math.floor((i+2)/24),layer:s+":"+d,t,base:value(0,5),stress:value(0,10),delay:i+11<648?value(1,5):null});
  }
 }
 function stats(rows,variant){
  const use=rows.filter(x=>x[variant]);const t=use.filter(x=>x.t),c=use.filter(x=>!x.t);
  const strata=[...new Set(t.map(x=>x.layer))].map(l=>{
   const a=t.filter(x=>x.layer===l),b=c.filter(x=>x.layer===l);
   if(!b.length)throw Error("missing matched controls");
   return {layer:l,nTarget:a.length,nComparison:b.length,comparison:mean(b.map(x=>x[variant].net)),target:mean(a.map(x=>x[variant].net))};
  });
  const m=Object.fromEntries(["price","funding","cost","net"].map(k=>[k,mean(t.map(x=>x[variant][k]))]));
  const control=strata.reduce((x,y)=>x+y.comparison*y.nTarget/t.length,0);
  const delta=m.net-control, z=Array(27).fill(0);
  for(const a of use){
   const g=strata.find(s=>s.layer===a.layer);
   if(!g)continue;
   const e=a[variant].net-g.comparison;
   z[a.day]+=(a.t ? e-delta : -e*g.nTarget/g.nComparison)/t.length;
  }
  const gamma=k=>z.slice(k).reduce((s,x,j)=>s+x*z[j],0);
  const se=Math.sqrt(27/26*(gamma(0)+2*(2/3*gamma(1)+1/3*gamma(2))));
  return {target:t.length,others:c.length,components:m,unmatchedMean:mean(c.map(x=>x[variant].net)),matchedMean:control,delta,strata,nominal_hac2_95bp:[delta-1.96*se,delta+1.96*se]};
 }
 const best=all.filter(x=>x.t).reduce((a,b)=>a.base.net>b.base.net?a:b);
 return {authority:0,base:stats(all,"base"),stress:stats(all,"stress"),delay:stats(all,"delay"),excludeBest:stats(all.filter(x=>x!==best),"base"),
   best:{symbol:best.s,offset:best.i,bp:best.base.net}};
}
if(typeof require==='function'&&require.main===module){
 const data=JSON.parse(require('node:fs').readFileSync(process.argv[2],"utf8"));
 console.log(JSON.stringify(crowd(data,s=>require('node:crypto').createHash('sha256').update(s).digest("hex")),null,2));
}
