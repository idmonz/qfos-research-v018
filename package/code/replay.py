"""Independent NumPy implementation of frozen C3 research semantics. No order API.
C3 legacy funding-gap heuristic is not proof of historical schedule completeness.
"""
import numpy as np
from datetime import datetime, timezone
D=86400000
MODELS=('CASH','T30','LSC','A_LSCVOL6','B_EQTOP2_6','EQ6','CORE6','RV6','EV6','C_STATIC','C_SHRINK','C_GROSS_CONTROL')
SLEEVES=('A_LSCVOL6','RV6','EV6')
def ms(x): return int(datetime.fromisoformat(x).replace(tzinfo=timezone.utc).timestamp()*1000) if isinstance(x,str) else int(x)
def require(x,msg):
    if not x: raise ValueError(msg)
def arrays(data, end, static_start=None):
    sy=list(data); n=len(sy); require(n>=(4 if static_start is not None else 5),'insufficient universe')
    k=np.stack([np.asarray(data[s]['k'],float) for s in sy],axis=1); ts=k[:,0,0].astype(np.int64); N=len(ts)
    require(np.all(k[:,:,0]==ts[:,None]) and np.all(np.diff(ts)==D) and ts[-1]==ms(end),'bar calendar')
    require(np.all(np.isfinite(k)) and np.all(k[:,:,1:]>0) and np.all(k[:,:,2]>=np.maximum(k[:,:,1],k[:,:,4])) and np.all(k[:,:,3]<=np.minimum(k[:,:,1],k[:,:,4])),'OHLCV')
    fc=np.zeros((N,n)); fr=fc.copy()
    for j,s in enumerate(sy):
        f=np.asarray(data[s]['f'],float); require(f.ndim==2 and f.shape[1]==3 and len(f)>0 and np.isfinite(f[:,:2]).all(),f'funding invalid {s}')
        bad=~np.isfinite(f[:,2]) | (f[:,2]<=0)
        require(not bad.any() or (static_start is not None and np.all(np.isnan(f[bad,2])) and np.all(f[bad,0]<ms(static_start)-D)), f'funding mark unavailable {s}')
        t=f[:,0].astype(np.int64); delta=np.diff(t); require(t[0]>=ts[0] and t[0]<=ts[0]+D/3+60000 and t[-1]>=ts[-1]-D/3-60000 and t[-1]<=ts[-1] and np.all((delta>0)&(delta<=D/3+60000)),f'funding coverage {s}; resolve source gap or audited schedule, never fill zero')
        a=(t-ts[0]+D-1)//D; b=(t-ts[0])//D
        np.add.at(fc[:,j],a[~bad],f[~bad,1]*f[~bad,2]); np.add.at(fr[:,j],b,f[:,1])
    R=np.zeros((N,n));R[1:]=np.log(k[1:,:,4]/k[:-1,:,4]);return sy,ts,k,fc,fr,R

def signals(ts,k,fr,R):
    N,n=R.shape; F=75; sig={}; mr=np.zeros(n,bool); age=np.zeros(n,int); br=np.zeros(n,bool); lock={}
    def cap(w,t):
        vol=np.std(R[t-60:t]@w)*np.sqrt(365);return w*min(1,1/max(1,np.abs(w).sum()),.06/max(.001,vol))
    def rank(v,reverse,kk):
        ix=np.lexsort((np.arange(n),v));w=np.zeros(n);w[ix[:kk]]=(1 if reverse else -1)/(2*kk);w[ix[-kk:]]=-(1 if reverse else -1)/(2*kk);return w
    for t in range(F,N-1):
        h=t-1;c=k[h,:,4];r=c/k[h-30,:,4]-1;vol=np.std(R[t-30:t],axis=0)*np.sqrt(365)
        T=(r>0).astype(float)/n; L=np.where(np.abs(r)>.02,np.sign(r),0)/n; A=L*np.minimum(2,.4/np.maximum(.01,vol)); trend=(T+L)/2
        shock=R[h]/np.maximum(1e-9,np.std(R[h-30:h],axis=0)); vr=k[h,:,5]/k[h-30:h,:,5].mean(axis=0); S=((shock<=-2)&(vr>=1.5)).astype(float)/n
        cs=k[t-20:t,:,4];z=(c-cs.mean(axis=0))/np.maximum(1e-9,cs.std(axis=0)); old=mr.copy(); age[old]+=1;exit_=old&((z>=0)|(age>=5));mr[exit_]=False;age[exit_]=0;entry=(~old)&(z<=-2);mr[entry]=True;age[entry]=0;M=mr.astype(float)/n
        old=br.copy();br[old&(c<k[h-10:h,:,3].min(axis=0))]=False;br[(~old)&(c>k[h-20:h,:,2].max(axis=0))]=True;B=br.astype(float)/n
        if t==F or datetime.fromtimestamp(int(ts[t])/1000,timezone.utc).weekday()==0:
            x=R[t-14:t].sum(axis=0); f=fr[t-7:t].sum(axis=0);r=R[t-2:t].sum(axis=0)
            lock={f'{name}{kk}':rank(v,rev,kk) for name,v,rev in [('x',x,False),('f',f,True),('r',r,True)] for kk in (1,2)}
        eq=lambda kk:np.mean([trend,lock[f'x{kk}'],lock[f'f{kk}'],lock[f'r{kk}'],S,M,B],axis=0)
        sig[t]={'T30':cap(T,t),'LSC':cap(L,t),'A_LSCVOL6':cap(A,t),'B_EQTOP2_6':cap(eq(2),t),'EQ6':cap(eq(1),t),'CORE6':cap((T+lock['x1'])/2,t),'RV6':cap(np.mean([lock['x2'],lock['f2'],lock['r2']],axis=0),t),'EV6':cap(np.mean([S,M,B],axis=0),t),'reg':int(R[t-30:t].mean(axis=1).sum()>0)}
    return sig,cap

def account_step(state,w,t,ts,k,fc,cost):
    old,q=state; p=k[t,:,1]; op=k[t-1,:,1] if t else p; price=q*(p-op);fund=-q*fc[t]; pre=old+price.sum()+fund.sum();rate=cost/20000
    require(pre>0 and np.abs(w).sum()<=1+1e-10 and 0<=rate<1,'bad pretrade/gross/cost')
    # Independent bisection of monotone post-cost NAV equation; not JS fixed-point iteration.
    lo,hi=0.,pre
    def equation(e): return e+np.sum(np.abs(w*e-q*p))*rate-pre
    require(equation(lo)<0,'insolvent cost')
    for _ in range(52):
        mid=(lo+hi)/2
        if equation(mid)>0:hi=mid
        else:lo=mid
    nav=(lo+hi)/2; nq=w*nav/p; fee=np.abs(nq-q)*p*rate;turn=np.abs(nq-q)@p/old
    require(nav>0 and abs(nav-old-price.sum()-fund.sum()+fee.sum())<1e-7,'NAV reconciliation')
    return (nav,nq),dict(t=int(ts[t]),nav=float(nav),ret=float(nav/old-1),price=float(price.sum()),fund=float(fund.sum()),fee=float(fee.sum()),gross=float(np.abs(nq)@p/nav),turnover=float(turn),oldq=q.tolist(),q=nq.tolist(),orders=(nq-q).tolist(),prices=p.tolist(),priceByAsset=price.tolist(),fundByAsset=fund.tolist(),feeByAsset=fee.tolist())

def hac(x):
    x=np.asarray(x);e=x-x.mean();L=min(7,len(e)-1);v=np.mean(e**2)
    for k in range(1,L+1):v+=2*(1-k/(L+1))*(e[k:]@e[:-k])/len(e)
    return np.sqrt(max(0,v)/len(e))
def replay(data,cost=10,lag=0,start='2025-07-01',end='2026-12-01'):
    sy,ts,k,fc,fr,R=arrays(data,end);N,n=R.shape;ix=np.flatnonzero(ts==ms(start));require(len(ix)==1 and ix[0]>165 and lag in (0,1),'eval dates / lag');J=int(ix[0]);sig,cap=signals(ts,k,fr,R)
    zero=np.zeros(n);state={m:(10000.,zero.copy()) for m in MODELS};shadow={m:(10000.,zero.copy()) for m in SLEEVES}; history={m:[] for m in SLEEVES};entry={};ledger={m:[] for m in MODELS};diag=[]
    for t in range(75+lag,N):
        u=min(t-lag,N-2);s=sig[u];ws=np.stack([s[m] for m in SLEEVES]);b=[]
        for m in SLEEVES:
            h=[x for x in history[m] if x['i']<t-1][-365:];g=[x['ret'] for x in h if x['reg']==s['reg']];all_=[x['ret'] for x in h]
            if len(h)<90 or len(g)<30:b.append(0.);continue
            mu=(sum(g)+60*np.mean(all_))/(len(g)+60);se=max(.0001,hac(g),hac(all_));b.append(max(0,min(1,(mu-1.28*se)/max(.0001,2*se)))/3)
        static=cap(ws.mean(axis=0),u);cond=cap(np.asarray(b)@ws,u);control=static*(np.abs(cond).sum()/np.abs(static).sum() if np.abs(static).sum()>0 else 0)
        targets={m:s[m] for m in MODELS if m in s};targets.update(CASH=zero,C_STATIC=static,C_SHRINK=cond,C_GROSS_CONTROL=control)
        for m in SLEEVES:
            old=shadow[m][0];shadow[m],row=account_step(shadow[m],zero if t==N-1 else targets[m],t,ts,k,fc,cost)
            if m in entry:
                r,f,pre=entry[m];history[m].append(dict(i=t,t=int(ts[t]),reg=r,ret=(row['price']+row['fund']-f)/pre))
            entry[m]=(s['reg'],row['fee'],old+row['price']+row['fund'])
        if t>=J:
            for m in MODELS:
                state[m],row=account_step(state[m],zero if t==N-1 else targets[m],t,ts,k,fc,cost);ledger[m].append(row)
            diag.append(dict(t=int(ts[t]),reg=s['reg'],b=b,staticGross=float(np.abs(static).sum()),conditionalGross=float(np.abs(cond).sum())))
    metrics={}
    for m,rows in ledger.items():
        nav=np.array([10000.]+[r['nav'] for r in rows]);ret=np.array([r['ret'] for r in rows]);v=ret.std()*np.sqrt(365);total=nav[-1]/10000-1
        require(np.all(state[m][1]==0) and abs(nav[-1]-10000-sum(r['price']+r['fund']-r['fee'] for r in rows))<1e-6,'terminal reconciliation')
        metrics[m]=dict(total=100*total,cagr=100*((1+total)**(365/((ts[-1]-ts[J])/D))-1),mdd=100*np.max(1-nav/np.maximum.accumulate(nav)),vol=100*v,sharpe=ret.mean()*365/v if v else 0.,turnover=sum(r['turnover'] for r in rows),price=sum(r['price'] for r in rows)/100,funding=sum(r['fund'] for r in rows)/100,fee=sum(r['fee'] for r in rows)/100,avgGross=np.mean([r['gross'] for r in rows]),worstDay=100*ret.min())
    return dict(metrics=metrics,ledger=ledger,diag=diag,shadow_labels=history,days=int((ts[-1]-ts[J])/D),avgBudget=np.mean([x['b'] for x in diag],axis=0).tolist())

STATIC_MODELS=('T30','LSC','A_LSCVOL6','B_EQTOP2_6','EQ6','CORE6','C_STATIC')
def static_replay(data,cost=10,lag=0,start='2024-01-01',end='2026-12-01'):
    """C4 static branch. Missing mark only in signal-only warmup; no shadow labels or positions before evaluation.
    Same targets as C3, supports four names; never claims exact C3 reproduction."""
    sy,ts,k,fc,fr,R=arrays(data,end,static_start=start); N,n=R.shape
    ix=np.flatnonzero(ts==ms(start));require(len(ix)==1 and ix[0]>=76 and lag in (0,1),'dates');J=int(ix[0]);sig,cap=signals(ts,k,fr,R);zero=np.zeros(n)
    state={m:(10000.,zero.copy()) for m in STATIC_MODELS};ledger={m:[] for m in STATIC_MODELS}
    for t in range(J,N):
        u=min(t-lag,N-2);s=sig[u];w={m:s[m] for m in STATIC_MODELS if m in s};w['C_STATIC']=cap(np.stack([s[m] for m in SLEEVES]).mean(axis=0),u)
        for m in STATIC_MODELS:
            state[m],row=account_step(state[m],zero if t==N-1 else w[m],t,ts,k,fc,cost);ledger[m].append(row)
    metrics={}
    for m,rows in ledger.items():
        nav=np.array([10000.]+[r['nav'] for r in rows]);ret=np.array([r['ret'] for r in rows]);v=ret.std()*np.sqrt(365);total=nav[-1]/10000-1;years={}
        for r in rows:
            y=datetime.fromtimestamp(r['t']/1000,timezone.utc).year;years[y]=years.get(y,1.)*(1+r['ret'])
        require(np.all(state[m][1]==0) and abs(nav[-1]-10000-sum(r['price']+r['fund']-r['fee'] for r in rows))<1e-6,'terminal reconciliation')
        metrics[m]=dict(total=100*total,cagr=100*((1+total)**(365/((ts[-1]-ts[J])/D))-1),mdd=100*np.max(1-nav/np.maximum.accumulate(nav)),vol=100*v,sharpe=ret.mean()*365/v if v else None,turnover=sum(r['turnover'] for r in rows),price=sum(r['price'] for r in rows)/100,funding=sum(r['fund'] for r in rows)/100,fee=sum(r['fee'] for r in rows)/100,avgGross=np.mean([r['gross'] for r in rows]),years={str(y):100*(v-1) for y,v in years.items()})
    return dict(metrics=metrics,ledger=ledger,days=int((ts[-1]-ts[J])/D))
