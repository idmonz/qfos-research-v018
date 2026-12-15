// Rows: ascending [YYYY-MM-DD, CL1 cents, CL2 cents] from EIA full daily HTML tables.
function curve(rows,sha){
 const pin="f0cd745de0ff353fa3b58d02e46cc1904ecb872e3b86cce0de8f20cd083a30fc";
 if(rows.length!==2325||sha(JSON.stringify(rows))!==pin)throw Error("wrong EIA vintage or coverage");
 const m=new Map();
 for(const row of rows){
  const [d,p,q]=row;
  if(!Number.isInteger(p)||!Number.isInteger(q))throw Error("non-cent settle");
  const k=d.slice(0,7),a=m.get(k)??[];
  a.push([d,p-q]);m.set(k,a);
 }
 if(m.size!==111)throw Error("missing month");
 const a=[];
 for(const [month,b] of m){
  if(b.length<8||Number(b[7][0].slice(-2))>13||Math.sign(b[0][1])===0)throw Error("month eligibility");
  const gross=(b[7][1]-b[2][1])*10,sign=Math.sign(b[0][1]);
  a.push({month,sign,gross:gross*sign,base:gross*sign-48,stress:gross*sign-88,always:gross-48});
 }
 const sum=v=>v.reduce((s,x)=>s+x,0);
 function hac(v){
  const n=v.length, mean=sum(v)/n,z=v.map(x=>(x-mean)/n);
  const gamma=k=>sum(z.slice(k).map((x,j)=>x*z[j]));
  const se=Math.sqrt(n/(n-1)*(gamma(0)+2*[1,2,3].reduce((s,k)=>s+(1-k/4)*gamma(k),0)));
  return [mean-1.96*se,mean+1.96*se];
 }
 const p=a.map(x=>x.base),d=a.map(x=>x.base-x.always);
 return {n:a.length,backwardation:a.filter(x=>x.sign===1).length,
 gross:sum(a.map(x=>x.gross)),base:sum(p),stress:sum(a.map(x=>x.stress)),control:sum(a.map(x=>x.always)),
 cashHAC3:hac(p),diff:sum(d),vsAlwaysHAC3:hac(d),
 withoutApr2020:a.filter(x=>x.month!=="2020-04").reduce((p,x)=>[p[0]+x.base,p[1]+x.base-x.always],[0,0])};
}
if(typeof require==="function"&&require.main===module){
 const rows=JSON.parse(require("node:fs").readFileSync(process.argv[2],"utf8"));
 console.log(JSON.stringify(curve(rows,s=>require("node:crypto").createHash("sha256").update(s).digest("hex")),null,2));
}
