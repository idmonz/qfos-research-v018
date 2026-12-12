"""Research-only delta-matched spot/perp diagnostic; not a margin simulator.
Input JSON: {symbol:{spot:[[open_ms,open,...]],perp:[[open_ms,open,high,...]],f:[[event_ms,rate,mark]]}}.
Requires full event marks, aligned UTC days; explicit terminal flatten. Gross breach is a blocker.
"""
import json,sys,math,datetime as dt
import numpy as np
D=86400000

def replay(data,start='2024-01-01',cost=10,policy='CARRY_MONTHLY',strict=False):
    if policy not in ('CARRY_MONTHLY','CARRY_WEEKLY','CARRY_POS30','CARRY_HURDLE30'):raise ValueError('policy')
    if not data or cost<0:raise ValueError('input')
    sy=list(data); n=len(sy); ts=np.asarray([int(r[0]) for r in data[sy[0]]['spot']]); N=len(ts)
    if N<31 or np.any(np.diff(ts)!=D):raise ValueError('UTC grid')
    S=np.zeros((N,n));P=S.copy();H=S.copy();F=S.copy();R=S.copy()
    for j,s in enumerate(sy):
        x=data[s]; a=x['spot'];b=x['perp'];f=x['f']
        if [int(r[0]) for r in a]!=list(ts) or [int(r[0]) for r in b]!=list(ts):raise ValueError('alignment')
        S[:,j]=[float(r[1]) for r in a];P[:,j]=[float(r[1]) for r in b];H[:,j]=[float(r[2]) for r in b]
        if not f or f[0][0]>ts[0]+D/3+60000 or f[-1][0]<ts[-1]-D/3-60000:raise ValueError('fund coverage')
        prev=None
        for t,r,m in f:
            t=int(t);r=float(r);m=float(m)
            if not math.isfinite(r) or not math.isfinite(m) or m<=0 or (prev is not None and not 0<t-prev<=D/3+60000):raise ValueError('fund gap/mark')
            prev=t; aidx=math.ceil((t-int(ts[0]))/D);bidx=(t-int(ts[0]))//D
            if 0<=aidx<N:F[aidx,j]+=r*m
            if 0<=bidx<N:R[bidx,j]+=r
    if not np.all(np.isfinite(S+P+H)) or np.any(S<=0) or np.any(P<=0) or np.any(H<P):raise ValueError('prices')
    startms=int(dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc).timestamp()*1000);ix=np.flatnonzero(ts==startms)
    if len(ix)!=1 or ix[0]<30 or ix[0]>=N-1:raise ValueError('start')
    j0=int(ix[0]);q=np.zeros(n);entry=q.copy();nav=10000.;rows=[];breach=False;maxrise=0.;peak=nav
    for t in range(j0,N):
        date=dt.datetime.fromtimestamp(int(ts[t])/1000,dt.timezone.utc);last=t==N-1
        reb=t==j0 or last or (date.weekday()==0 if policy=='CARRY_WEEKLY' else date.day==1)
        dp=float(q@(S[t]-S[t-1]-P[t]+P[t-1]));df=float(q@F[t]);old=nav;pre=old+dp+df;nn=q.copy();fee=0.
        active=(q>0)&(entry>0)
        if active.any():maxrise=max(maxrise,float(np.max(np.maximum(H[t-1,active],P[t,active])/entry[active]-1)))
        if reb:
            eligible=np.ones(n,dtype=bool)
            if policy in ('CARRY_POS30','CARRY_HURDLE30'):eligible=R[t-30:t].sum(axis=0)>(0 if policy=='CARRY_POS30' else 2*cost/10000+.002)
            w=np.zeros(n) if last else .8/n*eligible;prices=S[t]+P[t];rate=cost/20000
            lo=0.;hi=pre
            for _ in range(64):
                eq=(lo+hi)/2;nn=w*eq/prices;fee=float(np.abs(nn-q)@prices*rate)
                if eq+fee>pre:hi=eq
                else:lo=eq
            eq=(lo+hi)/2;nn=w*eq/prices;fee=float(np.abs(nn-q)@prices*rate);entry=np.where(nn>0,P[t],0)
        nav=pre-fee
        if nav<=0 or not math.isfinite(nav):raise ValueError('nonpositive nav')
        gross=float(nn@(S[t]+P[t])/nav);breach|=gross>1+1e-10;peak=max(peak,nav)
        rows.append(dict(ts=int(ts[t]),old_nav=old,nav=nav,spot_qty=nn.tolist(),perp_qty=(-nn).tolist(),basis_pnl=dp,funding=df,fee=fee,gross=gross,unallocated_gross_proxy=1-gross,ret=nav/old-1,dd=1-nav/peak,turnover=float(np.abs(nn-q)@(S[t]+P[t])/old)));q=nn
    if abs(nav-10000-sum(r['basis_pnl']+r['funding']-r['fee'] for r in rows))>1e-6:raise ValueError('reconciliation')
    return dict(status='GROSS_BREACH_MARGIN_UNVERIFIED' if breach else 'MARGIN_UNVERIFIED',strict_gate_pass=False,strict_requested=strict,authority=0,max_gross=max(r['gross'] for r in rows),max_perp_trade_high_rise_since_reset=maxrise,cagr=(nav/10000)**(365/(N-1-j0))-1,rows=rows)

if __name__=='__main__':
    data=json.load(open(sys.argv[1]));r=replay(data,*sys.argv[3:4],**({'cost':float(sys.argv[4])} if len(sys.argv)>4 else {}),**({'policy':sys.argv[5]} if len(sys.argv)>5 else {}));json.dump(r,open(sys.argv[2],'w'),indent=2,allow_nan=False)
