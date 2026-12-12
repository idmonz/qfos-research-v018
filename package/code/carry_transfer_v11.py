"""Explicit delayed collateral transfer ledger primitive. No exchange or liquidation claim."""
from dataclasses import dataclass,field
import math
@dataclass
class Collateral:
    cash:float
    wallets:dict
    pending:list=field(default_factory=list)
    clock:int=0
    def equity(self):return self.cash+sum(self.wallets.values())+sum(x['amount'] for x in self.pending)
    def advance(self,t):
        if t<self.clock:raise ValueError('backward clock')
        self.clock=t;done=[]
        for x in self.pending:
            if x['arrival']<=t:self.wallets[x['dest']]+=x['amount'];done.append(x)
        self.pending=[x for x in self.pending if x['arrival']>t];return done
    def submit(self,dest,amount,arrival):
        if dest not in self.wallets or not math.isfinite(amount) or amount<=0 or amount>self.cash or arrival<self.clock:raise ValueError('transfer blocked')
        self.cash-=amount;self.pending.append(dict(dest=dest,amount=amount,arrival=arrival));return self.advance(self.clock)
    def margin_check(self,required):
        if set(required)!=set(self.wallets) or any(not math.isfinite(v) or v<0 for v in required.values()):raise ValueError('margin schema')
        return all(self.wallets[k]>=v for k,v in required.items())
    def mark(self,dest,pnl):
        if not math.isfinite(pnl):raise ValueError('mark')
        self.wallets[dest]+=pnl
