"""Research-only exact account/venue/contract netting and reserve checks.
All notionals in common quote currency; no live permission or portfolio-margin offsets.
"""
import math

def research_gate(legs,nav,gross_cap=1.,capacity_fraction=.01):
    if not math.isfinite(nav) or nav<=0 or not 0<gross_cap<=1 or not 0<capacity_fraction<=1:raise ValueError('capital spec')
    groups={};errors=[];reserves={};gross_before=0.
    for r in legs:
        keys=('venue','account','instrument','qty','mark','multiplier','capacity','reserve','account_equity','evidence')
        if any(k not in r for k in keys):raise ValueError('leg schema')
        if not all(math.isfinite(r[k]) for k in ('qty','mark','multiplier','capacity','reserve','account_equity')) or min(r[k] for k in ('mark','multiplier','capacity','account_equity'))<=0 or r['reserve']<0:raise ValueError('leg values')
        k=tuple(r[x] for x in ('venue','account','instrument'));a=k[:2];v=r['qty']*r['mark']*r['multiplier'];gross_before+=abs(v)
        g=groups.setdefault(k,dict(qty=0.,mark=r['mark'],multiplier=r['multiplier'],capacity=r['capacity']))
        if any(g[x]!=r[x] for x in ('mark','multiplier','capacity')):raise ValueError('inconsistent contract snapshot')
        g['qty']+=r['qty'];z=reserves.setdefault(a,[0.,r['account_equity']]);z[0]+=r['reserve']
        if z[1]!=r['account_equity']:raise ValueError('account equity conflict')
        if r['evidence']!='VERIFIED_RESEARCH':errors.append('LEG_EVIDENCE_MISSING:'+str(k))
    gross=sum(abs(g['qty']*g['mark']*g['multiplier']) for g in groups.values())/nav
    if gross>gross_cap+1e-12:errors.append('GROSS_CAP')
    for k,g in groups.items():
        if abs(g['qty']*g['mark']*g['multiplier'])>capacity_fraction*g['capacity']:errors.append('CAPACITY_PROXY:'+str(k))
    for a,(reserve,equity) in reserves.items():
        if reserve>equity:errors.append('ACCOUNT_RESERVE:'+str(a))
    if sum(z[1] for z in reserves.values())>nav+1e-8:errors.append('ACCOUNT_CAPITAL_DOUBLE_COUNT')
    return dict(status='BLOCKED' if errors else 'RESEARCH_CHECKS_ONLY',authority=0,errors=errors,pre_net_gross=gross_before/nav,post_net_gross=gross,net_legs=[dict(key=k,**v) for k,v in groups.items()],limitations=['capacity proxy not order-size/impact model','no portfolio margin credit','no live authorization'])
