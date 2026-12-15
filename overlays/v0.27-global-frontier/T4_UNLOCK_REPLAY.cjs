// Exact input by year: [WLD spot bars, WLD perp bars, WLD funding, BTC perp bars, BTC funding].
function unlock(data,sha){
 const cfg={
   2024:{dir:-1,change:2000000,circulation:275e6,sha:"94e339047ec1617badcee14cb63ad49dfb52448b0c9fd1bfc0b1c2618f93180c"},
   2026:{dir:1,change:-2200000,circulation:3.3e9,sha:"44bcf3f3f5cd041cca5dfa190a6fca5cc3b8f6b4273973c9e047bf96a0d87d67"}};
 return Object.fromEntries(Object.entries(cfg).map(([year,c])=>{
  const input=data[year],s=sha(JSON.stringify(input));
  if(s!==c.sha||input.map(a=>a.length).join(",")!=="30,20,60,20,60")throw Error("incorrect locked data "+year);
  const [spot,wld,wldF,btc,btcF]=input,D=Date.UTC(+year,6,24),day=86400000,avg=a=>a.reduce((z,x)=>z+x,0)/a.length;
  function sample(offset,fee,roundMs=false){
   const t=D+offset*day,u=t+3*day;
   const leg=(a,f,side)=>{
    const E=+a.find(x=>x[0]===t)[1],X=+a.find(x=>x[0]===u)[1],ms=o=>roundMs?Math.floor(o/1000)*1000:o;
    const flows=f.filter(x=>ms(x[0])>t&&ms(x[0])<=u);
    const price=1e4*side*(X/E-1),funding=-1e4*side*flows.reduce((b,x)=>b+(+x[1])*(+x[2]),0)/E,cost=fee*(1+X/E);
    return {E,X,price,funding,cost,net:price+funding-cost,events:flows.length};
   };
   const legs=[leg(wld,wldF,c.dir),leg(btc,btcF,-c.dir)];
   return {legs,...Object.fromEntries(["price","funding","cost","net"].map(k=>[k,avg(legs.map(l=>l[k]))]))};
  }
  return [year,{hash:s,base:sample(1,5),stress:sample(1,10),delay:sample(2,5),placebo:sample(-13,5),millisecond_normalized_boundary:sample(1,5,true),
     change_pct_of_announcement_circulating:100*c.change/c.circulation,
     change_pct_of_previous_spot_mean_token_volume:100*c.change/avg(spot.map(o=>+o[5])),
     change_pct_of_previous_spot_mean_dollar_volume:100*c.change*(+spot.at(-1)[4])/avg(spot.map(o=>+o[7]))}];
 }));
}
if(typeof require==="function"&&require.main===module){
 const input=JSON.parse(require("node:fs").readFileSync(process.argv[2],"utf8"));
 console.log(JSON.stringify(unlock(input,s=>require("node:crypto").createHash("sha256").update(s).digest("hex")),null,2));
}
