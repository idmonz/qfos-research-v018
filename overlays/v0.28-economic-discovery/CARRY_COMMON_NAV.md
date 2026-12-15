# Q26 514-day opportunity-cost portfolio bridge (not new live integration)
Q26 same UTC rows as in F1_CARRY.cjs, Q26_CONTRIBUTIONS.csv at 86ae8a4f767cac7aa71f4cded91bfec325f98978: restore standalone baseline and increment P&L from exact prior combined NAV, preserving original netted fees; do not add cross offsets again. 75% means 75% of frozen EQ quantities, not 75% of account in cash. Initial NAV=10,000 USDT; substitute 5,000 reserved as 2.5 times the 2,000 CASH proxy for ALWAYS. Idle controls in Q26 RESULTS.csv show min_free 6,396/6,841, sufficient under original day-open gross reserve model but no intraday/real wallet claim. Interest-bearing assets not re-used for margin. Hypothetical non-executable Q25 CASH (DGS3MO yield minus 1% point, lag 3 days, 10bp one way) is not guaranteed USD/USDT conversion or an actual bill return. Prior-day NAV daily simple returns for ES05 worst ceil(0.05*514)=26 days, positive loss in %. Net fixed-quantity USDT. Original 75_ALWAYS reference net reproduced to <4e-10. The 100_CORE reconstruction divides cash flows by .75 since original Q26 net solver was linear scaled quantities; no hypothetical reinvestment.

```js
function bridge(out,contributions) {
 const books={},source=contributions.trim().split(/\r?\n/).slice(1).map(x=>x.split(",")),cash=out.daily["0:514:ALWAYS:BTCUSDT:0.019:28"];
 const metrics=a=>{let nav=1e4,high=nav,mdd=0; const ret=a.map(x=>{const z=x/nav;nav+=x;high=Math.max(high,nav);mdd=Math.max(mdd,1-nav/high);return z});
 const n=Math.ceil(ret.length*.05);return {net:nav-10000,dd:100*mdd,ES05:-100*ret.sort((x,y)=>x-y).slice(0,n).reduce((s,z)=>s+z,0)/n}};
 for(let j=1;j<=3;j+=2){let nav=10000;const pair=source.map((r,k)=>{if(r[0]!==cash[k][0])throw Error("clock");const b=nav*(+r[j]),inc=nav*(+r[j+1]);nav+=b+inc;return [b,inc,cash[k][6]];});
 const cases={"75_IDLE":x=>x[0],"100_CORE":x=>x[0]/.75,"75_ALWAYS":x=>x[0]+x[1],"75_CASH5000":x=>x[0]+x[2],"75_CASH2000":x=>x[0]+.4*x[2]};
 const q={};for(const [name,func] of Object.entries(cases))q[name]=metrics(pair.map(func));books[j===1?"EQ1":"EQ2"]=q;
 }return books;
}
```

Run bridge(analyze(...),Q26_CONTRIBUTIONS_csv_text).
```json
{
  "EQ1": {
    "75_IDLE": {
      "net": 636.4686759779797,
      "dd": 6.646786659761272,
      "ES05": 0.5155366722137339
    },
    "100_CORE": {
      "net": 848.6249013039451,
      "dd": 8.558054191962439,
      "ES05": 0.672234461865232
    },
    "75_ALWAYS": {
      "net": 728.3824868510255,
      "dd": 6.47389174055032,
      "ES05": 0.5092510215668202
    },
    "75_CASH5000": {
      "net": 839.5152513204466,
      "dd": 5.961722595947927,
      "ES05": 0.5063713354299879
    },
    "75_CASH2000": {
      "net": 717.6873061149472,
      "dd": 6.370856396945069,
      "ES05": 0.5117236007031906
    }
  },
  "EQ2": {
    "75_IDLE": {
      "net": 459.4479795612642,
      "dd": 7.188965445517059,
      "ES05": 0.47203436899270174
    },
    "100_CORE": {
      "net": 612.5973060817032,
      "dd": 9.277902264103865,
      "ES05": 0.6174282900446517
    },
    "75_ALWAYS": {
      "net": 551.3831759412842,
      "dd": 7.01088210722035,
      "ES05": 0.4672054969949936
    },
    "75_CASH5000": {
      "net": 662.4945549037348,
      "dd": 6.492089008199365,
      "ES05": 0.46531903961106563
    },
    "75_CASH2000": {
      "net": 540.6666096982499,
      "dd": 6.908261657979741,
      "ES05": 0.46932486458455097
    }
  }
}
```
