import json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))
from orchestration.financial_facts import quantities, table_quantities

with open(r'eval_artifacts\research_studies\20261018T225157518299Z\live\Q15_v1_graph.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

for idx, s in enumerate(d.get('sources', [])):
    content = s.get('content', '')
    if '21%' in content or '19%' in content or 'operating income' in content.lower():
        print(f"=== Source {idx} ({s.get('document_id')}) ===")
        for line in content.splitlines():
            if '21%' in line or '19%' in line or 'operating income' in line.lower():
                print(line)
