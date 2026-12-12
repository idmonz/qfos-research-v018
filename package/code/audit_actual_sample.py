"""Independent Decimal audit of transcribed C4 connector actual sample, not signal replay."""
import json,pathlib,decimal
from decimal import Decimal as Q
D=86400000;decimal.getcontext().prec=45
p=pathlib.Path(__file__).resolve().parents[1]/'experiments/C4_connector'
def read(name):return json.loads((p/name).read_text(),parse_float=Q,parse_int=Q)
data=read('actual_group_A_projection.json');ledger=read('actual_group_A_ledger_sample.json');k={s:{r[0]:r for r in d['k']} for s,d in data.items()};errors={x:Q(0) for x in ('nav','q','price','fund','fee','chain')};rows=0;checks=0
for model,rr in ledger.items():
    state=(rr[0]['old'],rr[0]['oldq'])
    for r in rr:
        t=r['t'];old,oq=state;ps=[k[s][t][1] for s in data];prev=[k[s][t-D][1] for s in data]
        price=sum(q*(a-b) for q,a,b in zip(oq,ps,prev));fund=-sum(q*sum(f[1]*f[2] for f in data[s]['f'] if t-D<f[0]<=t) for s,q in zip(data,oq));pre=old+price+fund;rate=Q('0.0005');lo=Q(0);hi=pre
        for i in range(150):
            mid=(lo+hi)/2;fee=sum(abs(w*mid-q*p)*rate for w,q,p in zip(r['w'],oq,ps))
            if mid+fee>pre:hi=mid
            else:lo=mid
        nav=(lo+hi)/2;nq=[w*nav/p for w,p in zip(r['w'],ps)];fee=sum(abs(a-b)*p*rate for a,b,p in zip(nq,oq,ps));e={'nav':abs(nav-r['nav']),'q':max(abs(a-b) for a,b in zip(nq,r['q'])),'price':abs(price-r['price']),'fund':abs(fund-r['fund']),'fee':abs(fee-r['fee']),'chain':max(abs(old-r['old']),*(abs(a-b) for a,b in zip(oq,r['oldq'])))}
        for key,v in e.items():errors[key]=max(errors[key],v);assert v<Q('0.00000001'),(model,key,v)
        state=(nav,nq);rows+=1;checks+=len(e)
    assert all(q==0 for q in state[1])
res={'status':'PASS_ACTUAL_SAMPLE_ACCOUNTING_ONLY','rows':rows,'checks':checks,'bar_rows':sum(len(d['k']) for d in data.values()),'funding_events':sum(len(d['f']) for d in data.values()),'max_absolute_errors':{k:float(v) for k,v in errors.items()},'limitations':'transcribed projection and target weights; no raw HTTP body, no independent signal reconstruction, no full actual ledger'};(p/'actual_sample_audit.json').write_text(json.dumps(res,indent=2));print(res)
