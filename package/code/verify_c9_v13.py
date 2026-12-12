"""Compare a local run against the remote historical summary. Not full row-level parity."""
import argparse,csv,pathlib,math
from collect import load,sha,canon
ROOT=pathlib.Path(__file__).resolve().parents[1]
def compare(run_dir,receipt=ROOT/'experiments/C9_v13/actual_summary.csv'):
    p=pathlib.Path(run_dir);m=load(p/'manifest.json')
    if m.get('authority')!=0 or m.get('status')!='HISTORICAL_NOT_PROMOTED':raise ValueError('run not complete')
    for k,h in m['outputs'].items():
        if sha((p/k).read_bytes())!=h:raise ValueError('output hash')
    a=load(p/'summary.json')['summary'];local={(r['case'],r['model']):r for r in a};out=[]
    with pathlib.Path(receipt).open(newline='') as f:
        for r in csv.DictReader(f):
            k='seg' if r['variant']=='seg' else 'EQ1_SNAP' if r['variant']=='snap_boundary' else r['model'];v=local[r['case'],k];errs={}
            for ref,loc in [('cagr','cagr'),('vol','vol'),('mdd','mdd'),('final','final'),('price','price'),('funding','funding'),('fees','fees'),('turnover','turnover'),('avg_gross','avg_gross'),('sharpe','sharpe')]:
                z=float(r[ref]);x=float(v[loc]);errs[ref]=abs(x-z)
                if not math.isclose(x,z,rel_tol=2e-7,abs_tol=1e-6):raise ValueError(f'summary mismatch {r["case"]}/{k}/{ref}: {x} vs {z}')
            out.append(dict(case=r['case'],model=k,errors=errs))
    if len(out)!=33:raise ValueError('receipt coverage')
    return dict(status='ACTUAL_SUMMARY_PARITY_ONLY',comparisons=out,authority=0)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('run_dir');q=a.parse_args();print(canon(compare(q.run_dir)).decode())
