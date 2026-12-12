"""Actual connector structured sample (reserialized, NOT REST wire bytes). Compare JS full-history prefix.
Terminal sample day has independent flatten and is not compared to nonterminal JS row.
"""
import pathlib,json,sys,numpy as np
from carry_margin_v10 import replay_margin
from collect import sha,canon,put
ROOT=pathlib.Path(__file__).resolve().parents[1];P=ROOT/'experiments/C6_actual_sample'
EXPECTED=[[1704067200000,9997.062520533176,0,0.6000000000000001,0,None,0,3499.549593468343,3499.549593468343,0.03545163232001654,0.6568916731726544,0,0,0,2.9991495912221526,0.06167012439887234],[1704153600000,9999.791414178228,0.6226172150999582,0.6226172150999582,0.6310377958084126,2.187730117806707,0,3433.5663488832356,3454.9458427454642,0.03545163232001654,0.6568916731726544,113.31588895303888,-114.48888060317476,3.9018852951879865,0,0],[1704240000000,10005.310792323307,0.6279931825788871,0.6279931825788871,0.652986226080807,2.071575921023102,0,3408.9214174025624,3455.738245272659,0.03545163232001654,0.6568916731726544,29.371907098557493,-27.85277818732332,4.0002492338444835,0,0],[1704326400000,10007.96581760679,0.5936789110215214,0.5936789110215214,0.6593354977730271,2.0992034016275833,0,3484.8580719978395,3552.6277369393297,0.03545163232001654,0.6568916731726544,-170.1711209784661,171.57759804612502,1.2485482158228507,0,0]]
def audit():
    raw=json.loads((P/'structured_response.json').read_bytes());d={s:{k:[[int(r[0]),*map(float,r[1:5])] for r in v[k]] for k in ('spot','perp','mark')}|{'f':[[int(r['fundingTime']),float(r['fundingRate']),float(r['markPrice'])] for r in v['f']]} for s,v in raw.items()}
    r=replay_margin(d,'2024-01-01','2024-01-05',10,.6,'GUARD');rows=r['rows'];err=[]
    for x,y in zip(rows,EXPECTED):
        v=[x['t'],x['nav'],x['pre_gross'],x['gross'],x['gross_upper_bound'],x['min_margin_ratio'],x['spot_cash'],*x['wallet'],*x['spot_q'],x['spot_pnl'],x['perp_mark_pnl'],x['funding'],x['fees'],x['execution']]
        for a,b in zip(v,y):
            if a is None or b is None:assert a is b
            else:err.append(abs(a-b));assert abs(a-b)<1e-8,(a,b)
    assert r['complete'];result=dict(status='ACTUAL_LOCAL_PREFIX_PARITY_ONLY',authority=0,structured_sha256=sha((P/'structured_response.json').read_bytes()),price_rows=36,funding_rows=30,compared_rows=4,numeric_comparisons=len(err),max_abs_error=max(err),local_terminal_rows=len(rows),limitations=['structured response manually reserialized, not wire bytes','endpoint funding last event 8h before end in short query; not historical schedule proof','only prefix 4 rows; not full long replay']);put(P/'projection.json',canon(d));put(P/'local_replay.json',canon(r));put(P/'prefix_reference.json',canon(EXPECTED));put(P/'audit.json',canon(result));print(result);return result
if __name__=='__main__':audit()
