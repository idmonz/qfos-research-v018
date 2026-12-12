"""Frozen C7 reconstruction, independent NumPy port of documented C7 research rules.
Separate from v0.10 engine; not a claim of equivalence to v0.10. Research only.
"""
import numpy as np
from independent_v11 import interval_replay,DAY
from replay import ms
FAM=['F_TREND','F_X','F_FUND','F_REV','F_SHOCK']
CMP=[('SAFE','FAM_EW','ERC_SAFE'),('ACTIVE','FAM_EW','ERC_ACTIVE'),('ADD','FAM_EW','ADD_RESID'),('ADDBN','FAM_EW','ADD_BN'),('REPLACE','FAM_EW','REPLACE_REV'),('TOP','EQ1','EQ2'),('BN','RESID_REV','RESID_BN')]
CASES=[(0,0),(10,0),(20,0),(40,0),(10,1)]
def signals(data,start):
    sy=list(data);n=len(sy);K=np.array([data[s]['perp'] for s in sy],float).transpose(1,0,2);ts=K[:,0,0].astype('int64');st=int(np.flatnonzero(ts==ms(start))[0]);T=len(ts);O,C,V=K[:,:,1],K[:,:,4],K[:,:,5]
    if n<4 or st<62:raise ValueError('C7 warmup/universe')
    L=np.vstack([np.zeros(n),np.log(C[1:]/C[:-1])]);M=L.mean(1);fc=np.zeros((T-1,n));fs=np.zeros_like(C);cov=np.zeros((T,n,n));mon=(ts//DAY+3)%7==0
    for i,s in enumerate(sy):
        a=data[s]['f'];ft=np.array([r[0] for r in a]);fr=np.array([r[1] for r in a]);
        for t,r,m in a:
            j=np.searchsorted(ts,t,side='left')-1
            if 0<=j<T-1:
                if m is None and j>=st:raise ValueError('missing mark')
                if m is not None:fc[j,i]+=r*m
        for t in range(T):
            b=np.searchsorted(ft,ts[t]);a0=max(0,b-40,np.searchsorted(ft,ts[t]-7*DAY));fs[t,i]=-fr[a0:b].mean() if b>a0 else 0
    for t in range(61,T):cov[t]=np.cov(L[t-60:t],rowvar=False,ddof=1)
    def vol(w,t):return np.sqrt(max(0,w@cov[t]@w*365))
    def cap(w,t):return w*min(1,1/max(np.abs(w).sum(),1e-30),.06/max(vol(w,t),1e-30))
    def rank(x,k):
        order=np.argsort(-x,kind='stable');w=np.zeros(n);w[order[:k]]=.5/k;w[order[-k:]]=-.5/k;return w
    def reg(x,y):
        z=x-x.mean();den=z@z;b=z@(y-y.mean())/den if den>1e-18 else 0;return y.mean()-b*x.mean(),b
    def neutral(w,t):
        b=np.array([reg(M[t-60:t],L[t-60:t,i])[1] for i in range(n)]);b-=b.mean();w=w-w.mean();return w-b*(b@w)/(b@b) if b@b>1e-12 else w
    W={};mr=np.zeros(n);age=np.zeros(n);br=np.zeros(n);lock=None
    def add(k,t,w):W.setdefault(k,np.zeros_like(C))[t]=cap(w,t)
    for t in range(61,T):
        j=t-1;r=C[j]/C[j-30]-1;tr=(r>0)/n;ls=((r>.02).astype(float)-(r<-.02).astype(float))/n;av=ls*np.minimum(2,.4/np.maximum(np.sqrt(np.diag(cov[t])*365),1e-12));hist=L[j-20:j];sh=((L[j]-hist.mean(0))/np.maximum(hist.std(0,ddof=1),1e-12)<=-2)&(V[j]>=1.5*V[j-20:j].mean(0));sh=sh/n;px=C[j-19:j+1];zz=(C[j]-px.mean(0))/np.maximum(px.std(0,ddof=1),1e-12)
        for i in range(n):
            if mr[i]:
                age[i]+=1
                if zz[i]>=0 or age[i]>=5:mr[i]=0;age[i]=0
            elif zz[i]<=-2:mr[i]=1/n;age[i]=0
            if br[i]:
                if C[j,i]<C[j-10:j,i].min():br[i]=0
            elif C[j,i]>C[j-20:j,i].max():br[i]=1/n
        if lock is None or mon[t]:
            x=C[j]/C[j-14]-1;rv=1-C[j]/C[j-2];res=np.zeros(n)
            if t>=63:
                for i in range(n):
                    o=(L[t-62:t].sum(1)-L[t-62:t,i])/(n-1);y=L[t-62:t,i];a,b=reg(o[:60],y[:60]);res[i]=-sum(y[60:]-a-b*o[60:])
            lock=dict(x1=rank(x,1),x2=rank(x,2),f1=rank(fs[t],1),f2=rank(fs[t],2),r1=rank(rv,1),r2=rank(rv,2),res=rank(res,2))
        m=lambda *x:np.mean(x,axis=0);trn=m(tr,ls);a=lock
        for k,w in dict(T30=tr,LSC=ls,A_LSCVOL=av,EQ1=m(trn,a['x1'],a['f1'],a['r1'],sh,mr,br),EQ2=m(trn,a['x2'],a['f2'],a['r2'],sh,mr,br),REV=a['r2'],REV_BN=neutral(a['r2'],t),RESID_REV=a['res'],RESID_BN=neutral(a['res'],t),F_TREND=m(tr,ls,br),F_X=a['x2'],F_FUND=a['f2'],F_REV=m(a['r2'],mr),F_SHOCK=sh).items():add(k,t,w)
        add('C_STATIC',t,m(W['A_LSCVOL'][t],cap(m(a['x2'],a['f2'],a['r2']),t),cap(m(sh,mr,br),t)));add('AB_EW',t,m(W['A_LSCVOL'][t],W['EQ1'][t],W['EQ2'][t]));add('FAM_EW',t,m(*(W[k][t] for k in FAM)))
    return W,O,fc,cov,st,mon,vol,cap

def run_case(ctx,bp,lag):
    W,O,fc,cov,st,mon,vol,cap=ctx;T,n=O.shape
    shadow=np.array([interval_replay(O,fc,W[k],st,bp,0,cov)[:,1] for k in FAM]).T;active=(np.abs(np.array([W[k][st:T-1] for k in FAM])).sum(2).T>1e-10)|(abs(shadow)>1e-12)
    names=['ERC_RAW','ERC_CAP','ERC_ACTIVE','ERC_SAFE'];b={k:np.ones(5)/5 for k in names};p=dict(W);p.update({k:np.zeros_like(O) for k in names});bud={k:[] for k in names}
    for t in range(st-1,T):
        i=t-st-1
        if i>=60 and mon[t]:
            h=shadow[i-60:i];a=active[i-60:i];cnt=a.sum(0);S=np.cov(h,rowvar=False,ddof=1);S=.5*S+.5*np.diag(np.diag(S))
            for k in names:
                ids=np.flatnonzero((np.diag(S)>1e-14)&((cnt>=12) if k in ('ERC_ACTIVE','ERC_SAFE') else True));B=np.zeros(5)
                if len(ids):
                    A=S[np.ix_(ids,ids)].copy()
                    if k=='ERC_SAFE':A[np.diag_indices(len(ids))]=np.maximum(np.diag(A),.25*(h[:,ids]**2*a[:,ids]).sum(0)/cnt[ids])
                    x=np.ones(len(ids))
                    for _ in range(150):
                        delta=0.
                        for j in range(len(ids)):
                            c=max(A[j,j],1e-14);v=A[j]@x-A[j,j]*x[j];y=(-v+np.sqrt(v*v+4*c))/(2*c);delta=max(delta,abs(y-x[j])/max(1,abs(x[j])));x[j]=y
                        if delta<1e-10:break
                    B[ids]=x/x.sum()
                    if k in ('ERC_CAP','ERC_SAFE'):B=np.minimum(B,.25)
                b[k]=B
        for k in names:
            p[k][t]=cap(b[k]@np.array([W[f][t] for f in FAM]),t)
            if st<=t<T-1:bud[k].append(b[k].copy())
    for k,v in [('ADD_RESID',.8*W['FAM_EW']+.2*W['RESID_REV']),('ADD_BN',.8*W['FAM_EW']+.2*W['RESID_BN']),('REPLACE_REV',np.mean([W[k] for k in ['F_TREND','F_X','F_FUND','RESID_REV','F_SHOCK']],axis=0))]:p[k]=np.array([cap(w,t) for t,w in enumerate(v)])
    for label,x,y in CMP:
        for mode in ('risk','gross'):
            a,b=p[x],p[y];v=lambda w,t:vol(w,t) if mode=='risk' else abs(w).sum();va=np.array([v(w,t) for t,w in enumerate(a)]);vb=np.array([v(w,t) for t,w in enumerate(b)]);m=np.minimum(va,vb)
            for tag,w,r in [('base',a,va),('test',b,vb)]:p[f'{label}_{mode}_{tag}']=w*np.divide(m,r,out=np.zeros(T),where=r>1e-14)[:,None]
    result={k:interval_replay(O,fc,w,st,bp,lag,cov) for k,w in p.items()};ret=(O[st+1:]-O[st:-1]-fc[st:])/O[st:-1];factors=np.column_stack([ret[:,0],ret[:,1:].mean(1)-ret[:,0],*[np.sum(W[k][st:T-1]*ret,axis=1) for k in ('F_X','F_FUND','REV')]])
    return result,factors,bud

def metrics(a):
    r=a[:,1];nav=np.r_[10000,a[:,0]];return dict(cagr=float(100*((nav[-1]/10000)**(365/len(r))-1)),vol=float(100*r.std(ddof=1)*np.sqrt(365)),mdd=float(100*np.max(1-nav/np.maximum.accumulate(nav))),price=float(a[:,2].sum()),funding=float(a[:,3].sum()),fees=float(a[:,4:6].sum()),final=float(nav[-1]))
