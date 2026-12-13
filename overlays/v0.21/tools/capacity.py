"""Q20 diagnostic overlay. This module never changes an allocator, a weight or an original ledger."""
from base21 import *
import numpy as np,pandas as pd
from q21_audit import capacity_share,actual_clock_risk
from dataset_v11 import parse,verify
from c7_replay_v11 import signals
DAY=86400000
def split(turn,closing,prior):
 ck(turn.shape[1:]==closing.shape and len(prior)==len(turn)+1,'terminal volume alignment')
 return capacity_share(turn,prior[:-1]),capacity_share(closing,prior[-1])
def run(d,a):
 src=B/'datasets/C8/perp';data,m=verify(src)
 W,O0,F0,S0,st,*_=signals(data,m['config']['evaluation_start'])
 bar=np.array([v['perp'] for v in data.values()],float).transpose(1,0,2)
 dates=bar[:,0,0].astype('int64')
 ck(np.all(dates%DAY==0) and np.all(np.diff(dates)==DAY),'UTC daily grid')
 for j,k in enumerate(data):
  raw=parse((src/'raw'/m['records'][k]['file']).read_bytes())['klines']
  ck(all(float(row[7])==bar[i,j,5] and int(row[6])+1==dates[i]+DAY and int(row[0])==dates[i] for i,row in enumerate(raw)),'raw quote volume UTC identity')
 prior=bar[st-1:-1,:,5]
 ck(len(prior)==1066 and (prior>0).all(),'volume')
 base=pd.read_csv(Q/'attribution.csv',float_precision='round_trip')
 acct=[];diag=[];repl=a/'repro';records=[];full=0
 for file in ['metrics.csv','comparison.csv','attribution.csv']:
  ck(sha(repl/'results'/file)==sha(Q/file),'byte parity '+file)
 ck(sha(repl/'results/independent.json')==sha(Q/'receipts/independent.json'),'independent')
 hashes=load(Q/'receipts/private_hashes.json')
 for bp,lag in load(Q/'design.json')['daily']['cases']:
  case=f'{bp}bp_lag{lag}';nm=f'daily_{case}.npz';f=d/nm;ck(sha(f)==hashes[nm]['sha256'],'ledger')
  z=np.load(f,allow_pickle=False);new=np.load(repl/nm,allow_pickle=False)
  for key in ['time','names','tags','raw','weights','matched','matched_weights','calibration','kkt']:
   ck(np.array_equal(z[key],new[key]),'noncapacity difference '+key)
  ck(np.array_equal(z['time'],dates[st:-1]*1000000),'daily timestamps')
  y=z['raw'];O=O0[st:];F=F0[st:];full+=len(y)+len(z['matched'])
  for name,A,v in zip(z['names'],y,z['weights']):
   pre=np.r_[10000.,A[:-1,0]]
   pos=v*(pre-A[:,4])[:,None]/O[:-1]
   entries=abs(np.diff(pos,axis=0,prepend=np.zeros((1,8)))*O[:-1])
   terminal=abs(pos[-1]*O[-1])
   combined=entries.copy();combined[-1]+=terminal
   pa,pt=split(entries,terminal,prior)
   old=(combined/(bar[st-1:-2,:,4]*prior[:-1])).max(0)
   # Independent check with prior day by timestamp, including terminal.
   per=open_by_time=np.vstack((entries,terminal))
   denom=bar[np.searchsorted(dates,dates[st:]-DAY),:,5]
   ck(np.array_equal(open_by_time/denom,np.vstack((pa,pt))),'participation')
   price=pos*(O[1:]-O[:-1]);fund=-pos*F;fees=combined*bp/20000
   rebuilt=np.c_[price.sum(1),fund.sum(1),entries.sum(1)*bp/20000,np.r_[np.zeros(len(pos)-1),terminal.sum()*bp/20000]]
   maxerr=np.max(abs(rebuilt-A[:,2:6]))
   ck(maxerr<1e-8 and abs(A[:,0]/pre-1-A[:,1]).max()<1e-12,'cashflow')
   ref=base[(base.model==name)&(base.case==case)].set_index('asset').loc[list(data)]
   ck(np.array_equal(old,ref.max_prior_dollar_volume_share.values),'legacy capacity')
   for field,val in [('price',price),('funding',fund),('fees',fees)]:
    ck(np.max(abs(ref[field].values-val.sum(0)))<1e-8,'attribution')
   for j,k in enumerate(data):
    records.append(dict(case=case,model=name,asset=k,old_invalid_share=old[j],entry_max=pa[:,j].max(),terminal_share=pt[j],corrected_max=max(pa[:,j].max(),pt[j]),corrected_unit='USDT/USDT'))
   acct.append(dict(case=case,model=name,max_abs_cashflow_error=maxerr,raw_path_sha256=digest(A.tobytes()),return_sha256=digest(A[:,1].tobytes())))
   if lag:
    risk=actual_clock_risk(v,S0[st:-1]);drift=np.vstack([np.zeros(8),pos[:-1]*O[1:-1]/pre[1:,None]])
    prior_target=np.vstack([np.zeros(8),v[:-1]])
    diag.append(dict(case=case,model=name,signal_peak=A[:,7].max(),execution_peak=risk.max(),execution_over_6pct_days=int(sum(risk>.06+1e-10)),max_signal_execution_gap=abs(risk-A[:,7]).max(),mean_drift_l1=abs(drift-prior_target).sum(1).mean(),annualized_anchor_turnover_gap=365*(abs(v-drift).sum(1)-abs(v-prior_target).sum(1)).mean()))
 x=pd.DataFrame(records);ck(len(x)==640,'count')
 x.to_csv(P/'capacity_repair.csv',index=False);pd.DataFrame(diag).to_csv(P/'execution_clock.csv',index=False)
 pd.DataFrame(acct).to_csv(H/'cashflow_hashes.csv',index=False)
 save(H/'repair.json',dict(parent=load(P/'design.json')['parent'],quote_index_raw=7,quote_index_projection=5,verified_bars=int(bar.shape[0]*8),rows=len(x),changed=int(sum(x.old_invalid_share!=x.corrected_max)),terminal_sets_max=int(sum(x.terminal_share>x.entry_max)),paths=full,intervals=full*1065,exact_array_parity=True,byte_parity={f:sha(Q/f) for f in ['metrics.csv','comparison.csv','attribution.csv']},max_abs_cashflow_error=max(r['max_abs_cashflow_error'] for r in acct),authority=0))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
