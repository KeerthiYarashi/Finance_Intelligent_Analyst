import json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))
from orchestration.validator import EvidenceValidator

with open(r'eval_artifacts\research_studies\20261018T225157518299Z\live\Q02_v1_graph.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

sources = d.get('sources', [])
ans = "Based on the provided context, the net income for Q2 FY26 was **$38.5** (in billions)."
v = EvidenceValidator()
res = v._validate_fact_bindings(d['question'], ans, d.get('context', ''), sources)
print('res:', res)
