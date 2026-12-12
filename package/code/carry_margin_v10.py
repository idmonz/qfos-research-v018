"""C6 segregated-collateral stress replay. Research only, no authenticated APIs.
Linear USD-M contracts; mark-to-market accounting, no portfolio-margin offsets.
Daily OHLC extreme envelope is conservative, not historical liquidation proof.
Maintenance/initial margin assumptions are hypothetical, not historical exchange tiers.
"""
import numpy as np
from datetime import datetime,timezone
from replay import ms,D,require


def replay_margin(data,start,end,cost=10,target=.6,policy='GUARD',maintenance=.01,liq_buffer=.005,initial=.5,trigger=.85):
    require(policy in ('MONTHLY','WEEKLY','DAILY','GUARD') and 0<target<=trigger<1 and 0<=cost<=100 and 0<maintenance+liq_buffer<initial<=1,'spec')
    sy=list(data);n=len(sy);require(n>0,'universe');ts=np.array([int(r[0]) for r in data[sy[0]]['spot']]);N=len(ts);require(np.all(np.diff(ts)==D) and ts[-1]==ms(end),'calendar')
    matrices={name:np.empty((N,n,4)) for name in ('spot','perp','mark')};F=np.zeros((N,n));badF=F.copy()
    for j,s in enumerate(sy):
        for name,a in matrices.items():
            b=np.asarray(data[s][name],float);require(len(b)==N and np.all(b[:,0]==ts) and b.shape[1]>=5,'price alignment');v=b[:,1:5];require(np.isfinite(v).all() and np.all(v>0) and np.all(v[:,1]>=np.maximum(v[:,0],v[:,3])) and np.all(v[:,2]<=np.minimum(v[:,0],v[:,3])),'OHLC');a[:,j]=v
        f=np.asarray(data[s]['f'],float);require(f.ndim==2 and f.shape[1]==3 and len(f)>0 and np.isfinite(f).all() and np.all(f[:,2]>0),'funding mark missing');t=f[:,0].astype(np.int64);require(t[0]>=ts[0] and t[0]<=ts[0]+D/3+60000 and t[-1]>=ts[-1]-D/3-60000 and t[-1]<=ts[-1] and np.all((np.diff(t)>0)&(np.diff(t)<=D/3+60000)),'funding coverage');a=(t-ts[0]+D-1)//D;v=f[:,1]*f[:,2];np.add.at(F[:,j],a,v);np.add.at(badF[:,j],a,np.minimum(v,0))
    S,P,M=[matrices[x] for x in ('spot','perp','mark')];ix=np.flatnonzero(ts==ms(start));require(len(ix)==1 and 0<ix[0]<N-1,'eval start');J=int(ix[0]);q=np.zeros(n);cash=10000.;wallet=np.zeros(n);oldnav=10000.;peak=oldnav;rows=[];stop=None;rate=cost/20000
    for t in range(J,N):
        s,p,m=S[t,:,0],P[t,:,0],M[t,:,0];last=t==N-1;date=datetime.fromtimestamp(int(ts[t])/1000,timezone.utc);spotp=float(q@(s-S[t-1,:,0]));perpp=q*(M[t-1,:,0]-m);fund=q*F[t];wallet0=wallet.copy();wallet+=perpp+fund;pre=cash+float(q@s)+wallet.sum();active=q>1e-12
        # Conservative interval envelope: full adverse funding before beneficial credits.
        mh=np.maximum(M[t-1,:,1],m);sh=np.maximum(S[t-1,:,1],s);sl=np.minimum(S[t-1,:,2],s);worst=wallet0+q*(M[t-1,:,0]-mh)+q*badF[t];need=q*mh*(maintenance+liq_buffer);lowernav=cash+q@sl+worst.sum();uppergross=float(q@(sh+mh)/lowernav) if lowernav>0 else None
        ratio=float(np.min(worst[active]/(q[active]*mh[active]))) if active.any() else None
        pre_gross=float(q@(s+m)/pre) if pre>0 else None
        if pre<=0 or np.any(wallet[active]<=q[active]*m[active]*maintenance) or np.any(worst[active]<=need[active]):
            stop=dict(t=int(ts[t]),reason='MARGIN_ENVELOPE_BLOCK',pre_nav=float(pre),min_margin_ratio=ratio,pre_gross=pre_gross,lowernav=float(lowernav));break
        reb=t==J or last or policy=='DAILY' or (date.weekday()==0 if policy=='WEEKLY' else date.day==1) or (policy=='GUARD' and pre_gross>=trigger)
        fee=0.;execution=0.;dq=np.zeros(n);transfer=np.zeros(n)
        if reb:
            # Delta match by quantity. Desired gross measured on mark+spot.
            w=np.zeros(n) if last else np.full(n,target/n);lo=0.;hi=pre*1.1
            def calc(e):
                nn=w*e/(s+m);d=nn-q;fee=float(np.abs(d)@(s+p)*rate);execution=float(d@(p-m));return nn,d,fee,execution,e+fee-execution-pre
            require(calc(lo)[-1]<=0 and calc(hi)[-1]>=0,'NAV root')
            for _ in range(55):
                mid=(lo+hi)/2
                if calc(mid)[-1]>0:hi=mid
                else:lo=mid
            nn,dq,fee,execution,_=calc((lo+hi)/2);cash-=float(dq@s+np.abs(dq)@s*rate);wallet+=dq*(p-m)-np.abs(dq)*p*rate
            # Explicit transfers only at rebalance: no spot collateral credit between rebalances.
            residual=cash+wallet.sum();newwallet=np.zeros(n) if last else np.full(n,residual/n);transfer=newwallet-wallet;cash-=transfer.sum();wallet=newwallet;q=nn
            if cash < -1e-7 or np.any(wallet+1e-8<initial*q*m):
                stop=dict(t=int(ts[t]),reason='INITIAL_MARGIN_OR_CASH_BLOCK',cash=float(cash),wallet=wallet.tolist(),q=q.tolist());break
        nav=float(cash+q@s+wallet.sum());require(abs(nav-oldnav-spotp-perpp.sum()-fund.sum()+fee-execution)<1e-7,'reconcile')
        gross=float(q@(s+m)/nav);peak=max(peak,nav);rows.append(dict(t=int(ts[t]),nav=nav,ret=nav/oldnav-1,spot_pnl=spotp,perp_mark_pnl=float(perpp.sum()),funding=float(fund.sum()),fees=fee,execution=execution,spot_cash=float(cash),wallet=wallet.tolist(),spot_q=q.tolist(),perp_q=(-q).tolist(),transfer=transfer.tolist(),pre_gross=pre_gross,gross=gross,gross_upper_bound=uppergross,min_margin_ratio=ratio,dd=1-nav/peak,rebalance=reb));oldnav=nav
    complete=stop is None and len(rows)==N-J;require(not complete or np.all(q==0),'terminal position');g=[r['pre_gross'] for r in rows if r['pre_gross'] is not None]+[r['gross'] for r in rows];u=[r['gross_upper_bound'] for r in rows if r['gross_upper_bound'] is not None];rat=[r['min_margin_ratio'] for r in rows if r['min_margin_ratio'] is not None];r=np.array([x['ret'] for x in rows]);vol=r.std()*np.sqrt(365) if len(r) else None
    return dict(authority=0,status='DAILY_ENVELOPE_RESEARCH_ONLY' if complete else 'CENSORED_MARGIN_BLOCK',complete=complete,stop=stop,days=N-1-J,rows=rows,metrics=dict(cagr=100*((oldnav/10000)**(365/(N-1-J))-1) if complete else None,total=100*(oldnav/10000-1),vol=100*vol if vol is not None else None,sharpe=float(r.mean()*365/vol) if vol else None,mdd=100*max([x['dd'] for x in rows],default=0),max_open_gross=max(g,default=0),max_joint_envelope_gross=max(u,default=None),open_gross_breach=sum(x['pre_gross'] is not None and x['pre_gross']>1+1e-10 for x in rows),envelope_gross_breach=sum(x['gross_upper_bound'] is None or x['gross_upper_bound']>1+1e-10 for x in rows),min_margin_ratio=min(rat,default=None),transfer_abs=sum(sum(abs(v) for v in x['transfer']) for x in rows),funding=sum(x['funding'] for x in rows)/100,fee=sum(x['fees'] for x in rows)/100,basis_and_exec=sum(x['spot_pnl']+x['perp_mark_pnl']+x['execution'] for x in rows)/100))
