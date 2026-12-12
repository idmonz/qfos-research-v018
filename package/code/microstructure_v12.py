"""Binance USD-M depth snapshot + diff adapter. No synthetic continuity.
Use recorded receive sequence/time; don't use trade IDs as depth sequence numbers.
No exchange credentials, no live execution. Decimal prices/size avoid float tick errors.
"""
from decimal import Decimal as D
import re

def dec(x):
    z=D(str(x))
    if not z.is_finite():raise ValueError('nonfinite decimal')
    return z

def levels(rows,zero=False):
    o={}
    for p,q in rows:
        p,q=dec(p),dec(q)
        if p<=0 or q<0 or (not zero and q==0) or p in o:raise ValueError('invalid level')
        o[p]=q
    return o

class Depth:
    def __init__(self,symbol,snapshot):
        self.symbol=symbol;self.last=int(snapshot['lastUpdateId']);self.bids=levels(snapshot['bids']);self.asks=levels(snapshot['asks']);self.synced=False;self.blocked=None;self.event_time=int(snapshot['E']);self.receive=None;self.validate()
    def validate(self):
        if not self.bids or not self.asks or max(self.bids)>=min(self.asks):raise ValueError('crossed/empty book')
    def apply(self,e,receive_seq):
        if self.blocked:raise ValueError(self.blocked)
        try:
            if e['s']!=self.symbol or int(e['U'])>int(e['u']):raise ValueError('invalid depth event')
            if self.receive is not None and receive_seq<=self.receive:raise ValueError('receive order')
            self.receive=receive_seq;u,U,pu=int(e['u']),int(e['U']),int(e['pu'])
            if not self.synced:
                if u<self.last:return False
                if not U<=self.last<=u:raise ValueError('snapshot bridge gap')
            elif pu!=self.last or u<=self.last:raise ValueError('depth previous-id gap')
            if self.synced and int(e['E'])<self.event_time:raise ValueError('exchange event time regression')
            for side,patch in [(self.bids,e['b']),(self.asks,e['a'])]:
                for p,q in levels(patch,True).items():
                    if q==0:side.pop(p,None)
                    else:side[p]=q
            self.validate();self.last=u;self.synced=True;self.event_time=int(e['E']);return True
        except (KeyError,ValueError,ArithmeticError) as err:self.blocked=str(err);raise
    def replay_book(self,t,seq):
        if not self.synced or self.blocked:raise ValueError('no continuous verified depth stream')
        return dict(type='book',t=int(t),seq=int(seq),bids=[[str(p),str(q)] for p,q in sorted(self.bids.items(),reverse=True)],asks=[[str(p),str(q)] for p,q in sorted(self.asks.items())])

def check_order(price,qty,filters,reference=None):
    p,q=dec(price),dec(qty);f={r['filterType']:r for r in filters};a=f['PRICE_FILTER'];b=f['LOT_SIZE'];c=f['MIN_NOTIONAL'];tick,step=dec(a['tickSize']),dec(b['stepSize'])
    if min(p,q,tick,step)<=0 or p%tick or q%step or not dec(a['minPrice'])<=p<=dec(a['maxPrice']) or not dec(b['minQty'])<=q<=dec(b['maxQty']) or p*q<dec(c['notional']):raise ValueError('exchange filter')
    if 'PERCENT_PRICE' in f:
        if reference is None:raise ValueError('point-in-time reference required')
        v=f['PERCENT_PRICE'];r=dec(reference)
        if r<=0 or not r*dec(v['multiplierDown'])<=p<=r*dec(v['multiplierUp']):raise ValueError('percent filter')
    return True
