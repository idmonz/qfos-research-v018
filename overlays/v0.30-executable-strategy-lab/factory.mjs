export default (function factory(){
const M=60000, cashday=864e5, q=x=>Number.isFinite(x)&&x>0, ordered=(a,key="t")=>a.every((v,i)=>Number.isSafeInteger(v[key])&&(!i||v[key]>a[i-1][key])), validQuote=x=>q(x.bid)&&q(x.ask)&&x.ask>=x.bid;
function checkQuotes(a){if(!ordered(a)||a.some(x=>!validQuote(x)))throw Error("invalid or ambiguous quote clock");}
const ny=new Intl.DateTimeFormat("en-US",{timeZone:"America/New_York",year:"numeric",month:"2-digit",day:"2-digit",weekday:"short",hour:"2-digit",minute:"2-digit",hourCycle:"h23"});
const stamp=t=>Object.fromEntries(ny.formatToParts(t).map(x=>[x.type,x.value]));
const broker=t=>{const z=stamp(t),b=new Date(Date.UTC(+z.year,+z.month-1,+z.day,+z.hour+7,+z.minute));return{d:b.toISOString().slice(0,10),w:b.getUTCDay(),m:b.getUTCHours()*60+b.getUTCMinutes()};};
const mid=x=>(x.bid+x.ask)/2;
function ibs(sessions,quotes){
 checkQuotes(quotes);let pending=null,entry=null;const out=[];let i=0,last=0;
 for(const s of sessions){
  if(!(s.rthFull&&s.bars.length===77&&s.check>last&&s.bars.every((b,i)=>b.t===s.check-(77-i)*5*M&&q(b.h)&&q(b.l)&&q(b.c)&&b.h>=b.c&&b.c>=b.l)))throw Error("incomplete RTH before decision");
  last=s.check;
  while(i<quotes.length&&quotes[i].t<=s.check)i++;
  const H=Math.max(...s.bars.map(x=>x.h)),L=Math.min(...s.bars.map(x=>x.l)),C=s.bars.at(-1).c,score=H>L?(C-L)/(H-L):null;
  const action=score!==null&&(entry?score>.5:score<.10);
  if(!action)continue;
  const fill=quotes[i];if(!fill||fill.t>=s.check+5*M){out.push({status:"NO_QUOTE",t:s.check});continue;}
  if(entry){out.push({entry,exit:{t:fill.t,p:fill.bid,score}});entry=null;}else entry={t:fill.t,p:fill.ask,score,riskScale:s.atr20>0?1/s.atr20:null};
 }return{out,open:entry};
}
function turnaround(weeks,quotes,{includeLive=true}={}){
 checkQuotes(quotes);const out=[];
 for(const w of weeks){
   const a=includeLive?w.daily.slice(-39):w.daily.slice(-40),n=includeLive?39:40;
   if(a.length!==n||!ordered(a)||a.some(x=>!q(x.close)||x.t>=w.start))throw Error("daily publication/coverage");
   const b=quotes.filter(x=>x.t>=w.start&&x.t<w.deadline),first=b.find(x=>{const z=broker(x.t);return z.w===1&&z.m>=545&&mid(x)<(a.reduce((s,x)=>s+x.close,0)+(includeLive?mid(x):0))/40;});
   if(!first)continue;
   const exit=quotes.find(x=>x.t>=w.deadline&&x.t<w.deadline+5*M);
   if(!exit||broker(exit.t).w!==2){out.push({first,status:"EXIT_DATA_BLOCKED"});continue;}
   out.push({entry:{t:first.t,p:first.ask},exit:{t:exit.t,p:exit.bid},notional:10000,sma:includeLive?"39+live":"40 closed"});
 }
 return out;
}
function rangeBreakout(days,quotes){
 checkQuotes(quotes);const out=[];
 for(const d of days){
  const b=quotes.filter(x=>x.t>=d.start&&x.t<d.cut);
  if(!b.length||b[0].t>d.start+M||b.at(-1).t<d.cut-M||broker(d.start).m!==180||broker(d.cut).m!==360||broker(d.end).m!==1080){out.push({day:d.start,status:"RANGE_DATA_BLOCKED"});continue;}
  const high=Math.max(...b.map(x=>mid(x))),low=Math.min(...b.map(x=>mid(x)));if(!(high>low))continue;
  let pos=null;
  for(const x of quotes.filter(x=>x.t>d.cut&&x.t<=d.end+M)){
   if(x.t>=d.end){if(pos){out.push({day:d.start,...pos,end:x.t,exit:pos.side>0?x.bid:x.ask,why:"TIME"});pos=null;}break;}
   if(!pos){const up=x.ask>=high,down=x.bid<=low;if(up&&down){out.push({day:d.start,status:"DUAL_TOUCH_NO_IDENTIFICATION"});break;}if(up||down)pos={time:x.t,side:up?1:-1,entry:up?x.ask:x.bid,stop:up?low:high,riskUnits:100/(high-low),high,low};}
   else if(pos.side>0?x.bid<=low:x.ask>=high){out.push({day:d.start,...pos,end:x.t,exit:pos.side>0?x.bid:x.ask,why:"STOP"});pos=null;break;}
  }
  if(pos)out.push({day:d.start,...pos,status:"EXIT_DATA_BLOCKED"});
 }return out;
}
function monday(weeks,quotes,{includeEqual=false,anchor="open"}={}){
 checkQuotes(quotes);const out=[];
 for(const d of weeks){
   if(!d.validThuFriMon||!q(d.atr14)||!q(d.open)||!q(d.friHigh)||!q(d.friLow)||!q(d.thuHigh))continue;
   if(!(includeEqual?d.friHigh<=d.thuHigh:d.friHigh<d.thuHigh)||!(d.open>d.friLow&&d.open<d.friHigh))continue;
   const signal=d.openTime+5*M,a=quotes.find(x=>x.t>signal&&x.t<Math.min(signal+M,d.closeTime));
   if(!a){out.push({day:d.openTime,status:"ENTRY_DATA_BLOCKED"});continue;}
   const p=anchor==="entry"?a.bid:d.open,stop=p+.1*d.atr14,target=p-d.atr14;
   if(a.ask>=stop||a.ask<=target){out.push({day:d.openTime,status:"ENTRY_OUTSIDE_BRACKET"});continue;}
   const b=quotes.find(x=>x.t>a.t&&(x.t>=d.closeTime||x.ask>=stop||x.ask<=target));
   if(!b||b.t>d.closeTime+M){out.push({day:d.openTime,status:"EXIT_DATA_BLOCKED"});continue;}
   out.push({entry:{t:a.t,p:a.bid},exit:{t:b.t,p:b.ask},stop,target,why:b.t>=d.closeTime?"TIME":b.ask>=stop?"STOP":"TARGET",riskUnits:100/(stop-a.bid)});
 }return out;
}
return {ibs,turnaround,rangeBreakout,monday,broker};
});
