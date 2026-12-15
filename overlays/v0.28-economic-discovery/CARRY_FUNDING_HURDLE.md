
## Separate exploratory mechanism: funding hurdle vs cash
Additional trial after viewing results. Not the original ALWAYS. Call switcher using same BTC S,P,Y as above and F **including** the 2023-11-01 00:00 UTC settlement to initialize trailing 28-day selection lagged one hour. Re-set the state separately at indices 28,458,972. Each 28 calendar days estimate forward holding-period funding as last lagged 28d sum (84 observations). Alternatives ALWAYS (1,500 per leg target at prior open, floor .001), POS (hold if sum positive), HURDLE (hold if predicted funding amount exceeds 28-day alternative interest on full 5,000 + both full switch costs), BILLS. Full 5,000 cash gets no strategy interest when carry is on, 10bp each direction on cash sleeve changes. Transfers and delays untested. The HURDLE was active for 28/430, 0/514, 0/168 days; excess -7.69/0/0 over BILLS. Lack of gross economics and sparse evidence cannot support market-timing. Rows 'trans' count changes in bill state before terminal and include first opening if held; cash-only control interest convention is Q25 proxy. No tuning for sensitivity.
```js
function switcher(S,P,F,Y,policy="HURDLE",hold=28,mult=1){
const T=Date.UTC(2023,10,1),D=86400000,H=3600000;
if(!["HURDLE","POS","BILLS","ALWAYS"].includes(policy))throw Error("policy");
const quote=t=>{const [v,y]=Y.filter(([u])=>u<=t-3*D).at(-1);if(t-v>10*D)throw Error("rate age");return Math.max(0,y-.01)};
return [[28,458],[458,972],[972,1140]].map(([l,r])=>{
 let pos=0,bill=0,gross=0,interest=0,fees=0,price=0,funding=0,active=0,red=0,trans=0,peak=0, cashOnly=0, by=[];
 for(let k=l;k<r;k++){
 let t=T+k*D,s=+S[k][1],p=+P[k][1],z=+S[k+1][1],y=+P[k+1][1];
 let w=pos,c=bill;
 if((k-l)%hold===0){
 const settled=F.filter(x=>t-H-28*D<x.fundingTime&&x.fundingTime<=t-H);
 // Historical 28d window excludes boundary in first day, first selection needs the Nov 1 00 snapshot too.
 if(settled.length!==84)throw Error("lag "+k);
 const forecast=settled.reduce((a,x)=>a+ +x.fundingRate,0)*(hold/28);
 const expectedCash=5000*quote(t)*hold/365;
 const choose=policy==="ALWAYS"||(policy==="POS"&&forecast>0)||(policy==="HURDLE"&&1500*forecast>expectedCash+1500*.003+5000*.002);
 w=choose?Math.floor(1500000/(+S[k-1][1]))/1000:0;c=choose?0:5000;
 }
 const change=Math.abs(w-pos),exit=k===r-1?w:0;
 const fr=F.filter(x=>t<x.fundingTime&&x.fundingTime<=t+D);
 const pr=w*((z-s)-(y-p)),fu=w*fr.reduce((a,x)=>a+x.markPrice*x.fundingRate,0),fee=mult*(change*(.001*s+.0005*p)+exit*(.001*z+.0005*y)+.001*(Math.abs(c-bill)+(k===r-1?c:0)));
 const earned=c*quote(t)/365;
 const cap=Math.max(w*(s+p),w*(z+y));
 peak=Math.max(peak,cap);red+=cap>5000;active+=w>0;trans+=((bill===0)!==(c===0));pos=w;bill=c;price+=pr;funding+=fu;fees+=fee;interest+=earned;cashOnly+=5000*quote(t)/365-5*mult*((k===l)+(k===r-1));
 by.push(pr+fu+earned-fee);
 }
 const net=price+funding+interest-fees;
 return {policy,hold,mult,l,r,n:r-l,active,trans,peak,red,price,funding,interest,fees,net,cashOnly,delta:net-cashOnly}
});}
```
```json
[{"policy":"HURDLE","hold":28,"mult":1,"l":28,"r":458,"n":430,"active":28,"trans":3,"peak":3152.5626,"red":0,"price":1.43418,"funding":22.100636,"interest":227.143836,"fees":24.149207,"net":226.529445,"cashOnly":234.215068,"delta":-7.685624},{"policy":"HURDLE","hold":28,"mult":1,"l":458,"r":972,"n":514,"active":0,"trans":1,"peak":0,"red":0,"price":0,"funding":0,"interest":213.046575,"fees":10,"net":203.046575,"cashOnly":203.046575,"delta":0},{"policy":"HURDLE","hold":28,"mult":1,"l":972,"r":1140,"n":168,"active":0,"trans":1,"peak":0,"red":0,"price":0,"funding":0,"interest":70.893151,"fees":10,"net":60.893151,"cashOnly":60.893151,"delta":0},{"policy":"POS","hold":28,"mult":1,"l":28,"r":458,"n":430,"active":430,"trans":0,"peak":4154.0835,"red":0,"price":-0.64741,"funding":234.508653,"interest":0,"fees":8.632113,"net":225.22913,"cashOnly":234.215068,"delta":-8.985939},{"policy":"POS","hold":28,"mult":1,"l":458,"r":972,"n":514,"active":430,"trans":2,"peak":3355.20738,"red":0,"price":-0.05246,"funding":73.059731,"interest":31.087671,"fees":20.64074,"net":83.454201,"cashOnly":203.046575,"delta":-119.592374},{"policy":"POS","hold":28,"mult":1,"l":972,"r":1140,"n":168,"active":168,"trans":0,"peak":3474.80452,"red":0,"price":-0.20911,"funding":38.708566,"interest":0,"fees":4.92989,"net":33.569566,"cashOnly":60.893151,"delta":-27.323585},{"policy":"BILLS","hold":28,"mult":1,"l":28,"r":458,"n":430,"active":0,"trans":1,"peak":0,"red":0,"price":0,"funding":0,"interest":244.215068,"fees":10,"net":234.215068,"cashOnly":234.215068,"delta":0},{"policy":"BILLS","hold":28,"mult":1,"l":458,"r":972,"n":514,"active":0,"trans":1,"peak":0,"red":0,"price":0,"funding":0,"interest":213.046575,"fees":10,"net":203.046575,"cashOnly":203.046575,"delta":0},{"policy":"BILLS","hold":28,"mult":1,"l":972,"r":1140,"n":168,"active":0,"trans":1,"peak":0,"red":0,"price":0,"funding":0,"interest":70.893151,"fees":10,"net":60.893151,"cashOnly":60.893151,"delta":0},{"policy":"ALWAYS","hold":28,"mult":1,"l":28,"r":458,"n":430,"active":430,"trans":0,"peak":4154.0835,"red":0,"price":-0.64741,"funding":234.508653,"interest":0,"fees":8.632113,"net":225.22913,"cashOnly":234.215068,"delta":-8.985939},{"policy":"ALWAYS","hold":28,"mult":1,"l":458,"r":972,"n":514,"active":514,"trans":0,"peak":3355.20738,"red":0,"price":-0.218,"funding":69.685026,"interest":0,"fees":7.634493,"net":61.832533,"cashOnly":203.046575,"delta":-141.214042},{"policy":"ALWAYS","hold":28,"mult":1,"l":972,"r":1140,"n":168,"active":168,"trans":0,"peak":3474.80452,"red":0,"price":-0.20911,"funding":38.708566,"interest":0,"fees":4.92989,"net":33.569566,"cashOnly":60.893151,"delta":-27.323585}]
```
