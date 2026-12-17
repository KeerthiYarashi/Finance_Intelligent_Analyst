"""Actual document recall; distinct relevant identities, not any-hit scoring."""
import re


def document_identity(value):
    text=re.sub(r'[^a-z0-9]','',str(value or '').lower())
    period=re.search(r'fy(\d{2,4})q([1-4])',text)
    if period:
        year,quarter=period.groups()
    else:
        reverse=re.search(r'q([1-4])fy(\d{2,4})',text)
        if reverse:quarter,year=reverse.groups()
        else:year=quarter=None
    if year:
        kind='press' if 'pressrelease' in text or 'earnings' in text else 'slides' if 'slides' in text or 'investor' in text else 'other'
        return 'fy'+year[-2:]+'q'+quarter+':'+kind
    if text=='annualreport':return 'fy25annualreport'  # legacy alias in this frozen corpus
    return text


def document_metrics(reference,trace,mode='strict',ks=(1,5,10,20)):
    candidates=trace.get('retrieved_candidates',trace.get('retrieved_top20'))
    field='strict_primary_files' if mode=='strict' else 'relaxed_files'
    gold={document_identity(x) for x in reference.get('gold_evidence',{}).get(field,[]) if x}
    if candidates is None or not gold:return None
    ordered=[document_identity(c.get('source_file',c.get('source',c.get('document',c.get('document_id',''))))) for c in candidates]
    first=next((i for i,x in enumerate(ordered,1) if x in gold),None)
    return {**{'Recall@'+str(k):len(set(ordered[:k])&gold)/len(gold) for k in ks},
            'MRR':1/first if first else 0.0}
