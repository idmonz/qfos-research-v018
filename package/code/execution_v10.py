"""E-track conservative event replay primitives, synthetic fixtures only.
No exchange access, no bar-crossing fills, no inferred queue cancellations.
Market-by-price queue is a model, not actual order priority. A data gap blocks replay.
"""
from dataclasses import dataclass
import math

@dataclass
class Order:
    oid:str; side:int; price:float; remaining:float; arrive:int
    ahead:float=0.; live:bool=False; cancel_at:int|None=None

class Replay:
    def __init__(self,max_inventory=2.,maker_fee=.0002,max_book_age_ms=1000,latency_ms=10):
        if not 0<max_inventory or not 0<=maker_fee<1 or latency_ms<=0 or max_book_age_ms<=0:raise ValueError('spec')
        self.limit=max_inventory;self.fee=maker_fee;self.age=max_book_age_ms;self.latency=latency_ms;self.q=0.;self.cash=0.;self.orders={};self.book=None;self.last=-1;self.seq=None;self.fills=[];self.blocked=None;self.log=[]
    def submit(self,oid,side,price,qty,now):
        if self.blocked or self.book is None or now!=self.last or side not in (-1,1) or price<=0 or qty<=0 or oid in self.orders or not math.isfinite(price+qty):raise ValueError('submit')
        if any(o.price==price and o.side==side and o.remaining>0 for o in self.orders.values()):raise ValueError('self queue unsupported')
        reserved=sum(o.remaining for o in self.orders.values() if o.side==side)
        if side*self.q+reserved+qty>self.limit+1e-12:raise ValueError('inventory reservation cap')
        self.orders[oid]=Order(oid,side,price,qty,now+self.latency)
    def cancel(self,oid,now):
        if now!=self.last or oid not in self.orders:raise ValueError('cancel')
        self.orders[oid].cancel_at=now+self.latency
    def _arrivals(self,t,inclusive):
        due=lambda x:x<=t if inclusive else x<t
        for o in self.orders.values():
            if o.remaining<=0:continue
            if o.cancel_at is not None and due(o.cancel_at):o.remaining=0;self.log.append((t,o.oid,'cancel'));continue
            if not o.live and due(o.arrive):
                if self.book is None or o.arrive-self.book['t']>self.age:self.blocked='STALE_BOOK_AT_ARRIVAL';return
                bids,asks=self.book['bids'],self.book['asks'];touch=max(bids) if o.side==1 else min(asks)
                # no hidden queue for price-improving quotes / deeper unknown price; exact visible level required
                levels=bids if o.side==1 else asks
                if o.price not in levels or (o.side==1 and o.price>=min(asks)) or (o.side==-1 and o.price<=max(bids)):
                    o.remaining=0;self.log.append((t,o.oid,'reject_unmodeled_or_marketable'));continue
                o.ahead=levels[o.price];o.live=True;self.log.append((t,o.oid,'active'))
    def event(self,e):
        if self.blocked:raise ValueError(self.blocked)
        t=int(e['t']);seq=int(e['seq']);kind=e['type']
        if t<self.last or (self.seq is not None and seq!=self.seq+1):self.blocked='SEQUENCE_GAP';raise ValueError(self.blocked)
        self._arrivals(t,False)
        if self.blocked:raise ValueError(self.blocked)
        if kind=='book':
            b={float(p):float(q) for p,q in e['bids']};a={float(p):float(q) for p,q in e['asks']}
            if not b or not a or max(b)>=min(a) or any(p<=0 or q<=0 or not math.isfinite(p+q) for p,q in list(b.items())+list(a.items())):self.blocked='INVALID_BOOK';raise ValueError(self.blocked)
            self.book=dict(t=t,bids=b,asks=a)
            for o in self.orders.values():
                if o.live and o.remaining>0 and o.price not in (b if o.side==1 else a):
                    # Unknown depletion/cancellation; don't infer fill. Block further replay if resting quote disappears.
                    self.blocked='RESTING_LEVEL_DISAPPEARED';raise ValueError(self.blocked)
        elif kind=='trade':
            if self.book is None or t-self.book['t']>self.age:self.blocked='STALE_BOOK';raise ValueError(self.blocked)
            p=float(e['price']);v=float(e['qty']);ag=int(e['aggressor'])
            if ag not in (-1,1) or p<=0 or v<=0 or not math.isfinite(p+v):raise ValueError('trade')
            for o in self.orders.values():
                if o.live and o.remaining>0 and o.side==-ag and o.price==p:
                    ahead=min(o.ahead,v);o.ahead-=ahead;v-=ahead;fill=min(o.remaining,v);o.remaining-=fill;v-=fill
                    if fill>0:
                        fee=fill*p*self.fee;self.q+=o.side*fill;self.cash-=o.side*fill*p+fee;self.fills.append(dict(t=t,oid=o.oid,side=o.side,price=p,qty=fill,fee=fee,inventory=self.q));assert abs(self.q)<=self.limit+1e-10
        else:raise ValueError('event type')
        self.last=t;self.seq=seq;self._arrivals(t,True)
        if self.blocked:raise ValueError(self.blocked)
    def nav(self):
        if self.book is None:raise ValueError('no mark')
        mid=(max(self.book['bids'])+min(self.book['asks']))/2;return self.cash+self.q*mid
    def markouts(self,books,horizon_ms):
        """Offline diagnostic. Books must be future-observed, never decision inputs."""
        out=[]
        for f in self.fills:
            hit=next((b for b in books if b['t']>=f['t']+horizon_ms),None)
            if hit is None:out.append(None);continue
            mid=(max(p for p,q in hit['bids'])+min(p for p,q in hit['asks']))/2;out.append(f['side']*(mid-f['price'])*f['qty']-f['fee'])
        return out

def inventory_quote(mid,q,sigma2,tau,gamma,half_spread,tick):
    if min(mid,half_spread,tick)<=0 or min(sigma2,tau,gamma)<0:raise ValueError('quote inputs')
    center=mid-gamma*q*sigma2*tau;bid=math.floor((center-half_spread)/tick)*tick;ask=math.ceil((center+half_spread)/tick)*tick
    if not 0<bid<ask:raise ValueError('invalid quote')
    return bid,ask
