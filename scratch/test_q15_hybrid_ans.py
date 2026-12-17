import json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))
from orchestration.validator import EvidenceValidator

with open(r'eval_artifacts\research_studies\20261018T225157518299Z\live\Q15_v1_hybrid.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

ans = d['self_correction']['original_answer']
sources = d.get('sources', [])
context = "\n".join(s.get('content') or '' for s in sources)
analysis = d.get('analysis', {})

v = EvidenceValidator()
res = v.validate(d['question'], ans, context, sources, analysis=analysis)
print("v1_hybrid Q15 Status:", res.get('status'))
print("v1_hybrid Q15 Issues:", json.dumps(res.get('issues'), indent=2))
