module.exports = (K,F,missingRate=0)=>{
const D=864e5,t0=Date.UTC(2026,3,2),end=Date.UTC(2026,11,15),n=(end-t0)/D,sy=["XAUUSDT","XAGUSDT","COPPERUSDT","CLUSDT","BZUSDT","NATGASUSDT","BTCUSDT","ETHUSDT"],G=[[0,1,2],[3,4,5],[6,7]], counts=[];
const P=K.map((a,j)=>{const m=new Map(a.map(x=>[x[0],x]));if(m.size!==a.length)throw Error("duplicate bars");return Array.from({length:n+1},(_,i)=>{const b=m.get(t0+i*D);if(!b||!(+b[1]>0)||(i<n&&b[6]+1!==t0+(i+1)*D))throw Error("bar gap "+j);return +b[1];});});
const Q=F.map((a,j)=>{const iv=(j<6?4:8)*36e5,m=new Map;for(const x of a){const t=Math.round(x.fundingTime/iv)*iv;if(x.symbol!==sy[j]||Math.abs(t-x.fundingTime)>2000||m.has(t)||!Number.isFinite(+x.fundingRate)||!(+x.markPrice>0))throw Error("funding data "+j);m.set(t,+x.fundingRate*+x.markPrice);}
const f=Array(n).fill(0);let count=0;for(let t=t0+iv;t<=end;t+=iv){const d=Math.ceil((t-t0)/D)-1;if(!m.has(t)){if(j>=6||t!==Date.UTC(2026,5,24,4))throw Error("unexpected funding gap "+j);f[d]+=missingRate*P[j][d];}else{count++;f[d]+=m.get(t);}}counts.push(count);return f;});
const R=P.map((p,j)=>p.slice(1).map((x,t)=>(x-p[t]-Q[j][t])/p[t]));const models=[["T28_CARRY","SIGN",28,true],["T28_PRICE","SIGN",28,false],["T56_CARRY","SIGN",56,true],["LONG_RISK","LONG",28,true],["LONG_EQUAL","EQ",28,true]],fees=[.0005,.001,.002];
const sum=a=>a.reduce((x,y)=>x+y,0);
function perf(a){let s=0,pk=0,dd=0;for(const v of a){s+=v;pk=Math.max(pk,s);dd=Math.max(dd,pk-s);}const tail=[...a].sort((x,y)=>x-y).slice(0,Math.ceil(a.length*.05));return {net:100*s,dd:100*dd,es:100*sum(tail)/tail.length};}
function run(cell,fee,skip=-1){let q=Array(8).fill(0),paths=[],turn=0,price=0,funding=0,cost=0,rebalances=0, legs=q.slice();
for(let i=57;i<n;i++){const t=t0+i*D,p=P.map(a=>a[i]); let v=q.slice(),fees=q.map(()=>0);
if(new Date(t).getUTCDay()===1){rebalances++;const w=q.map(()=>0);G.forEach((ids,g)=>{if(g===skip)return;const z=ids.map(j=>{const a=R[j].slice(i-57,i-1);const d=a.map((_,k)=>.94**(a.length-1-k));return cell[1]==="EQ"?1:1/Math.max(.005,Math.sqrt(sum(a.map((x,k)=>d[k]*x*x))/sum(d)));});
ids.forEach((j,k)=>{let s=1;if(cell[1]==="SIGN")s=Math.sign(cell[3]?sum(R[j].slice(i-cell[2]-1,i-1)):P[j][i-1]/P[j][i-cell[2]-1]-1);w[j]=s*z[k]/sum(z)/3;});});v=w.map((x,j)=>x/p[j]);fees=v.map((x,j)=>fee*Math.abs(x-q[j])*p[j]);}
if(i===n-1)fees=fees.map((x,j)=>x+Math.abs(v[j])*P[j][i+1]*fee);
let a=0,b=0,c=0;v.forEach((x,j)=>{const A=x*(P[j][i+1]-p[j]),B=-x*Q[j][i];a+=A;b+=B;c+=fees[j];legs[j]+=A+B-fees[j];});paths.push([new Date(t).toISOString().slice(0,10),a+b-c]);price+=a;funding+=b;cost+=c;turn+=c/fee;q=v;}
const x=paths.map(r=>r[1]),k=Math.floor(x.length*.6);return {paths,stat:perf(x), price,funding,cost,turn,legs,rebalances,early:perf(x.slice(0,k)),late:perf(x.slice(k))};}
let res=models.map(m=>fees.map(f=>run(m,f))), diff=res[0][1].paths.map((r,i)=>r[1]-res[3][1].paths[i][1]);
function ci(a,k){let seed=370000+k,x=[];for(let r=0;r<3000;r++){let s=0,l=0;while(l<a.length){seed=(Math.imul(1664525,seed)+1013904223)>>>0;let off=seed%a.length;for(let j=0;j<k&&l<a.length;j++,l++)s+=a[(off+j)%a.length];}x.push(s*100);}x.sort((a,b)=>a-b);return [x[74],x[2924]];}
const ablations=G.map((g,i)=>({excluded:g.map(j=>sy[j]),net:run(models[0],.001,i).stat.net,long:run(models[3],.001,i).stat.net}));
return {source:{sy,n,counts,missingRate,start:new Date(t0).toISOString(),end:new Date(end).toISOString()},results:res.map((r,i)=>({model:models[i][0],grid:r.map(({paths,...v})=>v)})),ci14:ci(diff,14),ci28:ci(diff,28),delta:perf(diff),deltaWithoutBestDay:100*(sum(diff)-Math.max(...diff)),ablations,matrix:res[0][1].paths.map((x,i)=>[x[0],...res.map(v=>v[1].paths[i][1])])};
};
