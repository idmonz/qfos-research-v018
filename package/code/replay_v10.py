"""C6 daily research engine, immutable C5 baselines, new beta and hierarchical controls.
Full decision clock lag; shadow labels attached to the decision that incurred entry fee.
"""
import numpy as np
from datetime import datetime,timezone
from replay import arrays,account_step,ms,D,require
from economic_replay import target_panel
from conditional_v10 import FAM,beta_project,rank_buffer,budgets,market_budget,fit_hmm,hmm_predict,soft_state_budget
from economic_diagnostics import paired_block_ci,hac_factor

BASE=('T30','LSC','A_LSCVOL6','EQ6','B_EQTOP2_6','C_STATIC','FAM_EW','AB_EW','RESID_REV','B_SOFT')
PAIRS=(('ERC_SAFE_M','EW_SAFE_M'),('ERC_CAP_M','EW_CAP_M'),('RESID_BN_M','RESID_ORIG_M'),('RESID_BN_REV_M','REV_BN_M'),('RV_BUFFER_M','RV_RAW_M'),('C_MARKET_M','C_STATIC_M'),('C_ASSET_M','C_MARKET_A_M'),('C_STRATEGY_M','C_ASSET_S_M'),('C_HMM_M','C_STATIC_H_M'))

def json_ready(v):
    if isinstance(v,np.generic):return v.item()
    if isinstance(v,np.ndarray):return v.tolist()
    if isinstance(v,dict):return {k:json_ready(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [json_ready(x) for x in v]
    return v

def replay_v10(data,buy,start,end,cost=10,lag=0,enable_hmm=True):
    sy,ts,k,fc,fr,R=arrays(data,end,static_start=start);N,n=R.shape;J=int(np.flatnonzero(ts==ms(start))[0]);require(J>=76 and n>=6 and lag in (0,1),'dates/universe');sig,cap,risk=target_panel(ts,k,fr,R,buy);z=np.zeros(n);targets={};locks={};beta_diag={}
    # independent rank-buffer and beta projection: pre-decision data only
    for t in range(75,N-1):
        w=sig[t];rr=w['RESID_REV'];rv=w['REV_FACTOR'];bn,beta=beta_project(rr,R[t-60:t]);rvbn,_=beta_project(rv,R[t-60:t]);w['RESID_BN']=cap(bn,t);w['REV_BN']=cap(rvbn,t);w['REV_RAW']=cap(rv,t)
        if t==75 or datetime.fromtimestamp(int(ts[t])/1000,timezone.utc).weekday()==0:
            for id,score in [('x',R[t-14:t].sum(0)),('f',-fr[t-7:t].sum(0)),('r',-R[t-2:t].sum(0))]:locks[id]=rank_buffer(score,locks.get(id))
        w['RV_BUFFER']=cap(np.mean(list(locks.values()),axis=0),t);w['RV_RAW']=cap(np.mean([w['X_FACTOR'],w['FUND_FACTOR'],w['REV_FACTOR']],axis=0),t);beta_diag[t]=beta
    state={};ledger={};hist=[];pending={};shadow={id:(10000.,z.copy()) for id in FAM};diag=[];factors=[];prev=None;last_bud=None;last_ref=-1;hmm=None;hmm_fit=-1
    def pair(w,a,b,t,n1,n2):
        x,y=risk(w[a],t),risk(w[b],t);v=min(x,y);w[n1]=w[a]*(v/x if x>1e-12 else 0);w[n2]=w[b]*(v/y if y>1e-12 else 0)
    def feature(i):
        m=R[i-30:i].mean(1);return np.array([m.sum(),m.std()*np.sqrt(365)])
    X=np.array([feature(i) for i in range(75,N)])
    for t in range(J,N):
        u=min(t-lag,N-2);w=dict(sig[u]);mkt=int(R[u-30:u].mean(1).sum()>0);sleeves=np.stack([w[id] for id in FAM]);last=t==N-1;labels=[];p=k[t,:,1];op=k[t-1,:,1]
        # available shadow interval end <= u-1, excluding current open/most recent row, full lag
        eligible=[h for h in hist if h['end']<=u-1];H=np.array([h['ret'] for h in eligible[-60:]]);A=np.array([h['active'] for h in eligible[-60:]],bool)
        if len(H)>=60 and (last_bud is None or (datetime.fromtimestamp(int(ts[u])/1000,timezone.utc).weekday()==0 and last_ref!=u)):
            last_bud=budgets(H,A);last_ref=u
        b=last_bud or {key:np.ones(5)/5 for key in ('raw','cap','active','safe')};counts=(b['counts'] if 'counts'in b else np.zeros(5,int));
        for key in ('raw','cap','active','safe'):w['ERC_'+key.upper()]=cap(b[key]@sleeves,u)
        past=eligible[-180:];h=np.array([x['ret'] for x in past]).reshape(-1,5);lab=np.array([x['state'] for x in past]);mb=market_budget(h,lab,np.eye(2)[mkt]);w['C_MARKET']=cap(mb@sleeves,u)
        # asset state is a risk tilt (not an independent alpha): high recent vol vs prior 60 days
        ratio=R[u-20:u].std(0)/np.maximum(1e-8,R[u-80:u-20].std(0)) if u>=80 else np.ones(n);w['C_ASSET']=cap(w['C_MARKET']*np.where(ratio>1.5,.5,1),u)
        sb=np.minimum(mb,.25);sb=np.where(counts>=12,sb,0) if last_bud is not None else mb;w['C_STRATEGY']=cap((sb@sleeves)*np.where(ratio>1.5,.5,1),u)
        prob=None;hb=np.ones(5)/5
        if enable_hmm and u>=75+120:
            # training only, re-estimate every 30 source-clock days; current feature never in fit
            if hmm is None or u-hmm_fit>=30:
                lo=max(75,u-180);hmm=fit_hmm(X[lo-75:u-75]);hmm_fit=u
            lo=max(75,hmm_fit-180);prob=hmm_predict(hmm,X[lo-75:u-75+1])[-1]
            hp=[x for x in past if x['hmm_prob'] is not None]
            hb=soft_state_budget(np.array([x['ret'] for x in hp]).reshape(-1,5),np.array([x['hmm_prob'] for x in hp]),prob)
        w['C_HMM']=cap(hb@sleeves,u)
        for a,c,n1,n2 in [('ERC_SAFE','FAM_EW','ERC_SAFE_M','EW_SAFE_M'),('ERC_CAP','FAM_EW','ERC_CAP_M','EW_CAP_M'),('RESID_BN','RESID_REV','RESID_BN_M','RESID_ORIG_M'),('RESID_BN','REV_BN','RESID_BN_REV_M','REV_BN_M'),('RV_BUFFER','RV_RAW','RV_BUFFER_M','RV_RAW_M'),('C_MARKET','FAM_EW','C_MARKET_M','C_STATIC_M'),('C_ASSET','C_MARKET','C_ASSET_M','C_MARKET_A_M'),('C_STRATEGY','C_ASSET','C_STRATEGY_M','C_ASSET_S_M'),('C_HMM','FAM_EW','C_HMM_M','C_STATIC_H_M')]:pair(w,a,c,u,n1,n2)
        ids=BASE+('ERC_RAW','ERC_CAP','ERC_ACTIVE','ERC_SAFE','RESID_BN','REV_BN','REV_RAW','RV_BUFFER','RV_RAW','C_MARKET','C_ASSET','C_STRATEGY','C_HMM')+tuple(x for p2 in PAIRS for x in p2)
        # shadow return for previous interval is booked only after current open; do not include in this decision
        for id in FAM:
            old=shadow[id][0];shadow[id],row=account_step(shadow[id],z if last else w[id],t,ts,k,fc,cost)
            if id in pending:
                prior=pending[id];labels.append((row['price']+row['fund']-prior['fee'])/prior['pre'])
            pending[id]=dict(fee=row['fee'],pre=old+row['price']+row['fund'],active=bool(np.abs(w[id]).sum()>1e-10),state=mkt)
        if labels:hist.append(dict(end=t,ret=labels,active=prev['active'],state=prev['state'],hmm_prob=prev['hmm_prob']))
        if prev is not None:
            ar=(p-op-fc[t])/op
            factors.append([float(ar[0]),float(ar[1:].mean()-ar[0]),*[float(v@ar) for v in prev['factors']],float(ar[0]*(2*prev['state']-1))])
        prev=dict(factors=[w[id].copy() for id in ('X_FACTOR','FUND_FACTOR','REV_FACTOR')],active=[pending[id]['active'] for id in FAM],state=mkt,hmm_prob=prob.tolist() if prob is not None else None)
        for id in ids:
            if id not in state:state[id]=(10000.,z.copy());ledger[id]=[]
            v=z if last else w[id];state[id],row=account_step(state[id],v,t,ts,k,fc,cost);row.update(target=v.tolist(),decision_source=int(ts[u]),forecast_vol=risk(v,u),beta_exposure=float(beta_diag[u]@v) if beta_diag[u] is not None else None);ledger[id].append(row)
        diag.append(dict(t=int(ts[t]),source=int(ts[u]),history_end=int(ts[eligible[-1]['end']]) if eligible else None,counts=counts.tolist(),raw=b['raw'].tolist(),safe=b['safe'].tolist(),market=mb.tolist(),strategy=sb.tolist(),hmm_prob=prob.tolist() if prob is not None else None,hmm_fit_source=int(ts[hmm_fit-1]) if hmm is not None else None,hmm_budget=hb.tolist()))
    metrics={}
    for id,rows in ledger.items():
        nav=np.array([10000.,*[r['nav'] for r in rows]]);r=np.array([x['ret'] for x in rows]);v=r.std()*np.sqrt(365);require(abs(nav[-1]-10000-sum(x['price']+x['fund']-x['fee'] for x in rows))<1e-6 and np.all(state[id][1]==0),'reconcile');metrics[id]=dict(cagr=100*((nav[-1]/10000)**(365/((ts[-1]-ts[J])/D))-1),total=100*(nav[-1]/10000-1),vol=100*v,sharpe=float(r.mean()*365/v) if v else None,mdd=100*np.max(1-nav/np.maximum.accumulate(nav)),turnover=sum(x['turnover'] for x in rows),avgGross=np.mean([x['gross'] for x in rows]),forecast=100*np.mean([x['forecast_vol'] for x in rows]),betaAbs=np.mean([abs(x['beta_exposure']) for x in rows if x['beta_exposure'] is not None]),es95=100*np.mean(np.sort(r)[:max(1,int(np.ceil(.05*len(r))))]))
    boot={a+'__'+b:paired_block_ci([r['ret'] for r in ledger[a]],[r['ret'] for r in ledger[b]],block=14,reps=1500,seed=61010) for a,b in PAIRS if len(ledger[a])>=28}
    fd={}
    for id in BASE+('ERC_SAFE','RESID_BN','C_MARKET','C_HMM'):
        y=[r['ret'] for r in ledger[id][1:]];Xf=np.asarray(factors)
        try:fd[id]={'base':hac_factor(y,Xf[:,:5]),'dynamic':hac_factor(y,Xf)}
        except ValueError as e:fd[id]={'status':'BLOCKED_RANK_OR_COVERAGE','reason':str(e)}
    return json_ready(dict(factor_series=factors,factor_diagnostics=fd,factor_columns=['BTC','ALT_MINUS_BTC','X','FUND','REV','BTC_X_PRIOR_MARKET_STATE'],authority=0,metrics=metrics,ledger=ledger,diag=diag,shadow=hist,paired=boot,days=int((ts[-1]-ts[J])/D),symbols=sy))
