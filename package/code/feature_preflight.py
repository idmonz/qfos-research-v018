"""C11 outcome-free feature preflight; not canonical T0 or T1.
Only historical warmup through 2023-12-31 UTC is inspected for feature availability.
No return labels, trades, PnL, portfolio selection or authority.
"""
import json, hashlib, math, statistics as st, sys
from pathlib import Path
DAY=86400000
CUTOFF=1704067200000 # 2024-01-01 UTC exclusive
def features(bars):
    # row schema: open_ms, open, high, low, close, quote volume, taker quote volume
    if len(bars)<62: return []
    if any(b[5]<=0 or b[4]<=0 or not math.isfinite(b[5]) or not math.isfinite(b[4]) for b in bars):
        raise ValueError("nonpositive/nonfinite input")
    if any(b[0]-a[0]!=DAY for a,b in zip(bars,bars[1:])):
        raise ValueError("daily grid gap")
    r=[None]+[math.log(b[4]/a[4]) for a,b in zip(bars,bars[1:])]
    ill=[None]+[abs(r[i])/bars[i][5] for i in range(1,len(bars))]
    result=[]
    for i in range(60,len(bars)):
        # all values through completed bar i; decision earliest next open; no claim of actual zero-latency availability.
        window=ill[i-59:i+1]
        avg=st.mean(window)
        cv=st.stdev(window)/avg if avg>0 else None
        volrel=bars[i][5]/st.median(b[5] for b in bars[i-20:i])
        reversal=-r[i] if volrel<1 else 0.0
        result.append((bars[i][0]+DAY,cv,volrel,reversal))
    return result
def main(root):
    root=Path(root)
    raw=(root/'projection.json').read_bytes()
    m=json.loads((root/'manifest.json').read_text())
    assert hashlib.sha256(raw).hexdigest()==m['projection_sha256'], "projection hash mismatch"
    data=json.loads(raw)
    rows=[]
    for symbol,x in sorted(data.items()):
        b=[r for r in x['perp'] if r[0]<CUTOFF]
        f=features(b)
        # causal prefix truncation and later data mutation; no labels or performance evaluated.
        cut=len(b)//2
        if cut<62: raise ValueError("short fixture")
        pre=features(b[:cut])
        assert pre==f[:len(pre)]
        changed=[r.copy() for r in b]
        for row in changed[cut:]:
            row[4]*=1.1
            row[5]*=2
        assert features(changed)[:len(pre)]==pre
        assert all(t<=CUTOFF and c is not None and math.isfinite(c) and math.isfinite(v) and math.isfinite(z) for t,c,v,z in f)
        rows.append({'symbol':symbol,'warmup_bars':len(b),'feature_rows':len(f),'finite_liquidity_cv':sum(c is not None for _,c,_,_ in f),'low_volume_gate_active':sum(v<1 for _,_,v,_ in f),'prefix_equal':True,'future_mutation_invariant':True})
    # negative controls: missing daily bar and invalid volume must fail
    b=[r.copy() for r in next(iter(data.values()))['perp'] if r[0]<CUTOFF]
    for invalid in (b[:70]+b[71:], [r[:5]+[0.0]+r[6:] if i==70 else r for i,r in enumerate(b)]):
        try: features(invalid)
        except ValueError: pass
        else: raise AssertionError("invalid input accepted")
    return {'status':'FEATURE_PREFLIGHT_PASS_NOT_CANONICAL_T0','dataset_id':m['dataset_id'],'projection_sha256':m['projection_sha256'],'cutoff_exclusive_ms':CUTOFF,'rows':rows,'feature_rows_total':sum(r['feature_rows'] for r in rows),'performance_trials':0,'invalid_input_controls_passed':2,'pit_membership_verified':False,'actual_available_at_verified':False,'authority':0}
if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),indent=2))
