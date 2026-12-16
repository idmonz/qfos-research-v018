// Node 20+. Default offline verification. --public-replay fetches only public historical USD-M data.
"use strict";
const {readFileSync}=require("node:fs"),{join}=require("node:path"),{createHash}=require("node:crypto");
const sha=x=>createHash("sha256").update(x).digest("hex");
const base=join(__dirname,"..","v0.28-economic-discovery");
const files={"TREND_MARKET_ADAPTATION.cjs":"ec3288c79bdc0e664d4c783665eb86acb7b72ad5096c217460c8e79be7b00626","TREND_RETURN_MATRIX.csv":"efe35b51941225a5b6430fdf5ee5f5fed386e5eb701dfd17486ebf5753454c3c","T29_REPLAY.cjs":"73e2905926d3d644823762a2a25be1d6415ffea166429652ca96e256fec9ee0d","T29_RESULTS.json":"8b8da7339b0cc02c080d6291a5cbb7f1a58fd8134bc08ca68dd2a9496682356c","T29_MATRIX.csv":"fd34693935b8a51e1fb33efecf4e878c7b40dfe25a17c9962bd6a143af169637"};
const digest={"XAUUSDT":"fb69e122d2d3f27ade6ec89f978f2f499ee35a646e11049bcd4ff818bb42a08a","XAGUSDT":"5cdbec6dc62412f5c000150bc159c45c0ed1b9952e8a4b6d3611bff2b85d2a6a","COPPERUSDT":"94d19689e4f5045fc1c5a32dec4dbb78d1d02d30f7cd0d9e01f9a978e593df8d","CLUSDT":"cde2f18c7482019a9714ff09228b53d1fbde5fd184233d07fb357c8272d500f9","BZUSDT":"8f416dd0a700b291d2c9e0691e6c7aa832ec496955c10f9447727a12523bfb69","NATGASUSDT":"06ae79e1ce88386a382cc962268147b5db68e24e53a928e14a516a6eed535c43","BTCUSDT":"5fa4a90d2a431348b9ac0b02fb452c9fcc2030cf26a5b16168073aab595239d3","ETHUSDT":"0b0ea0b87e5a74b4691b257c76ff69597252c9da4c1724e2c49138e19f2e8c8f","XPTUSDT":"29e2a8de1d8fc9695c8f0cce260936edf8a71a51925da813f72b005deabf6bc3","XPDUSDT":"b6df7bec048c8fe2ea9dd308e0eaabce6c23785d0ae92e84576616fbcc4a91b9","QQQUSDT":"4962ebc6635e28599b9dfee9122bacfb9685077ab71ac48e696f60a53af0ff2b","SPYUSDT":"94e119fe76a3f892619d2c538c94130c11e8ecfc304d04231943346ff9debc49","IWMUSDT":"9c4a281ed8715a7db42b39ba475d58491d4fa6d947596d75a3f5adf0494fa405"};
const projection=(d)=>JSON.stringify([d.k.map(x=>[x[0],x[1],x[6]]),d.f.map(x=>[x.fundingTime,x.fundingRate,x.markPrice,x.rateType]),d.h]);
const dump=x=>JSON.stringify(x,(k,v)=>typeof v!=="number"?v:Math.abs(v)<1e-10?+v.toPrecision(4):+v.toFixed(6))+"\n";
const D=86400000,H=3600000,T=Date.UTC(2026,3,2),E=Date.UTC(2026,11,15);
async function fetchRaw(get){
 const raw={};
 for(const s of Object.keys(digest)){
  const k=await get("klines",{symbol:s,interval:"1d",startTime:T,endTime:E,limit:300});
  let f=[],h=[];
  for(const j of [0,86,172])
   f.push(...await get("fundingRate",{symbol:s,startTime:T+j*D+2500,endTime:Math.min(T+(j+86)*D,E)+2500,limit:1000}));
  for(let t=T+(s==="IWMUSDT"?130:60)*D;t<E;t+=1000*H){
   const rows=await get("klines",{symbol:s,interval:"1h",startTime:t,endTime:Math.min(t+1000*H,E)-1,limit:1000});
   if(rows.some(b=>b[6]!==b[0]+H-1))throw Error("bad hourly close "+s);
   h.push(...rows.map(b=>[b[0],+b[1],+b[7]]));
  }
  raw[s]={k,f,h};
  if(sha(projection(raw[s]))!==digest[s])throw Error("historical data/schema changed: "+s);
 }
 return raw;
}
async function main(){
 for(const [n,x] of Object.entries(files)){
   const body=readFileSync(join(n.startsWith("TREND")?base:__dirname,n));
   if(sha(body)!==x)throw Error("changed file "+n+"; use LF checkout");
 }
 console.log("T29 offline hashes OK (not a fresh historical replay)");
 if(!process.argv.includes("--public-replay"))return;
 const raw=await fetchRaw(async(path,q)=>{
  const x=await fetch("https://fapi.binance.com/fapi/v1/"+path+"?"+new URLSearchParams(q));
  if(!x.ok)throw Error(path+" HTTP "+x.status);const a=await x.json();
  if(!Array.isArray(a))throw Error("expected array");return a;
 });
 const {result,matrix}=require("./T29_REPLAY.cjs")(require(join(base,"TREND_MARKET_ADAPTATION.cjs")),
   readFileSync(join(base,"TREND_RETURN_MATRIX.csv"),"utf8"),raw);
 if(sha(dump(result))!==files["T29_RESULTS.json"]||sha(matrix)!==files["T29_MATRIX.csv"])throw Error("result drift");
 console.log("T29 public replay OK");
}
module.exports={fetchRaw,projection,dump};
if(require.main===module)main().catch(e=>{console.error(e.message);process.exitCode=1;});
