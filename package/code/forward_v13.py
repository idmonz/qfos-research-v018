"""Research governance only. Digest is a commitment, not trusted timestamp or live approval."""
import re, datetime as dt
from collect import canon,sha

def seal(protocol):
    required={'research_cutoff','forward_start','forward_end','models','cost_lag','dataset_id','code_hashes','pit_required','selection_rule'}
    if not required<=set(protocol):raise ValueError('protocol fields')
    a,b,c=[dt.date.fromisoformat(protocol[k]) for k in ('research_cutoff','forward_start','forward_end')]
    if not a<b<c or (c-b).days<180 or protocol['pit_required'] is not True or protocol['selection_rule']!='NO_POST_START_RETUNING' or not protocol['models'] or len(set(protocol['models']))!=len(protocol['models']):raise ValueError('forward protocol')
    if not re.fullmatch('[a-f0-9]{64}',protocol['dataset_id']) or not protocol['code_hashes'] or any(not re.fullmatch('[a-f0-9]{64}',h) for h in protocol['code_hashes'].values()):raise ValueError('provenance')
    return dict(protocol=protocol,sha256=sha(canon(protocol)),authority=0,status='DRAFT_COMMITMENT_NOT_EXTERNALLY_TIMESTAMPED')

def verify_seal(record):
    if record!=seal(record['protocol']):raise ValueError('commitment changed')
    return record['protocol']

def pit_membership(records,universe,t,min_age=0):
    """Require a known record for EVERY candidate (including nontrading), no inferred omissions.
    Candidate universe completeness itself requires separate historical exchange evidence.
    """
    if not universe or len(set(universe))!=len(universe) or min_age<0:raise ValueError('universe')
    result=[]
    for s in universe:
        a=[]
        for r in records:
            if r['symbol']!=s:continue
            if not re.fullmatch('[a-f0-9]{64}',r.get('source_sha256','')) or r['effective_from']>=r['effective_to'] or r['status'] not in ('TRADING','NOT_LISTED','HALTED','DELISTED'):raise ValueError('membership evidence')
            if r['available_at']<=t and r['effective_from']<=t<r['effective_to']:a.append(r)
        if len(a)!=1:raise ValueError('missing/ambiguous PIT record: '+s)
        r=a[0]
        if r['status']=='TRADING':
            if r['listed_at'] is None or r['listed_at']>t:raise ValueError('invalid listing time')
            if r['listed_at']+min_age<=t:result.append(s)
    return sorted(result)
