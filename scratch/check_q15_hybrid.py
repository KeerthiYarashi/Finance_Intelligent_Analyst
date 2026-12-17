import json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))
from orchestration.validator import EvidenceValidator

with open(r'eval_artifacts\research_studies\20261018T225157518299Z\live\Q15_v1_hybrid.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

# Find answer
for step in d.get('trace', []):
    if step.get('node') == 'generate':
        ans = step.get('state', {}).get('answer')
        print("v1_hybrid Q15 generate answer:\n", ans)
        sources = step.get('state', {}).get('sources', [])
        context = step.get('state', {}).get('context', '')
        if not context.strip():
            context = "\n".join(s.get('content') or '' for s in sources)
        analysis = step.get('state', {}).get('analysis', {})
        v = EvidenceValidator()
        res = v.validate(d['question'], ans, context, sources, analysis=analysis)
        print("\nv1_hybrid Q15 Validation:\n", res)
        break
