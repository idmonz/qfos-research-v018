export default (function ml(pages){
const H=36e5,FEES=[0,2,5,10,20],T=Date.UTC(2025,0,1),sy=["BTCUSDT","ETHUSDT"],avg=a=>a.reduce((s,x)=>s+x,0)/a.length,ss=a=>a.reduce((s,x)=>s+x*x,0),sd=a=>Math.sqrt(avg(a.map(x=>(x-avg(a.slice(0,0)))**2)));
const g=sy.map(sym=>pages.filter(p=>p.k==="h"&&p.sym===sym).sort((a,b)=>a.t-b.t).flatMap(p=>p.data??[]));
if(g[0].length!==34704||g[1].length!==34704||g.some(a=>a.some((b,i)=>b[0]!==Date.UTC(2023,0,1)+H*i||b[6]!==b[0]+H-1||!(+b[1]>0&&+b[4]>0&&+b[7]>0))))throw Error("hourly coverage");
const result=[],ledger=[];
const solve=(A,b)=>{const n=b.length,M=A.map((x,i)=>[...x,b[i]]);for(let k=0;k<n;k++){let p=k;for(let i=k+1;i<n;i++)if(Math.abs(M[i][k])>Math.abs(M[p][k]))p=i;[M[p],M[k]]=[M[k],M[p]];const d=M[k][k];if(Math.abs(d)<1e-10)throw Error("singular");for(let j=k;j<=n;j++)M[k][j]/=d;for(let i=0;i<n;i++)if(i!==k){const c=M[i][k];for(let j=k;j<=n;j++)M[i][j]-=c*M[k][j];}}return M.map(r=>r[n]);};
for(let a=0;a<2;a++){
const x=g[a],y=g[1-a],ret=(p,i)=>Math.log(p[i][4]/p[i-1][4])*1e4,rows=[];
for(let i=168;i<x.length-3;i++){
 const t=x[i][0],r=Array.from({length:30},(_,j)=>ret(x,i-j)), yy=Array.from({length:24},(_,j)=>ret(y,i-j)), v=Array.from({length:24},(_,j)=>+x[i-j-1][7]), bar=x[i],hr=new Date(t+H).getUTCHours(), p=+x[i+2][1],q=+x[i+3][1], cur=+bar[4];
 const f=[r[0],avg(r.slice(0,4)),avg(r.slice(0,24)),Math.sqrt(avg(r.slice(0,24).map(z=>z*z))),1e4*Math.log(bar[2]/bar[3]),Math.log(+bar[7]/avg(v)),(+bar[9]/+bar[7])-.5,yy[0],avg(yy.slice(0,4)),r[0]-yy[0],Math.sin(2*Math.PI*hr/24),Math.cos(2*Math.PI*hr/24)];
 rows.push({t,price:cur,next:+x[i+1][4],r1:ret(x,i+1),p,q,label:1e4*(q/p-1),turn:1+q/p,ar:r,f});
}
const train=rows.filter(x=>x.t+3*H<T),test=rows.filter(x=>x.t+H>=T), mu=avg(train.map(r=>r.label));
const fit=key=>{const k=train[0][key].length,m=Array.from({length:k},(_,i)=>avg(train.map(r=>r[key][i]))),s=m.map((v,i)=>Math.sqrt(avg(train.map(r=>(r[key][i]-v)**2)))||1),X=r=>r[key].map((a,i)=>(a-m[i])/s[i]),A=Array.from({length:k},()=>Array(k).fill(0)),B=Array(k).fill(0);for(const r of train){const x=X(r);for(let i=0;i<k;i++){B[i]+=x[i]*(r.label-mu);for(let j=0;j<=i;j++)A[i][j]+=x[i]*x[j];}}for(let i=0;i<k;i++){A[i][i]+=0.1*train.length;for(let j=0;j<i;j++)A[j][i]=A[i][j];}const beta=solve(A,B);return{pred:r=>mu+X(r).reduce((s,t,i)=>s+t*beta[i],0),beta,m,s};};
const fits={AR30:fit("ar"),COND:fit("f")},den=ss(test.map(r=>r.label)),priceMean=avg(test.map(r=>r.next)),priceR2=1-ss(test.map(r=>r.next-r.price))/ss(test.map(r=>r.next-priceMean));
for(const [name,fn] of Object.entries({ZERO:()=>0,MEAN:()=>mu,AR30:fits.AR30.pred,COND:fits.COND.pred,ALWAYS_UP:()=>Infinity})){const pred=test.map(fn),r2=name==="ALWAYS_UP"?null:1-ss(test.map((r,i)=>r.label-pred[i]))/den;
 const costGrid=FEES.map(f=>{let sum=0,n=0,dd=0,peak=0;const by={};for(let i=0;i<test.length;i++){const r=test[i],s=Math.abs(pred[i])>2*f?Math.sign(pred[i]):0;const ret=s*r.label-Math.abs(s)*r.turn*f,nm=new Date(r.t+2*H).toISOString().slice(0,10);sum+=ret;n+=Math.abs(s);by[nm]=(by[nm]??0)+ret;peak=Math.max(peak,sum);dd=Math.max(dd,peak-sum);}return{f,n,netPct:sum/100,mddPct:dd/100,es5DailyBp:avg(Object.values(by).sort((a,b)=>a-b).slice(0,Math.ceil(Object.keys(by).length*.05)))};});
 result.push({symbol:sy[a],name,trainN:train.length,testN:test.length,meanForecast:mu,pricePersistenceR2:priceR2,returnR2VsZero:r2,directionAccuracy:avg(test.map((r,i)=>+(Math.sign(r.label)===Math.sign(pred[i])))),maeBp:name==="ALWAYS_UP"?null:avg(test.map((r,i)=>Math.abs(r.label-pred[i]))),costGrid,fitted:fits[name]?{beta:fits[name].beta,m:fits[name].m,s:fits[name].s}:null});
 for(let i=0;i<test.length;i++){const r=test[i];ledger.push([sy[a],name,r.t,r.label,r.turn,name==="ALWAYS_UP"?null:pred[i]]);}
}
}
return {result,ledger,notes:"One hour of explicit decision-to-execution lag, one hour hold, fixed nominal, no quote/slippage or funding beyond fee grid; no-promotion, historical only.",fees:FEES};
});
