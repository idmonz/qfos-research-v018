"use strict";
// Research-only; no connection to trading APIs. Node >= 18. No credentials.
// Usage: node B37_CROWD_REPLAY.cjs short in.json out.json [--projection]
// Input is an object keyed by symbol. See B37_CROWD_RECEIPT.json for exact schema.
// --projection permits short OI placeholder [] + fixed classifier bits; NOT raw-vintage OI replay.
const cfg={"B":1704067200000,"T":1794960000000,"H":3600000,"S":["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","ADAUSDT"],"E":1797292800000}, hash={"short":{"BTCUSDT":"c748b62c65e8e63522255c40f7cbadab119518744b9a883abfbe4748d180a282","ETHUSDT":"f17c8f27d34efa65b7986711b0bcacae3b81465fd7b7928cedbe378b6bcc17d4","BNBUSDT":"be1d4e5534b34cd23f3ad3b86d04f76c35bf6aa65fb407236ad752a2d9071ccc","SOLUSDT":"257643c15607173a033dc01d08fec87cd26ead76952108debed0821a39934fba","XRPUSDT":"59352b04ee1de854a09ca92784c242b05c1be73fc201aab7022c3f5668fa43e2","ADAUSDT":"635d1727305cdca633773f3b624521b4c3792f1d285d0d1af93dfb0a12f3ed52"},"long":{"BTCUSDT":"997fe957b1644a2a363d9367fdf15642812d416339524987be763e45756dfcff","ETHUSDT":"37e9fa957d48d4fb4c4fb138b46cc93122fac8a9d27dd96e49d3e34ecb318f14","BNBUSDT":"d17fc0a3c4542a5d6297ac877288c0907efb7a92db486672c9a41dfae9f7a740","SOLUSDT":"e0090a9c57b5f3359e13619bd584c20ee8fa3add7ff8ce6c964ba0f4aa2282fb","XRPUSDT":"675e191dfd7ca51279252018f538bdbaf8d4e72b0d784ab9420f6d0b3385eb73","ADAUSDT":"7ff325775ac98fea82505bb12e5faf4a2885b9760ecde2a393c8edd7649b6aed"}}, partial={"BTCUSDT":"d07a0d90c52f8c325557c8fd3b4370db7c992afa52a74f4dc0143d75e2454d4d","ETHUSDT":"932c3614826faed2c95520734f10eaea8755e79e0a1daea25711c239c1fedacf","BNBUSDT":"bbdbdae5b657e4eac778b1511a5db2e86da24003c4cd8eaffecd02463aa35b22","SOLUSDT":"2174fb6cd21b4eacaf1127bc7c48a1522506a1a389fb6419c2f39d3c75636558","XRPUSDT":"5490a6b30ca03f40b05eda987a2da46e524eb19122158ec446cd735d04756d9f","ADAUSDT":"0040c3d9a8f973bcdeb04b056aa9ae1681fd0978720e8fa9f633216527dde8e0"}, mask={"BTCUSDT":["0d0fff9801efdf00f1e0050003fe4001fdf6fffbe03ff7c007fffe3f01e787ff07fffc1e3fc0ff818602de1fffe7ff8e0ffc7c01ffa01ff8201fe3f007f48071fbf040fbffe0f800347bc02de180bf87c7","0687ffcc00f7ef8078f0028001ff2000fefb7ffdf01ffbe003ffff1f80f3c3ff83fffe0f1fe07fc0c3016f0ffff3ffc707fe3e00ffd00ffc100ff1f803fa4038fdf8207dfff07c001a3de016f0c05fc3e3"],"ETHUSDT":["0fffe7ffa7007f9000300c3f9fbcf810fe11fffef03f6f8007e7081f34ffffffc7fffc003f1ffe1ff6001fc7fc3ff8307c3ffe16d8001fff2043e300810ff80f0df003827e0f3f3f07ff803d7fe201e11e","07fff3ffd3803fc80018061fcfde7c087f08ffff781fb7c003f3840f9a7fffffe3fffe001f8fff0ffb000fe3fe1ffc183e1fff0b6c000fff9021f1804087fc0786f801c13f079f9f83ffc01ebff100f08f"],"BNBUSDT":["01e01a0014e7df8000387e000050187ff83fcff8f83fe38005fe000001ff0ff8107efde03ff81f9fc0003f0c007fffbfe3f83eff1f0020e4ff8fc0001ffc00000fc3fc200000601fbfc00303de0f6fc000","00f00d000a73efc0001c3f0000280c3ffc1fe7fc7c1ff1c002ff000000ff87fc083f7ef01ffc0fcfe0001f86003fffdff1fc1f7f8f8010727fc7e0000ffe000007e1fe100000300fdfe00181ef07b7e000"],"SOLUSDT":["02fe001f81f87ef8781010c03c07080c303c3f7f6d7f078000017e1fb0063cffc3df858007fcff1ec3de1c07fc33ffff1e07ff001f7e10782e18c001cf0f96bc3fc07ffdffbff9fc000100000f60000014","017f000fc0fc3f7c3c0808601e038406181e1fbfb6bf83c00000bf0fd8031e7fe1efc2c003fe7f8f61ef0e03fe19ffff8f03ff800fbf083c170c6000e787cb5e1fe03ffeffdffcfe0000800007b000000a"],"XRPUSDT":["03fe000d63fffdfe87861cfe3f8f0614003c1f87fe1fdfc007c7003cffe000fffeb794e01f7fffff025e1c469c13fe1e3ffdfc000000033e7cf1800f8000c1bc03fc1bfff83de3fe007c807c17fe1fff07","01ff0006b1fffeff43c30e7f1fc7830a001e0fc3ff0fefe003e3801e7ff0007fff5bca700fbfffff812f0e234e09ff0f1ffefe000000019f3e78c007c00060de01fe0dfffc1ef1ff003e403e0bff0fff83"],"ADAUSDT":["01ffd3878307fffffbda0fffef87047fe0031f0e407fcf801ef80e1e3a00fe01461ff8000ff7f87fc01c1005ffe87f00fc0607e3c7a1c1fc000fc0007c201e0f01807fc3cfff3cf0000f3ffe0fed7ffffc","00ffe9c3c183fffffded07fff7c3823ff0018f87203fe7c00f7c070f1d007f00a30ffc0007fbfc3fe00e0802fff43f807e0303f1e3d0e0fe0007e0003e100f0780c03fe1e7ff9e7800079fff07f6bffffe"]};
function panel(data,source,mode="long",only=6){
 const names=source.S.slice(0,only), h=3600000, long=mode==="long", start=long?source.B:source.T, n=long?25248:648;
 const mean=v=>v.length?v.reduce((x,y)=>x+y,0)/v.length:null;
 const mapmean=(v,f)=>mean(v.map(f));
 const med=v=>{const a=[...v].sort((x,y)=>x-y);return (a[11]+a[12])/2;};
 const signals=[],next=Object.fromEntries(names.map(s=>[s,-1])), legacy=[];
 for(const s of names){
  const [sp,p,oi,f]=data[s];
  for(const a of [sp,p])if(a.length!==n||a.some((x,i)=>x[0]!==start+i*h||x[6]!==x[0]+h-1||!(+x[4]>0&&+x[1]>0&&+x[2]>=Math.max(+x[1],+x[4])&&+x[3]<=Math.min(+x[1],+x[4])&&+x[7]>=0&&+x[10]>=0&&+x[10]<=+x[7])))throw Error("OHLC "+s);
  if(!long&&!source.projection&&(oi.length!==n||oi.some((x,i)=>x[0]!==start+i*h||!(+x[1]>0))))throw Error("OI "+s);
  if(f.length!==n/8||f.some((x,i)=>Math.abs(x[0]-start-8*i*h)>60000||!(+x[2]>0)||!Number.isFinite(+x[1])))throw Error("funding "+s);
  const r=p.map(k=>+k[4]/+k[1]-1), vol=p.map(k=>+k[7]), b=p.map((k,i)=>+k[4]/+sp[i][4]-1);
  for(let i=24;i<n-(long?27:10);i++){
   const d=Math.sign(r[i]),q=vol[i];
   if(!d||Math.abs(r[i])<Math.sqrt(mapmean(r.slice(i-24,i),z=>z*z))||q<=med(vol.slice(i-24,i))||d*(2*+p[i][10]-q)<=0)continue;
   const st=start+(i+1)*h, fd=f[Math.floor(i/8)],fundSat=d*(+fd[1])>0;
   const basisSat=d*(b[i]-med(b.slice(i-24,i)))>0, flowSat=d*(2*+sp[i][10]-+sp[i][7])>0;
   const isCrowd=lag=>!long&&(source.projection?Boolean((parseInt(source.projection[s][lag][i>>2],16)>>(3-i%4))&1):+oi[i-lag][1]>+oi[i-lag-4][1])&&fundSat&&basisSat;
   const value=(wait,hold,raw=false)=>{
    const a=i+1+wait,z=a+hold;if(z>=n)return null;
    const E=+p[a][1],X=+p[z][1],price=1e4*d*(1-X/E),cost=5*(1+X/E);
    let fm=0;
    for(let j=Math.max(0,Math.floor(a/8));j<=Math.floor(z/8);j++){
     const k=f[j],t=raw?k[0]:start+8*j*h;
     if(t>p[a][0]&&t<=p[z][0])fm+=(+k[1])*(+k[2]);
    }
    const funding=1e4*d*fm/E, gross=price+funding;
    return {price,funding,cost,rev:gross-cost,cont:-gross-cost,rev20:gross-2*cost,cont20:-gross-2*cost};
   };
   const evt={s,i,st,d,stratum:s+":"+d,crowd:isCrowd(0),lagged:isCrowd(1),basisSat,fundSat,flowSat,now:value(1,8),later:value(2,8)};
   if(long){evt.day=value(1,24);evt.lateDay=value(2,24);}
   if(!long&&i>=next[s]){legacy.push({...evt,raw:value(1,8,true),rawLate:value(2,8,true)});next[s]=i+8;}
   signals.push(evt);
  }
 }
 signals.sort((a,b)=>a.i-b.i);
 const groups=[];for(const e of signals){let g=groups.at(-1);if(!g||e.i-g[0].i>=26){g=[e];groups.push(g);}else if(e.i===g[0].i)g.push(e);}
 const metrics=["price","funding","cost","rev","cont","rev20","cont20"];
 function stats(a,k="now"){return Object.fromEntries(metrics.map(m=>[m,mapmean(a,x=>x[k][m])]));}
 function matched(aa,clock="now",predicate="crowd"){
  const a=aa.filter(x=>x[clock]);const t=a.filter(x=>x[predicate]),others=a.filter(x=>!x[predicate]);
  const by=Object.fromEntries([...new Set(t.map(x=>x.stratum))].map(s=>[s,others.filter(x=>x.stratum===s)]));
  const have=t.filter(x=>by[x.stratum].length);
  const control=mapmean(have,x=>mapmean(by[x.stratum],y=>y[clock].rev));
  const target=mapmean(have,x=>x[clock].rev);
  return {n:a.length,all:stats(a,clock),targetN:t.length,matchedN:have.length,days:new Set(have.map(x=>Math.floor(x.st/(24*h)))).size,target,control,delta:target-control};
 }
 if(!long){
  const top=legacy.filter(x=>x.crowd).sort((a,b)=>b.now.rev-a.now.rev)[0];
  const use=groups.flat();
  return {legacy:matched(legacy,"raw"),legacyLate:matched(legacy,"rawLate"),aligned:matched(legacy),alignedLate:matched(legacy,"later"),oiLag:matched(legacy,"now","lagged"),alignedExTop:matched(legacy.filter(x=>x!==top)),concurrent26h:{n:groups.length,rawNames:use.length,mean:mapmean(groups,g=>mapmean(g,x=>x.now.rev)),matched:matched(use)},eventRows:legacy};
 }
 const blocks=groups.map(g=>({t:g[0].st,legs:g.length,now:stats(g),later:stats(g,"later"),day:stats(g,"day"),lateDay:stats(g,"lateDay")}));
 const cut=Date.UTC(2024,0,1), w=7*24*h, nWeeks=Math.ceil((source.T-cut)/w);
 const dist=(a,clock,m)=>{
   const z=mapmean(a,u=>u[clock][m]),sums=Array(nWeeks).fill(0);
   for(const u of a)sums[Math.floor((u.t-cut)/w)]+=u[clock][m]-z;
   const se=Math.sqrt(nWeeks/(nWeeks-1)*sums.reduce((s,x)=>s+x*x,0))/a.length;
   const sorted=a.map(u=>u[clock][m]).sort((x,y)=>x-y);
   return {mean:z,clusterSe:se,nominal95:[z-1.96*se,z+1.96*se],mde80:2.8*se,removeBest:mean(sorted.slice(0,-1)),tail5:mean(sorted.slice(0,Math.ceil(a.length*.05)))};
 };
 const years=[2024,2025,2026].map(y=>{const z=blocks.filter(x=>new Date(x.t).getUTCFullYear()===y);return {year:y,n:z.length,now:stats(z),later:stats(z,"later"),day:stats(z,"day")};});
 const clocks=Object.fromEntries(["now","later","day","lateDay"].map(k=>[k,{...stats(blocks,k),reversal:dist(blocks,k,"rev"),trend:dist(blocks,k,"cont")}]));
 const conditional={};for(const key of ["flowSat","basisSat","fundSat"]){
   conditional[key]=[true,false].map(flag=>{const z=groups.map(g=>g.filter(x=>x[key]===flag)).filter(g=>g.length);return {flag,n:z.length,net:mapmean(z,g=>mapmean(g,x=>x.now.rev))};});
 }
 return {triggers:signals.length,groups:groups.length,names:groups.flat().length,nWeeks,clocks,years,conditional,eventRows:groups.flat()};
}
const hac=(ev,k)=>{const mu=(arr,get)=>arr.reduce((s,x)=>s+get(x),0)/arr.length;const a=ev.filter(e=>e[k]),t=a.filter(e=>e.crowd),c=a.filter(e=>!e.crowd);const groups=[...new Set(t.map(e=>e.stratum))].map(s=>{const g=t.filter(e=>e.stratum===s),j=c.filter(e=>e.stratum===s);return {s,nt:g.length,nc:j.length,cm:mu(j,e=>e[k].rev)}});const delta=mu(t,x=>x[k].rev)-groups.reduce((s,x)=>s+x.cm*x.nt/t.length,0),se=new Array(27).fill(0);
for(const e of a){const g=groups.find(x=>x.s===e.stratum);if(!g)continue;const index=Math.floor((e.i+2)/24),v=e[k].rev-g.cm;se[index]+=(e.crowd?v-delta:-v*g.nt/g.nc)/t.length;}const auto=m=>se.slice(m).reduce((s,x,i)=>s+x*se[i],0);const sd=Math.sqrt(27/26*(auto(0)+2*(2*auto(1)+auto(2))/3));return{n:a.length,nCrowd:t.length,delta,ci:[delta-1.96*sd,delta+1.96*sd],se:sd,counts:groups.map(r=>[r.s,r.nt,r.nc])};};
function run(data,mode,projection,sha){
 if(!["short","long"].includes(mode)||mode==="long"&&projection)throw Error("bad mode");
 for(const s of cfg.S)if(sha(JSON.stringify(data[s]))!==(projection?partial[s]:hash[mode][s]))throw Error("raw source differs: "+s);
 const c={...cfg,...(projection?{projection:mask}:{})};
 const two=panel(data,c,mode,2),six=panel(data,c,mode,6),extra={};
 if(mode==="short")for(const k of ["now","later"]){extra[k]=hac(six.eventRows,k);extra[k+"AddedFour"]=hac(six.eventRows.filter(e=>!cfg.S.slice(0,2).includes(e.s)),k);}
 return {authority:0,mode,projection,two,six,extra};
}
if(typeof require==="function"&&require.main===module){
 const fs=require("node:fs"),digest=s=>require("node:crypto").createHash("sha256").update(s).digest("hex");
 const [mode,src,dst,flag]=process.argv.slice(2);
 const result=run(JSON.parse(fs.readFileSync(src,"utf8")),mode,flag==="--projection",digest);
 fs.writeFileSync(dst,JSON.stringify(result,null,2)+"\n",{flag:"wx"});
}
