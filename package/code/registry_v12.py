"""Append provenance records, not an estimate of independent trials."""
import pathlib,json,csv
from collect import canon,sha,put,load
ROOT=pathlib.Path(__file__).resolve().parents[1]

def build(root=ROOT):
    root=pathlib.Path(root);m=load(root/'registry/C7_integrated_trial_index.json');rows=list(m['records']);e=load(root/'experiments/C8_v12/evidence.json');names=[r['record']['model'] for r in rows if r['era']=='C7' and r['record']['cost']==10 and r['record']['lag']==0];assert len(set(names))==52
    def append(era,source,record,ordinal=None,digest=None):
        a=dict(era=era,source=source,record=record,authority=0)
        if ordinal is not None:a['ordinal']=ordinal
        if digest is not None:a['source_sha256']=digest
        a['record_id']=sha(canon(a));rows.append(a)
    for era,fn in [('C3','legacy_v07/experiments/C3_48_cells.csv'),('C5','experiments/C5_connector/main_42_cells.csv'),('C5','experiments/C5_connector/stress_60_cells.csv'),('C5','experiments/C5_connector/loo_96_cells.csv'),('C5','experiments/C5_carry/carry_36_cells.csv')]:
        with (root/fn).open() as f:
            for i,r in enumerate(csv.DictReader(f),1):append(era,fn,r,i,sha((root/fn).read_bytes()))
    for excluded,page in e['loao']['pages'].items():
        for model in names:append('C8_LOAO',page,dict(model=model,excluded=excluded,cost=10,lag=0,days=1065,status='ACTUAL_REMOTE_C7_RECONSTRUCTED'))
    for r in e['pairs']['cells']:append('C8_PAIR',e['raw_audit']['page'],r)
    for r in e['conditional']['cells']:append('C8_SLEEVE',e['conditional']['page'],r)
    for i in range(48):append('C7_CARRY',e['prior_carry']['page'],dict(ordinal_in_source=i+1,status='HISTORICAL_STRESS_SCENARIO_REFERENCE_ONLY'))
    assert len({r['record_id'] for r in rows})==len(rows)
    inventory={str(p.relative_to(root)):sha(p.read_bytes()) for directory in ('experiments','registry','legacy_v07/experiments') for p in sorted((root/directory).rglob('*')) if p.is_file() and p.name!='C8_integrated_trial_index.json'}
    return dict(records=rows,source_files=inventory,global_trial_count_complete=False,global_DSR=None,global_PBO=None,global_SPA=None,authority=0,limitations=['provenance row count is not independent trial count','prior unpublished attempts and full aligned return paths not recovered','C7 carry references ordinal only; no duplicate-adjusted effective number','limited C8 tests separate from global governance'])
if __name__=='__main__':put(ROOT/'registry/C8_integrated_trial_index.json',canon(build()))
