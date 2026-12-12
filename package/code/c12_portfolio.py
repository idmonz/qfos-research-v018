"""C12 isolated consumed-history experiment, not formal T1. No orders/network."""
import argparse,csv,gzip,hashlib,json,sys
from pathlib import Path
import numpy as np
from scipy.stats import norm
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def targets(data,cov):
    K=np.array([x['perp'] for x in data.values()],float).transpose(1,0,2)
    C,V=K[:,:,4],K[:,:,5];T,n=C.shape
    if n<4 or np.any(C<=0) or np.any(V<=0) or not np.isfinite(K).all():raise ValueError('bad input')
    if not np.all(np.diff(K[:,:,0],axis=0)==86400000):raise ValueError('date gaps')
    L=np.vstack([np.zeros(n),np.diff(np.log(C),axis=0)])
    I=abs(L)/V;names=['LV','LV_RESID','ILL_MEAN','VOL','LOW_DVOL','VCR_LOW','VCR_HIGH','VCR_ALL'];w={k:np.zeros_like(C) for k in names}
    def rank(z):
        ix=np.argsort(-z,kind='stable');a=np.zeros(n);a[ix[:2]]=.25;a[ix[-2:]]=-.25;return a
    def center(s,active):
        a=np.zeros(n)
        if active.sum()<2:return a
        z=s[active];z=z-z.mean();g=abs(z).sum()
        if g>1e-15:a[active]=z/g
        return a
    for t in range(61,T):
        j=t-1;h=I[t-60:t];mu=h.mean(0);sig=L[t-60:t].std(0,ddof=1);dv=V[t-60:t].mean(0)
        if min(mu)<=0 or min(sig)<=0:raise ValueError('degenerate controls')
        cv=h.std(0,ddof=1)/mu
        X=np.column_stack([np.ones(n),np.log(mu),np.log(sig),np.log(dv)])
        res=cv-X@np.linalg.lstsq(X,cv,rcond=None)[0]
        low=V[j]<np.median(V[j-20:j],axis=0)
        for k,z in zip(names[:5],[cv,res,mu,sig,-dv]):w[k][t]=rank(z)
        for k,a in zip(names[5:],[low,~low,np.ones(n,bool)]):w[k][t]=center(-L[j],a)
    return {k:cap(a,cov) for k,a in w.items()}
def risk(a,cov):return np.sqrt(np.maximum(0,np.einsum('...i,...ij,...j->...',a,cov,a)*365))
def cap(a,cov):
    g=abs(a).sum(-1);v=risk(a,cov)
    return a*np.minimum(1,np.minimum(1/np.maximum(g,1e-30),.06/np.maximum(v,1e-30)))[...,None]
def match(a,b,cov,mode):
    x,y=(risk(a,cov),risk(b,cov)) if mode=='risk' else (abs(a).sum(1),abs(b).sum(1))
    m=np.minimum(x,y)
    return tuple(w*np.divide(m,z,out=np.zeros_like(m),where=z>1e-14)[:,None] for w,z in [(a,x),(b,y)])
def replay(W,O,fc,cov,st,bp,lag):
    M,T,A=W.shape;fee=bp/20000;nav=np.full(M,10000.);q=np.zeros((M,A));rows=np.zeros((M,T-st-1,9))
    for j,t in enumerate(range(st,T-1)):
        w=W[:,t-lag];px=O[t];post=nav.copy()
        for _ in range(20):post=nav-fee*np.abs(w*post[:,None]-q*px).sum(1)
        new=w*post[:,None]/px;trade=abs((new-q)*px).sum(1);entry=fee*trade
        price=new@(O[t+1]-px);fund=-new@fc[t]
        terminal=abs(new*O[t+1]).sum(1) if t==T-2 else np.zeros(M);exit=fee*terminal
        nxt=post+price+fund-exit
        if min(nxt)<=0 or not np.isfinite(nxt).all() or np.max(abs(nxt-nav-price-fund+entry+exit))>1e-8:raise ValueError('accounting')
        rows[:,j]=np.column_stack([nxt,nxt/nav-1,price,fund,entry,exit,abs(w).sum(1),risk(w,cov[t-lag]),(trade+terminal)/nav]);nav=nxt;q=new
    return rows
def hac(x,lags=14):
    n=len(x);m=x.mean();z=x-m;v=z@z/n
    for j in range(1,lags+1):v+=2*(1-j/(lags+1))*(z[j:]@z[:-j])/n
    se=np.sqrt(max(0,v)/n);p=2*norm.sf(abs(m/se)) if se>0 else (1. if m==0 else 0.)
    return [float(m*36500),float((m-1.96*se)*36500),float((m+1.96*se)*36500),float(p)]
def holm(p):
    p=np.asarray(p);ix=np.argsort(p);o=np.zeros_like(p);o[ix]=np.minimum(1,np.maximum.accumulate(p[ix]*np.arange(len(p),0,-1)));return o
def stats(a):
    r=a[:,1];nav=np.r_[10000,a[:,0]];v=r.std(ddof=1)*np.sqrt(365)
    return dict(cagr=100*((nav[-1]/10000)**(365/len(r))-1),vol=100*v,sharpe=r.mean()*365/v if v else 0,mdd=100*np.max(1-nav/np.maximum.accumulate(nav)),fees=a[:,4:6].sum(),turnover=a[:,8].sum(),gross=a[:,6].mean(),forecast_vol=100*a[:,7].mean(),price=a[:,2].sum(),funding=a[:,3].sum(),final=nav[-1])
def csvwrite(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def run(parent,out,design):
    sys.path.insert(0,str(parent/'code'))
    from dataset_v11 import verify
    from c7_replay_v11 import signals,FAM
    d,m=verify(parent/'datasets/C8/perp')
    spec=json.loads(design.read_text());assert spec['parent_dataset_id']==m['dataset_id'] and spec['projection_sha256']==m['projection_sha256']
    W,O,fc,cov,st,mon,vol,cp=signals(d,m['config']['evaluation_start'])
    q=targets(d,cov);T=len(O);ts=np.array(next(iter(d.values()))['perp'])[:,0].astype('int64')
    # prefix/future invariance in actual feature-to-target layer
    cut=700;prefix={s:{**x,'perp':x['perp'][:cut]} for s,x in d.items()}
    pq=targets(prefix,cov[:cut])
    assert all(np.array_equal(pq[k],q[k][:cut]) for k in q)
    mutated={s:{**x,'perp':[row.copy() for row in x['perp']]} for s,x in d.items()}
    for x in mutated.values():
        for row in x['perp'][cut:]:row[4]*=1.2;row[5]*=2
    mq=targets(mutated,cov)
    assert all(np.array_equal(mq[k][:cut],q[k][:cut]) for k in q)
    assert all(np.max(abs(a.sum(1)))<1e-12 and np.max(risk(a,cov))<=.0600000001 for a in q.values())
    base=['EQ1','EQ2','FAM_EW'];w={**{k:W[k] for k in base},**q};pairs=[]
    for b in base:
        for a in ('LV','VCR_LOW'):
            name=b+'__ADD_'+a;w[name]=cap(.8*W[b]+.2*q[a],cov);pairs.append((b,name))
    name='FAM_EW__REPLACE_REV';w[name]=cap((sum(W[k] for k in FAM if k!='F_REV')+q['VCR_LOW'])/5,cov);pairs.append(('FAM_EW',name))
    pairs += [('LV', 'LV_RESID'),('ILL_MEAN','LV'),('VOL','LV'),('LOW_DVOL','LV'),('VCR_HIGH','VCR_LOW'),('VCR_ALL','VCR_LOW')]
    contrasts=[]
    for a,b in pairs:
        contrasts.append((a,b,'raw',a,b))
        for mode in ('risk','gross'):
            x,y=match(w[a],w[b],cov,mode);prefix=f'{a}__VS__{b}__{mode}'
            na,nb=prefix+'__BASE',prefix+'__TEST';w[na]=x;w[nb]=y;contrasts.append((a,b,mode,na,nb))
            assert np.max(abs((risk(x,cov)-risk(y,cov)) if mode=='risk' else (abs(x).sum(1)-abs(y).sum(1))))<1e-12
    keys=list(w);Wmat=np.stack([w[k] for k in keys]);ix={k:i for i,k in enumerate(keys)}
    results=[];comparisons=[];corr=[];annual=[];parity=[];daily={}
    years=ts[st:-1].astype('datetime64[ms]').astype('datetime64[Y]').astype(int)+1970
    for bp,lag in spec['rules']['cases']:
        case=f'{bp}bp_lag{lag}';r=replay(Wmat,O,fc,cov,st,bp,lag)
        daily[case]={'names':keys,'rows':r.tolist()}
        with gzip.open(parent/'results/C7_full'/f'{case}.json.gz','rt') as f:ref=json.load(f)['ledger']
        for b in base:
            old=np.array(ref[b]);err=float(np.max(abs(old[:,0]-r[ix[b],:,0])));assert err<1e-6;parity.append({'case':case,'model':b,'nav_max':err})
        sm={k:stats(r[ix[k]]) for k in keys}
        for k in keys:results.append(dict(case=case,model=k,**sm[k]))
        for a,b,mode,na,nb in contrasts:
            ra,rb=r[ix[na]],r[ix[nb]];sa,sb=sm[na],sm[nb];est,lo,hi,p=hac(rb[:,1]-ra[:,1])
            comparisons.append(dict(case=case,base=a,test=b,mode=mode,base_id=na,test_id=nb,cagr_base=sa['cagr'],cagr_test=sb['cagr'],cagr_delta=sb['cagr']-sa['cagr'],vol_delta=sb['vol']-sa['vol'],sharpe_delta=sb['sharpe']-sa['sharpe'],mdd_delta=sb['mdd']-sa['mdd'],fees_delta=sb['fees']-sa['fees'],turnover_delta=sb['turnover']-sa['turnover'],annual_mean_delta=est,ci_low=lo,ci_high=hi,p=p))
        for k in q:
            for b in base:
                a,z=r[ix[k],:,1],r[ix[b],:,1]
                corr.append(dict(case=case,candidate=k,base=b,correlation=float(np.corrcoef(a,z)[0,1]),active_days=int(np.count_nonzero(r[ix[k],:,6]>1e-12))))
        for k in keys[:18]:
            for yr in sorted(set(years)):
                ret=r[ix[k],years==yr,1];annual.append(dict(case=case,model=k,year=int(yr),period_return=100*(np.prod(1+ret)-1)))
    for row,p in zip(comparisons,holm([x['p'] for x in comparisons])):row['holm_p']=float(p)
    for name,rows in [('metrics.csv',results),('comparisons.csv',comparisons),('correlations.csv',corr),('annual.csv',annual),('parity.csv',parity)]:csvwrite(out/name,rows)
    (out/'daily.json.gz').write_bytes(gzip.compress(json.dumps(dict(dates_ms=ts[st:-1].tolist(),columns=['nav','return','price','funding','entry','exit','gross','forecast_vol','turnover'],panels=daily),separators=(',',':'),allow_nan=False).encode(),mtime=0))
    receipt=dict(status=spec['status'],authority=0,dataset_id=m['dataset_id'],design_sha256=sha(design),code_sha256=sha(__file__),cells=len(results),intervals=len(results)*(T-st-1),contrasts=len(comparisons),significant_holm=sum(x['holm_p']<.05 for x in comparisons),max_baseline_nav_error=max(x['nav_max'] for x in parity),prefix_and_mutation_pass=8,neutrality_and_caps_pass=8,pit_verified=False,prospective_oos=False)
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2));return receipt
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('parent',type=Path);p.add_argument('output',type=Path);p.add_argument('--design',type=Path,required=True);a=p.parse_args();print(json.dumps(run(a.parent.resolve(),a.output.resolve(),a.design.resolve()),indent=2))
