function replay(data,L,sha){
 const U=L.ordered_symbols.slice(0,6),sum=a=>a.reduce((x,y)=>x+y,0),avg=a=>sum(a)/a.length;
 for(const s of U){
 const a=data[s],t=JSON.stringify(a);
 if(sha(t)!==L.locks[s].sha256||t.length!==L.locks[s].canonical_bytes||a.length!==607||a.some((r,i)=>r.length!==12||r[0]!==1730419200000+i*86400000||r[6]!==r[0]+86399999||!(+r[1]>0&&+r[4]>0)))throw Error(s)}
 const O=data.BTCUSDT.map((_,i)=>U.map(s=>+data[s][i][1])),R=O.map((_,i)=>U.map(s=>i?Math.log(data[s][i][4]/data[s][i-1][4]):0)),out={};
 for(const name of ['LOW_BETA','EW']){
 let T={},G={};
 for(let i=92;i<606;i+=28){
 const W=R.slice(i-90,i),M=W.map(avg),m=avg(M),B=U.map((s,j)=>sum(W.map((r,k)=>r[j]*(M[k]-m))));
 const idx=U.map((s,j)=>j).sort((a,b)=>B[a]-B[b]).slice(0,2);
 T[i]=U.map((s,j)=>name==='EW'?1000/6:idx.includes(j)?500:0)}
 function sim(mode){
 let q=U.map(()=>0),p=[],v=0,gross=0,cash=10000,nav=cash,peak=cash,mdd=0,returns=[],fills=0,err=0;
 for(let i=92;i<606;i++){
 const a=O[i],b=O[i+1],dot=x=>sum(x.map((n,j)=>n*a[j])),t=T[i];let w=0;
 if(t){
 const z=t.map((x,j)=>x/a[j]);let y=z;
 if(mode===1){
 y=z.map((x,j)=>q[j]>0&&x>0&&Math.abs(q[j]*a[j]-t[j])<=t[j]*.1?q[j]:x);
 if(dot(y)>1000+1e-8)y=z;
 G[i]=dot(y)}
 if(mode===2)y=z.map(x=>x*G[i]/1000);
 y.forEach((x,j)=>{const u=(x-q[j])*a[j];cash-=u;w+=Math.abs(u);if(Math.abs(u)>1e-9)fills++});q=y}
 const g=sum(q.map((x,j)=>x*(b[j]-a[j])));let value=sum(q.map((x,j)=>x*b[j]));
 if(i===605){w+=value;cash+=value;value=0;fills+=q.filter(x=>x>0).length}
 const n=g-w*.001;cash-=w*.001;p.push(n);returns.push(n/nav);nav+=n;peak=Math.max(peak,nav);mdd=Math.max(mdd,100*(1-nav/peak));v+=w;gross+=g;err=Math.max(err,Math.abs(cash+value-nav))}
 if(err>1e-7)throw Error('cash');
 return {p,row:[gross,v,v*.001,sum(p),gross-.003*v,mdd,-100*avg(returns.sort((a,b)=>a-b).slice(0,26)),fills]}}
 const [e,b,m]=[0,1,2].map(sim),r=L.spot[name];
 if([r.fee,r.net,r.stress_net].some((x,i)=>Math.abs(x-e.row[i+2])>1e-7))throw Error(name);
 const d=b.p.map((x,i)=>x-e.p[i]),h=[];let seed=3605,z=[];
 for(let i=0;i<514;i+=28)h.push(sum(d.slice(i,i+28)));
 for(let j=0;j<9999;j++){let v=0;
 for(let i=0;i<514;i+=28){seed=(Math.imul(seed,1664525)+1013904223)>>>0;let x=Math.floor(seed/4294967296*514);
 for(let k=0;k<Math.min(28,514-i);k++)v+=d[(x+k)%514]}z.push(v)}
 z.sort((a,b)=>a-b);
 out[name]={exact:e.row,band:b.row,match:m.row,netDiff:sum(d),netVsMatch:b.row[3]-m.row[3],volCutPct:100*(1-b.row[1]/e.row[1]),withoutBest:sum(d)-Math.max(...h),annualParts:[sum(d.slice(0,334)),sum(d.slice(334))],ci28:[z[249],z[9749]]}
 }return out}
// Node optional offline wrapper for saved rows.json and v3.5 receipt file:
if(typeof require==='function' && require.main===module){const read=p=>JSON.parse(require('node:fs').readFileSync(p,'utf8')); console.log(JSON.stringify(replay(read(process.argv[2]),read(process.argv[3]),s=>require('node:crypto').createHash('sha256').update(s).digest('hex')),null,2))}
