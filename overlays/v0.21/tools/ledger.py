from base21 import *
import csv,collections,shutil,engine_cents as ec,clocks
C=collections.Counter
def csvout(f,rows):
 with f.open('w',newline='',encoding='utf8') as g:
  w=csv.DictWriter(g,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def lines(f):return [json.loads(x) for x in f.read_bytes().splitlines()]
def run(a):
 ec.setup(a);records=[];total=C();quality=C();archive=C();extra=C();strict=C();roll=[];stats=[];ac=[];prev=None
 keys='records snapshots depth trades first_E last_E first_rx last_rx first_U first_u first_pu last_u market NA00 invalid_market other id_discontinuities id_noninc rx_reversal rx_before_ET T_after_E max_lag lag_gt1000 first_depth_rx depth_gap_gt1000 max_depth_gap snapshot_u market_mBTC skipped_ids'.split()
 rows=plan(a);origins={x['i']:x['source'] for x in lines(a/'transfer.jsonl') if x['status']=='VERIFIED'}
 for r in rows:
  i=r['i'];f=f'{i:04d}.json'
  out=dict(i=i,tar_index=r['tar_index'],schema=r['schema'],root=r['root'],v4=r['status'],eligible=int(r['eligible']),proof=r['proof_hash'],v4_reasons='|'.join(r['reasons']),raw_sha256=r['ident']['batch_sha256'],bytes=r['bytes'])
  records.append(out)
  if not r['eligible']:
   out.update(strict='EXCLUDED',archive='NOT_QUERIED');ck(i not in origins,'excluded');continue
  v=load(a/'state'/f);ck(v['i']==i and v['root']==r['root'] and v['raw']==out['raw_sha256'],'identity')
  if i==r['root']:prev=None
  shadow=bool(v.get('quarantine'))
  if shadow:
   ck(i==2669 and v['parent']==None and v['engine']==digest(canon([sha(P/'tools/shadow.c'),sha(P/'tools/engine.py'),sha(a/'shadow.dll'),sha(a/'pin.json')])),'quarantine')
   for ext in ['book','grid']:ck(sha(ec.path(a,r,ext))==v[ext+'_hash'],'shadow state')
  else:ck(ec.cached(a,r,prev)==v,'checkpoint')
  c=v['stats'];ck((prev is not None and prev['root']==v['root'] and c[10]==prev['stats'][11]) or (prev is None and c[1]==1 and (c[8]<=c[26]<c[9] or shadow and c[10]==c[26]<c[8])),'bridge')
  prev=v;cnt=dict(zip(keys,c));total.update(cnt);roll.append([i,r['bytes'],v['raw']])
  if not shadow:strict.update(cnt)
  out.update(origin=origins[i],strict='QUARANTINED' if shadow else 'STRUCTURAL_PASS',engine=v['engine'],price_scale=v.get('price_scale',10),book=v['book_hash'],grid=v['grid_hash'],parent=v['parent'],observed_minutes=v['observed_minutes'],empty_seconds=v['missing_whole_seconds'],levels=v['levels'],wire=v['status'],**cnt)
  for tag in ['depth','trade']:
   for pct,lag in zip([50,95,99],v[tag+'_lag']):out[f'{tag}_p{pct}_ms']=lag
  if any(clocks.counts(v)):out['clock_mask_sha256']=sha(a/'clocks'/f'{i:04d}.bin')
  if v['status']=='QA_FLAGS':
   z=load(a/'exceptions'/f);ck(z['sha256']==v['raw'] and sum(z['extras'].values())==sum(c[14:16]),'extras')
   extra.update(z['extras']);out.update(classes=canon(z['extras']).decode(),max_internal_reversal=z['max_rx_reversal_ms'],cross_batch_reversals=z['cross_batch_reversals'])
  z=load(a/'archive_check'/f);ck(z['i']==i and z['rows']==c[12] and z['matched']+z['different']+z['absent']==z['compared']<=c[12],'compare')
  ar={k:z[k] for k in ['compared','matched','absent','different','extra_in_span']};ar['unavailable']=c[12]-z['compared'];archive.update(ar)
  mode='MISMATCH' if any(ar[k] for k in ['absent','different','extra_in_span']) else 'PARTIAL' if ar['unavailable'] and ar['compared'] else 'UNAVAILABLE' if ar['unavailable'] else 'EXACT'
  out.update(archive=mode,projection=z['source'],missing_days='|'.join(z['missing_days']),**ar)
  issues=[k for k in ['invalid_market','other','id_discontinuities','rx_reversal','rx_before_ET','T_after_E','lag_gt1000','depth_gap_gt1000'] if out[k]]
  if shadow:issues.append('ROOT')
  if mode!='EXACT':issues.append(mode)
  out.update(flags='|'.join(issues),qa='REVIEW' if issues else 'NO_LISTED_FLAG')
  quality.update(issues)
  stats.append(out)
 ck(digest(canon(roll))==load(H/'raw_seal.json')['independent_sha256_root'],'full hash list')
 ck(total['records']==load(H/'freeze.json')['eligible_events']==622609588 and len(stats)==2964,'closure')
 csvout(P/'batches.csv',records)
 for k in ['transfer','replay']:shutil.copyfile(a/(k+'.jsonl'),H/(k+'.jsonl'))
 for name in ['trades','aggTrades']:
  ac.extend([dict(kind=name,**r) for r in lines(a/'vision'/name/'events.jsonl')])
 save(H/'vision.json',ac)
 groups=[load(f) for f in sorted((a/'groups').glob('*.json'))];csvout(H/'groups.csv',groups);gs=C()
 for row in groups:gs.update({k:t for k,t in row.items() if k!='day'})
 metrics='records snapshots depth trades market NA00 invalid_market other id_discontinuities id_noninc rx_reversal rx_before_ET T_after_E lag_gt1000 depth_gap_gt1000 market_mBTC skipped_ids'.split()
 report=dict(catalog=len(rows),attempted=len(stats),bytes=sum(x['bytes'] for x in stats),strict=C(x['strict'] for x in stats),versions=C(x['price_scale'] for x in stats),wire=C(x['wire'] for x in stats),flags=quality,qa=C(x['qa'] for x in stats),strict_totals={k:strict[k] for k in metrics},all_including_quarantine={k:total[k] for k in metrics},extra_classes=extra,archive=archive,archive_batches=C(x['archive'] for x in stats),mismatched_ids=[x['i'] for x in stats if x['archive']=='MISMATCH'],daily_pairs=len(groups),groups=gs,peaks={k:max(x.get(k,0) for x in stats) for k in ['depth_p99_ms','trade_p99_ms','max_lag','max_depth_gap','max_internal_reversal']},authority=0)
 save(H/'replay_summary.json',report);print(canon(report).decode())
if __name__=='__main__':run(Path(sys.argv[1]))
