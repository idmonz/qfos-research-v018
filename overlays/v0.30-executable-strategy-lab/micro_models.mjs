export default (function tools(){
const req=(x,s)=>{if(!x)throw Error(s);};
function ac({Q,T,N,k}){
 req([Q,T,N,k].every(Number.isFinite)&&Q>0&&T>0&&N>=1&&Number.isInteger(N)&&k>=0,"AC domain");
 const leg=t=>k===0?1-t/T:Math.exp(-k*t)*(-Math.expm1(-2*k*(T-t)))/(-Math.expm1(-2*k*T));
 const inventory=Array.from({length:N+1},(_,i)=>Q*leg(T*i/N));inventory[0]=Q;inventory[N]=0;return {inventory,schedule:inventory.slice(1).map((x,i)=>inventory[i]-x)};
}
function as({mid,q,gamma,sigma2,left,k}){
 req([mid,q,gamma,sigma2,left,k].every(Number.isFinite)&&mid>0&&gamma>=0&&sigma2>=0&&left>=0&&k>0,"AS domain");
 const r=mid-q*gamma*sigma2*left,spread=gamma*sigma2*left+2*(gamma===0?1/k:Math.log1p(gamma/k)/gamma);
 return{r,spread,bid:r-spread/2,ask:r+spread/2,simulationOnly:true};
}
function squareRoot({quantity,volume,sigma,Y}){req([quantity,volume,sigma,Y].every(Number.isFinite)&&quantity>=0&&volume>0&&sigma>=0&&Y>=0,"impact domain");return Y*sigma*Math.sqrt(quantity/volume);}
function ofi(a,b){req(b.t>a.t&&a.bid<a.ask&&b.bid<b.ask&&Math.min(a.bidSize,a.askSize,b.bidSize,b.askSize)>=0,"ofi sequence");return +(b.bid>=a.bid)*b.bidSize- +(b.bid<=a.bid)*a.bidSize- +(b.ask<=a.ask)*b.askSize+ +(b.ask>=a.ask)*a.askSize;}
function stress(a,quantities=[1000,10000,100000,1000000]){
 return a.filter(x=>x.coverageAccepted).map(x=>({symbol:x.symbol,t:x.t,volume:x.volume,capacityHypothetical:quantities.map(quantity=>({quantity,participation:quantity/x.volume,assumedImpactBp:[.5,1,2].map(Y=>squareRoot({quantity,volume:x.volume,sigma:20,Y}))})),label:"ex post 5m volume, hypothetical horizon sigma=20bp, no calibrated fills or impact"}));
}
return{ac,as,squareRoot,ofi,stress};
});
