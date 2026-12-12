"""F-track payoff and PIT guard; no historical option profitability claim."""
import math

def put_spread_terminal(spot,high_strike,low_strike,premium_paid,qty=1.):
    if not 0<low_strike<high_strike or not 0<=premium_paid<=high_strike-low_strike or spot<0 or qty<0:raise ValueError('defined risk input')
    return qty*(max(high_strike-spot,0)-max(low_strike-spot,0)-premium_paid)

def event_asof(records,t):
    """Select latest known revision per event_id, require timestamp provenance.
    Future announced event can be known, revision cannot be used before available_at.
    """
    out={}
    for r in records:
        if not all(k in r for k in ('event_id','available_at','event_at','revision','source_sha256')) or len(r['source_sha256'])!=64:raise ValueError('PIT evidence')
        if r['available_at']>t:continue
        old=out.get(r['event_id'])
        if old and old['available_at']==r['available_at'] and old['revision']==r['revision'] and old!=r:raise ValueError('conflicting revisions')
        if old is None or (r['available_at'],r['revision'])>(old['available_at'],old['revision']):out[r['event_id']]=r
    return list(out.values())
