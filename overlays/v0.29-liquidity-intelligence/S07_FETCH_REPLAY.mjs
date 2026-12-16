import fs from "node:fs/promises";
import replay from "./S07_REPLAY.mjs";
import reconcile from "./S07_NETTING_RECONCILIATION.mjs";
const R=JSON.parse(await fs.readFile(new URL("./S07_REGISTRATION.json",import.meta.url),"utf8"));
const start=Date.parse(R.start),end=Date.parse(R.end),p=14400000;
async function get(path,params){const response=await fetch('https://fapi.binance.com'+path+'?'+new URLSearchParams(params));if(!response.ok)throw Error(response.status+' '+path);const q=await response.json();if(!Array.isArray(q))throw Error(JSON.stringify(q));return q;}
const data=[];
for(const s of R.instrument){const bars=[],fu=[];for(let t=start;t<end;t+=490*p)bars.push(...await get('/fapi/v1/klines',{symbol:s,interval:'4h',startTime:t,endTime:Math.min(end,t+490*p)-1,limit:490}));for(let t=start;t<end;){const page=await get('/fapi/v1/fundingRate',{symbol:s,startTime:t,endTime:end-1,limit:1000});if(!page.length)break;fu.push(...page);const next=page.at(-1).fundingTime+1;if(next<=t)throw Error('non-progressing funding page');t=next;if(page.length<1000)break;}data.push({s,bars,fu});}
const result=replay(R,data,{includeNettingInputs:true});
const netting=reconcile(result.daily,R.split);
console.log(JSON.stringify({...result,netting,daily:process.argv.includes('--daily')?result.daily:undefined},null,2));
