"""C10: exact family coalition attribution, research-only, frozen C7 definitions.
Apply to verified v0.14 parent; no orders/network. Every subset keeps original denominator,
and is capped separately by frozen C7 risk/gross rules. No subset selection.
"""
import argparse, json, gzip, hashlib, math, sys, pathlib
import numpy as np
from scipy.stats import norm
LABELS=('Trend','CrossSection','Funding','Reversal','Shock')
CASES=((0,0),(10,0),(20,0),(40,0),(10,1))

def grouped_eq(data,ctx,k):
    W,O,fc,cov,st,mon,vol,cap=ctx
    C=np.array([data[s]['perp'] for s in data],float).transpose(1,0,2)[:,:,4]
    V=np.array([data[s]['perp'] for s in data],float).transpose(1,0,2)[:,:,5]
    T,n=C.shape; L=np.vstack([np.zeros(n),np.diff(np.log(C),axis=0)])
    f=np.zeros_like(C); ts=np.array(next(iter(data.values()))['perp'])[:,0]
    for i,s in enumerate(data):
        a=np.array([(r[0],r[1]) for r in data[s]['f']]); ft=a[:,0]
        for t in range(T):
            b=np.searchsorted(ft,ts[t]); q=max(0,b-40,np.searchsorted(ft,ts[t]-7*86400000))
            f[t,i]=-a[q:b,1].mean() if b>q else 0
    def rank(a):
        ix=np.argsort(-a,kind='stable');w=np.zeros(n);w[ix[:k]]=.5/k;w[ix[-k:]]=-.5/k;return w
    a=np.zeros((5,T,n));mr=np.zeros(n);age=np.zeros(n);br=np.zeros(n);lock=None
    for t in range(61,T):
        j=t-1;r=C[j]/C[j-30]-1;tr=(r>0)/n;ls=((r>.02).astype(float)-(r<-.02).astype(float))/n
        h=L[j-20:j];sh=((L[j]-h.mean(0))/np.maximum(h.std(0,ddof=1),1e-12)<=-2)&(V[j]>=1.5*V[j-20:j].mean(0))
        px=C[j-19:j+1];zz=(C[j]-px.mean(0))/np.maximum(px.std(0,ddof=1),1e-12)
        for i in range(n):
            if mr[i]:
                age[i]+=1
                if zz[i]>=0 or age[i]>=5:mr[i]=0;age[i]=0
            elif zz[i]<=-2:mr[i]=1/n;age[i]=0
            if br[i]:
                if C[j,i]<C[j-10:j,i].min():br[i]=0
            elif C[j,i]>C[j-20:j,i].max():br[i]=1/n
        if lock is None or mon[t]:lock=(rank(C[j]/C[j-14]-1),rank(f[t]),rank(1-C[j]/C[j-2]))
        a[:,t]=np.array([(tr+ls)/2+br,lock[0],lock[1],lock[2]+mr,sh/n])/7
    return a

def coalitions(a,cov):
    if a.shape[0]!=5:raise ValueError('five groups')
    masks=np.array([[(m>>i)&1 for i in range(5)] for m in range(32)])
    w=np.einsum('mf,fta->mta',masks,a)
    gross=np.abs(w).sum(2);v=np.sqrt(np.maximum(0,np.einsum('mti,tij,mtj->mt',w,cov,w)*365))
    w*=np.minimum(1,np.minimum(1/np.maximum(gross,1e-30),.06/np.maximum(v,1e-30)))[:,:,None]
    return w

def replay(w,O,fc,st,bp,lag):
    M,T,A=w.shape;fee=bp/20000;nav=np.full(M,10000.);q=np.zeros((M,A))
    rows=np.zeros((M,T-st-1,5))
    for j,t in enumerate(range(st,T-1)):
        target=w[:,t-lag];px=O[t];post=nav.copy()
        for _ in range(20):post=nav-fee*np.abs(target*post[:,None]-q*px).sum(1)
        new=target*post[:,None]/px
        entry=fee*np.abs((new-q)*px).sum(1);price=new@(O[t+1]-px);fund=-new@fc[t]
        exit=fee*np.abs(new*O[t+1]).sum(1) if t==T-2 else np.zeros(M)
        nxt=post+price+fund-exit
        if np.any(nxt<=0) or not np.isfinite(nxt).all() or np.max(abs(nxt-nav-price-fund+entry+exit))>1e-8:raise ValueError('accounting')
        rows[:,j]=np.column_stack([nxt/nav-1,price/nav,fund/nav,-(entry+exit)/nav,nxt])
        nav=nxt;q=new
    return rows

def shapley(values):
    # shape 32 x observations x channels
    s=np.zeros((5,*values.shape[1:]))
    for i in range(5):
        for m in range(32):
            if m&(1<<i):continue
            k=m.bit_count();weight=1/(5*math.comb(4,k))
            s[i]+=weight*(values[m|(1<<i)]-values[m])
    if not np.allclose(s.sum(0),values[-1]-values[0],atol=1e-12,rtol=1e-10):raise ValueError('Shapley efficiency')
    return s

def hac(x,lags=14):
    n=len(x);m=x.mean();z=x-m;v=z@z/n
    for j in range(1,lags+1):v+=2*(1-j/(lags+1))*(z[j:]@z[:-j])/n
    se=np.sqrt(max(0,v)/n);p=2*norm.sf(abs(m/se)) if se>0 else (1. if m==0 else 0.)
    return [float(m*36500),float((m-1.96*se)*36500),float((m+1.96*se)*36500),float(p)]

def holm(p):
    p=np.asarray(p);ix=np.argsort(p);o=np.zeros_like(p);o[ix]=np.minimum(1,np.maximum.accumulate(p[ix]*np.arange(len(p),0,-1)));return o

def run(parent,out):
    sys.path.insert(0,str(parent/'code'))
    from dataset_v11 import verify
    from c7_replay_v11 import signals,FAM
    d,m=verify(parent/'datasets/C8/perp');ctx=signals(d,m['config']['evaluation_start'])
    W,O,fc,cov,st,mon,vol,cap=ctx
    groups={'FAM_EW':np.array([W[k] for k in FAM])/5,'EQ1':grouped_eq(d,ctx,1),'EQ2':grouped_eq(d,ctx,2)}
    # FAM order is trend, cross section, funding, reversal, shock
    out.mkdir(parents=True,exist_ok=True)
    summary=[];attr=[];daily={};parity={};ts=np.array(next(iter(d.values()))['perp'])[:,0].astype('int64')
    years=ts[st:-1].astype('datetime64[ms]').astype('datetime64[Y]').astype(int)+1970
    for bp,lag in CASES:
        case=f'{bp}bp_lag{lag}'
        with gzip.open(parent/'results/C7_full'/f'{case}.json.gz','rt') as f:ref=json.load(f)['ledger']
        for model,a in groups.items():
            w=coalitions(a,cov)
            werr=float(np.max(abs(w[-1]-W[model])))
            if werr>1e-11:raise ValueError('target parity '+model)
            r=replay(w,O,fc,st,bp,lag)
            old=np.array(ref[model]);err=float(np.max(abs(old[:,1]-r[-1,:,0])));naverr=float(np.max(abs(old[:,0]-r[-1,:,4])))
            if err>1e-11 or naverr>1e-6:raise ValueError('replay parity')
            parity[f'{model}/{case}']={'target_max':werr,'return_max':err,'nav_max':naverr}
            phi=shapley(r[:,:,:4]); logphi=shapley(np.log1p(r[:,:,0]))
            for mask in range(32):
                x=r[mask,:,0];nav=np.r_[10000,r[mask,:,4]]
                summary.append(dict(model=model,case=case,mask=mask,groups='+'.join(LABELS[i] for i in range(5) if mask&(1<<i)) or 'CASH',cagr=100*((nav[-1]/10000)**(365/len(x))-1),mdd=100*np.max(1-nav/np.maximum.accumulate(nav)),vol=100*x.std(ddof=1)*np.sqrt(365),sharpe=x.mean()/x.std(ddof=1)*np.sqrt(365) if x.std(ddof=1)>0 else None))
            for i,k in enumerate(LABELS):
                est,lo,hi,p=hac(phi[i,:,0]);loo=r[-1,:,0]-r[31^(1<<i),:,0]
                attr.append(dict(model=model,case=case,family=k,annual_arithmetic_pp=est,ci95_low=lo,ci95_high=hi,p=p,annual_log_pp=float(logphi[i].mean()*36500),price_pp=float(phi[i,:,1].mean()*36500),funding_pp=float(phi[i,:,2].mean()*36500),fee_pp=float(phi[i,:,3].mean()*36500),loo_annual_pp=float(loo.mean()*36500),year_log_pp={str(y):float(logphi[i,years==y].sum()*100) for y in sorted(set(years))}))
            daily[f'{model}/{case}']={'returns':r[:,:,0].tolist(),'shapley':phi.tolist(),'log_shapley':logphi.tolist()}
    for row,p in zip(attr,holm([r['p'] for r in attr])):row['holm_p_75']=float(p)
    import csv
    for name,rows in [('coalitions.csv',summary),('attribution.csv',attr)]:
        with (out/name).open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    (out/'daily.json.gz').write_bytes(gzip.compress(json.dumps({'dates_ms':ts[st:-1].tolist(),'panels':daily},separators=(',',':'),allow_nan=False).encode(),mtime=0))
    receipt=dict(authority=0,status='HISTORICAL_ATTRIBUTION_NOT_PROMOTED',dataset_id=m['dataset_id'],cells=len(summary),intervals=len(summary)*(len(O)-st-1),contrasts=len(attr),parity=parity,source_code_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest())
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2))
    return receipt
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('parent',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);a=p.parse_args();print(json.dumps(run(a.parent.resolve(),a.output.resolve()),indent=2))
