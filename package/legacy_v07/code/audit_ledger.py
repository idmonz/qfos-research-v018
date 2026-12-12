"""Independent Decimal event-by-event accounting verification, not signal parity.
Use on locally retained full projection and run JSON. No external dependencies.
"""
import json,sys,bisect
from decimal import Decimal as D
from pathlib import Path
DAY=86400000

def dec(x):return D(str(x))

def audit(data,result,cost):
    sy=list(data);errors={k:D(0) for k in ('price','fund','fee','nav','gross','order','quantity_chain','return','turnover')};nrows=0
    times={s:[f[0] for f in data[s]['f']] for s in sy};opens={s:{r[0]:dec(r[1]) for r in data[s]['k']} for s in sy}
    for model,rows in result['ledger'].items():
        nav=D(10000);prev=[D(0)]*len(sy)
        for row in rows:
            t=row['t'];q=list(map(dec,row['q']));old=list(map(dec,row['oldq']));px=[opens[s][t] for s in sy]
            price=[];fund=[];fee=[];orders=[]
            for j,s in enumerate(sy):
                price.append(old[j]*(px[j]-opens[s].get(t-DAY,px[j])));l=bisect.bisect_right(times[s],t-DAY);r=bisect.bisect_right(times[s],t)
                fund.append(-old[j]*sum((dec(f[1])*dec(f[2]) for f in data[s]['f'][l:r]),D(0)));orders.append(q[j]-old[j]);fee.append(abs(orders[j])*px[j]*dec(cost)/D(20000))
                for key,x,y in [('price',price[j],row['priceByAsset'][j]),('fund',fund[j],row['fundByAsset'][j]),('fee',fee[j],row['feeByAsset'][j]),('order',orders[j],row['orders'][j]),('quantity_chain',old[j],prev[j])]:errors[key]=max(errors[key],abs(x-dec(y)))
            new=nav+sum(price)+sum(fund)-sum(fee);gr=sum(abs(x)*p for x,p in zip(q,px))/new;turn=sum(abs(x)*p for x,p in zip(orders,px))/nav
            for key,x,y in [('nav',new,row['nav']),('gross',gr,row['gross']),('return',new/nav-1,row['ret']),('turnover',turn,row['turnover'])]:errors[key]=max(errors[key],abs(x-dec(y)))
            nav=new;prev=q;nrows+=1
        assert all(x==0 for x in prev),model
    assert max(errors.values())<D('0.0000001'),errors
    return {'scope':'independent accounting using supplied projection, not independent signal parity','rows':nrows,'max_absolute_error':{k:float(v) for k,v in errors.items()},'status':'PASS'}

def legacy_actual_pilot(p):
    o=json.loads(Path(p).read_text());s=list(o['r']);q=[D(0)]*len(s);nav=D(10000);errs=[];rows=[]
    for i,t in enumerate(range(o['A'],o['E']+1,DAY)):
        op=[D(o['r'][v]['k'][i][1]) for v in s];price=sum(q[j]*(op[j]-D(o['r'][v]['k'][max(0,i-1)][1])) for j,v in enumerate(s));fund=-sum(q[j]*D(fr)*D(mp) for j,v in enumerate(s) for ft,fr,mp in o['r'][v]['f'] if t-DAY<ft<=t);target=[D(0),D(0)] if t==o['E'] else [D('-.03') if i%3==0 else D('.03'),D('.5') if i%2==0 else D('-.5')];fee=sum(abs(a-b)*p*D('.0005') for a,b,p in zip(q,target,op));nav+=price+fund-fee;rows.append({'time':t,'price':str(price),'fund':str(fund),'fee':str(fee),'nav':str(nav)});errs.extend(abs(x-dec(y)) for x,y in zip([price,fund,fee,nav],o['ledger'][i][1:]));q=target
    assert max(errs)<D('1e-8');return {'scope':'legacy actual 2-asset projection, synthetic fixed quantities; independent event sum','rows':len(rows),'numeric_cells':len(errs),'max_absolute_error':float(max(errs)),'final_nav':str(nav),'status':'PASS','ledger':rows}
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='fixture':
        x=json.loads(Path(sys.argv[2]).read_text());out=audit(x['data'],x['result'],x['cost'])
    elif mode=='legacy':out=legacy_actual_pilot(sys.argv[2])
    elif mode=='run':out=audit(json.loads(Path(sys.argv[2]).read_text()),json.loads(Path(sys.argv[3]).read_text()),int(sys.argv[4]))
    else:raise SystemExit('fixture FILE | legacy FILE | run PROJECTION RESULT COST')
    print(json.dumps(out,indent=2))
