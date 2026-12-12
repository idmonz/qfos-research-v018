"""Append-only source-lineage inventory; counts records, not independent trials."""
import csv,json,pathlib
from collect import sha,canon,put
from c7_replay_v11 import CASES,CMP
ROOT=pathlib.Path(__file__).resolve().parents[1]

def build(root=ROOT):
    root=pathlib.Path(root);out=[]
    for p in [root/'registry/C4_trial_cells.json',root/'registry/C6_trial_registry.csv']:
        b=p.read_bytes();rows=json.loads(b)['cells'] if p.suffix=='.json' else list(csv.DictReader(b.decode().splitlines()))
        for i,r in enumerate(rows):out.append(dict(era=p.name.split('_')[0],source=str(p.relative_to(root)),source_sha256=sha(b),ordinal=i+1,record=r,record_id=sha(canon([str(p.relative_to(root)),i,r])),authority=0))
    names=['T30','LSC','A_LSCVOL','EQ1','EQ2','C_STATIC','AB_EW','FAM_EW','REV','REV_BN','RESID_REV','RESID_BN','F_TREND','F_X','F_FUND','F_REV','F_SHOCK','ERC_RAW','ERC_CAP','ERC_ACTIVE','ERC_SAFE','ADD_RESID','ADD_BN','REPLACE_REV']+[f'{k}_{mode}_{side}' for k,_,_ in CMP for mode in ('risk','gross') for side in ('base','test')]
    ids=['1a29fb7d25848191a9c7bc8477988d89','a761c4ee68788191af4bf09e158b468c','595c3939286081919ab9c9102db792f9','18711a80f31c8191890432a6f22191f5','a49ff057ffa88191a390f74e91b39c47']
    for (bp,lag),id in zip(CASES,ids):
        for m in names:
            r=dict(model=m,cost=bp,lag=lag,days=1065,source_dataset_id='c6fb5223f732d579cc2eb17b49572a96176e3d5cd53196d42ad0f364cdb8942a',status='C7_RETURN_PARITY_PASS_HISTORICAL',independent_audit='page_ebd59490e5cc8191ae0821458c5cb004');out.append(dict(era='C7',source='page_'+id,record=r,record_id=sha(canon([id,r])),authority=0))
    # Include existing C5 and all earlier experiment file paths as evidence inventory, not imputed cells.
    files=[dict(path=str(p.relative_to(root)),sha256=sha(p.read_bytes()),bytes=p.stat().st_size) for p in sorted((root/'experiments').rglob('*')) if p.is_file() and 'C7_R1' not in p.parts]
    return dict(records=out,source_files=files,global_trial_count_complete=False,global_DSR=None,global_PBO=None,global_SPA=None,authority=0)
if __name__=='__main__':put(ROOT/'registry/C7_integrated_trial_index.json',canon(build()))
