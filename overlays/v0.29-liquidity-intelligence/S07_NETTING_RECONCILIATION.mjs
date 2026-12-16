export default (rows,split)=>{
const sum=x=>x.reduce((a,b)=>a+b,0);
return [["development",rows.filter(x=>x.date<split)],["later historical",rows.filter(x=>x.date>=split)],["all",rows]].map(([segment,rr])=>{
let p=0,fu=0,tr=0,tn=0,parity=0,agreementDiff=0,agreementGrossDiff=0,agreementTurn=0,agreementDays=0;
for(const {pol:[c,o,ag],legs} of rr){const w=c.weights.map((x,i)=>(x+o.weights[i])/2);
const deduced=sum(w.map((a,i)=>a*legs[i].r/8)),fund=sum(w.map((a,i)=>-a*(legs[i].fe+legs[i].fx*(1+legs[i].r))/8)),turn=sum(w.map((a,i)=>Math.abs(a)*(2+legs[i].r)/8)),sep=(c.turn+o.turn)/2;
parity=Math.max(parity,Math.abs(deduced-(c.px+o.px)/2),Math.abs(fund-(c.en+c.ex+o.en+o.ex)/2),Math.max(0,turn-sep));p+=deduced;fu+=fund;tr+=sep;tn+=turn;
const n=w.filter((a,i)=>a!==ag.weights[i]).length;agreementDiff+=n;agreementDays+=n>0;agreementGrossDiff+=deduced-ag.px;agreementTurn+=ag.turn;}
if(parity>1e-11)throw Error("accounting parity");
return{segment,days:rr.length,turnSeparate:tr,turnNetted:tn,turnReductionPct:100*(1-tn/tr),grossPct:100*p,bothBoundaryFundingPct:100*fu,maxDailyError:parity,agreement:{"daysWithHalfUnits":agreementDays,"legsWithHalfUnits":agreementDiff,"exactNettingMinusAgreeGrossPct":100*agreementGrossDiff,"agreeTurn":agreementTurn},stress:[5,10,20].map(b=>({feePerSideBp:b,separatePct:100*(p+fu-tr*b/10000),nettedPct:100*(p+fu-tn*b/10000),costSavingPct:100*(tr-tn)*b/10000}))};});}
