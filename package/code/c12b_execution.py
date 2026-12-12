"""C12B separate execution-policy diagnostic, no threshold optimization."""
import argparse,json,gzip,sys
from pathlib import Path
import numpy as np
from c12_portfolio import sha,hac,holm,stats,csvwrite,risk,cap
def band_replay(W,O,fc,cov,st,bp,lag,band=.005):
    nav=10000.;q=np.zeros(O.shape[1]);fee=bp/20000;rows=[];held=0;forced=0;eligible=0;dev=[]
    for t in range(st,len(O)-1):
        w=W[t-lag];px=O[t];cur=q*px/nav
        keep=(w*cur>0)&(abs(w-cur)<=band)
        eligible+=int(keep.sum())
        post=nav
        for _ in range(20):
            new=np.where(keep,q,w*post/px)
            post=nav-fee*abs((new-q)*px).sum()
        new=np.where(keep,q,w*post/px);act=new*px/post
        if abs(act).sum()>1+1e-12 or risk(act,cov[t-lag])>.06+1e-12:
            forced+=1;act=cap(act,cov[t-lag]);post=nav
            for _ in range(20):post=nav-fee*abs(act*post-q*px).sum()
            new=act*post/px
        held+=int(np.sum(keep & (new==q)))
        tr=abs((new-q)*px).sum();entry=fee*tr;price=new@(O[t+1]-px);fund=-new@fc[t]
        terminal=abs(new*O[t+1]).sum() if t==len(O)-2 else 0.;exit=fee*terminal;nxt=post+price+fund-exit
        if nxt<=0 or abs(post+entry-nav)>1e-8 or abs(nxt-nav-price-fund+entry+exit)>1e-8:raise ValueError('accounting')
        act=new*px/post;g=abs(act).sum();v=risk(act,cov[t-lag])
        if g>1+1e-10 or v>.06+1e-10:raise ValueError('cap')
        dev.append(abs(act-w).sum());rows.append([nxt,nxt/nav-1,price,fund,entry,exit,g,v,(tr+terminal)/nav]);q=new;nav=nxt
    return np.array(rows),dict(eligible_hold_asset_days=eligible,exact_hold_asset_days=held,risk_override_days=forced,mean_l1_tracking_error=float(np.mean(dev)))
def run(parent,out):
    sys.path.insert(0,str(parent/'code'))
    from dataset_v11 import verify
    from c7_replay_v11 import signals
    d,m=verify(parent/'datasets/C8/perp');spec=json.loads((out/'C12B_design.json').read_text());assert m['dataset_id']==spec['parent_dataset_id']
    W,O,fc,cov,st,mon,vol,cp=signals(d,m['config']['evaluation_start'])
    result=[];daily={}
    for bp,lag in spec['cases']:
        case=f'{bp}bp_lag{lag}';daily[case]={}
        with gzip.open(parent/'results/C7_full'/f'{case}.json.gz','rt') as f:ref=json.load(f)['ledger']
        for k in spec['models']:
            base=np.array(ref[k]);a,b=band_replay(W[k],O,fc,cov,st,bp,lag,spec['threshold_nav_weight'])
            sb=stats(base);sa=stats(a);est,lo,hi,p=hac(a[:,1]-base[:,1])
            result.append(dict(case=case,model=k,**{f'{x}_base':v for x,v in sb.items()},**{f'{x}_band':v for x,v in sa.items()},cagr_delta=sa['cagr']-sb['cagr'],fee_delta=sa['fees']-sb['fees'],turnover_delta=sa['turnover']-sb['turnover'],annual_mean_delta=est,ci_low=lo,ci_high=hi,p=p,**b))
            daily[case][k]=a.tolist()
    for row,p in zip(result,holm([r['p'] for r in result])):row['holm_p']=float(p)
    csvwrite(out/'execution_band.csv',result)
    (out/'execution_daily.json.gz').write_bytes(gzip.compress(json.dumps(daily,separators=(',',':'),allow_nan=False).encode(),mtime=0))
    receipt=dict(status=spec['status'],authority=0,dataset_id=m['dataset_id'],cells=len(result),intervals=len(result)*(len(O)-st-1),design_sha256=sha(out/'C12B_design.json'),code_sha256=sha(__file__),significant_holm=sum(r['holm_p']<.05 for r in result))
    (out/'execution_receipt.json').write_text(json.dumps(receipt,indent=2));return receipt
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('parent',type=Path);p.add_argument('output',type=Path);a=p.parse_args();print(json.dumps(run(a.parent.resolve(),a.output.resolve()),indent=2))
