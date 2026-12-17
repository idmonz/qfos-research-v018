export default (function micro(windows){
 const avg=a=>a.reduce((s,x)=>s+x,0)/a.length,q=(a,p)=>[...a].sort((a,b)=>a-b)[Math.ceil(p*a.length)-1],cov=(x,y)=>{const u=avg(x),v=avg(y);return avg(x.map((p,i)=>(p-u)*(y[i]-v)));},ols=(x,y)=>{const a=cov(x,x),b=cov(y,y),c=cov(x,y);return a>0&&b>0?{beta:c/a,r2:c*c/(a*b),n:x.length}:null;};
 return windows.slice().sort((a,b)=>a.t-b.t||a.symbol.localeCompare(b.symbol)).map(w=>{
 const {symbol,t,end,stop,d}=w,n=d.length,ok=stop==="end covered"&&n>0&&d.every((x,i)=>x.T>=t&&x.T<end&&+x.p>0&&+x.q>0&&typeof x.m==="boolean"&&(!i||x.a===d[i-1].a+1&&x.T>=d[i-1].T));
 const base={symbol,t,end,stop,n,coveredMs:n?d.at(-1).T-t:0,coverageAccepted:ok};if(!ok)return base;
 const dr=d.slice(1).map((x,i)=>+x.p-+d[i].p),c=cov(dr.slice(1),dr.slice(0,-1)),px=q(d.map(x=>+x.p),.5);
 const bars=Array.from({length:60},()=>({signed:0,usd:0,last:null}));for(const x of d){const b=bars[Math.floor((x.T-t)/5000)],v=+x.p*+x.q;b.signed+=(x.m?-1:1)*v;b.usd+=v;b.last=+x.p;}
 const v=[],r=[];for(let i=1;i<bars.length;i++){const a=bars[i-1],b=bars[i];if(a.last===null||b.last===null)continue;v.push(b.signed/1e5);r.push(1e4*Math.log(b.last/a.last));}
 const contemporaneous=ols(v,r),lead=ols(v.slice(0,-1),r.slice(1));
 const direction=avg(v.slice(0,-1).map((x,i)=>+(Math.sign(x)===Math.sign(r[i+1]))));
 const markouts=[1,5,30].map(s=>{let k=0;const m=[];for(const x of d){const target=x.T+s*1e3;if(target>=end)break;while(k<n&&d[k].T<target)k++;if(k===n||d[k].T-target>1000)continue;m.push((x.m?-1:1)*1e4*Math.log(d[k].p/x.p));}return{seconds:s,n:m.length,meanBp:avg(m),p05Bp:q(m,.05),p95Bp:q(m,.95)};});
 const volume=d.reduce((s,x)=>s + +x.q*+x.p,0);
 return {...base,px,rollCov:c,rollSpreadBp:c<0?2e4*Math.sqrt(-c)/px:null,contemporaneous,lead,direction,markouts,volume,participation:[1e3,1e4,1e5,1e6].map(x=>x/volume)};
 });
});
