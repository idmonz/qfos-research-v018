"""C5 historical research: independent NumPy signals/portfolio replay. No order interface.
Preserve C4 definitions. Quote taker buy volume required (not inferred from OHLC).
"""
import numpy as np
from datetime import datetime,timezone
from replay import arrays,signals,account_step,require,ms,D,STATIC_MODELS
from economic_diagnostics import erc,shrink_cov,hac_factor,paired_block_ci
FAM=('F_TREND','F_X','F_FUND','F_REV','F_SHOCK')
SAT=('RESID_MOM','RESID_REV','FLOW_MOM','FLOW_REV','FUND_ACCEL')
PAIRS=(('TOP_2','TOP_1'),('TOPG_2','TOPG_1'),('AE_2','AE_1'),('TA_2','TA_1'),('FAM_ERC','FAM_EW'),('FAM_IV','FAM_EW'))+tuple(('ADD_'+x,'BASE_'+x) for x in SAT)
LOO=('T30','LSC','A_LSCVOL6','B_EQTOP2_6','EQ6','FAM_EW','FAM_ERC',*SAT)

def target_panel(ts,k,fr,R,buy):
    n=R.shape[1];N=len(ts);buy=np.asarray(buy,float)
    require(buy.shape==R.shape and np.isfinite(buy).all() and np.all((buy>=0)&(buy<=k[:,:,5])), 'invalid taker quote volume')
    legacy,cap=signals(ts,k,fr,R);sig={};lock={};mr=np.zeros(n,bool);age=np.zeros(n,int);br=mr.copy()
    def rank(v,rev=False,num=2,soft=False):
        ix=np.lexsort((np.arange(n),v));w=np.zeros(n)
        if soft:
            w[ix]=np.arange(n)-(n-1)/2;w/=np.abs(w).sum()
        else:w[ix[:num]]=-.5/num;w[ix[-num:]]=.5/num
        return -w if rev else w
    def risk(w,t):return float(np.std(R[t-60:t]@w)*np.sqrt(365))
    def match(a,b,t,gross=False):
        f=(lambda w:np.abs(w).sum()) if gross else (lambda w:risk(w,t));x,y=f(a),f(b);v=min(x,y);return a*(v/x if x>1e-12 else 0),b*(v/y if y>1e-12 else 0)
    def residual(t,h):
        fit=R[t-h-60:t-h];recent=R[t-h:t];m=(fit.sum(axis=1,keepdims=True)-fit)/(n-1);m2=(recent.sum(axis=1,keepdims=True)-recent)/(n-1)
        beta=((fit-fit.mean(0))*(m-m.mean(0))).mean(0)/np.maximum(1e-12,m.var(0));alpha=fit.mean(0)-beta*m.mean(0)
        return (recent-alpha-beta*m2).sum(0)
    for t in range(75,N-1):
        h=t-1;c=k[h,:,4];r=c/k[h-30,:,4]-1;T=(r>0)/n;L=np.where(abs(r)>.02,np.sign(r),0)/n
        SC=-(r<-.02).astype(float)/n;MT=np.mean([np.sign(c/k[h-d,:,4]-1) for d in (10,30,60)],axis=0)/n
        shock=R[h]/np.maximum(1e-9,R[h-30:h].std(0));vr=k[h,:,5]/k[h-30:h,:,5].mean(0);SH=((shock<=-2)&(vr>=1.5))/n
        cs=k[t-20:t,:,4];z=(c-cs.mean(0))/np.maximum(1e-9,cs.std(0));old=mr.copy();age[old]+=1;ex=old&((z>=0)|(age>=5));mr[ex]=False;age[ex]=0;en=(~old)&(z<=-2);mr[en]=True;age[en]=0;M=mr.astype(float)/n
        old=br.copy();br[old&(c<k[h-10:h,:,3].min(0))]=False;br[(~old)&(c>k[h-20:h,:,2].max(0))]=True;B=br.astype(float)/n
        if t==75 or datetime.fromtimestamp(int(ts[t])/1000,timezone.utc).weekday()==0:
            x=R[t-14:t].sum(0);f=fr[t-7:t].sum(0);rev=R[t-2:t].sum(0);flow=2*buy[t-7:t].sum(0)/k[t-7:t,:,5].sum(0)-1;fa=fr[t-3:t].mean(0)-fr[t-17:t-3].mean(0)
            lock=dict(x=rank(x),f=rank(f,True),r=rank(rev,True),xs=rank(x,soft=True),fs=rank(f,True,soft=True),rs=rank(rev,True,soft=True),flow=rank(flow),flowrev=rank(flow,True),fa=rank(fa,True),rm=rank(residual(t,14)),rr=rank(residual(t,2),True))
        a=legacy[t];w={id:a[id] for id in STATIC_MODELS if id!='C_STATIC'};w['C_STATIC']=cap(np.mean([a['A_LSCVOL6'],a['RV6'],a['EV6']],axis=0),t)
        for id,v in dict(SC30=SC,MULTI_TREND=MT,B_SOFT=np.mean([(T+L)/2,lock['xs'],lock['fs'],lock['rs'],SH,M,B],axis=0),RESID_MOM=lock['rm'],RESID_REV=lock['rr'],FLOW_MOM=lock['flow'],FLOW_REV=lock['flowrev'],FUND_ACCEL=lock['fa'],F_TREND=(T+L+B)/3,F_X=lock['x'],F_FUND=lock['f'],F_REV=(lock['r']+M)/2,F_SHOCK=SH).items():w[id]=cap(v,t)
        w.update(X_FACTOR=lock['x'],FUND_FACTOR=lock['f'],REV_FACTOR=lock['r']);w['FAM_EW']=cap(np.mean([w[id] for id in FAM],axis=0),t);w['AB_EW']=cap(np.mean([w[id] for id in ('A_LSCVOL6','EQ6','B_EQTOP2_6')],axis=0),t)
        for i,j,nm,g in [('EQ6','B_EQTOP2_6','TOP',False),('A_LSCVOL6','EQ6','AE',False),('T30','A_LSCVOL6','TA',False),('EQ6','B_EQTOP2_6','TOPG',True)]:w[nm+'_1'],w[nm+'_2']=match(w[i],w[j],t,g)
        for id in SAT:
            v=cap(.8*w['FAM_EW']+.2*w[id],t);w['BASE_'+id],w['ADD_'+id]=match(w['FAM_EW'],v,t)
        sig[t]=w
    return sig,cap,risk

def replay_economic(data,buy,start,end,cost=10,lag=0,loo=False):
    sy,ts,k,fc,fr,R=arrays(data,end,static_start=start);N,n=R.shape;ix=np.flatnonzero(ts==ms(start));require(len(ix)==1 and ix[0]>=76 and lag in (0,1),'dates');J=int(ix[0]);sig,cap,risk=target_panel(ts,k,fr,R,buy)
    ids=LOO if loo else tuple(x for x in sig[75] if not x.endswith('_FACTOR'))+('FAM_IV','FAM_ERC');work=tuple(dict.fromkeys((*ids,*FAM)));zero=np.zeros(n);state={id:(10000.,zero.copy()) for id in work};ledger={id:[] for id in work};diag=[];factors=[];prev=None;iv=er=np.ones(5)/5;err=0.;active=np.arange(5)
    for t in range(J,N):
        u=min(t-lag,N-2);w=dict(sig[u]);p=k[t,:,1];op=k[t-1,:,1]
        if t-J>=61 and datetime.fromtimestamp(int(ts[u])/1000,timezone.utc).weekday()==0:
            H=np.array([[r['ret'] for r in ledger[id][-61:-1]] for id in FAM]).T;active=np.flatnonzero(H.std(0)>1e-7);iv=np.zeros(5);er=iv.copy();err=0.
            if len(active):
                hs=H[:,active];v=1/hs.std(0);iv[active]=v/v.sum()
                if len(active)==1:er[active]=1
                else:
                    v,rc=erc(shrink_cov(hs,.5));er[active]=v;err=float(np.max(abs(rc-1/len(active))))
        w['FAM_IV']=cap(iv@np.stack([w[id] for id in FAM]),u);w['FAM_ERC']=cap(er@np.stack([w[id] for id in FAM]),u)
        ar=(p-op-fc[t])/op;old=prev or {id:zero for id in ('X_FACTOR','FUND_FACTOR','REV_FACTOR')};factors.append([float(ar[0]),float(ar[1:].mean()-ar[0]),*[float(old[id]@ar) for id in ('X_FACTOR','FUND_FACTOR','REV_FACTOR')]]);prev=w
        diag.append(dict(t=int(ts[t]),erc=er.tolist(),iv=iv.tolist(),active=active.tolist(),rc_error=err,warmup=t-J<61))
        for id in work:
            v=zero if t==N-1 else w[id];state[id],row=account_step(state[id],v,t,ts,k,fc,cost);row.update(target=v.tolist(),decision_source=int(ts[u]),forecast_vol=risk(v,u));ledger[id].append(row)
    metrics={}
    for id in work:
        rows=ledger[id];nav=np.array([10000.]+[r['nav'] for r in rows]);ret=np.array([r['ret'] for r in rows]);v=ret.std()*np.sqrt(365);total=nav[-1]/10000-1
        require(np.all(state[id][1]==0) and abs(nav[-1]-10000-sum(r['price']+r['fund']-r['fee'] for r in rows))<1e-6,'terminal')
        metrics[id]=dict(total=100*total,cagr=100*((1+total)**(365/((ts[-1]-ts[J])/D))-1),mdd=100*np.max(1-nav/np.maximum.accumulate(nav)),vol=100*v,sharpe=float(ret.mean()*365/v) if v else None,turnover=sum(r['turnover'] for r in rows),price=sum(r['price'] for r in rows)/100,funding=sum(r['fund'] for r in rows)/100,fee=sum(r['fee'] for r in rows)/100,avgGross=np.mean([r['gross'] for r in rows]),avgForecastVol=100*np.mean([r['forecast_vol'] for r in rows]),activeDays=sum(r['gross']>1e-10 for r in rows),es95_pct=100*np.mean(np.sort(ret)[:max(1,int(np.ceil(.05*len(ret))))]))
    factor={};boot={}
    if not loo and cost==10 and lag==0:
        for id in ('T30','LSC','A_LSCVOL6','EQ6','B_EQTOP2_6','C_STATIC','FAM_EW','FAM_IV','FAM_ERC',*SAT):
            y=[r['ret'] for r in ledger[id]];factor[id]=hac_factor(y,factors)
        for a,b in PAIRS:boot[a+'__'+b]=paired_block_ci([r['ret'] for r in ledger[a]],[r['ret'] for r in ledger[b]],block=14,reps=1500,seed=51009)
    return dict(metrics={id:metrics[id] for id in ids},ledger=ledger,factors=factors,allocation=diag,factor_diagnostics=factor,paired_bootstrap=boot,days=int((ts[-1]-ts[J])/D),symbols=sy)
