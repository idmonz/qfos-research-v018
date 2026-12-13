"""Q21 read-only research diagnostics. No network, orders, or promotion authority."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import NormalDist
import numpy as np

DAY = 86_400_000
WEEK = 7 * DAY
# 1970-01-05 Monday UTC. Use fixed calendar weeks, not compressed event rows.
MONDAY = 4 * DAY


def holm(p):
    p = np.asarray(p, dtype=float)
    if p.ndim != 1 or not len(p) or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError('invalid p-values')
    ix = np.argsort(p, kind='stable')
    out = np.empty_like(p)
    out[ix] = np.minimum(1, np.maximum.accumulate(p[ix] * np.arange(len(p), 0, -1)))
    return out


def min_bootstrap_draws(m, alpha=.05):
    if not isinstance(m, int) or m < 1 or not 0 < alpha < 1:
        raise ValueError('invalid family')
    # Plus-one p = (1 + exceedances)/(B + 1), <= alpha/m.
    return math.ceil(m / alpha) - 1


def power_from_ci(lo, hi, n_old=1065, n_new=365, m=1, alpha=.05, power=.8):
    """Planning approximation only, stable long-run variance and normality assumed."""
    if not (math.isfinite(lo) and math.isfinite(hi) and hi > lo and n_old > 0 and n_new > 0 and m >= 1 and 0 < alpha < 1 and .5 < power < 1):
        raise ValueError('invalid power inputs')
    se = (hi-lo)/(2*1.96) * math.sqrt(n_old/n_new)
    z = NormalDist().inv_cdf(1-alpha/(2*m))
    return {'se_pp': se, 'mde_pp': (z+NormalDist().inv_cdf(power))*se,
            'n_days': n_new, 'family': m, 'power': power, 'alpha': alpha}


def capacity_share(trade_quote, prior_quote_volume):
    """Both inputs denominated in quote currency; no extra price multiplication."""
    t, v = np.asarray(trade_quote, float), np.asarray(prior_quote_volume, float)
    if t.shape != v.shape or not t.size or not np.isfinite(t).all() or not np.isfinite(v).all() or np.any(t < 0) or np.any(v <= 0):
        raise ValueError('invalid notional or quote volume')
    return t/v


def actual_clock_risk(weights, execution_cov):
    """Diagnostics at execution date, not a change to historic lagged policy."""
    w, s = np.asarray(weights, float), np.asarray(execution_cov, float)
    if w.ndim != 2 or s.shape != (len(w), w.shape[1], w.shape[1]) or not np.isfinite(w).all() or not np.isfinite(s).all() or not np.allclose(s, s.swapaxes(-1,-2), rtol=0, atol=1e-12) or np.min(np.linalg.eigvalsh(s)) < -1e-12:
        raise ValueError('invalid weight/covariance')
    return np.sqrt(365*np.maximum(0, np.einsum('ti,tij,tj->t',w,s,w)))


def weekly_state_test(rows, start_ms, end_ms, horizon_ms, *, draws=19999, family=64,
                      min_weeks=12, min_day_coverage=.8, seed=20261212):
    """Equal-calendar-week paired state-loss diagnostic. Input: complete grid,
    including explicit unavailable rows. Not a directional model or execution gate.
    A valid label at/after horizon end is required. Training must be independently
    frozen/purged; this function does not prove that model training was causal.
    Calendar weeks are assumed approximately independent for this diagnostic.
    """
    if not (isinstance(horizon_ms, int) and horizon_ms > 0 and DAY % horizon_ms == 0 and start_ms % DAY == end_ms % DAY == 0 and end_ms > start_ms and 0 < min_day_coverage <= 1 and min_weeks >= 2 and draws >= min_bootstrap_draws(family)):
        raise ValueError('invalid grid or insufficient p-value resolution')
    expected = (end_ms-start_ms)//horizon_ms
    daily = {}
    eligible = observed = 0
    # No future-label-dependent decision filtering is allowed in this contract.
    count = 0
    for i, row in enumerate(rows):
        count += 1
        if count > expected:
            raise ValueError('grid count exceeds frozen range')
        t = start_ms + i*horizon_ms
        if row['decision_ms'] != t or type(row['eligible']) is not bool:
            raise ValueError('unordered or duplicate grid/invalid decision flag')
        day = t//DAY*DAY
        a = daily.setdefault(day,[0,0,0.0])
        if not row['eligible']:
            continue
        eligible += 1; a[0] += 1
        if type(row.get('feature_max_av_ms')) is not int or row['feature_max_av_ms'] >= t:
            raise ValueError('feature lookahead or missing availability')
        b, c = row.get('baseline_loss'), row.get('candidate_loss')
        if b is None and c is None:
            continue
        if b is None or c is None or not all(math.isfinite(x) and x>=0 for x in (b,c)):
            raise ValueError('unpaired or invalid loss')
        if row.get('label_end_ms') != t+horizon_ms or type(row.get('label_av_ms')) is not int or row['label_av_ms'] < row['label_end_ms']:
            raise ValueError('invalid label clock')
        if t+horizon_ms > end_ms:
            raise ValueError('label beyond frozen sample')
        observed += 1; a[1] += 1; a[2] += b-c
    if count != expected:
        raise ValueError('grid count mismatch; explicitly record missing observations')
    # The fixed full grid is denominator, not only rows with observed future labels.
    per_day = DAY//horizon_ms
    valid_days = {d:x[2]/x[1] for d,x in daily.items() if x[1]/per_day >= min_day_coverage}
    weeks=[]
    first = ((start_ms-MONDAY+WEEK-1)//WEEK)*WEEK+MONDAY
    for w in range(first,end_ms-WEEK+1,WEEK):
        ds=[w+j*DAY for j in range(7)]
        if all(d in valid_days for d in ds):
            weeks.append(float(np.mean([valid_days[d] for d in ds])))
    receipt={'authority':0,'expected_grid':expected,'decision_eligible':eligible,
             'paired_observed':observed,'grid_coverage':observed/expected,
             'eligible_coverage':observed/eligible if eligible else 0.,
             'valid_days':len(valid_days),'complete_weeks':len(weeks),
             'p_floor':1/(draws+1),'family':family,'calendar_days':len(daily)}
    if len(weeks) < min_weeks:
        return receipt | {'status':'BLOCKED_CALENDAR_SUPPORT'}
    v=np.array(weeks); mean=float(v.mean()); rng=np.random.default_rng(seed)
    # Equal-week resampling. No artificial joining of observations across gaps.
    boot=v[rng.integers(0,len(v),size=(draws,len(v)))].mean(1)
    p=(1+int(np.sum(np.abs(boot-mean)>=abs(mean))))/(draws+1)
    return receipt | {'status':'DIAGNOSTIC_ONLY','mean_gain':mean,
                      'ci95':np.quantile(boot,[.025,.975]).tolist(),'raw_p':p,
                      'inference':'calendar-week cluster bootstrap; approximate independence required'}


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def audit_parent(root):
    """Recompute aggregate statistics from Q20; does not read R6 or raw ledgers."""
    root=Path(root)
    counts={'metrics.csv':80,'comparison.csv':665,'micro.csv':64,'carry.csv':4,'trial_registry_delta.csv':876}
    files={k:read_csv(root/k) for k in counts}
    if any(len(files[k])!=n for k,n in counts.items()):
        raise ValueError('unexpected Q20 row counts')
    t=files['trial_registry_delta.csv']
    if len({x['trial_id'] for x in t})!=len(t) or any(x['authority']!='0' for x in t):
        raise ValueError('trial registry integrity')
    result={'authority':0,'counts':counts,'global_trials_certified':False,'families':{}}
    for name in ('comparison.csv','micro.csv','carry.csv'):
        a=files[name]; p=np.array([float(x['p']) for x in a]); old=np.array([float(x['holm']) for x in a]); new=holm(p)
        if not np.isfinite(old).all() or np.max(abs(new-old))>1e-12:
            raise ValueError('Holm mismatch '+name)
        gains=np.array([float(x['gain_vs_state'] if name=='micro.csv' else x['annual_pp']) for x in a])
        result['families'][name]={'max_abs_holm_error':float(np.max(abs(new-old))), 'min_raw_p':float(p.min()),'min_adjusted_p':float(new.min()),'positive_nominal':int(np.sum((p<.05)&(gains>0))),'positive_adjusted':int(np.sum((new<.05)&(gains>0)))}
    result['micro_draws_minimum_for_64']=min_bootstrap_draws(64)
    result['power_planning']=[]
    for x in files['comparison.csv']:
        if x['case'] in ('10bp_lag0','40bp_lag0','10bp_lag1') and x['ref']=='EQ1' and x['model'] in ('EDGE_EQ1','PARTIAL','MPC') and x['mode']=='raw':
            result['power_planning'].append({'case':x['case'],'model':x['model'], 'historical_annual_pp':float(x['annual_pp']), 'one_test':power_from_ci(float(x['lo']),float(x['hi'])), 'six_tests':power_from_ci(float(x['lo']),float(x['hi']),m=6)})
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('q20_overlay',type=Path)
    args=p.parse_args(); print(json.dumps(audit_parent(args.q20_overlay),indent=2,allow_nan=False))
