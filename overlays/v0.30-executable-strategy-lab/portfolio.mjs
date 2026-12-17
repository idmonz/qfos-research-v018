export default (function portfolio(session,matrices){
 const D=864e5,mean=a=>a.reduce((s,x)=>s+x,0)/a.length,sum=a=>a.reduce((s,x)=>s+x,0),std=a=>Math.sqrt(mean(a.map((v,_,x)=>(v-mean(x))**2)));
 const parse=s=>s.trim().split("\n").slice(1).map(x=>x.split(","));const s=["STACK_RETURN_MATRIX_PART1.csv","STACK_RETURN_MATRIX_PART2.csv"].flatMap(k=>parse(matrices[k].content??matrices[k]));const lookup=new Map(s.map(x=>[x[0],x]));if(lookup.size!==s.length)throw Error("duplicate core date");
 const days=new Map();for(const r of session.records){if(!days.has(r.date))days.set(r.date,[]);days.get(r.date).push(r);}const outputs=[],ledger=[];
 const day=t=>new Date(t).toISOString().slice(0,10),stats=x=>{let s=0,p=0,m=0;for(const v of x){s+=v;p=Math.max(p,s);m=Math.max(m,p-s);}const z=[...x].sort((a,b)=>a-b);return{pct:s*100,mdd:m*100,esPct:-100*mean(z.slice(0,Math.ceil(z.length*.05))),daySdPct:100*std(x)};};
 const ci=x=>{const n=x.length,a=[];let s=45064;for(let j=0;j<1500;j++){let p=0;for(let i=0;i<n;i+=7){s=(Math.imul(s,1664525)+1013904223)>>>0;for(let k=0;k<Math.min(7,n-i);k++)p+=x[(s%n+k)%n];}a.push(100*p);}a.sort((a,b)=>a-b);return[a[37],a[1462]];};
 for(const y of [2025,2026]){const ky=[...days.keys()].filter(k=>k.startsWith(y)).sort();for(const fee of [5,10])for(const idx of [1,2]){
 let run=[];
 for(let t=Date.parse(ky[0]);t<=Date.parse(ky.at(-1));t+=D){const dt=day(t),v=lookup.get(dt)?.[idx],wk=[0,6].includes(new Date(t).getUTCDay()),b=days.get(dt);if(v==null||v.trim()===""||!Number.isFinite(+v))continue;if(!wk&&b?.length!==2)throw Error("missing candidate weekday");
 const p=wk?0:sum(b.map(r=>{const a=r.fills["11_exit13"];return .5*(r.perp*(a.ret+a.fund)-Math.abs(r.perp)*fee/1e4*a.turn);}));
 run.push({dt,C:+v/1e4,S:p});
 }
 if(!run.length){outputs.push({y,fee,core:"EQ"+idx,status:"DATA_BLOCKED_NO_COMMON_CORE"});continue;}
 if(run.some((x,i)=>i&&Date.parse(x.dt)-Date.parse(run[i-1].dt)!==D))throw Error("common calendar gap");
 const build=(a,reg)=>a.map((x,i)=>{const p=a.slice(Math.max(0,i-28),i),sc=p.length===28?std(p.map(z=>z.C)):0,ss=p.length===28?std(p.map(z=>z.S)):0,ws=reg?(ss>0?Math.min(2,sc/ss):0):1,sv=ws*.25*x.S,mix=.75*x.C+sv,mvol=p.length===28?std(p.map(z=>.75*z.C+.25*ws*z.S)):0,scale=sc>0?Math.min(2,mvol/sc):null;return{...x,ws,mix,base:.75*x.C,matched:scale===null?null:scale*x.C,sleeve:sv};});
 for(const reg of [false,true]){const z=build(run,reg),a=reg?z.slice(28):z, risk=z.filter(x=>x.matched!==null);if(!a.length)continue;
 outputs.push({y,fee,core:"EQ"+idx,reg,n:a.length,span:[a[0].dt,a.at(-1).dt],coreFull:stats(a.map(x=>x.C)),base:stats(a.map(x=>x.base)),mix:stats(a.map(x=>x.mix)),sleeve:stats(a.map(x=>x.sleeve)),pairedCiPct:ci(a.map(x=>x.mix-x.base)),riskN:risk.length,riskCappedCore:risk.length?stats(risk.map(x=>x.matched)):null,riskMix:risk.length?stats(risk.map(x=>x.mix)):null,riskPaired:risk.length?ci(risk.map(x=>x.mix-x.matched)):null,maxAccountingError:Math.max(...a.map(x=>Math.abs(x.mix-x.base-x.sleeve)))});
 for(const v of a)ledger.push({y,fee,core:"EQ"+idx,reg,...v});
 }
 }}
 return{outputs,ledger};
});
