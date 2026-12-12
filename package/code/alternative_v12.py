"""PIT option/VRP and event diagnostics. Quote validation is not option backtest."""
import math,re
import numpy as np
DAY=86400000

def matched_vrp(iv,spot_times,spot_prices,quote_at,expiry,quote_available_at,source_sha256):
    """Ex-post same-horizon variance spread, not a trade signal. Exact endpoints required."""
    if not re.fullmatch('[0-9a-f]{64}',source_sha256) or quote_available_at>quote_at or not quote_at<expiry or not math.isfinite(iv) or iv<=0:raise ValueError('quote provenance')
    t=np.asarray(spot_times,np.int64);p=np.asarray(spot_prices,float);mask=(t>=quote_at)&(t<=expiry);t=t[mask];p=p[mask]
    if len(t)<2 or t[0]!=quote_at or t[-1]!=expiry or np.any(np.diff(t)!=DAY) or np.any(p<=0) or not np.isfinite(p).all():raise ValueError('matched horizon/gap')
    r=np.diff(np.log(p));rv=float(np.sum(r*r)*365*DAY/(expiry-quote_at));return dict(implied_variance=iv*iv,realized_variance=rv,vrp=iv*iv-rv,status='EX_POST_DIAGNOSTIC_NOT_DECISION_INPUT',authority=0)

def executable_straddle(call,put,side,decision_at,max_age_ms=1000):
    if side not in (-1,1):raise ValueError('side')
    for q in (call,put):
        if not re.fullmatch('[0-9a-f]{64}',q.get('source_sha256','')) or not q['exchange_at']<=q['available_at']<=decision_at or decision_at-q['exchange_at']>max_age_ms or q['expiry']<=decision_at or not 0<q['bid']<=q['ask'] or min(q['bid_size'],q['ask_size'])<=0 or not all(math.isfinite(q[k]) for k in ('bid','ask','bid_size','ask_size')):raise ValueError('stale/invalid executable quote')
    if call['side']!='CALL' or put['side']!='PUT' or any(call[k]!=put[k] for k in ('expiry','strike','underlying','currency','unit')):raise ValueError('straddle mismatch')
    key='ask' if side==1 else 'bid';return dict(premium=call['unit']*(call[key]+put[key]),size=min(call[key+'_size'],put[key+'_size']),authority=0)
